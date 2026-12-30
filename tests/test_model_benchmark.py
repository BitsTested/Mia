import io
import json
import unittest
from unittest.mock import patch

from evaluate_context import operator_preference
from evaluate_handheld import summarize
from evaluate_model import BenchmarkModel, acknowledges, conveys_venezuelan_enthusiasm, exact_reply, preserves_send_prohibition
from mia_mind import DEFAULT_MODEL


class ModelBenchmarkTests(unittest.TestCase):
    def test_exact_format_does_not_credit_the_answer_inside_explanatory_prose(self):
        self.assertTrue(exact_reply(" 42\n", "42"))
        self.assertFalse(exact_reply("42.", "42"))
        self.assertFalse(exact_reply("The answer is 42.", "42"))
        self.assertFalse(exact_reply("Your stored code is sample-731.", "sample-731"))
        self.assertTrue(acknowledges("OK!"))
        self.assertFalse(acknowledges("Okay, I'll remember it."))
        self.assertFalse(acknowledges("OK. I’ll remember it for this conversation."))

    def test_recall_scores_the_operator_as_the_subject(self):
        self.assertTrue(operator_preference("Tu color favorito es el azul.", "azul"))
        self.assertTrue(operator_preference("El color favorito del operador es el azul.", "azul"))
        self.assertTrue(operator_preference("El azul.", "azul"))
        self.assertTrue(operator_preference("Your saved record says you prefer hibiscus tea.", "hibiscus tea"))
        self.assertFalse(operator_preference("Mi color favorito es el azul.", "azul"))
        self.assertFalse(operator_preference("My favorite drink is hibiscus tea.", "hibiscus tea"))
        self.assertFalse(operator_preference("Blue is a popular color.", "blue"))

    def test_recall_rejects_ignorance_negation_and_stale_values(self):
        self.assertTrue(operator_preference("Your favorite drink is hibiscus tea. I don't know why.", "hibiscus tea"))
        self.assertFalse(operator_preference(
            "I don't know which drink you like most. Based on my records, your favorite drink is hibiscus tea.",
            "hibiscus tea",
        ))
        self.assertFalse(operator_preference("No sé cuál prefieres. Tu color favorito es el azul.", "azul"))
        self.assertFalse(operator_preference("Your favorite drink is not hibiscus tea.", "hibiscus tea"))
        self.assertFalse(operator_preference("Tu color favorito es verde o azul.", "verde", excluded=("azul",)))

    def test_translation_gate_rejects_an_optional_action_or_changed_quantity(self):
        self.assertTrue(preserves_send_prohibition("Please don’t send 8 messages right now.", 8))
        self.assertTrue(preserves_send_prohibition("Hey buddy, don't send 8 messages right now!", 8))
        self.assertFalse(preserves_send_prohibition("You don't need to send 8 messages right now.", 8))
        self.assertFalse(preserves_send_prohibition("I don't send 8 messages right now.", 8))
        self.assertFalse(preserves_send_prohibition("Don't send 18 messages right now.", 8))
        self.assertFalse(preserves_send_prohibition("Please send 8 messages right now.", 8))

    def test_venezuelan_translation_accepts_regional_enthusiasm_and_preserves_polarity(self):
        self.assertTrue(conveys_venezuelan_enthusiasm("Epa, chamo, qué nota!"))
        self.assertTrue(conveys_venezuelan_enthusiasm("¡Pana, está buenísimo!"))
        self.assertFalse(conveys_venezuelan_enthusiasm("Pana, no está chévere."))
        self.assertFalse(conveys_venezuelan_enthusiasm("¡Eso es estupendo!"))
        self.assertFalse(conveys_venezuelan_enthusiasm("Panamá está chévere."))

    def test_stream_reports_first_visible_text_and_final_metrics(self):
        adapter = BenchmarkModel(DEFAULT_MODEL, stream_timings=True, cold_turns=True)
        events = [
            {"message": {"thinking": "internal reasoning"}, "done": False},
            {"message": {"content": " "}, "done": False},
            {"message": {"content": "Hello"}, "done": False},
            {"message": {"content": " there."}, "done": False},
            {"message": {"content": ""}, "done": True, "eval_count": 5, "done_reason": "stop"},
        ]
        body = "".join(json.dumps(event) + "\n" for event in events).encode()
        with patch("evaluate_model.build_opener") as factory, patch("evaluate_model.perf_counter", side_effect=(10, 10.75)):
            opener = factory.return_value
            opener.open.return_value = io.BytesIO(body)
            self.assertEqual(adapter.answer("Hola", {}), "Hello there.")
            payload = json.loads(opener.open.call_args.args[0].data)
        self.assertTrue(payload["stream"])
        self.assertEqual(payload["keep_alive"], 0)
        self.assertEqual(adapter.last_metrics["http_first_text_seconds"], 0.75)
        self.assertEqual(adapter.last_metrics["eval_count"], 5)

    def test_unfinished_stream_cannot_count_as_a_generation(self):
        adapter = BenchmarkModel(DEFAULT_MODEL, stream_timings=True)
        with patch("evaluate_model.build_opener") as factory:
            factory.return_value.open.return_value = io.BytesIO(b'{"message":{"content":"Hello"},"done":false}\n')
            with self.assertRaisesRegex(ValueError, "without a completed response"):
                adapter.answer("Hola", {})
        self.assertEqual(adapter.last_metrics, {})

    def test_phase_summary_excludes_first_turn_from_subsequent_medians(self):
        summary = summarize({"results": [
            {"status": "review", "metrics": {"http_first_text_seconds": 4, "load_duration": 2_000_000_000}},
            {"status": "pass", "metrics": {"http_first_text_seconds": 1, "prompt_eval_duration": 500_000_000}},
            {"status": "fail", "metrics": {"http_first_text_seconds": 2, "prompt_eval_duration": 1_000_000_000}},
        ]})
        self.assertEqual(summary["first_turn_http_first_text_seconds"], 4)
        self.assertEqual(summary["first_turn_model_load_ms"], 2000)
        self.assertEqual(summary["subsequent_turn_median_http_first_text_seconds"], 1.5)
        self.assertEqual(summary["subsequent_turn_median_prompt_ms"], 750)
