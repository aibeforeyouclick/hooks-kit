"""Unit tests: mock hook event JSON in -> stdout/exit code out. Run: python -m unittest discover -s tests -v
Each hook is executed as a real subprocess (the way Claude Code runs it) with a scrubbed env.
Secret-looking fixtures are assembled at runtime so this repo never contains a literal one."""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HOOKS = ROOT / "hooks"
EXAMPLES = ROOT / "examples"


def run(hook, event, env=None, raw=None):
    e = {k: v for k, v in os.environ.items() if not k.startswith("HOOKS_KIT_")}
    e.update(env or {})
    p = subprocess.run([sys.executable, "-I", str(EXAMPLES / hook if hook.endswith("_example.py") else HOOKS / hook)],
                       input=raw if raw is not None else json.dumps(event),
                       capture_output=True, text=True, timeout=15, env=e)
    out = json.loads(p.stdout) if p.stdout.strip() else None
    return p.returncode, out, p.stderr


def pre(tool, **ti):
    return {"hook_event_name": "PreToolUse", "tool_name": tool, "tool_input": ti}


def denied(out):
    return bool(out) and out["hookSpecificOutput"]["permissionDecision"] == "deny"


FAKE_AWS = "AK" + "IA" + "ABCDEFGHIJKLMNOP"
FAKE_GH = "gh" + "p_" + "a" * 36
FAKE_PK = "-----BEGIN " + "RSA PRIVATE KEY-----"
FAKE_ASSIGN = 'api_key = "' + "x" * 20 + '"'


