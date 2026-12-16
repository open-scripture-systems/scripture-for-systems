import json
import os
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
TOOLS = os.path.join(os.path.dirname(HERE), "tools")


def run(tool, *args, stdin=None):
    p = subprocess.run([sys.executable, os.path.join(TOOLS, tool)] + list(args), input=stdin,
                       capture_output=True, text=True)
    return p.returncode, p.stdout


class LintTasks(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()
        self.settings = os.path.join(self.d, "settings.json")
        with open(self.settings, "w") as f:
            json.dump({"permissions": {"ask": ["Bash(gh pr merge:*)", "mcp__mail__send_message"]}}, f)

    def write(self, name, text):
        p = os.path.join(self.d, name)
        with open(p, "w") as f:
            f.write(text)
        return p

    def test_ask_listed_tool_fails(self):
        p = self.write("t.md", "Merge it with gh pr merge 12 --squash.")
        rc, out = run("lint_tasks.py", p, "--settings", self.settings)
        self.assertEqual(rc, 3)
        self.assertIn("gh pr merge", out)

    def test_mcp_ask_tool_fails(self):
        p = self.write("t.md", "Then call mcp__mail__send_message.")
        rc, _ = run("lint_tasks.py", p, "--settings", self.settings)
        self.assertEqual(rc, 3)

    def test_archive_and_sendmessage_warn_only(self):
        p = self.write("t.md", "Last step: archive_session self. Report with SendMessage.")
        rc, out = run("lint_tasks.py", p, "--settings", self.settings)
        self.assertEqual(rc, 0)
        self.assertIn("2 warning(s)", out)

    def test_clean_prompt(self):
        p = self.write("t.md", "Read the board and write a summary file.")
        rc, out = run("lint_tasks.py", p, "--settings", self.settings)
        self.assertEqual(rc, 0)
        self.assertIn("0 error(s), 0 warning(s)", out)


class AiTells(unittest.TestCase):
    def test_hits(self):
        rc, out = run("check_ai_tells.py", stdin="The tool serves as a bridge.\nIt plays a key role here.\n")
        self.assertEqual(rc, 0)
        self.assertIn("2 line(s)", out)

    def test_plain_text_passes(self):
        rc, out = run("check_ai_tells.py", stdin="the board is one file. he reads it twice a day.\n")
        self.assertIn("0 line(s)", out)


if __name__ == "__main__":
    unittest.main()
