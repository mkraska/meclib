"""gitsync from the workbench (gitsync_wb.py): state of a gitsync repository, commit, and a run of a
gitsync script with its "Abort? y/n" question answered by the page. git is needed; the gitsync
script is replaced by a small Python script (run as "php")."""
import json
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import gitsync_wb as gw  # noqa: E402

Q = '<?xml version="1.0" encoding="UTF-8"?>\n<quiz>\n<question type="stack">\n<name><text>%s</text></name>\n</question>\n</quiz>\n'


def sh(cwd, *cmd):
    subprocess.run(list(cmd), cwd=cwd, check=True, capture_output=True)


class Repo(unittest.TestCase):

    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        self.repo = self.root / "test-1"
        (self.repo / "top" / "cat").mkdir(parents=True)
        sh(self.repo, "git", "init", "-q")
        sh(self.repo, "git", "config", "user.email", "t@example.org")
        sh(self.repo, "git", "config", "user.name", "T")
        for n in ("A", "B"):
            (self.repo / "top" / "cat" / (n + ".xml")).write_text(Q % ("Question " + n), encoding="utf-8")
        (self.repo / ".gitignore").write_text("**/*_question_manifest.json\n", encoding="utf-8")
        sh(self.repo, "git", "add", "-A")
        sh(self.repo, "git", "commit", "-q", "-m", "init")
        head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=self.repo, capture_output=True, text=True).stdout.strip()
        man = {"context": {"contextlevel": 70, "coursename": "C", "modulename": "Bank", "instanceid": "8479",
                           "moodleurl": "https://moodle.example.org"},
               "questions": [{"questionbankentryid": str(10 + i), "filepath": "/top/cat/%s.xml" % n, "importedversion": "1",
                              "exportedversion": "1", "currentcommit": head, "moodlecommit": head} for i, n in enumerate("AB")]}
        (self.repo / "test_module_c_bank_question_manifest.json").write_text(json.dumps(man), encoding="utf-8")

    def states(self):
        return {q["path"]: q["state"] for q in gw.repo_info(self.repo)["questions"]}

    def test_find_and_info(self):
        self.assertEqual(gw.find_repo(self.repo / "top" / "cat" / "A.xml"), self.repo)
        info = gw.repo_info(self.repo)
        self.assertEqual((info["instance"], info["module"], info["changes"]), ("test", "Bank", 0))
        self.assertEqual(info["bank_url"], "https://moodle.example.org/question/edit.php?cmid=8479")
        q = info["questions"][0]
        self.assertEqual((q["name"], q["state"]), ("Question A", "ok"))
        self.assertIn("history.php?entryid=10&cmid=8479", q["url"])

    def test_states_and_commit(self):
        (self.repo / "top" / "cat" / "A.xml").write_text(Q % "Question A2", encoding="utf-8")
        (self.repo / "top" / "cat" / "C.xml").write_text(Q % "Question C", encoding="utf-8")
        (self.repo / "top" / "cat" / "A.xml.bak").write_text("x", encoding="utf-8")
        self.assertEqual(self.states(), {"top/cat/A.xml": "modified", "top/cat/B.xml": "ok", "top/cat/C.xml": "new"})
        self.assertEqual(gw.file_states(self.repo.parent), {"test-1/top/cat/A.xml": "modified", "test-1/top/cat/C.xml": "new"})
        gw.commit(self.repo, "A changed, C new")
        self.assertIn(".workbench-history/", (self.repo / ".gitignore").read_text())
        st = self.states()
        self.assertEqual((st["top/cat/A.xml"], st["top/cat/C.xml"]), ("toimport", "new"))   # C: not in the manifest
        self.assertEqual(gw.repo_info(self.repo)["changes"], 0)                           # .bak ignored
        with self.assertRaises(ValueError):
            gw.commit(self.repo, " ")

    def test_run_with_prompt(self):
        cli = self.root / "cli"
        cli.mkdir()
        (cli / "importrepotomoodle.php").write_text(
            "import sys\nprint('args', sys.argv[1:])\nprint('Abort? y/n', flush=True)\n"
            "a = sys.stdin.readline().strip()\nprint('answer', a)\nprint('Updated 1 question.' if a == 'n' else 'aborted')\n",
            encoding="utf-8")
        cfg = {"gitsync_cli": str(cli), "php": sys.executable}
        gw.JOB = None
        v = gw.start(cfg, self.repo, "import")
        for _ in range(100):
            if gw.job_view()["state"] == "prompt":
                break
            time.sleep(0.05)
        v = gw.job_view()
        self.assertEqual((v["state"], v["prompt"]), ("prompt", "Abort? y/n"))
        self.assertIn("'-f', 'test-1/test_module_c_bank_question_manifest.json', '-i', 'test'", v["output"])
        self.assertTrue(gw.JOB.answer(True))          # continue: "n" to "Abort?"
        for _ in range(100):
            if gw.job_view()["state"] in ("done", "failed"):
                break
            time.sleep(0.05)
        v = gw.job_view()
        self.assertEqual(v["state"], "done")
        self.assertIn("answer n", v["output"])
        self.assertIn("Updated 1 question.", v["output"])

    def test_run_refused_when_dirty(self):
        cli = self.root / "cli"
        cli.mkdir()
        (cli / "exportrepofrommoodle.php").write_text("print('x')\n", encoding="utf-8")
        (self.repo / "top" / "cat" / "A.xml").write_text(Q % "changed", encoding="utf-8")
        gw.JOB = None
        with self.assertRaises(RuntimeError) as cm:
            gw.start({"gitsync_cli": str(cli), "php": sys.executable}, self.repo, "export")
        self.assertIn("commit first", str(cm.exception))


if __name__ == "__main__":
    unittest.main()
