"""Backslash escapes in Markdown texts (questions.html, mdxEscapes): Moodle's Markdown (Michelf
MarkdownExtra) keeps a backslash before characters it does not escape (\\, \; ...), marked would
drop it - so the page doubles such a backslash before marked. Needs node (skipped without)."""
import json
import re
import shutil
import subprocess
import unittest
from pathlib import Path

HTML = Path(__file__).resolve().parent.parent / "questions.html"


def mdx(texts):
    src = HTML.read_text(encoding="utf-8")
    const = re.search(r"^const MDX_ESCAPABLE = .*$", src, re.M).group(0)
    func = re.search(r"^function mdxEscapes\(t\) \{.*?^\}", src, re.M | re.S).group(0)
    js = const + "\n" + func + "\nconsole.log(JSON.stringify(%s.map(mdxEscapes)));" % json.dumps(texts)
    out = subprocess.run([shutil.which("node"), "-e", js], capture_output=True, text=True, encoding="utf-8")
    if out.returncode:
        raise RuntimeError(out.stderr)
    return json.loads(out.stdout)


@unittest.skipUnless(shutil.which("node"), "node not found")
class MdxEscapes(unittest.TestCase):

    def test_not_escapable_doubled(self):
        self.assertEqual(mdx([r"\\\(A_1={12{,}2}\,\mathrm{mm}\\\)", r"a\;b", r"x\=y \% \~"]),
                         [r"\\\(A_1={12{,}2}\\,\mathrm{mm}\\\)", r"a\\;b", r"x\\=y \\% \\~"])

    def test_escapable_and_letters_unchanged(self):
        same = [r"\\\(\|Q\|_\max\\\)", r"\* \_ \{ \} \[ \] \( \) \# \+ \- \. \! \: \| \> \`", r"\alpha \mathrm{m}", r"\\, x"]
        self.assertEqual(mdx(same), same)


if __name__ == "__main__":
    unittest.main()
