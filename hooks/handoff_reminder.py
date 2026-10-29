"""handoff-reminder: reminds the USER to write handoff notes after a substantial session.

Why Stop and not SessionEnd: per the official docs, SessionEnd output (systemMessage,
additionalContext) is discarded, so a reminder there is invisible. We therefore register this
on Stop, show a user-only `systemMessage` (it never blocks and never reaches Claude),
and stay quiet unless the session did real work:
  - at least HOOKS_KIT_HANDOFF_MIN (default 5) Write/Edit/MultiEdit/NotebookEdit tool calls in the transcript, and
  - the session has not already invoked session-handoff (Skill tool call or slash command; a mere
    mention does not count, the skills listing in every transcript mentions it), and
  - we have not reminded for this session_id yet (marker file in the OS temp dir, name derived
    from a sanitized session_id; the only thing this kit ever writes).
If the event is SessionEnd, we only write one line to stderr (visible to nobody, kept for debugging).
Exit codes: always 0.
"""
import json
import os
import re
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _common import emit, note, read_event  # noqa: E402

EDIT_TOOLS = {"Write", "Edit", "MultiEdit", "NotebookEdit"}
TAIL = 4_000_000
MESSAGE = ("hooks-kit: substantial session without a handoff. "
           "Write your handoff notes (e.g. run a session-handoff skill) before you close it.")


def _handoff_in_text(text):
    return "<command-name>" in text and "session-handoff" in text.split("<command-name>", 1)[1][:80]


def analyze(transcript_path):
    """Return (edit_count, handoff_done).

    handoff_done is True only for a real invocation: a Skill tool_use naming session-handoff,
    or a user slash-command entry. A plain mention (e.g. the available-skills listing that
    Claude Code puts in every transcript) does NOT count; that bug made the first version silent.
    """
    edits, done = 0, False
    try:
        size = os.path.getsize(transcript_path)
        with open(transcript_path, "rb") as f:
            if size > TAIL:
                f.seek(size - TAIL)
                f.readline()
            lines = f.read().decode("utf-8", "replace").splitlines()
    except OSError:
        return 0, False
    for line in lines:
        try:
            rec = json.loads(line)
            msg = rec.get("message") or {}
            content = msg.get("content")
        except (ValueError, AttributeError):
            continue
        if rec.get("type") == "user" and isinstance(content, str) and _handoff_in_text(content):
            done = True
        if isinstance(content, list):
            for b in content:
                if not isinstance(b, dict):
                    continue
                if b.get("type") == "text" and rec.get("type") == "user" and _handoff_in_text(b.get("text") or ""):
                    done = True
                if b.get("type") != "tool_use":
                    continue
                if b.get("name") in EDIT_TOOLS:
                    edits += 1
                elif b.get("name") == "Skill" and "session-handoff" in str((b.get("input") or {}).get("skill", "")):
                    done = True
    return edits, done


def marker_path(session_id):
    """Per-session flag path, or None when the id is missing/odd: no shared fallback id, no flag, no reminder."""
    sid = session_id if isinstance(session_id, str) else ""
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", sid):
        return None
    return os.path.join(tempfile.gettempdir(), f"hooks-kit-handoff-{sid}.flag")


def main():
    event = read_event()
    if event is None:
        note("handoff-reminder: unreadable input, skipping")
        return 0
    if event.get("hook_event_name") == "SessionEnd":
        note(MESSAGE)
        return 0
    tp = event.get("transcript_path")
    marker = marker_path(event.get("session_id", ""))
    if not isinstance(tp, str) or not tp or not marker or os.path.exists(marker):
        return 0
    try:
        minimum = int(os.environ.get("HOOKS_KIT_HANDOFF_MIN", "5"))
    except ValueError:
        minimum = 5
    edits, done = analyze(tp)
    if done or edits < minimum:
        return 0
    try:
        # O_EXCL: never reuse an existing path; O_NOFOLLOW (POSIX): never follow a planted symlink.
        fd = os.open(marker, os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0), 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write("1")
    except FileExistsError:
        return 0  # someone (a parallel Stop, or a planted file) already holds the flag: stay silent
    except OSError:
        pass  # cannot write the flag: remind anyway; worst case it repeats next turn
    emit({"systemMessage": MESSAGE})
    return 0


if __name__ == "__main__":
    sys.exit(main())
