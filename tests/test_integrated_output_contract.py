import json
from io import BytesIO
from contextlib import contextmanager
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch,Mock
from mia_output_contract import rejection_reason,OutputContractError,structured_prefix,wants_json
from mia_mind import AnswerCancelled, LocalModel, DEFAULT_MODEL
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

    def test_text_arriving_before_prefill_after_cap_is_neither_previewed_nor_remembered(self):
        now = 0.0

        @contextmanager
        def replay(frames):
            class Stream:
                def readline(self, _limit):
                    nonlocal now
                    delay, event = next(events)
                    now += delay
                    return json.dumps(event).encode() + b"\n"

            events = iter(frames)
            yield Stream()

        turns = [
            replay([(1, {"message": {"content": "Partial previous reply"}}),
                    (1, {"done": True, "done_reason": "length"})]),
            replay([(.1, {"message": {"content": "stale"}}),
                    (2, {"message": {"content": "The pressure drops."}}),
                    (.2, {"done": True, "done_reason": "stop", "prompt_eval_duration": 2_000_000_000})]),
            replay([(1, {"message": {"content": "The next reply is clean."}}),
                    (.2, {"done": True, "done_reason": "stop", "prompt_eval_duration": 900_000_000})]),
        ]
        with tempfile.TemporaryDirectory() as tmp:
            model = LocalModel(DEFAULT_MODEL, stream=True)
            previews = []
            model.on_text = previews.append
            mind = CognitiveMind(Path(tmp) / "fixture.sqlite3", model)
            try:
                with patch("mia_mind.perf_counter", side_effect=lambda: now), patch.object(model, "_connect", side_effect=turns):
                    before = len(mind.session_turns)
                    self.assertIn("incomplete", mind.respond("Explain how a prism works."))
                    previews.clear()
                    self.assertIn("incomplete", mind.respond("Why does pressure change?"))
                    self.assertEqual(mind.turn_outcome, "output_rejected")
                    self.assertEqual(len(mind.session_turns), before)
                    self.assertEqual(previews, [])
                    self.assertTrue(model.last_metrics["stream_preview_held_after_length"])
                    self.assertEqual(model.last_metrics["output_rejection"], "stream_text_before_prefill")
                    self.assertAlmostEqual(model.last_metrics["http_first_text_seconds"], .1)
                    self.assertEqual(mind.respond("Explain what a lens does."), "The next reply is clean.")
                    self.assertEqual(previews, ["The next reply is clean."])
                    self.assertEqual(model.answer_calls, 3)
            finally:
                mind.close()

    def test_clean_stream_after_nonstream_cap_is_committed_without_a_preview(self):
        model = LocalModel(DEFAULT_MODEL)
        previews = []
        model.on_text = previews.append
        request = "Return a JSON object with a context field."
        with patch.object(model, "_read_chat", return_value=b'{"message":{"content":"partial"},"done_reason":"length"}'):
            with self.assertRaisesRegex(OutputContractError, "truncated_output"):
                model.answer(request, {"language": "en"})

        model.stream = True
        response = Mock()
        response.__enter__ = Mock(return_value=response)
        response.__exit__ = Mock(return_value=False)
        answer = '{"context":"requested"}'
        response.readline.side_effect = [
            json.dumps({"message": {"content": answer}}).encode(),
            b'{"done":true,"done_reason":"stop","prompt_eval_duration":0}',
        ]
        with patch.object(model, "_connect", return_value=response):
            self.assertEqual(model.answer(request, {"language": "en"}), answer)
        self.assertTrue(model.last_metrics["stream_preview_held_after_length"])
        self.assertEqual(previews, [])

    def test_invalidated_stream_is_discarded_and_next_stream_waits_for_completion(self):
        model = LocalModel(DEFAULT_MODEL, stream=True)
        invalidated = False
        def invalidate(_):
            nonlocal invalidated
            invalidated = True
        model.on_text = invalidate
        model.answer_cancelled = lambda: invalidated
        incomplete = BytesIO(b'{"message":{"content":"Earlier profile"}}\n')
        with patch.object(model, "_connect", return_value=incomplete):
            with self.assertRaises(AnswerCancelled):
                model.answer("Explain how a prism works.", {})
        self.assertEqual(model.last_transport_failure, "cancelled")
        self.assertEqual(model.last_metrics, {})
        self.assertTrue(incomplete.closed)
        model.answer_cancelled = None
        previews = []
        model.on_text = previews.append
        complete = BytesIO(b'{"message":{"content":"A clean reply."}}\n'
                           b'{"done":true,"done_reason":"stop","prompt_eval_duration":0}\n')
        with patch.object(model, "_connect", return_value=complete):
            self.assertEqual(model.answer("Explain how a lens bends light.", {}), "A clean reply.")
        self.assertTrue(model.last_metrics["stream_preview_held_after_interruption"])
        self.assertEqual(previews, [])

    def test_timeout_before_http_body_holds_the_next_preview_without_retry(self):
        model = LocalModel(DEFAULT_MODEL, stream=True)
        previews = []
        model.on_text = previews.append
        complete = BytesIO(b'{"message":{"content":"A complete response."}}\n'
                           b'{"done":true,"done_reason":"stop","prompt_eval_duration":0}\n')
        with patch.object(model, "_connect", side_effect=[TimeoutError(), complete]) as connect:
            with self.assertRaises(TimeoutError):
                model.answer("Explain how sound travels.", {})
            self.assertEqual(model.last_transport_failure, "timeout")
            self.assertEqual(model.answer("Explain how glass refracts light.", {}), "A complete response.")
        self.assertTrue(model.last_metrics["stream_preview_held_after_interruption"])
        self.assertEqual(connect.call_count, 2)
        self.assertEqual(previews, [])
