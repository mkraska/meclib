"""STACK's validation of a units input (stack_question.UNITS_CHECK, as stack_validate_units() in
STACK's stackunits.mac): the answer must be number * units. 12*kg+300*g, a unit alone, a missing or
an extra unit make the input invalid, and the PRT does not run - in the preview, in the test mode
of the page and in question test runs (TM1 12 04 Klotz am Seil, 2026-12-07; checked against the
STACK API, STACK 4.13.1). Needs Maxima (skipped without)."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import maxima_session  # noqa: E402
import stack_question as sq  # noqa: E402

Q = """<question type="stack">
<name><text>q</text></name>
<questiontext format="html"><text>[[input:S_m]] [[validation:S_m]] [[feedback:m]] [[input:x]] [[validation:x]] [[feedback:p]]</text></questiontext>
<questionvariables><text>stack_unit_si_declare(true);
m0: 12.3;</text></questionvariables>
<input><name>S_m</name><type>units</type><tans>m0*kg</tans></input>
<input><name>x</name><type>units</type><tans>m0</tans></input>
<prt><name>m</name><value>1</value><autosimplify>1</autosimplify><feedbackstyle>1</feedbackstyle>
<feedbackvariables><text></text></feedbackvariables>
<node><name>0</name><answertest>UnitsRelative</answertest><sans>S_m</sans><tans>m0*kg</tans><testoptions>0.01</testoptions>
<quiet>0</quiet><truescoremode>=</truescoremode><truescore>1</truescore><truepenalty></truepenalty><truenextnode>-1</truenextnode>
<trueanswernote>m-1-T</trueanswernote><truefeedback format="html"><text></text></truefeedback>
<falsescoremode>=</falsescoremode><falsescore>0</falsescore><falsepenalty></falsepenalty><falsenextnode>-1</falsenextnode>
<falseanswernote>m-1-F</falseanswernote><falsefeedback format="html"><text></text></falsefeedback></node></prt>
<prt><name>p</name><value>1</value><autosimplify>1</autosimplify><feedbackstyle>1</feedbackstyle>
<feedbackvariables><text></text></feedbackvariables>
<node><name>0</name><answertest>NumRelative</answertest><sans>x</sans><tans>m0</tans><testoptions>0.01</testoptions>
<quiet>0</quiet><truescoremode>=</truescoremode><truescore>1</truescore><truepenalty></truepenalty><truenextnode>-1</truenextnode>
<trueanswernote>p-1-T</trueanswernote><truefeedback format="html"><text></text></truefeedback>
<falsescoremode>=</falsescoremode><falsescore>0</falsescore><falsepenalty></falsepenalty><falsenextnode>-1</falsenextnode>
<falseanswernote>p-1-F</falseanswernote><falsefeedback format="html"><text></text></falsefeedback></node></prt>
</question>"""


@unittest.skipUnless(maxima_session.find_maxima(), "Maxima not found")
class UnitsValidation(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.session = maxima_session.MaximaSession()
        cls.data = sq.question_data(sq.question_element('<quiz>' + Q + '</quiz>', 0))
        cls.resolver = sq.IncludeResolver("local", {}, lambda u: None)

    @classmethod
    def tearDownClass(cls):
        cls.session.close()

    def check(self, answers, test_exprs=None):
        r = sq.evaluate(self.session, self.data, 1, self.resolver, answers=answers, test_exprs=test_exprs)
        return r["check"]

    def note(self, c, n):
        i = c["inputs"][n]
        return i["state"], (i.get("msg") or "").split(":")[0]

    def test_valid(self):
        c = self.check({"S_m": "12*kg", "x": "12.3"})
        self.assertEqual(self.note(c, "S_m"), ("valid", ""))
        self.assertEqual(c["prts"]["m"]["notes"], "m-1-F")
        self.assertEqual(c["prts"]["p"]["notes"], "p-1-T")

    def test_invalid_answers(self):
        for ans, note in [("12*kg+300*g", "ATUnits_SA_bad_units"), ("12.3*kg+3", "ATUnits_SA_bad_units"),
                          ("kg", "ATUnits_SA_only_units"), ("12", "ATUnits_SA_no_units")]:
            c = self.check({"S_m": ans, "x": "12.3"})
            self.assertEqual(self.note(c, "S_m"), ("invalid", note), ans)
            self.assertIn("invalid input", c["prts"]["m"]["skipped"], ans)
            self.assertEqual(c["prts"]["p"]["notes"], "p-1-T", ans)       # the other PRT runs

    def test_excess_units(self):
        c = self.check({"S_m": "12.3*kg", "x": "12.3*kg"})
        self.assertEqual(self.note(c, "x"), ("invalid", "ATUnits_SA_excess_units"))

    def test_test_mode(self):
        c = self.check({"S_m": "", "x": ""}, test_exprs={"S_m": "m0*kg+3", "x": "m0"})
        self.assertEqual(self.note(c, "S_m"), ("invalid", "ATUnits_SA_bad_units"))
        c = self.check({"S_m": "", "x": ""}, test_exprs={"S_m": "m0*kg", "x": "m0"})
        self.assertEqual(self.note(c, "S_m"), ("valid", ""))
        self.assertEqual(c["prts"]["m"]["notes"], "m-1-T")


if __name__ == "__main__":
    unittest.main()