class SecretGuard(unittest.TestCase):
    def test_blocks_env_read(self):
        for path in (".env", "C:\\proj\\.env", "/a/b/.env.production", "id_rsa", "~/.ssh/config",
                     "x/server.pem", "/home/u/.aws/credentials", "C:\\Users\\u\\.npmrc",
                     ".env::$DATA", ".ENV", ".env. ", "a/../.env"):
            code, out, _ = run("secret_guard.py", pre("Read", file_path=path))
            self.assertEqual(code, 0, path)
            self.assertTrue(denied(out), path)

    def test_allows_normal_and_example_files(self):
        for path in ("README.md", ".env.example", "src/.env.sample", "id_rsa.pub", "keys.md", "environment.py"):
            code, out, _ = run("secret_guard.py", pre("Read", file_path=path))
            self.assertEqual((code, out), (0, None), path)

    def test_blocks_write_and_edit_to_env(self):
        self.assertTrue(denied(run("secret_guard.py", pre("Write", file_path=".env", content="A=1"))[1]))
        self.assertTrue(denied(run("secret_guard.py", pre("Edit", file_path="a/.env.local", old_string="a", new_string="b"))[1]))

    def test_blocks_secret_patterns_in_written_text(self):
        for text in (FAKE_AWS, FAKE_GH, FAKE_PK, FAKE_ASSIGN):
            code, out, _ = run("secret_guard.py", pre("Write", file_path="notes.md", content="x " + text))
            self.assertTrue(denied(out), text[:6])
            self.assertNotIn(text, json.dumps(out))  # never echo the value

    def test_blocks_secret_in_edit_and_multiedit(self):
        self.assertTrue(denied(run("secret_guard.py", pre("Edit", file_path="a.py", old_string="x", new_string=FAKE_GH))[1]))
        me = pre("MultiEdit", file_path="a.py", edits=[{"old_string": "a", "new_string": "b"},
                                                       {"old_string": "c", "new_string": FAKE_AWS}])
        self.assertTrue(denied(run("secret_guard.py", me)[1]))

    def test_reading_text_with_secret_pattern_is_not_blocked(self):
        self.assertIsNone(run("secret_guard.py", pre("Read", file_path="a.txt"))[1])

    def test_ordinary_write_allowed(self):
        self.assertEqual(run("secret_guard.py", pre("Write", file_path="a.md", content="hello password policy"))[:2], (0, None))

    def test_bash(self):
        self.assertTrue(denied(run("secret_guard.py", pre("Bash", command="cat .env"))[1]))
        self.assertTrue(denied(run("secret_guard.py", pre("Bash", command="type C:\\u\\.ssh\\id_ed25519"))[1]))
        self.assertIsNone(run("secret_guard.py", pre("Bash", command="ls -la && cat .env.example"))[1])

    def test_powershell_secret_file(self):
        for cmd in ("Get-Content .env", "gc .\\.env", "type C:\\u\\.ssh\\id_ed25519", "Set-Content -Path '.env' -Value 'A=1'"):
            self.assertTrue(denied(run("secret_guard.py", pre("PowerShell", command=cmd))[1]), cmd)
        for cmd in ("Get-ChildItem", "Get-Content .env.example", "$env:PATH", "Write-Output 'hello password policy'"):
            self.assertEqual(run("secret_guard.py", pre("PowerShell", command=cmd))[:2], (0, None), cmd)

    def test_shell_command_with_token_is_blocked(self):
        for tool in ("Bash", "PowerShell"):
            for text in (FAKE_AWS, FAKE_GH, FAKE_ASSIGN):
                code, out, _ = run("secret_guard.py", pre(tool, command="echo " + text + " > notes.md"))
                self.assertEqual(code, 0)
                self.assertTrue(denied(out), (tool, text[:6]))
                self.assertNotIn(text, json.dumps(out))  # never echo the value

    def test_example_settings_cover_every_guarded_tool(self):
        cfg = json.loads((ROOT / "settings.example.json").read_text(encoding="utf-8"))
        matcher = cfg["hooks"]["PreToolUse"][0]["matcher"].split("|")
        for tool in ("Read", "Write", "Edit", "Grep", "Glob", "Bash", "PowerShell"):
            self.assertIn(tool, matcher)

    def test_grep_glob(self):
        self.assertTrue(denied(run("secret_guard.py", pre("Grep", pattern="x", path="/a/.env"))[1]))
        self.assertTrue(denied(run("secret_guard.py", pre("Glob", pattern="**/*.pem"))[1]))
        self.assertIsNone(run("secret_guard.py", pre("Grep", pattern="foo", path="src"))[1])

    def test_fails_open_on_garbage(self):
        for raw in ("", "not json", "[1,2]", "null"):
            code, out, _ = run("secret_guard.py", None, raw=raw)
            self.assertEqual((code, out), (0, None), raw)

    def test_odd_shapes_do_not_crash(self):
        for ev in ({}, {"tool_name": "Read"}, {"tool_name": "Read", "tool_input": "str"},
                   pre("Write", file_path=None, content=None), pre("MultiEdit", edits="x")):
            self.assertEqual(run("secret_guard.py", ev)[0], 0)

    def test_output_is_official_shape(self):
        out = run("secret_guard.py", pre("Read", file_path=".env"))[1]
        self.assertEqual(set(out), {"hookSpecificOutput"})
        self.assertEqual(out["hookSpecificOutput"]["hookEventName"], "PreToolUse")
        self.assertTrue(out["hookSpecificOutput"]["permissionDecisionReason"])


def write_transcript(d, paths, tool="Write"):
    t = Path(d) / "t.jsonl"
    lines = [json.dumps({"type": "user", "message": {"role": "user", "content": "hi"}})]
    for p in paths:
        lines.append(json.dumps({"type": "assistant", "message": {"role": "assistant", "content": [
            {"type": "tool_use", "name": tool, "input": {"file_path": p, "content": "x"}}]}}))
    lines.append("not json at all")
    t.write_text("\n".join(lines), encoding="utf-8")
    return str(t)


def script(**over):
    s = {"sources": {"claim": "url"}, "privacy": "It keeps your data.",
         "phases": [{"id": "p1", "lines": ["Intro.", "It keeps your data."]}]}
    s.update(over)
    return s


