"""Test mode of the Questions page with a matrix input (TM1 13 02 Ballon, 2026-12-10): the cells take
CAS expressions with question variables, the page sends them as one expression
matrix([FC3[1,1]],[FC3[2,1]],[FC3[3,1]]) (or FC3), evaluated with the variant's question
variables as STACK evaluates a test input - so a test holds for every variant. Before, the cells
were read as a student's answer (question variable names forbidden) and the test stored the
numbers of one variant. Needs Maxima (skipped without)."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import maxima_session  # noqa: E402
import stack_question as sq  # noqa: E402

Q = """<question type="stack">
<name><text>q</text></name>
<questiontext format="html"><text>[[input:S_F]] [[validation:S_F]] [[feedback:F]]</text></questiontext>
<questionvariables><text>a: 2;
FC3: float(a*matrix([1],[-2],[3]));</text></questionvariables>
<input><name>S_F</name><type>matrix</type><tans>FC3</tans></input>
<prt><name>F</name><value>1</value><autosimplify>1</autosimplify><feedbackstyle>1</feedbackstyle>
<feedbackvariables><text></text></feedbackvariables>
<node><name>0</name><answertest>NumRelative</answertest><sans>args(transpose(S_F))[1]</sans><tans>args(transpose(FC3))[1]</tans><testoptions>0.01</testoptions>
<quiet>0</quiet><truescoremode>=</truescoremode><truescore>1</truescore><truepenalty></truepenalty><truenextnode>-1</truenextnode>
<trueanswernote>F-1-T</trueanswernote><truefeedback format="html"><text></text></truefeedback>
<falsescoremode>=</falsescoremode><falsescore>0</falsescore><falsepenalty></falsepenalty><falsenextnode>-1</falsenextnode>
<falseanswernote>F-1-F</falseanswernote><falsefeedback format="html"><text></text></falsefeedback></node></prt>
</question>"""


class TestInputs(unittest.TestCase):
    """Which inputs take an expression in test mode (no Maxima needed)."""

    def test_matrix_included(self):
        data = sq.question_data(sq.question_element("<quiz>" + Q + "</quiz>", 0))
        self.assertEqual(sq.test_inputs(data, {"S_F": "FC3"}), {"S_F": "FC3"})
        self.assertEqual(sq.test_inputs(data, {"S_F": " "}), {})


@unittest.skipUnless(maxima_session.find_maxima(), "Maxima not found")
class MatrixTestMode(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.session = maxima_session.MaximaSession()
        cls.data = sq.question_data(sq.question_element("<quiz>" + Q + "</quiz>", 0))
        cls.resolver = sq.IncludeResolver("local", {}, lambda u: None)

    @classmethod
    def tearDownClass(cls):
        cls.session.close()

    def check(self, expr):
        r = sq.evaluate(self.session, self.data, 1, self.resolver, answers={"S_F": ""}, test_exprs={"S_F": expr})
        return r["check"]

    def test_entries_as_expressions(self):
        c = self.check("matrix([FC3[1,1]],[FC3[2,1]],[FC3[3,1]])")
        self.assertEqual(c["inputs"]["S_F"]["state"], "valid")
        self.assertEqual(c["prts"]["F"]["notes"], "F-1-T")

    def test_whole_matrix(self):
        self.assertEqual(self.check("FC3")["prts"]["F"]["notes"], "F-1-T")

    def test_wrong_entry(self):
        self.assertEqual(self.check("matrix([FC3[1,1]],[-FC3[2,1]],[a*3])")["prts"]["F"]["notes"], "F-1-F")

    def test_empty_cell_not_evaluable(self):
        c = self.check("matrix([FC3[1,1]],[],[a])")
        self.assertEqual(c["inputs"]["S_F"]["state"], "invalid")
        self.assertIn("skipped", c["prts"]["F"])


if __name__ == "__main__":
    unittest.main()
