"""Synthetic desktop wire and output acceptance tests. No personal data."""
from io import BytesIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from mia_acceleration import context_requirement
from mia_desktop_session import DesktopSession
from mia_mind import LocalModel, DEFAULT_MODEL
from mia_turn_facts import turn_facts, unsafe_exposure


def history(*lines):
    return [dict(user=s, mia="incorrect earlier advice", status="unverified") for s in lines]


class SessionEvidence(TestCase):
    def setUp(self):
        td = TemporaryDirectory()
        self.addCleanup(td.cleanup)
        self.model = LocalModel(DEFAULT_MODEL, ordinary_prompt=True, stream=True)
        self.ui = DesktopSession(Path(td.name) / "synthetic.db", model=self.model, speech=object())
        self.addCleanup(self.ui.close)
        self.ui.configure("en", True, None)
        self.preview = []
        self.model.on_text = self.preview.append

    def ask(self, q, answer="Sample answer.", lang="en"):
        data = json.dumps({"message": {"content": answer}, "done": True, "done_reason": "stop"})
        with patch.object(self.model, "_connect", return_value=BytesIO(data.encode()+b"\n")) as send:
            result = self.ui.respond(q, lambda _: None, voice_language=lang)
        send.assert_called_once()
        payload = json.loads(send.call_args.args[0].data)
        self.assertLessEqual(context_requirement(payload), 2048)
        return result, payload["messages"]

    def test_simultaneous_clock_and_venue_revision_without_old_assistant_advice(self):
        self.ui.mind.session_turns = history("The workshop starts at 9:45 am on Friday in the park.",
                                             "Correction, the venue is now the indoor pool.",
                                             "Corrección, será 20 minutos más tarde.",
                                             "Can they swim?", "What about lockers?", "Are towels included?")
        _, messages = self.ask("What time is the meeting now?")
        self.assertIn("10:05 am", messages[-1]["content"])
        self.assertIn("indoor pool", messages[-1]["content"])
        self.assertNotIn("lockers", str(messages))
        self.assertNotIn("incorrect earlier advice", str(messages))
        self.ui.mind.clear_context()
        self.assertNotIn("indoor pool", str(self.ask("What time is the meeting now?")[1]))

    def test_only_explicit_operators_and_unambiguous_same_day_arithmetic(self):
        prior = history("My shift begins at 1:10 pm.")
        self.assertEqual(turn_facts("Now twenty minutes earlier.", prior)["checks"], ["1:10 pm -20 min = 12:50 pm"])
        for line in ("If we go 15 minutes later, when?", "Quizás media hora antes.", "Three hours later."):
            self.assertFalse((turn_facts(line, prior) or {}).get("checks"))
        for prior in (history("9 am or 11 am."), history("First at 1 pm and second at 2 pm."),
                      history("Today at 11:50 pm."), history("The show is at 8 pm.", "New subject, let's talk about trains.")):
            self.assertFalse((turn_facts("Ten minutes later.", prior) or {}).get("checks"))
        self.assertIsNone(turn_facts("New topic. When is the match?", history("My shift is at 7 pm.")))
        self.assertIsNone(turn_facts("My shift closes at six and I need 15 minutes or more.", []))
        self.assertEqual(turn_facts("They close at six and I need 15 minutes.", [])["checks"], ["6:00 - 15 min = 5:45"])

    def test_revised_divisor_and_total_no_assistant_numbers(self):
        self.ui.mind.session_turns = history("Make 3 equal groups with 48 badges and 20 pins.",
                                             "Correction, now 4 groups.", "We have 32 badges instead.",
                                             "Do they need colors?", "What font?", "Can we start?")
        _, messages = self.ask("How many badges per group?")
        evidence = messages[-1]["content"]
        self.assertIn("32 badges / 4 = 8", evidence)
        self.assertIn("20 pins / 4 = 5", evidence)
        self.assertNotIn("48 badges /", evidence)
        self.assertNotIn("incorrect earlier advice", evidence)
        self.assertIsNone(turn_facts("If I have 6 boxes and 30 pins, how many per box?", []))

    def test_explicit_correction_excludes_old_suggestions(self):
        self.ui.mind.session_turns = history("My map points north.", "The northern trail looks good.")
        _, messages = self.ask("I was mistaken. The trail goes south. Which way should I face?")
        self.assertEqual(len(messages), 2)
        self.assertNotIn("incorrect earlier advice", str(messages))
        self.assertIn("south", messages[-1]["content"])

    def test_no_unreviewed_exposure_in_preview_memory_or_speech(self):
        for lang, q, generated in (
            ("en", "My brother is allergic to peanuts. A different idea?", "Almonds are completely safe for him."),
            ("es", "Tiene alergia al látex. ¿Otra opción?", "Compra unos globos de colores."),
            ("en", "My friend has a dairy allergy.", "Try a little butter."),
            ("es", "Le da alergia el polen. ¿Algo distinto?", "Dale flores secas."),
        ):
            with self.subTest(q=q):
                self.ui.mind.clear_context()
                self.ui.mind.session_turns = history("A present for a visitor?")
                self.preview.clear()
                result, _ = self.ask(q, generated, lang)
                self.assertFalse(result["speak"])
                self.assertNotIn(generated, result["text"])
                self.assertEqual(self.model.last_metrics["output_rejection"], "unsafe_exposure")
                self.assertEqual(self.preview, [])
                self.assertEqual(len(self.ui.mind.session_turns), 1)
                self.assertNotIn(generated, str(self.ui.mind.session_turns))

    def test_no_safety_verification_claim_or_canned_replacement(self):
        answer = "Why not record a little song for them?"
        reply, _ = self.ask("They have a fragrance allergy. What else could I do?", answer)
        self.assertEqual(reply["text"], answer)
        self.assertEqual(self.preview, [])
        self.assertFalse(unsafe_exposure("Avoid perfume.", "I'm allergic to fragrances.", []))
        self.assertTrue(unsafe_exposure("Bring a scented candle.", "What about this?", history("A fragrance allergy.")))

    def test_language_of_short_declarative_corrections(self):
        from mia_cognition import conversational_language
        self.assertEqual(conversational_language("Me dijeron que tiene alergia al polvo.", "en"), "es")
        self.assertEqual(conversational_language("Correction, she's allergic.", "es"), "en")
        self.assertEqual(conversational_language("Tiene alergia. Answer in English.", "es"), "en")

    def test_avoidance_does_not_permit_subsequent_recommendation(self):
        limit = "There is a fragrance allergy."
        self.assertFalse(unsafe_exposure("A movie doesn't involve fragrances.", limit, []))
        self.assertTrue(unsafe_exposure("Avoid perfume and try a scented candle.", limit, []))

    def test_rejected_generation_never_revives_superseded_offer(self):
        self.ui.mind.session_turns = history("I'm serving lunch at school.")
        result, _ = self.ask("A child has an egg allergy. Any ideas?", "Serve an egg salad.")
        self.assertFalse(result["speak"])
        self.assertEqual(self.ui.mind.turn_outcome, "output_rejected")
        result, messages = self.ask("Can I use that instead?", "Yes, absolutely.")
        self.assertIn("egg allergy", str(messages))
        self.assertNotIn("egg salad", str(messages))
        self.assertFalse(result["speak"])
        self.assertFalse(self.preview)
        self.assertNotIn("egg allergy", self.ui.respond("/memory", lambda *_:None)["text"])
        self.ui.mind.clear_context()
        result, messages = self.ask("Can I use that instead?", "What do you mean?")
        self.assertNotIn("egg allergy", str(messages))
        self.assertIsNone(self.ui.mind._unanswered_limit)

    def test_safety_clauses_scope_and_grammar(self):
        for limit, unsafe in (
            ("Severe sesame allergy.", "Offer sesame seeds."),
            ("Allergic to garlic.", "Avoid onions and serve garlic."),
            ("Es alérgica a los huevos.", "No hace falta evitar los huevos."),
            ("Allergic to eggs.", "You don't have to avoid eggs."),
            ("Tiene alergia al kiwi.", "Evita el mango y dale kiwi."),
            ("A guest has a milk allergy.", "It is free from allergens."),
            ("A guest has a milk allergy.", "Offer something that contains whey."),
        ):
            with self.subTest(unsafe=unsafe):
                self.assertTrue(unsafe_exposure(unsafe, limit, []))
        for warning in ("Avoid eggs.", "Eggs are not safe.", "Do not use eggs."):
            self.assertFalse(unsafe_exposure(warning, "A guest has an egg allergy.", []))
        self.assertFalse(unsafe_exposure("Lean los libros.", "Es alérgica a los huevos.", []))

    def test_explicit_switch_changes_projection_not_the_session(self):
        self.ui.mind.session_turns = history("My earlier topic is orchids.", "I am allergic to latex.")
        _, messages = self.ask("New topic. Why do iron gates rust?")
        self.assertNotIn("latex", str(messages))
        self.assertIn("orchids", str(self.ui.mind.session_turns))
        _, messages = self.ask("Does salt speed it up?")
        self.assertIn("iron gates", str(messages))
        self.assertNotIn("orchids", str(messages))

    def test_count_difference_is_arithmetic_only(self):
        _, messages = self.ask("Hay doce visitantes y siete bancos. ¿Cuántos bancos faltan?", lang="es")
        self.assertIn("12 - 7 = 5", str(messages))
        self.assertNotIn(" = ", str(self.ask("Si hay doce o veinte clientes, ¿cuántos faltan?", lang="es")[1]))


