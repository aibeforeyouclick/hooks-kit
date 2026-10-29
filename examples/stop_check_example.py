"""EXAMPLE Stop hook (project-specific rule, shown as a pattern to copy, not part of the core kit).
Rule: if this session wrote/edited a `script.json` that has no non-empty `sources` block, or no
`privacy` line that is spoken in a phase, ask Claude to fix it before finishing.

"What changed this session" comes from the transcript file named in the event
(tool_use Write/Edit/MultiEdit on a file called script.json). No git, no directory scan.
Exit codes: always 0. Block = JSON {"decision": "block", "reason": ...}. When
`stop_hook_active` is true we never block again (prevents loops).
HOOKS_KIT_STOP_MODE=warn  -> only show a systemMessage to the user, do not block.
"""
import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "hooks"))
from _common import emit, note, read_event  # noqa: E402

TRANSCRIPT_TAIL_BYTES = 4_000_000
EDIT_TOOLS = {"Write", "Edit", "MultiEdit"}


def touched_scripts(transcript_path):
    """script.json paths written/edited in the transcript (order preserved, unique)."""
    found = []
    try:
        size = os.path.getsize(transcript_path)
        with open(transcript_path, "rb") as f:
            if size > TRANSCRIPT_TAIL_BYTES:
                f.seek(size - TRANSCRIPT_TAIL_BYTES)
                f.readline()  # drop the partial first line
            lines = f.read().decode("utf-8", "replace").splitlines()
    except OSError:
        return found
    for line in lines:
        try:
            msg = json.loads(line).get("message") or {}
            content = msg.get("content")
        except (ValueError, AttributeError):
            continue
        if not isinstance(content, list):
            continue
        for block in content:
            if not isinstance(block, dict) or block.get("type") != "tool_use":
                continue
            if block.get("name") not in EDIT_TOOLS:
                continue
            fp = (block.get("input") or {}).get("file_path")
            if isinstance(fp, str) and fp.replace("\\", "/").rsplit("/", 1)[-1] == "script.json":
                if fp not in found:
                    found.append(fp)
    return found


def problems(script_path, cwd):
    p = script_path if os.path.isabs(script_path) else os.path.join(cwd or "", script_path)
    try:
        with open(p, encoding="utf-8-sig") as f:
            script = json.load(f)
    except (OSError, ValueError):
        return []  # deleted or not JSON: not our business
    if not isinstance(script, dict) or "phases" not in script:
        return []  # some other script.json, not one this rule applies to
    out = []
    if not script.get("sources"):
        out.append("no non-empty `sources` block (every claim needs a source)")
    privacy = script.get("privacy")
    privacy = privacy.strip() if isinstance(privacy, str) else ""
    if not privacy:
        out.append("no `privacy` line (one sentence on what the tool does with user data)")
    else:
        spoken = [ln for ph in script.get("phases") or [] if isinstance(ph, dict)
                  for ln in ph.get("lines") or [] if isinstance(ln, str)]
        if not any(privacy in ln for ln in spoken):
            out.append("`privacy` line is not spoken in any phase")
    return out


def main():
    event = read_event()
    if event is None:
        note("stop-check: unreadable input, skipping")
        return 0
    if event.get("stop_hook_active"):
        return 0
    tp = event.get("transcript_path")
    if not isinstance(tp, str) or not tp:
        return 0
    issues = []
    for sp in touched_scripts(tp):
        for pr in problems(sp, event.get("cwd")):
            issues.append(f"{sp}: {pr}")
    if not issues:
        return 0
    text = "stop-check: script.json does not meet the project rules:\n- " + "\n- ".join(issues)
    if os.environ.get("HOOKS_KIT_STOP_MODE", "block").lower() == "warn":
        emit({"systemMessage": text})
    else:
        emit({"decision": "block", "reason": text + "\nFix these, then finish."})
    return 0


if __name__ == "__main__":
    sys.exit(main())
