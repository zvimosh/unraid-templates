"""Local checks for Unraid dockerMan templates before publishing.

Usage: python tools/validate_template.py templates/*.xml
"""
import pathlib
import re
import sys
try:
    import defusedxml.ElementTree as ET  # safer parser when available
except ImportError:
    import xml.etree.ElementTree as ET  # templates are local files you wrote

REQUIRED = ['Name', 'Repository', 'Registry', 'Network', 'Support', 'Project', 'Overview', 'Category', 'TemplateURL', 'Icon']
CONFIG_ATTRS = ['Name', 'Target', 'Default', 'Mode', 'Description', 'Type', 'Display', 'Required', 'Mask']
TYPES = {'Port', 'Path', 'Variable', 'Label', 'Device'}
DISPLAYS = {'always', 'always-hide', 'advanced', 'advanced-hide'}


def check(path):
    errs = []
    raw = path.read_text(encoding='utf-8')
    if re.search(r'&(?!amp;|lt;|gt;|quot;|apos;|#)', raw):
        errs.append('bare & (escape as &amp;)')
    try:
        root = ET.fromstring(raw)
    except ET.ParseError as e:
        return [f'XML parse error: {e}']
    if root.tag != 'Container' or root.get('version') != '2':
        errs.append('root must be <Container version="2">')
    for tag in REQUIRED:
        el = root.find(tag)
        if el is None or not (el.text or '').strip():
            errs.append(f'missing or empty <{tag}>')
    repo = (root.findtext('Repository') or '').strip()
    if not repo:
        errs.append('empty Repository')
    for tag in ('TemplateURL', 'Icon', 'Support', 'Project'):
        v = (root.findtext(tag) or '').strip()
        if v and not v.startswith('https://'):
            errs.append(f'<{tag}> should be https: {v}')
    if not (root.findtext('Icon') or '').lower().endswith('.png'):
        errs.append('Icon should be a PNG')
    targets, names = set(), set()
    for c in root.findall('Config'):
        for a in CONFIG_ATTRS:
            if c.get(a) is None:
                errs.append(f'Config {c.get("Name")!r} missing attribute {a}')
        if c.get('Type') not in TYPES:
            errs.append(f'Config {c.get("Name")!r} bad Type {c.get("Type")}')
        if c.get('Display') not in DISPLAYS:
            errs.append(f'Config {c.get("Name")!r} bad Display {c.get("Display")}')
        key = (c.get('Type'), c.get('Target'))
        if key in targets:
            errs.append(f'duplicate Target {key}')
        targets.add(key)
        if c.get('Name') in names:
            errs.append(f'duplicate Config Name {c.get("Name")!r}')
        names.add(c.get('Name'))
        if re.search(r'<[A-Za-z_]+>', c.get('Description') or ''):
            errs.append(f'Config {c.get("Name")!r} description looks like an HTML tag')
        if re.search(r'pass|secret|token|key', c.get('Target') or '', re.I) and c.get('Type') == 'Variable' \
                and c.get('Mask') != 'true' and 'QUERY' not in (c.get('Target') or ''):
            errs.append(f'Config {c.get("Name")!r} looks secret but Mask is not true')
        if (c.text or '').strip() and c.get('Mask') == 'true':
            errs.append(f'Config {c.get("Name")!r} ships a value for a masked field')
    return errs


bad = 0
for arg in sys.argv[1:]:
    p = pathlib.Path(arg)
    e = check(p)
    bad += len(e)
    print(f'{p}: ' + ('OK' if not e else ''))
    for x in e:
        print(f'  - {x}')
sys.exit(1 if bad else 0)
