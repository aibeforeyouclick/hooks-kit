# Changelog

## 0.1.1 – 2026-10-29
- **Fix: `handoff_reminder` never fired in a live session.** It treated any mention of `session-handoff` in the transcript as "handoff done", but Claude Code's transcript always contains the available-skills listing, which mentions it. Now only a real invocation counts (a `Skill` tool call or a slash command).
- `handoff_reminder`: a missing or unusual `session_id` now means no reminder and no flag file (previously a sanitized fallback could share one flag between sessions).
- The handoff flag is created with `O_CREAT|O_EXCL` (and `O_NOFOLLOW` on POSIX), so a pre-planted file or symlink is never written.
- Tests use a transcript shaped like a real one (skills listing, attachment records, non-JSON lines); 42 tests.
- The video-script Stop hook moved to `examples/` as `stop_check_example.py`; `session_start_map` is generic (`MAP.md`, or `HOOKS_KIT_MAP`).

## 0.1.0
- First version: `secret_guard`, `session_start_map`, `handoff_reminder`, and a Stop-check example. Tested against the documented hook formats with mock events.
