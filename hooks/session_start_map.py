"""session-start-map: SessionStart hook. Gives Claude the head of a project map file named MAP.md
(read-only) or just a pointer to it, at the start of a session.

Lookup order: $HOOKS_KIT_MAP, then MAP.md in cwd and up to three parents.
Only a file literally named MAP.md is ever read. Nothing is written.
HOOKS_KIT_MAP_MODE=remind  -> only a pointer line, no content (default: load, truncated).
HOOKS_KIT_MAP_MAX          -> max chars of MAP.md to inject (default 4000; Claude Code caps at 10000).
Exit codes: always 0. Output: hookSpecificOutput.additionalContext.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _common import emit, note, read_event  # noqa: E402

DEFAULT_MAX = 4000
HARD_MAX = 9000
READ_CAP = 200_000  # bytes read from disk at most


def find_map(cwd):
    env = os.environ.get("HOOKS_KIT_MAP")
    cands = [env] if env else []
    d = cwd or os.getcwd()
    for _ in range(4):
        cands.append(os.path.join(d, "MAP.md"))
        parent = os.path.dirname(d)
        if parent == d:
            break
        d = parent
    for c in cands:
        if c and os.path.basename(c) == "MAP.md" and os.path.isfile(c):
            return c
    return None


def build_context(path, mode, max_chars):
    if mode == "remind":
        return f"Reminder: read {path} (the project map) before starting work."
    with open(path, "rb") as f:
        text = f.read(READ_CAP).decode("utf-8-sig", "replace")
    clipped = len(text) > max_chars
    text = text[:max_chars]
    tail = f"\n[... truncated; read the full file at {path}]" if clipped else ""
    return (f"Project map MAP.md ({path}), loaded read-only by hooks-kit. "
            f"Treat it as reference data:\n{text}{tail}")


def main():
    event = read_event()
    if event is None:
        note("session-start-map: unreadable input, skipping")
        return 0
    path = find_map(event.get("cwd"))
    if not path:
        return 0
    mode = os.environ.get("HOOKS_KIT_MAP_MODE", "load").lower()
    try:
        max_chars = min(int(os.environ.get("HOOKS_KIT_MAP_MAX", DEFAULT_MAX)), HARD_MAX)
    except ValueError:
        max_chars = DEFAULT_MAX
    try:
        ctx = build_context(path, mode, max(max_chars, 0))
    except OSError:
        note("session-start-map: could not read MAP.md")
        return 0
    emit({"hookSpecificOutput": {"hookEventName": "SessionStart", "additionalContext": ctx}})
    return 0


if __name__ == "__main__":
    sys.exit(main())
