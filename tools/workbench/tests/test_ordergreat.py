"""ordergreat/orderless in the question variables (TM3 13 T03 Matrixform, 2026-12-14). STACK moves
such statements ("blockexternal" in its security map) before all other question variables; Maxima
allows only one ordergreat per session without unorder(), and the workbench reuses its session:
the second evaluation failed with "ordergreat: reordering is not allowed." and the order was lost.
Now each evaluation starts with unorder() and runs these statements first."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import maxima_session  # noqa: E402
import stack_question as sq  # noqa: E402


def question(qv):
    return sq.question_data(sq.question_element(
        '<quiz><question type="stack"><name><text>q</text></name>'
        '<questiontext format="html"><text>{@e@}</text></questiontext>'
        '<questionvariables><text>%s</text></questionvariables></question></quiz>' % qv, 0))


class BlockExternal(unittest.TestCase):

    def test_detect(self):
        self.assertTrue(sq.blockexternal("ordergreat(C_1, C_2)"))
        self.assertTrue(sq.blockexternal(" orderless (x)"))
        self.assertFalse(sq.blockexternal("e: ordergreat_x(1)"))
        self.assertFalse(sq.blockexternal("e: C_2+C_1"))

    def test_moved_first(self):
        st = sq.split_statements("e: C_2+C_1;\nordergreat(C_1, C_2);")
        code, done = sq.order_code(st)
        self.assertEqual(code[0], "unorder()$")
        self.assertEqual(done, {1})


@unittest.skipUnless(maxima_session.find_maxima(), "Maxima not found")
class OrderInSession(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.session = maxima_session.MaximaSession()
        cls.resolver = sq.IncludeResolver("local", {}, lambda u: None)

    @classmethod
    def tearDownClass(cls):
        cls.session.close()

    def raw(self, r, name):
        v = r["variables"]
        return (v.get(name) if isinstance(v, dict) else next(x for x in v if x["name"] == name))["raw"]

    def test_repeated_and_other_question(self):
        q = question("e: C_2+C_1;\n\nordergreat(C_1, C_2);")
        names = ()
        for _ in range(3):              # the same question again (seed changed, Check, ...)
            r = sq.evaluate(self.session, q, 1, self.resolver, previous_names=names)
            names = r["names"]
            self.assertEqual([x.get("error") for x in r["statements"] if x.get("error")], [])
            self.assertEqual(self.raw(r, "e"), "C_1+C_2")   # ordered as in STACK, though defined before
        v, names = sq.variant(self.session, q, 5, self.resolver, names, None)
        self.assertEqual(v["error"], "")
        r = sq.evaluate(self.session, question("e: C_2+C_1;"), 1, self.resolver, previous_names=names)
        self.assertEqual(self.raw(r, "e"), "C_2+C_1")        # the next question: Maxima's order again


if __name__ == "__main__":
    unittest.main()
