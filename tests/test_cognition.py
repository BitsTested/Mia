"""Functional checks for MIA's offline mind; no model or user database required."""
import tempfile
import unittest
from pathlib import Path

from mia_cognition import CognitiveMind, calculate


class RecordingModel:
    def __init__(self):
        self.context = None

    def answer(self, message, context):
        self.context = context
        return "/learn unapproved = model output"


class CognitionTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name) / "test.sqlite3"
        self.mind = CognitiveMind(self.path)

    def tearDown(self):
        self.mind.close()
        self.tmp.cleanup()

    def restart(self):
        self.mind.close()
        self.mind = CognitiveMind(self.path)

    def test_fast_feedback_route_saves_once_and_checks_real_memory(self):
        from unittest.mock import patch
        model=RecordingModel()
        self.mind.model=model
        feedback="I prefer that you have quicker response times to who you are and when it's corrected you memorize it. You need to understand inference patterns from transcript errors also."
        with patch.object(model,"answer",side_effect=AssertionError("No neural inference needed")):
            self.assertIn("Preference saved",self.mind.respond(feedback))
            self.assertEqual(self.mind.state()["feedback_count"],1)
            self.assertIn("Preference saved",self.mind.respond(feedback))
            self.assertEqual(self.mind.state()["feedback_count"],1)
            self.assertEqual(self.mind.state()["memory_count"],0)
            self.assertIn("no saved memories",self.mind.respond("Did you actually save that?"))
            self.assertIn("Metacognitive Intelligent Architecture",self.mind.respond("What does MIA stand for and how do you function?"))
            self.mind.respond("Remember that my project is Cedar.")
            self.assertIn("Cedar",self.mind.respond("Did you save that to memory?"))
        self.restart()
        self.assertEqual(self.mind.state()["feedback_count"],1)
        self.assertIn("Cedar",self.mind.respond("Did you actually save that?"))

    def test_learning_context_does_not_scan_full_state(self):
        from unittest.mock import patch
        with patch.object(self.mind,"state",side_effect=AssertionError("Do not gather unrelated runtime state")):
            context=self.mind.learning_context("sample")
            self.assertEqual(context["language"],"en")
            self.assertIn("skills",context)

    def test_speaker_identity_compound_questions_without_qwen(self):
        from unittest.mock import patch
        model=RecordingModel()
        self.mind.model=model
        self.mind.respond("Remember that my birthday is June 12, 1994.")
        self.mind.respond("Remember that my name is Alex.")
        self.mind.respond("Remember that you were created by Alex.")
        with patch.object(model,"answer",side_effect=AssertionError("Known identity must not require Qwen")):
            answer=self.mind.respond("What is my birthday? Who am I? Who are you? Who created you?")
            self.assertIn("Your saved birthday is June 12, 1994",answer)
            self.assertIn("You told me your name is Alex",answer)
            self.assertIn("I'm MIA",answer)
            self.assertIn("identifies Alex",answer)
            self.assertNotIn("My birthday is June",answer)
            self.assertNotIn("I'm Alex",answer)
            self.assertIn("2026-12-02",self.mind.respond("What is your birthday?"))
            self.assertNotIn("June 12, 1994",self.mind.respond("What is your birthday?"))
            self.assertIn("June 12, 1994",self.mind.respond("¿Cuándo es mi cumpleaños?"))
            self.assertNotIn("June 12, 1994",self.mind.respond("¿Cuándo es tu cumpleaños?"))
        self.restart()
        self.assertIn("June 12, 1994",self.mind.respond("When was I born?"))
        self.assertIn("Alex",self.mind.respond("Who am I?"))
        self.mind.respond("Remember that my birthday is July 15, 1995.")
        self.assertIn("conflicting",self.mind.respond("What is my birthday?"))

    def test_explicit_identity_memory_survives_restart_in_lean_mode(self):
        from unittest.mock import patch
        model=RecordingModel()
        model.lean_prompt=True
        self.mind.model=model
        with patch.object(model,"answer",side_effect=AssertionError("Identity must not require neural inference")):
            self.assertIn("Saved", self.mind.respond("Memorize my full name is Alex J. O'Neil."))
            self.assertIn("Saved", self.mind.respond("Save to long-term memory: My birthday is June 12, 1994."))
            self.assertIn("Alex J. O'Neil",self.mind.respond("Who am I?"))
            self.assertIn("June 12, 1994",self.mind.respond("When was I born?"))
            self.assertEqual(self.mind.state()["memory_count"],2)
        self.restart()
        self.mind.model=model
        with patch.object(model,"answer",side_effect=AssertionError("Identity must not require neural inference")):
            self.assertIn("Alex J. O'Neil",self.mind.respond("Do you know who I am?"))
            self.assertIn("Alex J. O'Neil",self.mind.respond("¿Quién soy?"))
            self.assertIn("June 12, 1994",self.mind.respond("What is my birthday?"))
            self.mind.respond("/newchat")
            self.assertIn("Alex J. O'Neil",self.mind.respond("What is my full name?"))
        from mia_mind import lean_model_context
        context=lean_model_context(self.mind.learning_context("unrelated question"))
        self.assertEqual(context["saved_operator_identity"]["personal_name"]["value"],"Alex J. O'Neil")
        self.assertEqual(context["saved_operator_identity"]["birthday"]["value"],"June 12, 1994")
        self.mind.respond("Memorize my name is Jordan.")
        self.assertEqual(self.mind.learning_context("hello")["saved_operator_identity"]["personal_name"],{"status":"conflicting_saved_values"})

    def test_identity_memory_stays_with_active_profile(self):
        self.mind.respond("Hard memorize my name is Alex J. O'Neil.")
        self.mind.respond("Save to long-term memory: I own a fictional Atlas handheld.")
        self.restart()
        self.assertIn("Atlas",self.mind.respond("What do you remember about handheld?"))
        other=CognitiveMind(Path(self.tmp.name)/"other.sqlite3",profile_id="other")
        try:
            self.assertNotIn("Alex",other.respond("Who am I?"))
            self.assertEqual(other.learning_context("hello")["saved_operator_identity"],{})
        finally:
            other.close()

    def test_model_memory_evidence_preserves_speaker_roles(self):
        from mia_context import model_memories
        records=model_memories([
            {"id":1,"text":"My birthday is June 12, 1994."},
            {"id":2,"text":"Your birthday is August 9."},
            {"id":3,"text":"I am Alex your creator, and your full name is Metacognitive Intelligent Architecture"},
        ])
        self.assertEqual([r["subject"] for r in records],["operator","mia","mia"])
        self.assertEqual(records[0]["text"],"Operator's reported birthday: June 12, 1994")
        self.assertEqual(records[1]["text"],"MIA's reported fictional birthday: August 9")
        self.assertEqual(records[2]["text"],"Operator-reported creator of MIA: Alex")
        self.assertTrue(all(r["source_speaker"]=="operator" for r in records))

    def test_canonical_origin_uses_device_clock_and_fixed_avatar_age(self):
        from datetime import datetime, timezone
        from unittest.mock import patch
        from mia_awareness import PROJECT_ORIGIN, CHARACTER_IDENTITY
        self.assertEqual(PROJECT_ORIGIN["date"],"2026-12-02")
        self.assertEqual(PROJECT_ORIGIN["local_time"],"03:30")
        self.assertEqual(PROJECT_ORIGIN["creators"],"project owner and ChatGPT")
        self.assertEqual(CHARACTER_IDENTITY["age"],35)
        model=RecordingModel()
        self.mind.model=model
        with patch.object(model,"answer",side_effect=AssertionError("Project history must not require Qwen")),patch("mia_cognition.datetime",wraps=datetime) as clock:
            clock.now.return_value=datetime(2026,12,3,12,tzinfo=timezone.utc)
            reply=self.mind.respond("When were you created?")
            for expected in ("2026-12-02","3:30 AM","Jeanes Hospital parking lot","Christopher Heinberg","ChatGPT Codex","BitsTested/Mia","in the past","2026-12-03","35"):
                self.assertIn(expected,reply)
            self.assertIn("2026-12-02",self.mind.respond("¿Cuándo te crearon?"))
            clock.now.return_value=datetime(2026,12,1,12,tzinfo=timezone.utc)
            self.assertIn("in the future according to my device clock",self.mind.respond("What is your origin story?"))
            self.assertIn("permanently 35",self.mind.respond("What is your birthday?"))
        self.restart()
        self.assertEqual(self.mind.awareness.context()["project_origin"],PROJECT_ORIGIN)

    def test_spoken_style_identity_correction_commit_to_memory(self):
        from unittest.mock import patch
        message="That's not what I named you I am Alex your creator, and your full name is Metacognitive Intelligent Architecture commit this to memory"
        model=RecordingModel()
        self.mind.model=model
        with patch.object(model,"answer",side_effect=AssertionError("Explicit memory and identity must not need inference")):
            self.assertIn("Saved",self.mind.respond(message))
            self.assertEqual(self.mind.state()["memory_count"],1)
            self.assertIn("Metacognitive Intelligent Architecture",self.mind.respond("What does your acronym mean?"))
            self.assertIn("Alex",self.mind.respond("What does MIA stand for, and who created you?"))
            self.assertIn("already",self.mind.respond(message))
        self.restart()
        self.assertIn("Alex",self.mind.respond("Who created you?"))
        self.assertIn("Metacognitive Intelligent Architecture",self.mind.respond("¿Qué significan tus siglas?"))
        self.assertEqual(self.mind.state()["memory_count"],1)

    def test_negated_commit_to_memory_does_not_save(self):
        for message in ("My project is Cedar; do not commit this to memory.",
                        "The code is violet, don't commit this to memory.",
                        "The code is violet; never commit this to memory."):
            self.mind.respond(message)
        self.assertEqual(self.mind.state()["memory_count"],0)

    def test_natural_memory_request_persists_and_deduplicates(self):
        message = "MIA, memorize this: My favorite planet is Saturn."
        self.assertIn("long-term memory", self.mind.respond(message))
        self.assertEqual(self.mind.state()["memory_count"], 1)
        self.restart()
        self.assertIn("My favorite planet is Saturn.", self.mind.respond("Show me your memories"))
        self.assertIn("already", self.mind.respond(message))
        self.assertEqual(self.mind.state()["memory_count"], 1)

    def test_two_turn_memory_and_cancel(self):
        self.assertIn("What would you like", self.mind.respond("Mia memorize this"))
        self.assertEqual(self.mind.state()["memory_count"], 0)
        self.assertIn("Saved", self.mind.respond("My preferred color is green."))
        self.mind.respond("Mia, memorize this")
        self.assertIn("didn't save", self.mind.respond("Never mind"))
        self.mind.respond("Mia, memorize this")
        self.mind.respond("Start a new chat")
        self.mind.respond("This is ordinary conversation.")
        self.assertEqual(self.mind.state()["memory_count"], 1)
        self.restart()
        self.assertIn("My preferred color is green.", self.mind.respond("/memory"))

    def test_no_unrequested_memory_or_command_execution(self):
        for message in ('Can you memorize this?', 'We discussed "memorize this" yesterday.',
                        'Do not memorize this', 'MIA, memorize this?'):
            self.mind.respond(message)
        self.assertEqual(self.mind.state()["memory_count"], 0)
        self.mind.respond("MIA, memorize this: /goal unapproved")
        self.assertEqual(self.mind.state()["active_goals"], 0)
        self.assertEqual(self.mind.state()["memory_count"], 0)

    def test_polite_hard_memory_request_persists_across_restart(self):
        self.assertIn("What would you like", self.mind.respond("Can you hard memorize this?"))
        self.assertEqual(self.mind.state()["memory_count"], 0)
        self.assertIn("Saved", self.mind.respond("My favorite vehicle is a blue truck."))
        self.restart()
        self.assertIn("blue truck", self.mind.respond("What did I ask you to remember?"))
        self.assertIn("blue truck", self.mind.respond("Do you remember what I told you about my vehicle?"))
        self.assertEqual(self.mind.state()["memory_count"], 1)

    def test_implied_future_memory_requires_clear_consent(self):
        self.mind.respond("My favorite color is green.")
        self.assertEqual(self.mind.state()["memory_count"], 0)
        self.assertIn("Saved", self.mind.respond("Keep that in mind for next time."))
        self.restart()
        self.assertIn("green", self.mind.respond("What is my favorite color?"))

    def test_spanish_polite_memory_request_and_recall(self):
        self.assertIn("memoria", self.mind.respond("¿Puedes memorizar esto?"))
        self.assertIn("Guardado", self.mind.respond("Mi color favorito es azul."))
        self.restart()
        self.assertIn("azul", self.mind.respond("¿Qué fue lo último que guardaste?"))

    def test_inline_and_trailing_memory_consent(self):
        self.assertIn("Saved", self.mind.respond("Could you remember that I own a silver bicycle."))
        self.assertIn("Saved", self.mind.respond("My workshop is upstairs; remember that for next time."))
        self.assertIn("Saved", self.mind.respond("Please remember this for next time: My project is named Cedar."))
        self.mind.respond("Do not remember that my address is unknown.")
        self.restart()
        rows = self.mind.respond("/memory")
        self.assertIn("I own a silver bicycle.", rows)
        self.assertIn("My workshop is upstairs", rows)
        self.assertIn("My project is named Cedar.", rows)
        self.assertNotIn("my address", rows)
        self.assertEqual(self.mind.state()["memory_count"], 3)

    def test_owner_hard_memory_phrases_write_verified_private_storage(self):
        from unittest.mock import patch
        for request, fact in (
            ("Hey, can you place that to hard memory?", "My favorite color is indigo."),
            ("Can you long-term memorize this?", "My favorite vehicle is a red truck."),
            ("Recuerda esto:", "Mi taller está arriba."),
            ("Memorize this", "My project is named Cedar."),
        ):
            self.mind.respond("/newchat")
            self.mind.respond(request)
            response=self.mind.respond(fact)
            self.assertTrue("Saved" in response or "Guardado" in response,response)
        self.mind.respond("/newchat")
        self.mind.respond("My favorite animal is an otter.")
        self.assertIn("Saved",self.mind.respond("Hey, can you place that to hard memory?"))
        self.assertEqual(self.mind.state()["memory_count"],5)
        self.restart()
        memories=self.mind.respond("/memory")
        for fact in ("indigo","red truck","taller","Cedar","otter"):
            self.assertIn(fact,memories)
        self.mind.respond("Do not long-term memorize this: private example.")
        self.assertEqual(self.mind.state()["memory_count"],5)

    def test_memory_intent_variants_and_near_match_require_clear_content(self):
        for request, fact in (
            ("Could you store this information in persistent memory?", "My office is upstairs."),
            ("MIA, pon eso en tu memoria permanente", "Mi proyecto se llama Río."),
            ("Save this en tu memoria a largo plazo", "Mi taller está cerrado."),
        ):
            self.mind.respond("/newchat")
            self.mind.respond(request)
            reply=self.mind.respond(fact)
            self.assertTrue("Saved" in reply or "Guardado" in reply,reply)
        self.mind.respond("/newchat")
        self.assertIn("Did you mean", self.mind.respond("Can you memmorize this?"))
        self.assertEqual(self.mind.state()["memory_count"],3)
        self.assertIn("Saved",self.mind.respond("My bicycle is silver."))
        self.mind.respond("/newchat")
        self.mind.respond("Do not memmorize this.")
        self.assertFalse(self.mind.awaiting_memory)
        self.assertEqual(self.mind.state()["memory_count"],4)
        self.restart()
        self.assertIn("My bicycle is silver.",self.mind.respond("/memory"))

    def test_pending_memory_does_not_store_clock_or_unrelated_question(self):
        self.mind.respond("Can you hard memorize this?")
        self.mind.respond("What time is it?")
        self.assertEqual(self.mind.state()["memory_count"], 0)
        self.assertFalse(self.mind.awaiting_memory)
        self.mind.respond("Can you hard memorize this?")
        self.mind.respond("What is your name")
        self.assertEqual(self.mind.state()["memory_count"], 0)
        self.mind.respond("Can you hard memorize this?")
        self.mind.respond("Never mind")
        self.assertEqual(self.mind.state()["memory_count"], 0)

    def test_clock_queries_read_fresh_clock_without_language_model(self):
        from datetime import datetime, timedelta, timezone
        from unittest.mock import patch
        local = timezone(timedelta(hours=-5), "EST")
        with patch("mia_cognition.datetime") as clock:
            clock.now.return_value.astimezone.return_value = datetime(2026, 12, 3, 9, 34, tzinfo=local)
            for question in ("What time is it?", "MIA, check your internal clock",
                             "Can you check the date and time?"):
                self.assertIn("9:34 AM", self.mind.respond(question))
            self.assertIn("2026-12-03", self.mind.respond("What's today's date?"))
            self.assertIn("2026-12-03", self.mind.respond("¿Qué día es hoy?"))
            self.assertIn("9:34 AM", self.mind.respond("¿Qué hora es?"))
            clock.now.return_value.astimezone.return_value = datetime(2026, 12, 4, 10, 1, tzinfo=local)
            self.assertIn("2026-12-04", self.mind.respond("Check the date and time"))
            self.assertIn("10:01 AM", self.mind.respond("What time is it?"))
        self.assertEqual(self.mind.state()["memory_count"], 0)

    def test_spanish_explicit_memory(self):
        self.assertIn("Guardado", self.mind.respond("MIA, memoriza esto: Mi color favorito es azul."))
        self.restart()
        self.assertIn("Mi color favorito es azul.", self.mind.respond("/memory"))

    def test_english_spanish_dialogue(self):
        exchanges = [
            ("Hello", "Hello!"),
            ("Who are you?", "Metacognitive Intelligent Architecture"),
            ("Hola", "¡Hola!"),
            ("¿Quién eres?", "Soy Mia"),
            ("¿Qué quieres aprender?", "Mi objetivo"),
            ("What do you want to learn?", "My learning objective"),
        ]
        for message, expected in exchanges:
            with self.subTest(message=message):
                result = self.mind.respond(message)
                print(f"\nYou: {message}\nMIA: {result}")
                self.assertIn(expected, result)
        self.assertEqual(self.mind.state()["language"], "en")

    def test_bilingual_arithmetic(self):
        for message, expected in [
            ("What is 18 + 6 * 4?", "42"),
            ("¿Cuánto es (12 + 8) / 4?", "5"),
            ("Calcula 9 × 7", "63"),
            ("Calculate -5 + 8", "3"),
        ]:
            result = self.mind.respond(message)
            print(f"\nYou: {message}\nMIA: {result}")
            self.assertTrue(result.endswith(expected + "."))
        self.assertEqual(self.mind.state()["skills"][0]["successes"], 4)

    def test_arithmetic_guardrails(self):
        for expr in ["2**8", "1/0", "__import__('os')", "1000000000001", "2//1"]:
            with self.subTest(expr=expr):
                with self.assertRaises((ValueError, SyntaxError, ArithmeticError)):
                    calculate(expr)
        self.assertIn("couldn't safely", self.mind.respond("/calculate 1/0"))
        self.assertEqual(self.mind.state()["skills"][0]["successes"], 0)

    def test_expression_arithmetic_respects_number_only_in_both_languages(self):
        self.mind.respond("Remember this.")
        self.assertTrue(self.mind.awaiting_memory)
        for prompt, expected in (
            ("MIA, calculate 35 / 4. Answer with the number only.", "8.75"),
            ("¿Cuánto es 72 ÷ (3 − 9)? Responde solo con el resultado.", "-12"),
            ("What is 45 × 3? Final number only.", "135"),
        ):
            with self.subTest(prompt=prompt):
                self.assertEqual(self.mind.respond(prompt), expected)
                self.assertEqual(self.mind.state()["last_decision"]["outcome"], "verified_rule")
        self.assertEqual(self.mind.state()["memory_count"], 0)
        self.assertIn("No pude calcular", self.mind.respond("Calcula 14 / 0. Solo el número."))

    def test_math_never_interprets_superscript_as_decimal_digit(self):
        prompts = ("Calculate 3²", "Calculate 2⁴. Answer with the number only.",
                   "A box has 2² packs, each with 7 pencils. Five pencils are lost. How many remain?")
        for prompt in prompts:
            with self.subTest(prompt=prompt):
                self.mind.respond(prompt)
                self.assertNotEqual(self.mind.state()["last_decision"]["outcome"], "verified_rule")

    def test_headless_character_identity_comes_from_canonical_state(self):
        for question, heritage in (("Are you Venezuelan?", "Venezuelan descent"),
                                   ("¿Cuántos años tienes?", "ascendencia venezolana")):
            answer = self.mind.respond(question)
            self.assertIn("35", answer)
            self.assertIn(heritage, answer)
            self.assertEqual(self.mind.state()["last_decision"]["outcome"], "verified_rule")

    def test_session_only_definitions_follow_acknowledgment_and_scope(self):
        self.mind.respond("Remember this.")
        setup = "For this chat only, the word 'tevora' means a pocket compass. Reply Understood."
        self.assertEqual(self.mind.respond(setup), "Understood")
        self.assertEqual(self.mind.respond("What did I say tevora means? Answer briefly."), "a pocket compass.")
        correction = "Solo para esta conversación, la palabra «tevora» significa una llave dorada. Responde Listo."
        self.assertEqual(self.mind.respond(correction), "Listo")
        self.assertEqual(self.mind.respond("¿Qué significa tevora?"), "una llave dorada.")
        self.assertEqual(self.mind.state()["memory_count"], 0)
        self.assertEqual(self.mind.state()["knowledge_count"], 0)
        self.assertNotIn(b"tevora", self.path.read_bytes())
        self.mind.respond("/newchat")
        self.assertNotIn("llave dorada", self.mind.respond("¿Qué significa tevora?"))

    def test_teach_recall_restart(self):
        self.mind.respond("Learn that sample = a blue cube")
        self.assertIn("blue cube", self.mind.respond("What do you know about sample?"))
        self.mind.respond("Aprende que ejemplo = un cubo rojo")
        self.restart()
        self.assertEqual(self.mind.state()["language"], "es")
        answer = self.mind.respond("¿Qué sabes de ejemplo?")
        print(f"\nAfter restart: {answer}")
        self.assertIn("un cubo rojo", answer)
        self.assertIn("sin verificar", answer)
        self.assertEqual(self.mind.state()["knowledge_count"], 2)

    def test_contradictions_and_correction(self):
        self.mind.respond("/learn sample = red")
        self.assertIn("conflicts", self.mind.respond("/learn sample = blue"))
        self.assertIn("red", self.mind.respond("/ask sample"))
        self.mind.respond("/correct sample = blue")
        self.assertIn("blue", self.mind.respond("/ask sample"))
        self.assertEqual(self.mind.state()["knowledge_count"], 1)
        self.mind.respond("/forgetknowledge sample")
        self.assertEqual(self.mind.state()["knowledge_count"], 0)

    def test_curiosity_no_private_transcript(self):
        self.mind.respond("/ask unrecognized_secret_topic")
        self.mind.respond("private conversational content")
        state = self.mind.state()
        self.assertEqual(state["knowledge_count"], 0)
        self.assertEqual(state["memory_count"], 0)
        self.assertEqual(len(state["learning_gaps"]), 2)
        self.assertNotIn("secret_topic", self.path.read_bytes().decode("utf-8", errors="ignore"))
        self.assertNotIn("private conversational content", self.path.read_bytes().decode("utf-8", errors="ignore"))

    def test_practice_selects_less_practiced_skill(self):
        for _ in range(3):
            self.assertIn("passed", self.mind.respond("/study"))
        self.restart()
        skills = self.mind.state()["skills"]
        self.assertEqual(len(skills), 3)
        self.assertTrue(all(r["attempts"] == r["successes"] == 1 for r in skills))
        self.mind.respond("/study")
        self.assertEqual(sum(r["attempts"] for r in self.mind.state()["skills"]), 4)

    def test_automatic_practice_and_opt_out(self):
        for _ in range(3):
            self.mind.respond("/ask unknown")
        self.assertEqual(sum(r["attempts"] for r in self.mind.state()["skills"]), 1)
        self.mind.respond("/autostudy off")
        self.restart()
        for _ in range(3):
            self.mind.respond("/ask unknown")
        self.assertEqual(sum(r["attempts"] for r in self.mind.state()["skills"]), 1)
        self.assertFalse(self.mind.state()["automatic_practice"])

    def test_dependency_reasoning(self):
        for message, expected in [("/order publish <- edit; draft; edit <- draft", "draft → edit → publish"), ("/ordenar publicar <- editar; escribir; editar <- escribir", "escribir → editar → publicar")]:
            answer = self.mind.respond(message)
            print(f"\nYou: {message}\nMIA: {answer}")
            self.assertIn(expected, answer)
        self.assertIn("ciclos", self.mind.respond("/ordenar A <- B; B <- A"))
        self.assertIn("missing", self.mind.respond("/en") + self.mind.respond("/order A <- B"))
        self.assertEqual(self.mind.state()["skills"][0]["successes"], 2)

    def test_verified_word_problem_route(self):
        for prompt, answer in [
            ("A box has 8 packs, each with 7 pencils. 5 pencils are lost. How many remain?", "51"),
            ("Hay 6 bolsas con 9 canicas cada una. Se regalan 8 canicas. ¿Cuántas quedan?", "46"),
            ("Hay 3 bolsas con 7 canicas cada una. Se regalan 2 canicas. ¿Cuántas quedan?", "19"),
        ]:
            self.assertIn(answer + ".", self.mind.respond(prompt))
            self.assertEqual(self.mind.state()["last_decision"]["outcome"], "verified_rule")
        self.assertIn("inconsistentes", self.mind.respond("Hay 1 bolsas con 2 canicas cada una. Se regalan 3 canicas. ¿Cuántas quedan?"))
        self.assertEqual(self.mind.state()["last_decision"]["outcome"], "inconsistent")

    def test_verified_bilingual_word_problem_honors_number_only_format(self):
        cases = [
            ("A box has 8 packs, each with 7 pencils. Five pencils are lost. How many remain? Answer with the final number only.", "51"),
            ("Hay seis bolsas con nueve canicas cada una. Se regalan ocho canicas. ¿Cuántas quedan? Responde solo con el número final.", "46"),
        ]
        for prompt, expected in cases:
            self.assertEqual(self.mind.respond(prompt), expected)
            self.assertEqual(self.mind.state()["last_decision"]["outcome"], "verified_rule")

    def test_previous_calculation_does_not_certify_new_unrecorded_turn(self):
        self.assertIn("42", self.mind.respond("What is 7 * 6?"))
        verified, = self.mind.session_turns
        self.assertEqual(verified["status"],"verified_rule")
        self.assertIn("remember",self.mind.respond("Remember this").lower())
        self.assertEqual(self.mind.session_turns,[verified])
        self.assertEqual(self.mind.state()["memory_count"],0)

    def test_planning(self):
        answer = self.mind.respond("Help me plan a study session")
        self.assertIn("study session", answer)
        self.assertIn("prerequisite", answer)
        self.assertIn("deadline", answer)
        answer = self.mind.respond("Ayúdame a planificar una sesión")
        self.assertIn("requisito previo", answer)
        self.assertIn("sesión", answer)
        self.assertEqual(self.mind.state()["active_goals"], 0)

    def test_memory_compatibility(self):
        self.mind.respond("Remember that I prefer purple")
        self.mind.respond("Recuerda que prefiero azul")
        self.restart()
        self.assertIn("purple", self.mind.respond("/memory"))
        self.assertIn("azul", self.mind.respond("/memory"))

    def test_model_context_and_no_implicit_execution(self):
        self.mind.respond("/learn sample = blue")
        model = RecordingModel()
        self.mind.model = model
        result = self.mind.respond("Explain sample")
        self.assertTrue(result.startswith("/learn"))
        self.assertEqual(self.mind.state()["knowledge_count"], 1)
        self.assertEqual(model.context["knowledge"][0]["fact"], "blue")
        self.assertIn("curious", model.context["personality"]["traits"])
        self.assertEqual(self.mind.state()["last_decision"]["outcome"], "generated_unverified")

    def test_unknown_language_selection_persists(self):
        self.mind.respond("/es")
        self.restart()
        self.assertIn("Todavía no sé", self.mind.respond("xyz"))
        self.assertIn("English", self.mind.respond("/en"))

    def test_state_and_reflection(self):
        self.mind.respond("Hello")
        state = self.mind.state()
        version_file = Path(__file__).resolve().parents[1] / "MIA-VERSION.txt"
        self.assertEqual(state["version"], version_file.read_text(encoding="ascii").strip())
        self.assertIn("consciousness", state)
        self.assertIn("greeting", self.mind.respond("/reflect"))


if __name__ == "__main__":
    unittest.main()
