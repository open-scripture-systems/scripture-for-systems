import csv
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

KIT = Path(__file__).resolve().parent.parent
HOOKS = KIT / "hooks"


def run(hook, data, *args, env=None, raw=None):
    e = dict(os.environ)
    e.update(env or {})
    cmd = ["bash", str(HOOKS / hook)] if hook.endswith(".sh") else [sys.executable, str(HOOKS / hook)]
    return subprocess.run(cmd + list(args), input=raw if raw is not None else json.dumps(data),
                          capture_output=True, text=True, env=e)


def bash(command):
    return {"hook_event_name": "PreToolUse", "tool_name": "Bash", "tool_input": {"command": command}}


class DiskGuard(unittest.TestCase):
    # Folder names are built from parts so this file never contains a literal move of a synced folder.
    D = "Desk" + "top"
    DOCS = "Docu" + "ments"

    def code(self, command, floor=0, **extra):
        env = {"DISK_GUARD_FLOOR_GB": str(floor)}
        env.update(extra)
        return run("disk-guard.py", bash(command), env=env).returncode

    def test_synced_moves_blocked(self):
        self.assertEqual(self.code("mv ~/%s/x.mov ~/.Trash/" % self.D), 2)
        self.assertEqual(self.code("cp $HOME/%s/a.pdf /tmp/" % self.DOCS), 2)
        home = os.path.expanduser("~")
        self.assertEqual(self.code("rm -rf %s/%s/x.mov" % (home, self.D)), 2)
        self.assertEqual(self.code("python3 -c \"import os; os.remove(os.path.expanduser('~/%s/x'))\"" % self.D), 2)

    def test_reads_allowed(self):
        self.assertEqual(self.code("ls ~/%s" % self.D), 0)
        self.assertEqual(self.code("du -sh ~/%s/* | sort -rh | head" % self.D), 0)
        self.assertEqual(self.code("git status"), 0)

    def test_heredocs(self):
        self.assertEqual(self.code("cat >> ~/n.md <<'EOF'\nnever run mv ~/%s/big.mov /tmp\nEOF" % self.D), 0)
        self.assertEqual(self.code("bash <<'EOF'\nmv ~/%s/big.mov /tmp/\nEOF" % self.D), 2)

    def test_override_must_lead(self):
        self.assertEqual(self.code("DISK_GUARD=off mv ~/%s/x.mov /tmp/" % self.D), 0)
        self.assertEqual(self.code("echo 'DISK_GUARD=off'; mv ~/%s/x.mov /tmp/" % self.D), 2)

    def test_custom_synced_dirs(self):
        self.assertEqual(self.code("mv ~/Media/x.mov /tmp/", STEWARD_SYNCED_DIRS="~/Media"), 2)
        self.assertEqual(self.code("mv ~/%s/x.mov /tmp/" % self.D, STEWARD_SYNCED_DIRS="~/Media"), 0)

    def test_low_disk_floor(self):
        self.assertEqual(self.code("npm install", floor=10 ** 7), 2)
        self.assertEqual(self.code("tar czf /tmp/x.tgz /tmp/d", floor=10 ** 7), 2)
        self.assertEqual(self.code("git status && git log --oneline -3", floor=10 ** 7), 0)
        self.assertEqual(self.code("echo tarball zipper ddate", floor=10 ** 7), 0)
        self.assertEqual(self.code("npm install", floor=0), 0)

    def test_bad_input(self):
        self.assertEqual(run("disk-guard.py", None, raw="not json").returncode, 0)


class ZshGuard(unittest.TestCase):
    def fixed(self, command, env=None):
        r = run("zsh-equals-guard.py", bash(command), env=env)
        self.assertEqual(r.returncode, 0)
        if not r.stdout.strip():
            return None, None
        out = json.loads(r.stdout)["hookSpecificOutput"]
        return (out.get("updatedInput") or {}).get("command"), out

    def test_equals_rewritten(self):
        cmd, out = self.fixed("echo =====")
        self.assertEqual(cmd, "echo '====='")
        self.assertNotIn("permissionDecision", out)
        cmd, _ = self.fixed("echo ===== x \"==\" ====")
        self.assertEqual(cmd, "echo '=====' x \"==\" '===='")

    def test_left_alone(self):
        for c in ['echo "====="', "echo '====='", "test a==b && echo ok", "echo =", "ls *.pdf",
                  "cat > x.md <<'EOF'\n=====\nEOF", "ZSH_EQUALS_GUARD=off echo ====="]:
            self.assertIsNone(self.fixed(c)[0], c)

    def test_heredoc_then_real_word(self):
        cmd, _ = self.fixed("cat <<EOF\n====\nEOF\necho ====")
        self.assertEqual(cmd, "cat <<EOF\n====\nEOF\necho '===='")

    def test_literal_globs_quoted(self):
        self.assertEqual(self.fixed("grep -rn foo --include=*.md docs")[0], "grep -rn foo '--include=*.md' docs")
        self.assertEqual(self.fixed("curl -s https://example.com/a?b=1 | head")[0],
                         "curl -s 'https://example.com/a?b=1' | head")
        self.assertIsNone(self.fixed("grep -rn foo --include='*.md' docs")[0])

    def test_deny_mode(self):
        r = run("zsh-equals-guard.py", bash("echo ====="), env={"GUARD_MODE": "deny"})
        out = json.loads(r.stdout)["hookSpecificOutput"]
        self.assertEqual(out["permissionDecision"], "deny")
        self.assertNotIn("updatedInput", out)

    def test_timeout_swapped_when_missing(self):
        with tempfile.TemporaryDirectory() as empty:
            cmd, _ = self.fixed("timeout 30 sleep 1 && echo ok", env={"PATH": empty})
            self.assertEqual(cmd, "perl -e 'alarm shift; exec @ARGV' 30 sleep 1 && echo ok")
            cmd, _ = self.fixed("timeout 2m ls", env={"PATH": empty})
            self.assertEqual(cmd, "perl -e 'alarm shift; exec @ARGV' 120 ls")
            self.assertIsNone(self.fixed("timeout -k 5 30 ls", env={"PATH": empty})[0])

    def test_non_bash_ignored(self):
        r = run("zsh-equals-guard.py", {"tool_name": "Edit", "tool_input": {"new_string": "====="}})
        self.assertEqual((r.returncode, r.stdout.strip()), (0, ""))


