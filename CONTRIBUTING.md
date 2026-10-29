# Contributing

Thanks for helping. The most useful contribution is a **bypass report or false positive** for `secret_guard`, or a **report from a Claude Code version where a hook's input or output format differs** from what the tests assume. Describe the case generically: never paste real secrets or private paths.

## Code changes
- Python standard library only. No network calls, no subprocesses, no git (a test enforces the imports).
- Never print or echo a secret value; report the rule name and the path.
- Hooks exit 0 and express decisions as JSON; malformed input must not crash a hook.
- Add a unit test for every change: `python -I -m unittest discover -s tests -v`. Secret-looking fixtures must be assembled at runtime so the repository never contains a literal one.
- Keep changes small and explain the real case that motivated them.

By contributing you agree that your contribution is licensed under the MIT License of this repository.
