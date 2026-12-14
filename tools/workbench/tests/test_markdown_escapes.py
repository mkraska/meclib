"""Backslash escapes in Markdown texts (questions.html, mdxEscapes): Moodle's Markdown (Michelf
MarkdownExtra) keeps a backslash before characters it does not escape (\\, \; ...), marked would
drop it - so the page replaces such a backslash by a placeholder (U+E000) before marked and
restores it afterwards (inside HTML blocks marked keeps everything, a doubled backslash stayed). Needs node (skipped without)."""
import json
import re
import shutil
import subprocess
import unittest
from pathlib import Path

BS = "\ue000"   # MDX_BS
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
                         [r"\\\(A_1={12{,}2}" + BS + r",\mathrm{mm}\\\)", "a" + BS + ";b", "x" + BS + "=y " + BS + "% " + BS + "~"])

    def test_escapable_and_letters_unchanged(self):
        same = [r"\\\(\|Q\|_\max\\\)", r"\* \_ \{ \} \[ \] \( \) \# \+ \- \. \! \: \| \> \`", r"\alpha \mathrm{m}", r"\\, x"]
        self.assertEqual(mdx(same), same)

    def test_with_marked(self):
        """\\, stays a single backslash outside and inside an HTML block (TM3 11 T03, TM1 12 03)."""
        marked = HTML.parent / "vendor" / "npm" / "marked@12.0.2" / "marked.min.js"
        if not marked.is_file():
            self.skipTest("marked not in vendor/")
        src = HTML.read_text(encoding="utf-8")
        const = re.search(r"^const MDX_ESCAPABLE = .*$", src, re.M).group(0)
        func = re.search(r"^function mdxEscapes\(t\) \{.*?^\}", src, re.M | re.S).group(0)
        text = "<p>\\(A={10}\\,\\rm{N}\\)</p>\n\nText \\\\\\(r={2{,}0}\\,\\mathrm{mm}\\\\\\) a\\;b"
        js = ("const {marked} = require(%s);\n%s\n%s\n"
              "console.log(JSON.stringify(marked.parse(mdxEscapes(%s)).replaceAll(MDX_BS, '\\\\')));"
              % (json.dumps(str(marked)), const, func, json.dumps(text)))
        out = subprocess.run([shutil.which("node"), "-e", js], capture_output=True, text=True, encoding="utf-8")
        html = json.loads(out.stdout)
        self.assertIn(r"<p>\(A={10}\,\rm{N}\)</p>", html)
        self.assertIn(r"\(r={2{,}0}\,\mathrm{mm}\)", html)
        self.assertIn(r"a\;b", html)
        self.assertNotIn("\\\\,", html)


if __name__ == "__main__":
    unittest.main()
