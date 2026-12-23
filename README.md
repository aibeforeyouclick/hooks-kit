# hooks-kit

> **A speed bump, not a sandbox.** These hooks catch common mistakes (an agent reading `.env`, writing a pasted token into a file). They do not stop a determined or obfuscated command. Read `THREAT-MODEL.md` before relying on them.

Small, auditable [Claude Code hooks](https://code.claude.com/docs/en/hooks). Python standard library only; no network, no subprocess, no git. About 365 lines of hooks (plus a 100-line example).

| Hook | Event | What it does |
|---|---|---|
| `hooks/secret_guard.py` | PreToolUse | Denies access to secret files (`.env`, private keys, credential files) and denies writing text that looks like a credential. The reason never contains the matched value. |
| `hooks/session_start_map.py` | SessionStart | Gives Claude the head of a `MAP.md` file (read-only), or just a pointer to it. Path via `HOOKS_KIT_MAP`, otherwise `MAP.md` in the working directory or up to three parents. |
| `hooks/handoff_reminder.py` | Stop | After a substantial session (default: 5+ file edits) shows the *user* one reminder to write a handoff, once per session. It uses Stop because Claude Code discards SessionEnd output. |
| `examples/stop_check_example.py` | Stop | **Example, not core:** blocks the end of a turn once if a `script.json` written in the session lacks `sources` or a spoken `privacy` line. Copy it as a pattern for your own project rule. |

Example output when Claude tries to read `.env`:
```
secret-guard: access to .env file is blocked by policy. Ask the repository owner to handle it manually.
```

## Install
Manual, by you: see [INSTALL.md](INSTALL.md) (Windows, Linux, macOS; how to turn off and remove). Nothing is applied automatically.

## Tested
- `python -I -m unittest discover -s tests -v`: 45 tests (each hook runs as a real subprocess with mock event JSON; fixtures use a transcript shaped like a real one). CI runs them on Windows and Linux, Python 3.10 and 3.12.
- **Live Claude Code session on 0.1.1** (2026-10-29, Claude Code desktop on Windows, an isolated test folder with fake secrets only, hooks wired from this repository's `hooks/` and `examples/`): 11 of 11 checks passed. `session_start_map` put the map into context before the first tool call; `secret_guard` denied reading `.env` through Read, a shell `cat` and Grep, allowed `.env.example`, and denied writing a fake AWS key and a fake GitHub token through Write and Edit, without echoing the value; the example Stop hook blocked once on a script without sources and let the session end after the fix (no loop); `handoff_reminder` showed its message once after two edits. No hook message names a person.
- **0.1.2** (the PowerShell check and the token scan of shell commands): unit tests, plus a short live check on 2026-12-23 (Claude Code 2.1.354 on Windows, a scratch folder with a fake `.env`): PowerShell `Get-Content .env.example` was allowed, `Get-Content .env` was denied, `Get-ChildItem` was allowed. The token scan of shell commands was checked by unit tests only.
- Not tested: macOS; other Claude Code versions.

## Options
Environment variables: `HOOKS_KIT_MAP`, `HOOKS_KIT_MAP_MODE=remind`, `HOOKS_KIT_MAP_MAX`, `HOOKS_KIT_STOP_MODE=warn` (example hook), `HOOKS_KIT_HANDOFF_MIN`. Details in INSTALL.md.

## More
[THREAT-MODEL.md](THREAT-MODEL.md) · [SELF-REVIEW.md](SELF-REVIEW.md) · [CHANGELOG.md](CHANGELOG.md) · [CONTRIBUTING.md](CONTRIBUTING.md) · [SECURITY.md](SECURITY.md) · MIT license.
