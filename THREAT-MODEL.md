# Threat model – hooks-kit v0.1

## What a hook is
A Claude Code hook is a shell command that Claude Code runs on an event (PreToolUse, Stop, SessionStart, ...). It runs **with the user's full OS permissions**, receives event JSON on stdin, and can block a tool call (PreToolUse deny / exit 2), push Claude to keep working (Stop block), or inject text into Claude's context (SessionStart `additionalContext`). Whoever controls the hook script or the settings entry controls the machine. A hook is therefore code you must review like any dependency.

## Risks we care about
| Risk | Where | Our stance |
|---|---|---|
| Prompt injection via injected context | SessionStart loads MAP.md into Claude's context | Only a file literally named `MAP.md`, truncated, labeled "reference data". A poisoned MAP.md is still a risk: keep it under your own control. `HOOKS_KIT_MAP_MODE=remind` injects no content. |
| Secrets read or written by the agent | Read/Write/Edit/Grep/Glob/Bash/PowerShell | `secret-guard` denies known secret file names, and credential-looking text in writes and shell commands. Reasons never include the matched value. |
| Hooks that act on git / publish | any | **Not allowed.** No hook runs git, subprocesses, or network (enforced by a test that parses imports). Committing and publishing stay with a human. |
| Hook breaks the session | all | Every hook exits 0 on malformed input and has a timeout in the example settings. Stop-blocking is limited by `stop_hook_active` (and Claude Code's own cap). |
| Supply chain | install | stdlib only, no packages, no downloads. Copy the folder, read about 365 lines of hooks. |
| Hook output leaking data | all | Stdout carries only fixed text plus file paths and rule names. stderr carries fixed text only. |

## What we block on purpose
- Read/Write/Edit/Grep/Glob/Bash/PowerShell touching: `.env*` (except `.example/.sample/.template/.dist/.defaults`), SSH private keys, `*.pem/*.key/*.pfx/*.p12/*.ppk/*.jks`, `.netrc/.npmrc/.pypirc/.git-credentials/.pgpass`, `credentials*`, `secrets.*`, files under `.ssh/`, `.gnupg/`, `.aws/credentials`, gh/docker token files.
- Writing text, or running a shell command, that matches: AWS key id, private key block, GitHub tokens, Anthropic/OpenAI-style keys, Slack tokens, Google API keys, and `password/secret/api_key/token = "<12+ chars>"` assignments.

## What we do NOT protect against (honest limits)
- `secret-guard` is a speed bump, not a sandbox. Shell commands can be obfuscated (`cat .e*`, `python -c`, variable concatenation). Symlinks and junctions are not resolved. Content scanning covers Write/Edit/MultiEdit/NotebookEdit text and the text of shell commands, not files that a script writes.
- False positives happen: a legitimate `ssh -i ~/.ssh/<key>` is denied, because it names a key file.
- Pattern lists are incomplete by nature; unknown token formats pass.
- The Stop example only sees `script.json` files written via Write/Edit/MultiEdit (not via Bash) and trusts the transcript file named in the event.
- Fail-open: if a hook cannot parse its input it allows the action.
- SessionEnd output is discarded by Claude Code, so the handoff reminder runs on Stop instead (once per session).
- Hooks do not replace permission rules, a sandbox, or OS file permissions.

## Rules for adding hooks to this kit
No network, no subprocess, no git, no writes except the single temp marker of handoff-reminder, stdlib only, tests required, never print secrets.
