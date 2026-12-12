import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch,Mock
from mia_output_contract import rejection_reason,OutputContractError,structured_prefix,wants_json
from mia_mind import LocalModel,DEFAULT_MODEL
from mia_cognition import CognitiveMind

class IntegratedOutputContractTests(unittest.TestCase):
    def test_structured_and_truncated_rejections(self):
        for sample in ('{"context":{"glosses":{"a":"b"}}, "answer":"unfinished',
                       'ols{"context":{"question_subject":"sample"}',
                       '{"context":{"assumptions":["example"]},"answer":"done"}',
                       '[1,2'):
            self.assertIsNotNone(rejection_reason(sample,"Explain the result.","stop"),sample)
        self.assertEqual(rejection_reason("A partial but natural sentence", "Explain the result.","length"),"truncated_output")
        self.assertTrue(structured_prefix('ols{"context":'))
        self.assertTrue(structured_prefix('{'))

    def test_valid_requested_formats(self):
        for prompt in ("Return a JSON object with a context field.","Responde en JSON.","Give the result as JSON."):
            self.assertTrue(wants_json(prompt))
            self.assertIsNone(rejection_reason('{"context":{"glosses":"requested example"}}',prompt,"stop"))
        self.assertFalse(wants_json("What is a JSON object?"))
        self.assertIsNone(rejection_reason("A JSON object stores key-value pairs.","What is a JSON object?","stop"))
        self.assertIsNone(rejection_reason("print(42)","Write code.","stop"))
        self.assertEqual(rejection_reason('{"ok":',"Return JSON.","stop"),"malformed_structured_output")

    def test_local_model_rejection_is_one_call_not_backend_failure(self):
        model=LocalModel(DEFAULT_MODEL,scoped_prompt=True,reusable_prefix=True,prefix_clock_last=True)
        policy=Mock()
        # Exercise only answer-level failure behavior independently of engine admission.
        with patch.object(model,"_answer",side_effect=OutputContractError("truncated_output")):
            model.request_policy=policy
            with self.assertRaises(OutputContractError):model.answer("Explain the result.",{})
            policy.failed.assert_not_called()
        model.request_policy=None
        with patch("mia_mind.build_opener") as factory:
            factory.return_value.open.return_value.__enter__.return_value.read.return_value=json.dumps(
                {"message":{"content":'{"context":{"glosses":"example"}'}, "done_reason":"length"}).encode()
            with self.assertRaises(OutputContractError):
                model.answer("Explain how glass bends.",{"language":"en","self_model":{"local_time":"now","calendar":{}}})
            self.assertEqual(model.answer_calls,1)
            self.assertEqual(model.last_metrics["output_rejection"],"truncated_output")
            self.assertTrue(model.last_metrics["prefix_clock_last_applied"])
            sent=json.loads(factory.return_value.open.call_args.args[0].data)
            self.assertIn("Reference evidence is not an output template",sent["messages"][0]["content"])
            self.assertNotIn("format (including literal, number-only, JSON)",sent["messages"][0]["content"])

    def test_rejected_content_does_not_enter_working_memory(self):
        with tempfile.TemporaryDirectory() as tmp:
            model=LocalModel(DEFAULT_MODEL)
            mind=CognitiveMind(Path(tmp)/"fixture.sqlite3",model)
            try:
                with patch("mia_mind.build_opener") as factory:
                    factory.return_value.open.return_value.__enter__.return_value.read.return_value=json.dumps(
                        {"message":{"content":'{"context":{"question_subject":"private scaffold"}}'}, "done_reason":"stop"}).encode()
                    before=len(mind.session_turns)
                    answer=mind.respond("Explain how a prism works.")
                    self.assertIn("incomplete",answer)
                    self.assertNotIn("private scaffold",answer)
                    self.assertEqual(mind.turn_outcome,"output_rejected")
                    self.assertEqual(len(mind.session_turns),before)
                    self.assertEqual(model.answer_calls,1)
                    self.assertEqual(mind.awareness.model_status,"responded")
            finally:mind.close()