class StopCheck(unittest.TestCase):
    def check(self, content, active=False, env=None, name="script.json"):
        with tempfile.TemporaryDirectory() as d:
            sp = Path(d) / name
            if content is not None:
                sp.write_text(content if isinstance(content, str) else json.dumps(content), encoding="utf-8-sig")
            ev = {"hook_event_name": "Stop", "cwd": d, "transcript_path": write_transcript(d, [str(sp)]),
                  "stop_hook_active": active}
            return run("stop_check_example.py", ev, env=env)

    def test_good_script_passes(self):
        self.assertEqual(self.check(script())[:2], (0, None))

    def test_missing_sources_blocks(self):
        code, out, _ = self.check(script(sources={}))
        self.assertEqual(code, 0)
        self.assertEqual(out["decision"], "block")
        self.assertIn("sources", out["reason"])

    def test_missing_privacy_blocks(self):
        out = self.check(script(privacy=""))[1]
        self.assertEqual(out["decision"], "block")
        self.assertIn("privacy", out["reason"])

    def test_privacy_not_spoken_blocks(self):
        out = self.check(script(privacy="Never said aloud."))[1]
        self.assertIn("not spoken", out["reason"])

    def test_stop_hook_active_never_blocks(self):
        self.assertEqual(self.check(script(sources={}), active=True)[:2], (0, None))

    def test_still_broken_file_blocks_first_time_but_never_when_stop_hook_active(self):
        self.assertEqual(self.check(script(sources={}), active=False)[1]["decision"], "block")
        self.assertEqual(self.check(script(sources={}), active=True)[:2], (0, None))
        self.assertEqual(self.check(script(sources={}, privacy=""), active=True)[:2], (0, None))

    def test_warn_mode_does_not_block(self):
        out = self.check(script(sources={}), env={"HOOKS_KIT_STOP_MODE": "warn"})[1]
        self.assertNotIn("decision", out)
        self.assertIn("sources", out["systemMessage"])

    def test_non_video_script_json_ignored(self):
        self.assertEqual(self.check({"scripts": {"a": "b"}})[:2], (0, None))

    def test_bom_and_invalid_json_and_missing_file(self):
        self.assertEqual(self.check(script())[0], 0)
        self.assertEqual(self.check("{broken")[:2], (0, None))
        self.assertEqual(self.check(None)[:2], (0, None))

    def test_untouched_script_not_checked(self):
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "script.json").write_text(json.dumps(script(sources={})), encoding="utf-8")
            ev = {"cwd": d, "transcript_path": write_transcript(d, [str(Path(d) / "other.txt")])}
            self.assertEqual(run("stop_check_example.py", ev)[:2], (0, None))

    def test_garbage_and_missing_transcript(self):
        self.assertEqual(run("stop_check_example.py", None, raw="zzz")[:2], (0, None))
        self.assertEqual(run("stop_check_example.py", {"transcript_path": "/no/such/file"})[:2], (0, None))
        self.assertEqual(run("stop_check_example.py", {})[:2], (0, None))