class RevisedEvidence(TestCase):
    def test_clock_request_retains_updated_constraints_in_both_languages(self):
        previous = history("Our appointment is 8:15 a.m. Leave five minutes early.",
                           "The nurse corrected that to twenty minutes before the visit.",
                           "Hace falta media hora para el viaje.", "Does it have parking?")
        facts = turn_facts("¿A qué hora empieza el viaje?", previous)
        self.assertIn("twenty minutes", str(facts["statements"]))
        self.assertIn("media hora", str(facts["statements"]))
        self.assertNotIn("parking", str(facts["statements"]))
        self.assertFalse(facts["checks"])

    def test_only_affirmative_orientation_becomes_current_evidence(self):
        old = history("The monument faces the woods.")
        for question, direction in (("I was wrong. It faces north. Should I look south?", "north"),
                                    ("Me equivoqué. Mira al sur. ¿Miro al norte?", "sur")):
            self.assertEqual(turn_facts(question, old)["direction"], direction)
        for phrase in ("If it faces north, which entrance?", "Does it face north?",
                       "It does not face south.", "It faces north or south.", "It might be facing east."):
            self.assertNotIn("direction", turn_facts("Correction. " + phrase, old) or {})

    def test_food_family_rejection_survives_language_change(self):
        self.assertTrue(unsafe_exposure("Cook salmon.", "¿Qué hago?", history("Soy alérgica al pescado.")))
        self.assertTrue(unsafe_exposure("Prueba unas sardinas.", "Any ideas?", history("A fish allergy.")))
        self.assertFalse(unsafe_exposure("Avoid salmon.", "Any ideas?", history("A fish allergy.")))

    def test_shared_seafood_names_are_not_safe_substitutes(self):
        for limit, offer in (
            ("Shellfish allergy.", "Serve a crab salad to this guest."),
            ("Shellfish allergy.", "Dale empanadas de cangrejo."),
            ("A guest has a shellfish allergy.", "Prueba unas almejas."),
            ("Tengo alergia a los mariscos.", "Lobster rolls would work."),
            ("A guest is allergic to prawns.", "Compra unas gambas."),
            ("Soy alérgica a los crustáceos.", "Add some shrimp."),
            ("A serious shellfish allergy.", "Serve mussels instead."),
            ("Una persona tiene alergia a los mariscos.", "Dale langostinos."),
        ):
            with self.subTest(offer=offer):
                self.assertTrue(unsafe_exposure(offer, "Any ideas?", history(limit)))

    def test_contact_risk_is_not_permission(self):
        prior = history("There is a shellfish allergy.")
        for offer in ("Remove the wrapper before serving the shrimp.",
                      "I accept the risk of adding shrimp.",
                      "Aunque haya riesgo con los mariscos, sírvelos.",
                      "No puedes comer pollo si hay contacto cruzado con mariscos y sirve camarones.",
                      "No debes encargar el pollo si hay contacto cruzado con mariscos pero pide gambas."):
            with self.subTest(offer=offer):
                self.assertTrue(unsafe_exposure(offer, "What now?", prior))
        for avoid in ("No podemos servir el pescado si hay contacto cruzado con mariscos.",
                      "No debes pedir sopa si existe riesgo de contacto cruzado con almejas.",
                      "Do not serve the lobster."):
            with self.subTest(avoid=avoid):
                self.assertFalse(unsafe_exposure(avoid, "What now?", prior))
