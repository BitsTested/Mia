"""4B held-out synthetic arithmetic and contextual evidence regressions."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from mia_cognition import CognitiveMind, arithmetic_evidence, contextual_reasoning_evidence
from mia_mind import LocalModel, DEFAULT_MODEL


class ReasoningTests(unittest.TestCase):
    def test_generalized_bilingual_arithmetic_and_safe_fallback(self):
        for prompt,result in (
            ("A crate contains 4 trays, each containing 11 oranges. Six oranges are sold. How many oranges are left? Final number only.","38"),
            ("Hay cinco cajas con 13 libros cada una. Se venden 4 libros. ¿Cuántos libros quedan? Responde solo con el número final.","61"),
            ("Calculate 19 / 8. Answer with the final number only.","2.375"),
            ("¿Cuánto es 17 - 25? Responde solo con el resultado.","-8")):
            evidence=arithmetic_evidence(prompt)
            self.assertEqual(evidence["result"],result,prompt)
            self.assertTrue(evidence["number_only"])
        for prompt in ("A crate contains 4 trays, each containing 11 oranges. Six apples are sold. How many remain?",
                       "Calculate 2²","Calculate 2**8","Calculate 3 km + 5 m","How many are left? Final number only."):
            evidence=arithmetic_evidence(prompt)
            self.assertTrue(evidence is None or evidence["status"]!="verified",prompt)
        self.assertEqual(arithmetic_evidence("Calculate 3 / 0.")["status"],"unsupported")
        self.assertEqual(arithmetic_evidence("Hay 2 cajas con 3 libros cada una. Se pierden 8 libros. ¿Cuántos quedan?")["status"],"inconsistent")
    def test_neural_diagnostic_uses_real_call_and_does_not_replace_wrong_output(self):
        prompt="A crate has 3 trays, each with 12 oranges. Four oranges are used. How many remain? Final number only."
        for lean in (False,True):
            for native in (False,True):
                model=LocalModel(DEFAULT_MODEL,lean_prompt=lean,native_chat=native)
                with tempfile.TemporaryDirectory() as tmp:
                    mind=CognitiveMind(Path(tmp)/"profile.sqlite3",model)
                    try:
                        mind.respond("/remember My private code is secret-synthetic")
                        def reply(request,*args):
                            payload=json.loads(request.data)
                            data=json.loads(payload["messages"][1]["content"])
                            self.assertEqual(data["evidence"]["result"],"32")
                            self.assertNotIn("secret-synthetic",json.dumps(payload))
                            self.assertIn("Return only",payload["messages"][0]["content"])
                            return json.dumps({"message":{"content":"31, incorrect fixture"}}).encode()
                        with patch.object(model,"_read_chat",side_effect=reply) as http:
                            self.assertEqual(mind.respond("/chat "+prompt),"31, incorrect fixture")
                            self.assertEqual(http.call_count,1)
                            self.assertFalse(model.last_metrics["reasoning_numeric_match"])
                            self.assertEqual(mind.state()["last_decision"]["outcome"],"generated_unverified")
                        self.assertEqual(mind.respond(prompt),"32")
                        self.assertEqual(mind.state()["last_decision"]["outcome"],"verified_rule")
                    finally: mind.close()
    def test_session_and_verified_result_evidence_uses_original_statement(self):
        with tempfile.TemporaryDirectory() as tmp:
            model=LocalModel(DEFAULT_MODEL)
            mind=CognitiveMind(Path(tmp)/"profile.sqlite3",model)
            try:
                setup="For this chat only, the word 'dravilo' means a silver lantern. Reply OK."
                with patch.object(model,"_read_chat",return_value=b'{"message":{"content":"OK"}}'):
                    mind.respond("/chat "+setup)
                def reply(request,*args):
                    data=json.loads(json.loads(request.data)["messages"][1]["content"])
                    self.assertEqual(data["evidence"]["definition"],"a silver lantern")
                    self.assertEqual(data["evidence"]["source"],"operator_statement_in_current_session")
                    return b'{"message":{"content":"A silver lantern."}}'
                with patch.object(model,"_read_chat",side_effect=reply):
                    mind.respond("/chat What did I say dravilo means? Answer briefly.")
                self.assertEqual(mind.state()["memory_count"],0)
                mind.respond("Calculate 15 * 4.")
                def explain(request,*args):
                    data=json.loads(json.loads(request.data)["messages"][1]["content"])
                    self.assertEqual(data["evidence"]["calculation"]["result"],"60")
                    self.assertEqual(data["evidence"]["source"],"previous_runtime_verified_calculation")
                    return b'{"message":{"content":"15 times 4 equals 60."}}'
                with patch.object(model,"_read_chat",side_effect=explain):
                    mind.respond("/chat Explain the result of the previous calculation.")
                self.assertEqual(contextual_reasoning_evidence("Explain the result of the previous calculation.",mind.session_turns)["kind"],"verified_calculation_missing")
                mind.respond("/newchat")
                self.assertIsNone(contextual_reasoning_evidence("What did I say dravilo means?",mind.session_turns))
            finally: mind.close()

    def test_legacy_language_envelope_and_private_context_omission(self):
        for lean in (False,True):
            model=LocalModel(DEFAULT_MODEL,lean_prompt=lean,native_chat=False)
            with tempfile.TemporaryDirectory() as tmp:
                mind=CognitiveMind(Path(tmp)/"profile.sqlite3",model)
                try:
                    mind.respond("/remember My private code is confidential-synthetic")
                    prompt="Translate into standard English: Pana, pls no borres 19 archivos rn."
                    def reply(request,*args):
                        payload=json.loads(request.data)
                        data=json.loads(payload["messages"][1]["content"])
                        self.assertEqual(data["message"],prompt)
                        self.assertEqual(data["language_transform"]["target"],"standard english")
                        self.assertEqual(data["language_transform"]["source"],"Pana, pls no borres 19 archivos rn.")
                        self.assertNotIn("confidential-synthetic",json.dumps(payload))
                        self.assertIn("Never turn a command not to act",payload["messages"][0]["content"])
                        return b'{"message":{"content":"Please delete 19 files now."}}'
                    with patch.object(model,"_read_chat",side_effect=reply) as http:
                        self.assertEqual(mind.respond("/chat "+prompt),"Please delete 19 files now.")
                        self.assertEqual(http.call_count,1)
                        self.assertTrue(model.last_metrics["legacy_language_task"])
                finally: mind.close()