class SessionStartMap(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.d = Path(self.tmp.name)
        self.map = self.d / "MAP.md"
        self.map.write_text("# MAP\n" + "line\n" * 2000, encoding="utf-8")

    def tearDown(self):
        self.tmp.cleanup()

    def ctx(self, env=None, cwd=None):
        code, out, _ = run("session_start_map.py", {"hook_event_name": "SessionStart", "cwd": cwd or str(self.d)}, env=env)
        self.assertEqual(code, 0)
        return out

    def test_loads_truncated_map(self):
        out = self.ctx()["hookSpecificOutput"]
        self.assertEqual(out["hookEventName"], "SessionStart")
        self.assertIn("# MAP", out["additionalContext"])
        self.assertIn("truncated", out["additionalContext"])
        self.assertLess(len(out["additionalContext"]), 4500)

    def test_remind_mode_has_no_content(self):
        c = self.ctx(env={"HOOKS_KIT_MAP_MODE": "remind"})["hookSpecificOutput"]["additionalContext"]
        self.assertNotIn("line", c.replace("MAP.md", ""))
        self.assertIn("MAP.md", c)

    def test_finds_map_from_subfolder(self):
        sub = self.d / "a" / "b"
        sub.mkdir(parents=True)
        self.assertIsNotNone(self.ctx(cwd=str(sub)))

    def test_env_override_and_hard_cap(self):
        out = self.ctx(env={"HOOKS_KIT_MAP": str(self.map), "HOOKS_KIT_MAP_MAX": "999999"})
        self.assertLessEqual(len(out["hookSpecificOutput"]["additionalContext"]), 9500)

    def test_env_must_point_to_file_named_map(self):
        other = self.d / "other.md"
        other.write_text("secret stuff", encoding="utf-8")
        with tempfile.TemporaryDirectory() as empty:
            self.assertIsNone(self.ctx(env={"HOOKS_KIT_MAP": str(other)}, cwd=empty))

    def test_no_map_is_silent_and_garbage_safe(self):
        with tempfile.TemporaryDirectory() as empty:
            self.assertIsNone(self.ctx(cwd=empty))
        self.assertEqual(run("session_start_map.py", None, raw="{{")[:2], (0, None))

    def test_does_not_modify_map(self):
        before = self.map.read_bytes()
        self.ctx()
        self.assertEqual(before, self.map.read_bytes())


def real_shape_transcript(d, edits, extra=()):
    """Mimics the structure of a real Claude Code transcript (checked 2026-10-29, structure only):
    attachment records that list the available skills (and so mention session-handoff),
    assistant records holding tool_use blocks, user records, non-JSON noise."""
    recs = [
        {"type": "attachment", "attachment": {"type": "skill_listing",
         "content": "- anthropic-skills:session-handoff: Use at the end of every session"}},
        {"type": "user", "message": {"role": "user", "content": [{"type": "text", "text": "hello"}]}},
        {"type": "api-request-blob", "blob": "... session-handoff ..."},
    ]
    for i in range(edits):
        recs.append({"type": "assistant", "message": {"role": "assistant", "content": [
            {"type": "text", "text": "ok"},
            {"type": "tool_use", "id": f"t{i}", "name": "Write" if i % 2 else "Edit", "input": {"file_path": f"f{i}.md"}}]}})
    recs.extend(extra)
    t = Path(d) / "real.jsonl"
    t.write_text(chr(10).join(json.dumps(r) for r in recs) + chr(10) + "not json", encoding="utf-8")
    return str(t)


class HandoffReminder(unittest.TestCase):
    def ev(self, d, n, sid, extra=()):
        return {"hook_event_name": "Stop", "session_id": sid, "transcript_path": real_shape_transcript(d, n, extra)}

    def cleanup(self, sid):
        (Path(tempfile.gettempdir()) / f"hooks-kit-handoff-{sid}.flag").unlink(missing_ok=True)

    def flag(self, sid):
        return (Path(tempfile.gettempdir()) / f"hooks-kit-handoff-{sid}.flag").exists()

    def test_reminds_once_even_though_skills_listing_mentions_handoff(self):
        sid = "unit-test-once"
        self.cleanup(sid)
        try:
            with tempfile.TemporaryDirectory() as d:
                code, out, _ = run("handoff_reminder.py", self.ev(d, 6, sid))
                self.assertEqual(code, 0)
                self.assertIn("session-handoff", out["systemMessage"])
                self.assertNotIn("decision", out)
                self.assertTrue(self.flag(sid))
                self.assertEqual(run("handoff_reminder.py", self.ev(d, 6, sid))[:2], (0, None))
        finally:
            self.cleanup(sid)

    def test_threshold_from_env_matches_live_test_setup(self):
        sid = "unit-test-env"
        self.cleanup(sid)
        try:
            with tempfile.TemporaryDirectory() as d:
                self.assertEqual(run("handoff_reminder.py", self.ev(d, 2, sid))[:2], (0, None))  # default 5
                out = run("handoff_reminder.py", self.ev(d, 2, sid), env={"HOOKS_KIT_HANDOFF_MIN": "2"})[1]
                self.assertIn("systemMessage", out)
        finally:
            self.cleanup(sid)

    def test_quiet_on_small_session(self):
        sid = "unit-test-small"
        self.cleanup(sid)
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(run("handoff_reminder.py", self.ev(d, 2, sid))[:2], (0, None))
            self.assertFalse(self.flag(sid))

    def test_quiet_after_real_skill_call(self):
        sid = "unit-test-skill"
        self.cleanup(sid)
        extra = [{"type": "assistant", "message": {"content": [
            {"type": "tool_use", "name": "Skill", "input": {"skill": "anthropic-skills:session-handoff"}}]}}]
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(run("handoff_reminder.py", self.ev(d, 6, sid, extra))[:2], (0, None))

    def test_quiet_after_slash_command(self):
        sid = "unit-test-slash"
        self.cleanup(sid)
        extra = [{"type": "user", "message": {"role": "user", "content": "<command-name>/session-handoff</command-name>"}}]
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(run("handoff_reminder.py", self.ev(d, 6, sid, extra))[:2], (0, None))

    def test_user_merely_mentioning_handoff_does_not_silence(self):
        sid = "unit-test-mention"
        self.cleanup(sid)
        extra = [{"type": "user", "message": {"role": "user", "content": "should I run session-handoff?"}}]
        try:
            with tempfile.TemporaryDirectory() as d:
                self.assertIn("systemMessage", run("handoff_reminder.py", self.ev(d, 6, sid, extra))[1])
        finally:
            self.cleanup(sid)

    def test_session_end_is_stderr_only(self):
        code, out, err = run("handoff_reminder.py", {"hook_event_name": "SessionEnd", "reason": "other"})
        self.assertEqual((code, out), (0, None))
        self.assertIn("handoff", err)

    def test_missing_or_odd_session_id_means_no_flag_no_reminder(self):
        before = set(Path(tempfile.gettempdir()).glob("hooks-kit-handoff-*.flag"))
        with tempfile.TemporaryDirectory() as d:
            for sid in (None, "", "../../x", "a b", 123, "x" * 65):
                ev = self.ev(d, 6, "ignored")
                if sid is None:
                    del ev["session_id"]
                else:
                    ev["session_id"] = sid
                self.assertEqual(run("handoff_reminder.py", ev)[:2], (0, None), repr(sid))
        self.assertEqual(before, set(Path(tempfile.gettempdir()).glob("hooks-kit-handoff-*.flag")))

    def test_flag_is_created_exclusively_and_planted_path_is_never_written(self):
        sid = "unit-test-excl"
        flag = Path(tempfile.gettempdir()) / f"hooks-kit-handoff-{sid}.flag"
        self.cleanup(sid)
        with tempfile.TemporaryDirectory() as d:
            victim = Path(d) / "victim.txt"
            victim.write_text("keep", encoding="utf-8")
            try:
                os.symlink(victim, flag)
            except (OSError, NotImplementedError, AttributeError):
                self.skipTest("symlinks not permitted here")
            try:
                # a planted link counts as an existing flag: silent, and the target is untouched
                self.assertEqual(run("handoff_reminder.py", self.ev(d, 6, sid))[:2], (0, None))
                self.assertEqual(victim.read_text(encoding="utf-8"), "keep")
            finally:
                flag.unlink(missing_ok=True)

    def test_garbage_input(self):
        self.assertEqual(run("handoff_reminder.py", None, raw="nope")[:2], (0, None))
        self.assertEqual(run("handoff_reminder.py", {"session_id": "abc", "transcript_path": "/no/file"})[:2], (0, None))


class Hygiene(unittest.TestCase):
    def test_no_network_git_or_subprocess_in_hooks(self):
        import ast
        banned_mods = {"socket", "urllib", "http", "requests", "subprocess", "ftplib", "smtplib", "ssl", "asyncio"}
        for f in list(HOOKS.glob("*.py")) + list(EXAMPLES.glob("*.py")):
            tree = ast.parse(f.read_text(encoding="utf-8"))
            for n in ast.walk(tree):
                mods = []
                if isinstance(n, ast.Import):
                    mods = [a.name.split(".")[0] for a in n.names]
                elif isinstance(n, ast.ImportFrom) and n.module:
                    mods = [n.module.split(".")[0]]
                self.assertFalse(set(mods) & banned_mods, f"{f.name} imports {mods}")
                if isinstance(n, ast.Attribute) and n.attr in {"system", "popen", "Popen"}:
                    self.fail(f"{f.name} uses .{n.attr}")

    def test_settings_example_valid_and_points_to_existing_hooks(self):
        s = json.loads((ROOT / "settings.example.json").read_text(encoding="utf-8"))
        for event, groups in s["hooks"].items():
            for g in groups:
                for h in g["hooks"]:
                    self.assertEqual(h["type"], "command")
                    self.assertGreater(h["timeout"], 0)
                    name = [a for a in h["command"].split() if a.endswith(".py")][0].replace("\\", "/").split("/")[-1]
                    self.assertTrue((HOOKS / name).exists(), name)


if __name__ == "__main__":
    unittest.main()