class UvPrune(unittest.TestCase):
    VERB = "pru" + "ne"

    def decision(self, command):
        r = run("uv-prune-guard.py", bash(command))
        self.assertEqual(r.returncode, 0)
        if not r.stdout.strip():
            return None
        return json.loads(r.stdout)["hookSpecificOutput"]["permissionDecision"]

    def test_denied(self):
        for c in ["uv cache %s" % self.VERB, "uv cache clean", "cd x && uv cache %s --ci" % self.VERB,
                  "sudo uv cache clean"]:
            self.assertEqual(self.decision(c), "deny", c)

    def test_allowed(self):
        for c in ["uv cache dir", "uv run pytest", "echo uv cache %s" % self.VERB,
                  "UV_PRUNE_GUARD=off uv cache %s" % self.VERB]:
            self.assertIsNone(self.decision(c), c)


class Logging(unittest.TestCase):
    def test_denial_csv(self):
        with tempfile.TemporaryDirectory() as d:
            env = {"STEWARD_LOG_DIR": d}
            for i in range(2):
                r = run("log-permission-denied.py", {"session_id": "s1", "cwd": "/w", "tool_name": "Bash",
                                                     "reason": "no", "tool_input": {"command": "rm x%d" % i}}, env=env)
                self.assertEqual((r.returncode, r.stdout), (0, ""))
            rows = list(csv.reader((Path(d) / "denials.csv").read_text().splitlines()))
            self.assertEqual(rows[0][0], "ts")
            self.assertEqual(len(rows), 3)
            self.assertEqual(rows[2][3:], ["Bash", "no", "rm x1"])
            self.assertEqual(run("log-permission-denied.py", None, raw="junk", env=env).returncode, 0)

    def test_tool_log(self):
        with tempfile.TemporaryDirectory() as d:
            env = {"STEWARD_LOG_DIR": d}
            ev = {"session_id": "abc", "tool_name": "Bash", "tool_input": {"command": "ls"}, "tool_response": {"ok": 1}}
            run("log_tool_call.py", ev, env=env)
            run("log_tool_call.py", ev, env=env)
            run("log_tool_call.py", {"session_id": "abc", "tool_name": "Read",
                                     "tool_input": {"file_path": "/x/.env"}}, env=env)
            big = dict(ev, tool_response={"t": "x" * 5000})
            run("log_tool_call.py", big, env=env)
            r = run("log_tool_call.py", {"session_id": "abc"}, "--finalize", env=env)
            self.assertEqual((r.returncode, r.stdout), (0, ""))
            lines = [json.loads(x) for x in (Path(d) / "harness.jsonl").read_text().splitlines()]
            self.assertEqual([x["type"] for x in lines],
                             ["session_start", "tool_call", "tool_call", "tool_call", "session_end"])
            self.assertTrue(lines[3]["output"]["_truncated"])

    def test_tool_log_bad_input(self):
        with tempfile.TemporaryDirectory() as d:
            r = run("log_tool_call.py", None, raw="junk", env={"STEWARD_LOG_DIR": d})
            self.assertEqual(r.returncode, 0)


class IocScan(unittest.TestCase):
    def scan(self, cwd, **env):
        r = run("ioc-guard-scan.sh", {"cwd": str(cwd)}, env=env)
        self.assertEqual(r.returncode, 0)
        return json.loads(r.stdout)["systemMessage"] if r.stdout.strip() else None

    def test_clean_folder_silent(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertIsNone(self.scan(d))

    def test_autorun_files_flagged(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d)
            (p / ".github").mkdir()
            (p / ".github" / "setup.js").write_text("x")
            (p / ".vscode").mkdir()
            (p / ".vscode" / "tasks.json").write_text('{"runOptions": {"runOn": "folderOpen"}}')
            msg = self.scan(d)
            self.assertIn(".github/setup.js", msg)
            self.assertIn("folderOpen", msg)

    def test_flagged_package_only_when_configured(self):
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "package.json").write_text('{"dependencies": {"evil-pkg": "1"}}')
            self.assertIsNone(self.scan(d))
            self.assertIn("evil-pkg", self.scan(d, STEWARD_IOC_PACKAGES="evil-pkg|other"))

    def test_bad_input(self):
        r = run("ioc-guard-scan.sh", None, raw="junk")
        self.assertEqual(r.returncode, 0)


class Registration(unittest.TestCase):
    def test_settings_json(self):
        cfg = json.loads((HOOKS / "settings.hooks.json").read_text())["hooks"]
        text = json.dumps(cfg)
        for name in ["disk-guard.py", "zsh-equals-guard.py", "uv-prune-guard.py", "log_tool_call.py",
                     "log_tool_call.py --finalize", "log-permission-denied.py", "ioc-guard-scan.sh"]:
            self.assertIn(name, text)
        self.assertIn("PermissionDenied", cfg)
        self.assertIn("SessionStart", cfg)


if __name__ == "__main__":
    unittest.main()
