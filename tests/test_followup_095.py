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

    def test_impersonal_question_with_generic_you_does_not_follow_into_an_activity(self):
        self.ui.mind.remember_turn("Why does a thick coat keep you warmer than a shirt?", "Insulation.")
        self.ui.mind.remember_turn("What if both are soaked?", "Moisture matters.")
        self.ui.mind.remember_turn("¿De qué color son mis zapatos?", "No lo sé.")
        wire = self.wire("Necesito una actividad para dos. Tengo papel y lápices.", "es")
        self.assertNotIn("coat", str(wire))
        self.assertNotIn("zapatos", str(wire))
        self.ui.mind.clear_context()
        self.ui.mind.remember_turn("Why does a strong scent make me dizzy?", "Avoid it.")
        self.assertIn("dizzy", str(self.wire("I need an indoor game. I have paper and pens.")))

    def test_correcting_comparison_keeps_the_current_question_separate(self):
        q = "Why do dark surfaces heat up faster than pale ones?"
        self.ui.mind.remember_turn(q, "Earlier speculation.")
        followup = "What if both stay in the shade?"
        sent = self.wire(followup)["messages"]
        self.assertEqual(sent[-1], {"role": "user", "content": followup})
        self.assertNotIn(q, sent[0]["content"])
        self.assertIn(q, sent[-2]["content"])
        self.assertNotEqual(q, sent[-2]["content"])
        self.assertEqual(self.ui.mind.session_turns[0]["user"], q)
        self.assertNotIn("Earlier speculation", str(sent))

    def test_closed_list_keeps_the_goal_and_identifies_withdrawn_materials(self):
        opener = "Necesito un juego para dos. Tengo botones y semillas."
        self.ui.mind.remember_turn(opener, "Prueba un collage.")
        change = "En realidad solo tengo los botones. ¿Qué hacemos?"
        request = self.wire(change, "es")
        self.assertIn(opener, str(request))
        self.assertIn("Disponible: botones. No disponible: semillas.", str(request))
        self.assertNotIn("collage", str(request))
        self.assertEqual(request["messages"][-1]["content"], change)
        self.assertEqual(self.ui.mind.session_turns[0]["user"], opener)
        follow = self.wire("What if neither of us can draw?")
        self.assertIn("Available: botones. Unavailable: semillas.", str(follow))
        self.assertIn(change, str(follow))
        self.assertNotIn("Unavailable", str(self.ui.mind.session_turns))

    def test_list_comparison_preserves_ambiguity_and_only_matches_whole_items(self):
        from mia_context import revised_inventory
        prior = "We need a game. I have a paper cup, a ball and a pen."
        self.assertEqual(revised_inventory(prior, "Actually I only have the ball and a pen."),
                         (["ball", "pen"], ["paper cup"]))
        for message in ("Actually I have the pen.", "I only have two minutes.",
                        "Correction: I only have paper.", "Actually I only have the other option.",
                        "En realidad solo tengo un bolígrafo.", "What if both are unavailable?",
                        "Actually I only have the pen if it works.", "I have a pen and your spare ink."):
            self.assertIsNone(revised_inventory(prior, message), message)

    def test_new_advice_can_use_operator_constraints_but_not_old_generated_suggestions(self):
        self.ui.mind.remember_turn("I cannot use stairs.", "Try the mountain trail.")
        req = self.wire("Do you have any tips for indoor gardening?")
        self.assertIn("cannot use stairs", str(req))
        self.assertNotIn("mountain trail", str(req))
        self.assertIn("mountain trail", str(self.ui.mind.session_turns))
        self.ui.mind.clear_context()
        self.ui.mind.remember_turn("I want a cheap game.", "Try checkers.")
        self.assertIn("checkers", str(self.wire("Do you have any tips for that game?")))

    def test_short_social_questions_with_day_words_stay_neural_and_skip_profile_reads(self):
        for question, lang in (("Hola, ¿cómo te sientes hoy?", "es"),
                               ("¿Cómo andas hoy, MIA?", "es"),
                               ("Epa MIA, ¿cómo estás hoy?", "es"),
                               ("How are you doing today?", "en"),
                               ("Hi Mia, how are you feeling today?", "en"),
                               ("Hey, how's your day going today?", "en")):
            with self.subTest(question=question), patch.object(
                    self.ui.mind, "retrieve", side_effect=AssertionError("unexpected profile read")):
                payload = self.wire(question, lang)
                self.assertEqual(self.model.last_metrics["route_reason"], "social_check_in")
                self.assertEqual(payload["messages"][-1]["content"], question)
                self.assertEqual(len(payload["messages"]), 2)
                self.assertNotIn("Rory", str(payload))
                self.assertNotIn("host_device", str(payload))

    def test_day_word_cannot_hide_a_second_task_or_change_the_query_subject(self):
        from mia_context import everyday_check_in
        for question in ("How do you feel about my plan today?", "How are you doing on battery today?",
                         "How am I feeling today?", "Hi, how are you today? What did I tell you?",
                         "Hola, ¿cómo te sientes hoy y qué fecha es?", "¿Cómo me siento hoy?",
                         "¿Cómo estás hoy de memoria?", "¿Qué tal el clima hoy?", "¿Qué día es hoy?"):
            self.assertIsNone(everyday_check_in(question), question)

    def test_disjoint_advice_keeps_older_and_recent_user_evidence_in_their_own_role(self):
        self.ui.mind.remember_turn("Can you suggest a game for two while we wait? I have a coin and a scarf.",
                                   "My earlier guess is irrelevant.")
        self.ui.mind.remember_turn("Actually I only have the coin. How can we play?", "Try guessing.")
        self.ui.mind.remember_turn("¿Y si ninguno de los dos puede hablar?", "Use a signal.")
        self.ui.mind.remember_turn("¿De qué color es la bicicleta de mi prima?", "Try a coin purse.")
        q = "Do you have any advice on how to store fresh herbs?"
        sent = self.wire(q)["messages"]
        self.assertEqual(sent[-1], {"role": "user", "content": q})
        self.assertTrue(all(t["role"] == "user" for t in sent[1:]))
        self.assertIn("a coin and a scarf", str(sent[1:-1]))
        self.assertIn("only have the coin", str(sent[1:-1]))
        self.assertNotIn("scarf", sent[0]["content"])
        self.assertNotIn("coin purse", str(sent))
        self.assertNotIn("earlier guess", str(sent))

    def test_subject_change_does_not_promote_prior_messages_to_instructions(self):
        self.ui.mind.remember_turn("I have a red toolbox.", "I think you have a blue bag.")
        q = "What color is my cousin's backpack?"
        sent = self.wire(q)["messages"]
        self.assertEqual(sent[-1], {"role": "user", "content": q})
        self.assertIn("red toolbox", str(sent[1:-1]))
        self.assertNotIn("red toolbox", sent[0]["content"])
        self.assertNotIn("blue bag", str(sent))

    def test_flotation_uses_submerged_volume_and_aggregate_density_only_in_domain(self):
        from mia_output_contract import physics_reference
        for question in ("¿Por qué flotan los barcos de acero?", "Why does a cork float in water?",
                         "Explain buoyancy on a loaded raft.", "¿Cómo flota una lancha?"):
            principle = physics_reference(question)
            self.assertIn("weight equals", principle)
            self.assertIn("submerged volume", principle)
            self.assertIn("average density", principle)
        for question in ("Why is floating point math inexact?", "Why are the boats red?",
                         "Why does this float in the air?", "How do I float an idea?",
                         "Explain why an ice cube floats in JSON."):
            self.assertEqual(physics_reference(question), "", question)
