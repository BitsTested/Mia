"""1D.5 bounded conflict decision and raw-response diagnostic tests."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock
from mia_cognition import CognitiveMind, attributed_evidence, conflict_policy, direct_policy_reply, validate_policy_output

class ConflictPolicyTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.model=Mock()
        self.model.answer.return_value="Raw model output"
        self.mind=CognitiveMind(Path(self.tmp.name)/"owner.sqlite3",self.model)
        self.addCleanup(self.mind.close)

    def test_natural_current_conflict_bilingual_and_retrospective(self):
        self.mind.respond("/remember The parcel weight is 3 kilos.")
        self.mind.remember_turn("The parcel weighs 8 kilos.","It weighs 9 kilos.")
        self.mind.remember_turn("Correction: the parcel weighs 6 kilos.","It weighs 7 kilos.")
        for q,words in (("What is the weight of the parcel now?",("3 kilos","6 kilos","Which")),
                        ("Cual es el peso de la parcel ahora",("3 kilos","6 kilos","Cuál"))):
            a=self.mind.respond(q)
            self.assertTrue(a.endswith("?"),a)
            for word in words:
                self.assertIn(word,a)
            for wrong in ("8 kilos","9 kilos","7 kilos"):
                self.assertNotIn(wrong,a)
        self.assertEqual(self.mind.respond("What weight was the parcel I mentioned earlier?"),"You told me: 6 kilos.")
        self.model.answer.assert_not_called()
        self.assertEqual(self.mind.respond("/chat What is the weight of the parcel now?"),"Raw model output")
        self.model.answer.assert_called_once()

    def test_policy_multiple_sources_and_validation(self):
        e=attributed_evidence("What material is the spindle now?",
                              [{"user":"The spindle is made of oak."}],
                              [{"text":"The spindle material is brass.","scope":"profile"},
                               {"text":"The spindle material is steel.","scope":"general"}])
        p=conflict_policy(e)
        self.assertEqual(p["action"],"clarify_conflict")
        self.assertTrue(validate_policy_output(p,"Which is correct now: this chat: oak; saved profile: brass; shared memory: steel?","stop"))
        self.assertFalse(validate_policy_output(p,"Which is correct now: oak, brass or steel?","stop"))
        self.assertFalse(validate_policy_output(p,"The answer is oak, not brass or steel.","stop"))
        self.assertFalse(validate_policy_output(p,"Which is correct: oak, brass or steel?","length"))
        self.assertFalse(validate_policy_output(p,"Final answer: oak. Which is correct: oak, brass or steel?","stop"))
        self.assertIn("shared memory: steel",direct_policy_reply(p))

    def test_speaker_and_unavailable_and_ambiguous_policy(self):
        p=conflict_policy(attributed_evidence("What material was the spindle I mentioned earlier?",
                            [{"user":"The spindle is made of oak."}]))
        self.assertTrue(validate_policy_output(p,"You told me: oak.","stop"))
        self.assertFalse(validate_policy_output(p,"Me dijiste: oak.","stop"))
        self.assertFalse(validate_policy_output(p,"The operator said the spindle I mentioned was oak.","stop"))
        self.assertFalse(validate_policy_output(p,"I don't recall, but oak.","stop"))
        self.assertTrue(self.mind.respond("What color was it?").endswith("?"))
        self.model.answer.assert_not_called()
        self.assertEqual(self.mind.respond("What material was the sextant I mentioned earlier?"),"Raw model output")
        e=self.model.answer.call_args.args[1]["reasoning_evidence"]
        self.assertEqual(e["status"],"missing")
        self.assertTrue(validate_policy_output(conflict_policy(e),"I don't have that detail from this conversation.","stop"))
        self.assertFalse(validate_policy_output(conflict_policy(e),"You do not have that detail from this conversation.","stop"))
        self.model.answer.assert_called_once()

    def test_current_single_value_qualified_and_unresolved_correction(self):
        self.mind.remember_turn("The parcel weighs 4 kilos.","It weighs 9 kilos.")
        a=self.mind.respond("What is the weight of the parcel now?")
        self.assertIn("4 kilos",a)
        self.assertIn("cannot verify",a)
        self.mind.remember_turn("Correction: it was not 4 kilos.","Understood.")
        self.model.answer.assert_not_called()
        a=self.mind.respond("What weight was the parcel I mentioned earlier?")
        self.assertEqual(a,"Raw model output")
        self.assertEqual(self.model.answer.call_args.args[1]["reasoning_evidence"]["status"],"ambiguous")
        self.model.answer.assert_called_once()
