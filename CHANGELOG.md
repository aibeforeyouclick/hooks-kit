# Changelog

## 0.1.2 – 2026-12-23
- **Fix: `secret_guard` ignored the `PowerShell` tool.** On Windows, Claude Code can run commands through PowerShell, and `Get-Content .env` was not checked. PowerShell commands now get the same check as Bash.
- `secret_guard` now also denies a Bash or PowerShell command whose text contains something that looks like a credential. Before, only text written with Write/Edit was scanned.
- **If you already installed the kit:** add `PowerShell` to the `matcher` in your settings (see `settings.example.json`). Without it Claude Code never calls the hook for PowerShell.
- 45 tests.

## 0.1.1 – 2026-10-29
- **Fix: `handoff_reminder` never fired in a live session.** It treated any mention of `session-handoff` in the transcript as "handoff done", but Claude Code's transcript always contains the available-skills listing, which mentions it. Now only a real invocation counts (a `Skill` tool call or a slash command).
- `handoff_reminder`: a missing or unusual `session_id` now means no reminder and no flag file (previously a sanitized fallback could share one flag between sessions).
- The handoff flag is created with `O_CREAT|O_EXCL` (and `O_NOFOLLOW` on POSIX), so a pre-planted file or symlink is never written.
- Tests use a transcript shaped like a real one (skills listing, attachment records, non-JSON lines); 42 tests.
- The video-script Stop hook moved to `examples/` as `stop_check_example.py`; `session_start_map` is generic (`MAP.md`, or `HOOKS_KIT_MAP`).

## 0.1.0
- First version: `secret_guard`, `session_start_map`, `handoff_reminder`, and a Stop-check example. Tested against the documented hook formats with mock events.
