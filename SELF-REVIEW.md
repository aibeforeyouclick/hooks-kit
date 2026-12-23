# SELF-REVIEW (single reviewer, 2026-10-24, updated 2026-10-29)

Scope: `hooks/*.py`, `examples/*.py` and `settings.example.json`. Method: read all code, then try bypasses by hand and with tests. A full multi-agent run was not done (cost; about 470 lines in total). Not independent: author reviewed own code.

Surfaces: (1) stdin parsing, (2) path classification, (3) content scanning, (4) transcript parsing, (5) MAP.md read, (6) temp marker write, (7) example settings.

| # | Severity | Finding | Status |
|---|---|---|---|
| 1 | Medium | secret-guard Bash check is token matching; obfuscation (`cat .e*`, `python -c`, concatenation, here-doc writes) bypasses it | Accepted, documented as speed bump (THREAT-MODEL) |
| 2 | Medium | Symlinks/junctions not resolved: a link named `notes.txt` -> `.env` passes | Accepted, documented |
| 3 | Low | NTFS tricks (`.env::$DATA`, `.env.` trailing dot/space, `.ENV`, `a/../.env`) | **Fixed**, tests added |
| 4 | Low | Fail-open on malformed input lets an action through | By design, documented |
| 5 | Low | Content scan skips files written by a script and unknown token formats | Accepted, documented. Tokens in the text of a shell command: **fixed in 0.1.2** |
| 6 | Low | handoff marker in shared temp dir: a pre-planted symlink named `hooks-kit-handoff-<id>.flag` would make the hook write "1" into its target | **Fixed in 0.1.1:** the flag is created with `O_CREAT\|O_EXCL` (plus `O_NOFOLLOW` where the OS has it, mode 0600); an existing path, including a planted symlink, is never written and means "already reminded". The session id must match `[A-Za-z0-9_-]{1,64}`. On Windows, `O_EXCL` alone gives the no-overwrite guarantee. The symlink unit test is skipped where symlinks are not permitted (it runs on Linux CI). |
| 7 | Low | stop-check only sees script.json written via Write/Edit/MultiEdit, relative paths resolved against event `cwd` | Accepted, documented |
| 8 | Info | session-start-map injects file content into Claude's context (injection vector if MAP.md is attacker-controlled); mitigated by name check, truncation, labeling, `remind` mode | Documented |
| 9 | Info | A script.json that is huge or deeply nested could slow `json.load`; hook timeout (10s) bounds it | Accepted |
| 10 | Low | `handoff_reminder` counted any mention of `session-handoff` (the skills listing) as done and never fired live; shared fallback flag id for odd session ids | **Fixed in 0.1.1**, tests with a real-shaped transcript |
| 11 | Pass | No network/subprocess/git/eval/exec/pickle imports (AST test); no secrets in repo (fixtures assembled at runtime); reasons never echo matched values (tested) | Verified |

Not checked: macOS; Linux and Python 3.10 outside CI; other Claude Code versions; `MultiEdit` (absent in the Claude Code build used for the live test, so its `edits[].new_string` handling is defensive code only). Hook input/output formats were checked against the official hooks documentation and in a live Claude Code session on 2026-10-29 (project-level hooks, fake secrets only); the results of the live test of this exact release are in the README "Tested" section.
