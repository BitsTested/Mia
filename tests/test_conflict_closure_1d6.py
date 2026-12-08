"""1D.6: validate unchanged source policy and bounded conversational wrappers."""
import unittest
from mia_cognition import attribution_request, attributed_evidence, conflict_policy, validate_policy_output

class ConflictClosureTests(unittest.TestCase):
    def test_polite_wrapper_and_exact_subject(self):
        q="Could you remind me what weight was Lina I mentioned earlier?"
        turns=[{"user":"Lina weighs 52 kilos.","mia":"61 kilos"},
               {"user":"Linda weighs 54 kilos.","mia":"64 kilos"}]
        self.assertEqual(attributed_evidence(q,turns)["values"],["52 kilos"])
        self.assertIsNone(attribution_request("Could you remind me what color the sky is?"))
        self.assertIsNone(attribution_request("Do not tell me what weight was Lina I mentioned earlier"))

    def test_reported_statement_not_direct_fact(self):
        q="What color was the kettle I mentioned earlier?"
        e=attributed_evidence(q,[{"user":"Amina said that the kettle is green.","mia":"It is pink."}])
        self.assertEqual(e["status"],"unresolved")
        self.assertEqual(e["values"],[])
        self.assertEqual(e["operator_candidates"],["Amina said that the kettle is green."])
        self.assertEqual(conflict_policy(e)["action"],"interpret_or_clarify")

    def test_missing_policy_requires_scope_and_speaker(self):
        for q,valid,invalid in [
            ("What material was the spool I mentioned earlier?",
             "I do not have that detail in this conversation.","I do not have that detail."),
            ("De que color era el mantel que te describi antes",
             "No tengo ese dato en esta conversación.","No tengo ese dato.")]:
            policy=conflict_policy(attributed_evidence(q,[]))
            self.assertTrue(validate_policy_output(policy,valid,"stop"))
            self.assertFalse(validate_policy_output(policy,invalid,"stop"))
            self.assertFalse(validate_policy_output(policy,valid,"length"))

    def test_policy_correction_and_ambiguous_source_separation(self):
        q="What material was the sculpture I described earlier?"
        turns=[{"user":"The sculpture in the foyer is made of granite."},
               {"user":"The sculpture in the garden is made of marble."}]
        self.assertEqual(conflict_policy(attributed_evidence(q,turns))["action"],"clarify_conflict")
        turns.append({"user":"Correction: the sculpture in the garden is made of granite."})
        self.assertEqual(attributed_evidence(q,turns)["values"],["granite"])
        self.assertEqual(conflict_policy(attributed_evidence(q,turns))["action"],"report_testimony")
