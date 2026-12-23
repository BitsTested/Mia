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

    def test_question_after_new_fact_omits_only_prior_non_answer(self):
        for previous, refusal, followup in (
            ("How many rolls arrived?", "I don't know how many rolls arrived.",
             "The courier left nine rolls. How many pairs can we make?"),
            ("¿Cuántos libros llegaron?", "No sé cuántos libros llegaron.",
             "Llegaron doce libros nuevos. ¿Cuántas parejas puedo formar?"),
        ):
            self.ui.mind.clear_context()
            with patch.object(self.model, "_connect", return_value=BytesIO(
                    json.dumps({"message":{"content":refusal},"done":True,"done_reason":"stop"}).encode() + b"\n")):
                self.ui.respond(previous, lambda _: None, voice_language="es" if previous.startswith("¿") else "en")
            messages = str(self.wire(followup)["messages"])
            self.assertIn(previous, messages)
            self.assertIn(followup, messages)
            self.assertNotIn(refusal, messages)
            self.assertEqual(self.ui.mind.session_turns[-2]["mia"], refusal)

    def test_unknown_with_figures_or_requested_quote_stays_available(self):
        from mia_mind import _new_premise
        evidence = {"status":"unverified","mia":"I don't know the total, but there are 5 here."}
        self.assertFalse(_new_premise("There are more. How many?", [evidence]))
        evidence["mia"] = "I don't know the total."
        self.assertFalse(_new_premise("There are more. What did you say before?", [evidence]))
        evidence["status"] = "verified_rule"
        self.assertFalse(_new_premise("There are more. How many?", [evidence]))

    def test_public_switch_drops_prior_topic_and_keeps_reply_language(self):
        for q in ("Changing the subject, why do old buildings creak?",
                  "Cambiando de tema, ¿por qué flotan los barcos?"):
            self.ui.mind.clear_context()
            self.wire("How do I store macaroni?")
            messages = str(self.wire(q)["messages"])
            self.assertNotIn("macaroni", messages)
            self.assertIn(q, messages)

    def test_loan_and_ownership_are_distinct_without_a_second_anchor(self):
        from mia_context import _dialogue_records
        for q, owned, loan in (
            ("which case fits the rented guitar", "I have a classical guitar.", "I rented a red guitar."),
            ("que color tiene el coche prestado", "Tengo un coche gris.", "Me prestaron un coche verde."),
        ):
            owner, other = {"text": owned}, {"text": loan}
            self.assertEqual(_dialogue_records(q, [owner, other]), [other])
            self.assertEqual(_dialogue_records("recall " + q, [owner, other]), [owner, other])

    def test_full_name_after_extended_history_stays_local(self):
        for i in range(19):
            self.ui.mind.remember_turn(f"How long is route {i}?", "That depends on the starting point.")
        with patch.object(self.model, "_connect", side_effect=AssertionError("unexpected dispatch")):
            for query in (
                "Do you remember the full name I gave you?",
                "Mia, can you recall my full name?",
                "¿Recuerdas el nombre completo que te di?",
                "¿Me puedes repetir mi nombre completo?",
            ):
                with self.subTest(query=query):
                    self.assertIn("Sage Y. Wells", self.ui.respond(query, lambda _: None)["text"])
                    self.assertEqual(self.ui.mind.context_stats["route"], "direct_identity")
            self.ui.create_profile("Other synthetic player")
            self.assertNotIn("Sage", self.ui.respond("¿Recuerdas mi nombre completo?", lambda _: None)["text"])

    def test_no_implicit_named_third_party_or_command(self):
        for query in (
            "Do you remember the full name I gave you for the puppy?",
            "Do you remember the name I gave you?",
            "Do you remember your full name?",
            "¿Recuerdas el nombre completo que te di de mi hermana?",
            "Don't repeat the full name I gave you.",
            'Translate "Do you remember the full name I gave you?"',
        ):
            with self.subTest(query=query):
                self.assertIsNone(self.ui.mind._identity_recall(query))
