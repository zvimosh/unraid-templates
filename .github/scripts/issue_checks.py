#!/usr/bin/env python3
"""Rule-based issue checks. No AI runs this script.

  form-check     Close an issue that skipped the issue forms (no form label).
                 Writes ok=true|false to $GITHUB_OUTPUT.
  comment-check  Hide a comment that looks like a malware lure (download
                 links to archives or programs, download-and-run commands).

Inputs come from environment variables set by the workflow, never from
${{ }} expressions inside shell code:
  TRIAGE_ISSUE, GITHUB_REPOSITORY          form-check
  COMMENT_BODY, COMMENT_NODE_ID            comment-check
"""
import json
import os
import re
import subprocess
import sys
import time

FORM_LABELS = {"bug", "enhancement", "question"}
DRY_RUN = os.environ.get("TRIAGE_DRY_RUN") == "1"

NOT_FROM_FORM = (
    "Thanks for opening an issue! This repository only accepts issues made with one of its "
    "forms, because they ask for the details needed to help. Please open a new issue and pick "
    "**Template problem**, **Question** or **Idea or new template**.\n\n"
    "<!-- issue-checks: not-from-form -->"
)

# Links to archives or programs, the usual payload of "here is a fix" malware comments.
RISKY_FILE = re.compile(
    r"https?://\S+?\.(zip|rar|7z|tar|gz|tgz|exe|msi|scr|bat|cmd|ps1|vbs|js|jar|apk|dmg|pkg|deb|rpm|appimage|iso|img)\b",
    re.I,
)
DOWNLOAD = re.compile(r"\b(curl|wget|iwr|irm|invoke-webrequest|invoke-restmethod|bitsadmin|certutil)\b", re.I)
EXECUTE = re.compile(r"(\|\s*(ba)?sh\b|\|\s*iex\b|\biex\b|invoke-expression|\bpowershell\b.*-e(nc)?\b|chmod\s+\+x)", re.I)


def fail(msg):
    print(f"error: {msg}", file=sys.stderr)
    sys.exit(2)


def env(name, pattern):
    value = os.environ.get(name, "")
    if not re.fullmatch(pattern, value):
        fail(f"{name} is missing or malformed")
    return value


def shown(cmd):
    """The command for the dry-run log, with comment text replaced by its length."""
    return [f"<{len(a)} characters>" if i and cmd[i - 1] in ("--body", "--comment") else a
            for i, a in enumerate(cmd)]


def gh(*args):
    cmd = ["gh", *args]
    writes = args[:2] in (("issue", "close"), ("issue", "edit")) or args[:2] == ("api", "graphql")
    if DRY_RUN and writes:
        print("DRY RUN:", json.dumps(shown(cmd), ensure_ascii=False))
        return ""
    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode != 0:
        fail(f"gh {' '.join(args[:2])} failed: {res.stderr.strip()[:300]}")
    return res.stdout


def set_output(key, value):
    path = os.environ.get("GITHUB_OUTPUT")
    if path:
        with open(path, "a", encoding="utf-8") as f:
            f.write(f"{key}={value}\n")
    print(f"{key}={value}")


def form_check():
    n = env("TRIAGE_ISSUE", r"[0-9]+")
    repo = env("GITHUB_REPOSITORY", r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+")
    if DRY_RUN and "TRIAGE_DRY_LABELS" in os.environ:
        labels = set(filter(None, os.environ["TRIAGE_DRY_LABELS"].split(",")))
    else:
        labels = set()
        # Form labels can arrive a few seconds after the issue (paperless-ngx retries the same way).
        for delay in (0, 15, 30):
            time.sleep(delay)
            out = gh("issue", "view", n, "--repo", repo, "--json", "labels")
            labels = {l["name"] for l in json.loads(out or "{}").get("labels", [])}
            if labels & FORM_LABELS:
                break
    if labels & FORM_LABELS:
        set_output("ok", "true")
        return
    gh("issue", "edit", n, "--repo", repo, "--add-label", "invalid")
    gh("issue", "close", n, "--repo", repo, "--reason", "not planned", "--comment", NOT_FROM_FORM)
    set_output("ok", "false")


def is_suspicious(body):
    text = body.replace("`", "").replace("\\", "")
    if RISKY_FILE.search(text):
        return "link to an archive or program"
    if DOWNLOAD.search(text) and EXECUTE.search(text):
        return "download-and-run command"
    return None


def comment_check():
    body = os.environ.get("COMMENT_BODY", "")
    reason = is_suspicious(body)
    if not reason:
        print("comment looks fine")
        return
    node = env("COMMENT_NODE_ID", r"[A-Za-z0-9_=-]+")
    print(f"hiding comment: {reason}")
    gh(
        "api", "graphql",
        "-f", "query=mutation($id: ID!) { minimizeComment(input: {subjectId: $id, classifier: SPAM}) { minimizedComment { isMinimized } } }",
        "-f", f"id={node}",
    )


def main(argv):
    if argv == ["form-check"]:
        form_check()
    elif argv == ["comment-check"]:
        comment_check()
    else:
        fail(__doc__)


if __name__ == "__main__":
    main(sys.argv[1:])
