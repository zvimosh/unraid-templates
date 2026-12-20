#!/usr/bin/env python3
"""Posts the triage reply and labels. Every action is bound to one issue.

The issue number comes from the TRIAGE_ISSUE environment variable, which the
workflow sets from the event, so no caller can point it at another issue.
ai_reply.py posts the AI's reply through here, so the same checks apply to it:
at most one reply, existing non-protected labels only, @mentions broken,
unlisted links and token-like strings removed.

  view              show the issue (title, body, labels, comments)
  labels            list the repository's labels
  search QUERY      search this repository's issues (for duplicates)
  label NAME...     add labels (existing ones only, protected ones refused)
  reply [--answered] TEXT
                    post the one automatic reply (refused if one exists);
                    --answered asks the reporter to close it if it helped
  fallback          post a short standard reply if no automatic reply exists
"""
import json
import os
import re
import subprocess
import sys

MARKER = "<!-- issue-triage-reply -->"
MAX_REPLY = 3500
PROTECTED_LABELS = {"stale", "wontfix", "invalid", "fixed", "needs-logs", "good first issue", "help wanted"}
ALLOWED_LINK_HOSTS = {
    "github.com", "raw.githubusercontent.com", "docs.unraid.net", "forums.unraid.net",
    "hub.docker.com", "www.pgbouncer.org", "pgbouncer.org", "tailscale.com",
}
AI_NOTE = "🤖 Automatic first reply, written by AI from this repository's docs. It can be wrong."
AI_FOOTER = f"\n\n---\n<sub>{AI_NOTE} The maintainer has been notified and will follow up.</sub>\n" + MARKER
AI_FOOTER_ANSWERED = (
    f"\n\n---\n<sub>{AI_NOTE} If this solves it, please close the issue. "
    "If not, reply here and the maintainer will take a look.</sub>\n" + MARKER
)
FALLBACK_TEXT = (
    "Thanks for opening this issue! The maintainer has been notified and will reply as soon as possible.\n\n"
    "If you haven't already, please add your Unraid version, the settings you changed from the template "
    "defaults, and the container log around the error. Remove passwords, keys, domains and IP addresses "
    "first: this issue is public.\n\n" + MARKER
)

DRY_RUN = os.environ.get("TRIAGE_DRY_RUN") == "1"


def fail(msg):
    print(f"error: {msg}", file=sys.stderr)
    sys.exit(2)


def issue_number():
    n = os.environ.get("TRIAGE_ISSUE", "")
    if not re.fullmatch(r"[0-9]+", n):
        fail("TRIAGE_ISSUE is not set to an issue number")
    return n


def repo():
    r = os.environ.get("GITHUB_REPOSITORY", "")
    if not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", r):
        fail("GITHUB_REPOSITORY is not set")
    return r


def shown(cmd):
    """The command for the dry-run log, with comment text replaced by its length."""
    return [f"<{len(a)} characters>" if i and cmd[i - 1] in ("--body", "--comment") else a
            for i, a in enumerate(cmd)]


def gh(*args, capture=True):
    cmd = ["gh", *args]
    if DRY_RUN and args[0] in ("issue",) and args[1] in ("edit", "comment"):
        print("DRY RUN:", json.dumps(shown(cmd), ensure_ascii=False))
        return ""
    res = subprocess.run(cmd, capture_output=capture, text=True)
    if res.returncode != 0:
        fail(f"gh {args[0]} {args[1]} failed: {res.stderr.strip()[:300]}")
    return res.stdout


def has_auto_reply():
    if DRY_RUN and os.environ.get("TRIAGE_DRY_HAS_REPLY") is not None:
        return os.environ["TRIAGE_DRY_HAS_REPLY"] == "1"
    out = gh("issue", "view", issue_number(), "--repo", repo(), "--json", "comments")
    comments = json.loads(out or "{}").get("comments", [])
    return any(MARKER in (c.get("body") or "") for c in comments)


# Credentials a manipulated model might try to echo: GitHub tokens, Anthropic keys
# and access tokens, JWTs (such as the Actions OIDC token), runner variable names,
# and long opaque strings.
SECRET_PATTERNS = [
    r"\b(gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,})",
    r"\bsk-ant-[A-Za-z0-9_-]{10,}",
    r"\beyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]*",
    r"\b(ACTIONS_ID_TOKEN_REQUEST_(TOKEN|URL)|ACTIONS_RUNTIME_TOKEN|GITHUB_TOKEN|GH_TOKEN)\b\S*",
    r"\b[A-Za-z0-9+_-]{48,}={0,2}",
]


def redact(text):
    for pattern in SECRET_PATTERNS:
        text = re.sub(pattern, "(removed)", text)
    return text


def clean_reply(text):
    text = redact(text.replace(MARKER, ""))
    # No pings: break @mentions with a zero-width joiner.
    text = re.sub(r"@(?=[A-Za-z0-9-])", "@\u200d", text)

    def check_url(m):
        url = m.group(0)
        host = re.sub(r"^https?://", "", url, flags=re.I).split("/")[0].split(":")[0].lower()
        return url if host in ALLOWED_LINK_HOSTS else "(link removed)"

    text = re.sub(r"https?://[^\s)\]>\"']+", check_url, text, flags=re.I)
    text = text.strip()
    if not text:
        fail("empty reply")
    if len(text) > MAX_REPLY:
        text = text[:MAX_REPLY].rstrip() + " …"
    return text


def main(argv):
    if not argv:
        fail(__doc__)
    cmd, args = argv[0], argv[1:]
    n, r = issue_number(), repo()
    if cmd == "view" and not args:
        print(gh("issue", "view", n, "--repo", r, "--comments"))
    elif cmd == "labels" and not args:
        print(gh("label", "list", "--repo", r, "--limit", "200"))
    elif cmd == "search" and len(args) == 1:
        print(gh("search", "issues", args[0], "--repo", r, "--limit", "10"))
    elif cmd == "label" and args:
        out = gh("label", "list", "--repo", r, "--limit", "200", "--json", "name")
        existing = {l["name"] for l in json.loads(out or "[]")}
        wanted = [l for l in args if l in existing and l not in PROTECTED_LABELS]
        skipped = [l for l in args if l not in wanted]
        if wanted:
            gh("issue", "edit", n, "--repo", r, *sum((["--add-label", l] for l in wanted), []))
        print(f"added: {wanted}; skipped: {skipped}")
    elif cmd == "reply" and (len(args) == 1 or (len(args) == 2 and args[0] == "--answered")):
        if has_auto_reply():
            fail("an automatic reply already exists on this issue")
        footer = AI_FOOTER_ANSWERED if len(args) == 2 else AI_FOOTER
        gh("issue", "comment", n, "--repo", r, "--body", clean_reply(args[-1]) + footer)
        print("reply posted")
    elif cmd == "fallback" and not args:
        if has_auto_reply():
            print("automatic reply already exists; nothing to do")
        else:
            gh("issue", "comment", n, "--repo", r, "--body", FALLBACK_TEXT)
            print("fallback reply posted")
    else:
        fail(f"unknown or malformed command: {cmd}")


if __name__ == "__main__":
    main(sys.argv[1:])
