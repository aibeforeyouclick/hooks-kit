"""secret-guard: PreToolUse hook. Blocks access to well-known secret files and
blocks writing text that looks like a credential.

Exit codes: always 0. A deny is expressed as JSON on stdout
(hookSpecificOutput.permissionDecision = "deny"). Unparseable input fails OPEN
(exit 0, note on stderr) because a broken guard must not freeze the session;
see THREAT-MODEL.md. The reason text never contains the matched value, only the rule name.
"""
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _common import emit, note, read_event  # noqa: E402

FILE_TOOLS = {"Read", "Write", "Edit", "MultiEdit", "NotebookEdit", "NotebookRead"}
WRITE_TOOLS = {"Write", "Edit", "MultiEdit", "NotebookEdit"}
SEARCH_TOOLS = {"Grep", "Glob"}
SHELL_TOOLS = {"Bash", "PowerShell"}
SAFE_ENV_SUFFIX = (".example", ".sample", ".template", ".dist", ".defaults")

SECRET_BASENAME = [
    (re.compile(r"^\.env(\..+)?$"), ".env file"),
    (re.compile(r"^id_(rsa|dsa|ecdsa|ed25519)(?!.*\.pub$).*$"), "SSH private key"),
    (re.compile(r".+\.(pem|key|pfx|p12|ppk|keystore|jks)$"), "key/certificate file"),
    (re.compile(r"^(\.netrc|\.npmrc|\.pypirc|\.git-credentials|\.pgpass)$"), "credentials file"),
    (re.compile(r"^(credentials|credentials\.json|service-account.*\.json|secrets?\.(json|ya?ml|toml))$"),
     "credentials file"),
]
SECRET_PATH_PARTS = [
    ("/.ssh/", "SSH directory"),
    ("/.aws/credentials", "AWS credentials"),
    ("/.gnupg/", "GnuPG directory"),
    ("/.config/gh/hosts.yml", "GitHub CLI token"),
    ("/.docker/config.json", "Docker credentials"),
]

# Only the rule NAME is ever reported, never the matched text.
SECRET_CONTENT = [
    (re.compile(r"AKIA[0-9A-Z]{16}"), "AWS access key id"),
    (re.compile(r"-----BEGIN (?:[A-Z]+ )?PRIVATE KEY(?: BLOCK)?-----"), "private key block"),
    (re.compile(r"gh[pousr]_[A-Za-z0-9]{30,}"), "GitHub token"),
    (re.compile(r"github_pat_[A-Za-z0-9_]{40,}"), "GitHub fine-grained token"),
    (re.compile(r"sk-ant-[A-Za-z0-9_\-]{20,}"), "Anthropic API key"),
    (re.compile(r"sk-[A-Za-z0-9]{32,}"), "OpenAI-style API key"),
    (re.compile(r"xox[abprs]-[A-Za-z0-9-]{10,}"), "Slack token"),
    (re.compile(r"AIza[0-9A-Za-z_\-]{35}"), "Google API key"),
    (re.compile(r"""(?i)\b(?:password|passwd|secret|api[_-]?key|access[_-]?token|auth[_-]?token)\b\s*[:=]\s*["'][^"'\s]{12,}["']"""),
     "hard-coded credential assignment"),
]


def norm(path):
    p = str(path).replace("\\", "/")
    p = re.sub(r"/{2,}", "/", p)
    return os.path.normpath(p).replace("\\", "/") if p else p


def classify_path(path):
    """Return a rule name if the path points at a secret file, else None."""
    p = norm(path)
    if not p:
        return None
    base = p.rsplit("/", 1)[-1].lower().split(":")[0].rstrip(". ")  # NTFS stream / trailing dot tricks
    if base.startswith(".env") and base.endswith(SAFE_ENV_SUFFIX):
        return None
    for rx, name in SECRET_BASENAME:
        if rx.match(base):
            return name
    low = "/" + p.lower().lstrip("/")
    if not low.endswith("/"):
        low += "/"
    for part, name in SECRET_PATH_PARTS:
        if part in low or (part.endswith("credentials") and low.endswith(part + "/")):
            return name
    return None


def scan_text(text):
    if not isinstance(text, str):
        return None
    for rx, name in SECRET_CONTENT:
        if rx.search(text):
            return name
    return None


def written_texts(tool_input):
    for key in ("content", "new_string", "new_source"):
        v = tool_input.get(key)
        if isinstance(v, str):
            yield v
    for e in tool_input.get("edits") or []:
        if isinstance(e, dict) and isinstance(e.get("new_string"), str):
            yield e["new_string"]


def bash_secret_path(command):
    """Best effort: a shell command that names a secret file. Not a sandbox."""
    for token in re.split(r"""[\s;|&<>()"'`=]+""", command or ""):
        if token:
            rule = classify_path(token)
            if rule:
                return rule
    return None


def decide(event):
    """Return a deny reason string, or None to allow."""
    tool = event.get("tool_name")
    ti = event.get("tool_input")
    if not isinstance(ti, dict):
        return None
    if tool in FILE_TOOLS:
        rule = classify_path(ti.get("file_path") or ti.get("notebook_path") or ti.get("path") or "")
        if rule:
            return f"secret-guard: access to {rule} is blocked by policy. Ask the repository owner to handle it manually."
    elif tool in SEARCH_TOOLS:
        for key in ("path", "pattern", "glob"):
            rule = classify_path(ti.get(key) or "")
            if rule:
                return f"secret-guard: searching {rule} is blocked by policy."
    elif tool in SHELL_TOOLS:
        rule = bash_secret_path(ti.get("command"))
        if rule:
            return f"secret-guard: shell command touches {rule}; blocked by policy."
        rule = scan_text(ti.get("command"))
        if rule:
            return f"secret-guard: the shell command contains what looks like a {rule}; blocked by policy."
    if tool in WRITE_TOOLS:
        for text in written_texts(ti):
            rule = scan_text(text)
            if rule:
                return (f"secret-guard: the text to be written looks like a {rule}. "
                        "Never write secrets to files; record only where the secret is stored.")
    return None


def main():
    event = read_event()
    if event is None:
        note("secret-guard: unreadable input, failing open")
        return 0
    reason = decide(event)
    if reason:
        emit({"hookSpecificOutput": {"hookEventName": "PreToolUse",
                                     "permissionDecision": "deny",
                                     "permissionDecisionReason": reason}})
    return 0


if __name__ == "__main__":
    sys.exit(main())
