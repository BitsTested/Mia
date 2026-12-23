"""Regression fixtures exercise the production wire. No fake generations in timing QA."""

from io import BytesIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from mia_acceleration import context_requirement
from mia_desktop_session import DesktopSession
from mia_mind import LocalModel, DEFAULT_MODEL


class Dialogue96(TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.model = LocalModel(DEFAULT_MODEL, ordinary_prompt=True, stream=True)
        self.ui = DesktopSession(Path(folder.name) / "synthetic.db", model=self.model, speech=object())
        self.addCleanup(self.ui.close)
        for line in (
            "/remember My full name is Sage Y. Wells.",
            "/goal study geometry",
            "/remember I have a cat named Delta.",
            "/remember My favorite color is purple.",
        ):
            self.ui.respond(line, lambda _: None)
        self.ui.mind.clear_context()

    def wire(self, question):
        with patch.object(
            self.model,
            "_connect",
            return_value=BytesIO(
                b'{"message":{"content":"Earlier idea."},"done":true,"done_reason":"stop"}\n'
            ),
        ) as send:
            self.ui.respond(
                question, lambda _: None, voice_language="es" if question.startswith("¿") else "en"
            )
        send.assert_called_once()
        return json.loads(send.call_args.args[0].data)

    def test_generic_explanations_and_exercise_skip_device_and_profile(self):
        for q in (
            "Why do cats purr?",
            "What are the benefits of exercise?",
            "¿Para qué sirve el ejercicio?",
            "Is the battery in a laptop rechargeable?",
            "Can a computer remember everything?",
            "Are you able to help me organize a trip?",
        ):
            with self.subTest(q=q):
                self.ui.mind.clear_context()
                text = self.wire(q)
                self.assertLessEqual(context_requirement(text), 2048)
                for data in (
                    "host_device",
                    "profile.db",
                    "Sage",
                    "Delta",
                    "purple",
                    "geometry",
                    "last_reported_location",
                    "calendar",
                ):
                    self.assertNotIn(data, str(text))
        self.assertIn("Delta", str(self.wire("What's unusual about my cat Delta?")))
        self.assertIn("host_device", str(self.wire("How much battery is left?")))

    def test_personal_goal_and_unknown_relationship_after_other_turn(self):
        self.ui.mind.remember_turn("Please help me study.", "What subject?")
        request = str(self.wire("How could I work towards my goals?"))
        self.assertIn("study geometry", request)
        self.assertNotIn("host_device", request)
        self.ui.mind.clear_context()
        self.ui.mind.remember_turn("My dog likes to dig.", "That's interesting.")
        query = self.wire("What is my dog's name?")
        self.assertIn("likes to dig", str(query))
        self.assertNotIn("Sage", str(query))
        self.assertNotIn("host_device", str(query))
        self.assertIn("Sage Y. Wells", self.ui.respond("Who am I?", lambda _: None)["text"])

    def test_local_turn_cannot_force_full_device_prompt(self):
        self.ui.mind.remember_turn("A previous question", "A verified local result", status="verified")
        wire = self.wire("Tell me a little joke about a rabbit.")
        self.assertLessEqual(context_requirement(wire), 2048)
        self.assertIn("verified local result", str(wire))
        self.assertNotIn("host_device", str(wire))
        self.assertEqual([m["role"] for m in wire["messages"]], ["system", "user"])

    def test_spanish_contraction_selects_only_named_person(self):
        self.ui.respond("/remember El color favorito de Omar es azul.", lambda _: None)
        with patch.object(self.model, "_connect", side_effect=AssertionError("unexpected request")):
            reply = self.ui.respond("¿Qué sabes del color favorito de Omar?", lambda _: None)["text"]
        self.assertIn("azul", reply)
        self.assertNotIn("purple", reply)
