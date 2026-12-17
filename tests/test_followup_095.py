"""Regression tests for costly evidence mismatches in ordinary 0.9.5 chat."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
import json

from mia_context import dialogue_context
from mia_desktop_session import DesktopSession
from mia_mind import DEFAULT_MODEL, LocalModel


class EvidenceRouting(TestCase):
    def setUp(self):
        home = TemporaryDirectory()
        self.addCleanup(home.cleanup)
        self.model = LocalModel(DEFAULT_MODEL, ordinary_prompt=True)
        self.ui = DesktopSession(Path(home.name)/"temporary.db", model=self.model, speech=object())
        self.addCleanup(self.ui.close)
        for text in ("my favorite color is green", "my full name is Rory J. Vale"):
            self.ui.respond("Remember that " + text + ".", lambda _: None)

    def wire(self, question, language="en"):
        self.ui.configure(language, False, None)
        response = b'{"message":{"content":"An unverified reply."},"done_reason":"stop"}'
        with patch.object(self.model, "_read_chat", return_value=response) as chat:
            self.ui.respond(question, lambda _: None)
            chat.assert_called_once()
            return json.loads(chat.call_args.args[0].data)

    def test_possession_is_not_evidence_of_a_preference(self):
        for text, language in (("What color is my cousin's backpack?", "en"),
                               ("What colour are my neighbour’s boots?", "en"),
                               ("What is the color of my car?", "en"),
                               ("¿De qué color es el carro de mi vecina?", "es"),
                               ("¿De qué color son mis guantes?", "es")):
            with self.subTest(text=text):
                self.ui.mind.clear_context()
                payload = self.wire(text, language)
                self.assertEqual(self.model.last_metrics["route_reason"], "dialogue")
                self.assertLess(len(json.dumps(payload)), 1200)
                self.assertEqual(payload["messages"][-1]["content"], text)
                self.assertNotIn("green", str(payload))
                self.assertNotIn("Rory", str(payload))
                self.assertEqual(payload["options"]["num_predict"], 256)
        self.ui.configure("en", False, None)
        self.assertIn("green", self.ui.respond("What is my favorite color?", lambda _: None)["text"])

    def test_personal_question_is_not_grounded_in_assistant_speculation(self):
        self.ui.mind.remember_turn("La mochila de mi prima es dorada.", "The backpack is scarlet.")
        payload = self.wire("What color is my cousin's backpack?")
        self.assertIn("dorada", str(payload))
        self.assertNotIn("scarlet", str(payload))
        self.assertIn("scarlet", str(self.ui.mind.session_turns))
        self.ui.mind.clear_context()
        self.ui.respond("Remember that my canoe has a silver hull.", lambda _: None)
        self.assertIn("silver", str(self.wire("What color is my canoe?")))

    def test_personal_match_keeps_named_values_and_device_evidence(self):
        self.assertIn("green", str(self.wire("What color is my green coat?")))
        self.ui.mind.clear_context()
        self.assertIsNone(dialogue_context("What color is my computer screen?",
                                           {"language": "en", "self_model": {"source_rules": []}}))
        self.ui.mind.clear_context()
        self.assertIn("green", str(self.wire("What color is my bag if it matches my favorite color?")))

    def test_prior_check_in_is_not_an_unanswered_question_after_revision(self):
        for first, change, lang in (
            ("Why do thin sheets dry faster than towels?", "What if both are sealed in bags?", "en"),
            ("¿Por qué se seca más rápido una camisa que un pantalón?", "¿Y si ambos están mojados?", "es"),
        ):
            with self.subTest(change=change):
                self.ui.mind.clear_context()
                self.ui.mind.remember_turn("Hi Mia, how's it going?", "All good.")
                self.ui.mind.remember_turn(first, "Unsupported order.")
                wire = self.wire(change, lang)
                self.assertNotIn("how's it going", str(wire))
                self.assertNotIn("Unsupported order", str(wire))
                self.assertIn(first, str(wire))
                self.assertEqual(wire["messages"][-1]["content"], change)
                self.assertEqual(len(self.ui.mind.session_turns), 3)

    def test_advice_request_does_not_pollute_chat_with_clock_or_device(self):
        for text in ("Do you have any advice on planting herbs?", "How could I study with little free time?",
                     "¿Tienes algún consejo para cultivar tomates?", "¿Cómo puedo practicar con poco tiempo libre?"):
            with self.subTest(text=text):
                self.ui.mind.clear_context()
                request = self.wire(text, "es" if text.startswith("¿") else "en")
                self.assertNotIn("host_device", str(request))
                self.assertIn(text, str(request))
        for text in ("Do you have any advice on my microphone?", "Do you have a calendar?",
                     "What time is it here?", "¿Tienes algún consejo para mi batería?"):
            with self.subTest(text=text):
                self.ui.mind.clear_context()
                self.assertIn("host_device", str(self.wire(text, "es" if text.startswith("¿") else "en")))

    def test_resource_correction_cannot_reopen_an_unrelated_question(self):
        for earlier in ("What colour is my uncle's coat?", "¿De qué color es el carro de mi vecina?"):
            with self.subTest(earlier=earlier):
                self.ui.mind.clear_context()
                self.ui.mind.remember_turn("¿Y si los dos están cubiertos?", "No lo sé.")
                self.ui.mind.remember_turn("Can you tell the breed of a dog without seeing it?", "Need a photo.")
                self.ui.mind.remember_turn(earlier, "Unknown.")
                goal = "I need an indoor activity for two. I have a ball and chalk."
                self.assertNotIn("breed", str(self.wire(goal)))
                change = "Actually only chalk is available. What can we do?"
                wire = str(self.wire(change))
                self.assertIn(goal, wire)
                self.assertNotIn(earlier, wire)
                next_turn = self.wire("¿Y si ninguno puede hablar?", "es")
                self.assertIn(change, str(next_turn))
                self.assertIn(goal, str(next_turn))
                self.assertNotIn("cubiertos", str(next_turn))
                self.assertNotIn(earlier, str(next_turn))
                self.assertNotIn("breed", str(next_turn))

    def test_an_earlier_private_restriction_and_a_reopened_topic_still_matter(self):
        self.ui.mind.remember_turn("What if I cannot use stairs?", "Avoid them.")
        self.ui.mind.remember_turn("Where does my aunt live?", "Unknown.")
        payload = self.wire("I need a warm up for two. I have a ball and chalk.")
        self.assertIn("stairs", str(payload))
        self.ui.mind.clear_context()
        self.ui.mind.remember_turn("Can you tell the size of a box without seeing it?", "Measure it.")
        payload = self.wire("I need a cover for a box. I have some fabric.")
        self.assertIn("size of a box", str(payload))

    def test_name_lookup_for_someone_else_does_not_disclose_the_operator(self):
        for query, language in (("What's the name of my dog?", "en"),
                                ("What is my dog's name?", "en"),
                                ("¿Cuál es el nombre de mi perro?", "es")):
            with self.subTest(query=query):
                self.ui.mind.clear_context()
                payload = self.wire(query, language)
                self.assertIn(query, payload["messages"][-1]["content"])
                self.assertNotIn("Rory", str(payload))
                self.assertNotIn("host_device", str(payload))
        self.ui.configure("en", False, None)
        self.ui.respond("Remember that my dog's name is Juniper.", lambda _: None)
        with patch.object(self.model, "_read_chat", side_effect=AssertionError("unexpected inference")):
            self.assertIn("Juniper", self.ui.respond("What is my dog's name?", lambda _: None)["text"])
            self.assertIn("Rory J. Vale", self.ui.respond("Who am I?", lambda _: None)["text"])
            self.ui.configure("es", False, None)
            # A generic English role does not establish the animal's sex.
            self.assertIn("aclar", self.ui.respond("¿Cómo se llama mi perra?", lambda _: None)["text"])

    def test_advice_request_preserves_operator_testimony(self):
        self.ui.respond("Remember that my seedlings are growing on a shaded ledge.", lambda _: None)
        wire = self.wire("Do you have any advice for my seedlings?")
        self.assertIn("shaded ledge", str(wire))
        self.assertNotIn("host_device", str(wire))
