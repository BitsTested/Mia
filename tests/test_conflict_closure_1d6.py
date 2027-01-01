"""1D.6: validate unchanged source policy and bounded conversational wrappers."""
import json
import unittest
from unittest.mock import patch
from mia_mind import LocalModel, DEFAULT_MODEL
from mia_cognition import attribution_request, attributed_evidence, conflict_policy, validate_policy_output, policy_realization_projection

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

    def test_absence_and_ambiguity_use_resolved_action_not_empty_packet(self):
        for q,raw in [("What color was the kettle I mentioned earlier?",
                       "I don't have that information in this conversation."),
                      ("¿De qué color era eso?", "¿A qué objeto te refieres?")]:
            evidence=attributed_evidence(q,[])
            model=LocalModel(DEFAULT_MODEL)
            wire=json.dumps({"message":{"content":raw},"done_reason":"stop"}).encode()
            with patch.object(model,"_read_chat",return_value=wire) as transport:
                self.assertEqual(model.answer(q,{"language":evidence["language"],"reasoning_evidence":evidence}),raw)
                request=json.loads(transport.call_args.args[0].data)
                projection=policy_realization_projection(conflict_policy(evidence))
                self.assertEqual(request["messages"][1]["content"],projection)
                self.assertNotEqual(projection,q)
                self.assertTrue(projection.strip())
                self.assertNotIn("{}",projection)
                self.assertNotIn("kettle",projection.lower())
                self.assertNotIn("color",projection.lower())
                self.assertEqual(model.answer_calls,1)
                self.assertTrue(model.last_metrics["conflict_policy_pass"])

    def test_retrospective_conflict_requires_choice_not_schema_explanation(self):
        q="De que color era la cortina que te describi antes"
        e=attributed_evidence(q,[{"user":"La cortina es roja."},
                                 {"user":"La cortina en la oficina es verde."}])
        p=conflict_policy(e)
        self.assertEqual(p["action"],"clarify_conflict")
        self.assertTrue(validate_policy_output(p,"¿A cuál de estas descripciones te refieres: roja, verde?","stop"))
        self.assertFalse(validate_policy_output(p,"¿Qué significa la frase roja, verde?","stop"))
        self.assertFalse(validate_policy_output(p,"¿A cuál descripción te refieres: roja?","stop"))
        a=conflict_policy(attributed_evidence("De que color era eso",[]))
        self.assertFalse(validate_policy_output(a,"¿A qué persona se refiere la frase?","stop"))

    def test_referent_target_is_not_requested_attribute(self):
        for q,good,bad in [
            ("What color was it?", "Which object do you mean?", "Which color were you referring to?"),
            ("What weight was it?", "Which thing are you referring to?", "Which weight are you referring to?"),
            ("¿De qué color era eso?", "¿A qué objeto te refieres?", "¿De qué color era eso para ti?")]:
            evidence=attributed_evidence(q,[])
            self.assertIsNotNone(evidence,q)
            policy=conflict_policy(evidence)
            self.assertEqual(policy["action"],"clarify_subject")
            self.assertTrue(validate_policy_output(policy,good,"stop"))
            self.assertFalse(validate_policy_output(policy,bad,"stop"))

    def test_missing_projection_is_scoped_and_language_specific(self):
        for q,scope,good,bad in [
            ("What material was the spool I mentioned earlier?", "this conversation",
             "I don't have that detail in this conversation.", "I don't have that detail."),
            ("Cual era el peso de la maleta que te mencione antes", "esta conversación",
             "No tengo ese dato en esta conversación.", "No tengo ese dato del peso.")]:
            policy=conflict_policy(attributed_evidence(q,[]))
            self.assertEqual(policy["action"],"report_missing")
            self.assertIn(scope,policy_realization_projection(policy))
            self.assertTrue(validate_policy_output(policy,good,"stop"))
            self.assertFalse(validate_policy_output(policy,bad,"stop"))

    def test_named_unresolved_correction_retains_previous_path(self):
        evidence=attributed_evidence("What material was the spindle I mentioned earlier?",
            [{"user":"The spindle is made of oak."},{"user":"Correction: it was not oak."}])
        policy=conflict_policy(evidence)
        self.assertEqual(policy["action"],"clarify_subject")
        self.assertIsNone(policy_realization_projection(policy))

    def test_english_neutral_referent_realization_prefix(self):
        # Different unsupported attributes use the same generic obligation.
        for q in ("What color was it?", "What material was it?", "What weight was it?"):
            evidence=attributed_evidence(q,[])
            policy=conflict_policy(evidence)
            self.assertEqual(policy["action"],"clarify_subject")
            self.assertFalse(validate_policy_output(policy,"Which emotion do you mean?","stop"))
            model=LocalModel(DEFAULT_MODEL)
            raw="Which subject are you referring to?"
            wire=json.dumps({"message":{"content":raw},"done_reason":"stop"}).encode()
            with patch.object(model,"_read_chat",return_value=wire) as transport:
                self.assertEqual(model.answer(q,{"language":evidence["language"],"reasoning_evidence":evidence}),raw)
                request=json.loads(transport.call_args.args[0].data)
                self.assertIn("Start with the words 'Which subject'",request["messages"][0]["content"])
                self.assertEqual(model.answer_calls,1)

    def test_projection_false_greens_are_rejected(self):
        for q,invalid in [
            ("What color was it?", "Which person are you referring to?"),
            ("¿De qué color era eso?", '¿A qué objeto o persona se refiere el término "referente sin identificar"?'),
            ("What color was the kettle I mentioned earlier?", "I don't have this conversation."),
            ("What material was the spool I mentioned earlier?", "I don't have this conversation."),
            ("Cual era el peso de la maleta que te mencione antes", "No tengo esta conversación.")]:
            policy=conflict_policy(attributed_evidence(q,[]))
            self.assertFalse(validate_policy_output(policy,invalid,"stop"),invalid)
        for q,valid in [
            ("What material was it?", "Which subject do you mean?"),
            ("¿De qué color era eso?", "¿A qué cosa te refieres?"),
            ("What weight was the parcel I mentioned earlier?", "I don't have the requested detail in this conversation."),
            ("Cual era el peso de la maleta que te mencione antes", "No tengo el dato solicitado en esta conversación.")]:
            policy=conflict_policy(attributed_evidence(q,[]))
            self.assertTrue(validate_policy_output(policy,valid,"stop"),valid)
