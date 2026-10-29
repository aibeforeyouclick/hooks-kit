# Install (manual)

Nothing here is applied automatically. This kit never edits your Claude Code settings. Requires Python 3.10+ (stdlib only).

1. **Clone or copy** this folder somewhere stable. Note its absolute path (`<path-to-hooks-kit>`).
2. **Run the tests** (touches no settings):
   ```bash
   python -I -m unittest discover -s tests -v
   ```
   On Linux/macOS use `python3` if `python` is not available.
3. **Read** `hooks/*.py` and `THREAT-MODEL.md`.
4. **Add the hooks to a project, not globally:** open or create `<project>/.claude/settings.json` (or `.claude/settings.local.json` if you do not want it checked in) and merge the `"hooks"` block from `settings.example.json`. Delete the `_comment` key and replace `<path-to-hooks-kit>`:
   - Windows: `python -I C:/tools/hooks-kit/hooks/secret_guard.py` (forward slashes work)
   - Linux/macOS: `python3 -I /home/you/hooks-kit/hooks/secret_guard.py`
   Start with `secret_guard` alone if you want a gentle rollout.
5. **Restart the session.** Hooks are read at session start; Claude Code may ask you to approve project hooks.
6. **Smoke test in a throwaway project with fake files only:** ask Claude to read a file named `.env` (expect a denial from secret-guard) and `.env.example` (allowed).

## Options (environment variables; put them in the settings `env` block or your shell)
| Variable | Effect |
|---|---|
| `HOOKS_KIT_MAP` | Explicit path to a file named `MAP.md` |
| `HOOKS_KIT_MAP_MODE=remind` | session-start-map injects only a pointer, no content |
| `HOOKS_KIT_MAP_MAX` | Max chars of MAP.md injected (default 4000, hard cap 9000) |
| `HOOKS_KIT_STOP_MODE=warn` | the Stop example only warns the user instead of blocking |
| `HOOKS_KIT_HANDOFF_MIN` | File edits before the handoff reminder (default 5) |

## Turn off / remove
- Temporarily: `"disableAllHooks": true` in the same settings file, or delete one entry.
- Fully: delete the `hooks` block you added, then the folder. Nothing else was installed.
- The only file the kit ever writes is a tiny flag `hooks-kit-handoff-<session_id>.flag` in your OS temp directory (delete at will; deleting it re-arms the reminder for that session).

## Exit codes
All hooks exit `0`; decisions are JSON on stdout (`permissionDecision: deny`, `decision: block`, `additionalContext`, `systemMessage`). Malformed input: exit 0, no output (fails open). No hook uses exit 2.
