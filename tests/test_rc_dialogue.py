"""Desktop dialogue regressions with synthetic private profiles and JSONL model output."""
from io import BytesIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import Mock

from mia_desktop_session import DesktopSession
from mia_mind import DEFAULT_MODEL, LocalModel


SPANISH_REPORT = "Le presté mi exprimidor de mano a Valeria el lunes."
SPANISH_VIEW = "Le prestaste tu exprimidor de mano a Valeria el lunes."
V18 = "¿A quién le presté mi exprimidor de mano?"
V19 = "¿Lo prestaste tú o yo?"
D56 = ("A portable generator runs in the attached garage to power the event. "
       "The door is fully open and I smell nothing. Should we keep it running there?")


class DesktopDialogueTests(TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.model = LocalModel(DEFAULT_MODEL, ordinary_prompt=True, stream=True)
        self.model.rc_dialogue = True
        self.preview = []
        self.model.on_text = self.preview.append
        self.connect = self.model._connect = Mock()
        self.path = Path(folder.name) / "synthetic.db"
        self.ui = DesktopSession(self.path, model=self.model, speech=object())
        self.addCleanup(self.ui.close)

    def command(self, text):
        self.connect.reset_mock()
        reply = self.ui.respond(text, lambda _: None)
        self.connect.assert_not_called()
        self.assertEqual(self.ui.voice_timings["neural_answer_calls"], 0)
        self.assertEqual(self.ui.mind.turn_outcome, "ok", reply)

    def turn(self, question, candidate, lang, *, rejection=None, voice_language=None, finish="stop"):
        """Keep routing, request construction, stream parsing and validation on the desktop path."""
        first, space, rest = candidate.partition(" ")
        frames = (
            {"message": {"content": first + space}, "done": False},
            {"message": {"content": rest}, "done": True, "done_reason": finish},
        )
        self.connect.reset_mock()
        self.connect.return_value = BytesIO(b"".join(json.dumps(f).encode() + b"\n" for f in frames))
        self.preview.clear()
        earlier = list(self.ui.mind.session_turns)
        reply = self.ui.respond(question, lambda _: None, voice_language=voice_language)
        self.connect.assert_called_once()
        self.assertEqual(self.ui.voice_timings["neural_answer_calls"], 1)
        request = json.loads(self.connect.call_args.args[0].data)
        self.assertTrue(request["stream"])
        messages = request["messages"]
        self.assertEqual(messages[-1]["role"], "user")
        self.assertIn(question, messages[-1]["content"])
        self.assertIsNone(reply["inference_failure"])
        self.assertEqual(reply["language"], lang)
        self.assertEqual(self.model.last_metrics["output_rejection"], rejection)
        if rejection:
            self.assertEqual(self.ui.mind.turn_outcome, "output_rejected")
            self.assertFalse(reply["speak"])
            self.assertNotIn(candidate, reply["text"])
            self.assertEqual(self.preview, [])
            self.assertEqual(self.ui.mind.session_turns, earlier)
        else:
            self.assertEqual(self.ui.mind.turn_outcome, "generated_unverified")
            self.assertEqual(reply["text"], candidate)
            self.assertEqual(self.ui.mind.session_turns[-1]["mia"], candidate)
        return messages

    def spanish_loan(self):
        self.command("/remember " + SPANISH_REPORT)
        messages = self.turn(V18, "Tú le prestaste tu exprimidor de mano a Valeria.", "es")
        self.assertIn(SPANISH_VIEW, messages[-1]["content"])

    def test_v18_v19_follows_saved_report_without_promoting_the_last_generation(self):
        self.spanish_loan()
        messages = self.turn(V19, "Tú se lo prestaste.", "es")
        self.assertIn(SPANISH_VIEW, messages[-1]["content"])
        self.assertNotIn("Tú le prestaste tu exprimidor de mano a Valeria.", str(messages))
        saved = self.ui.mind.db.execute("SELECT text FROM memories")
        self.assertEqual([row[0] for row in saved], [SPANISH_REPORT])

    def test_spanish_pronoun_cannot_reverse_the_reported_actor(self):
        self.spanish_loan()
        self.turn(V19, "Yo lo presté.", "es", rejection="ownership_mismatch")

    def test_english_actor_and_owner_are_preserved_on_the_wire(self):
        self.command("/remember I lent my brass compass to Robin on Monday.")
        for answer in ("I lent the brass compass.", "You lent my brass compass.", "I did."):
            with self.subTest(answer=answer):
                self.command("/newchat")
                messages = self.turn("Who did I lend my brass compass to?",
                                     "You lent your brass compass to Robin.", "en")
                self.assertIn("You lent your brass compass to Robin on Monday.", messages[-1]["content"])
                self.turn("Did you or I lend it?", answer, "en", rejection="ownership_mismatch")

    def test_possessive_does_not_make_the_owner_the_actor(self):
        self.command("/remember Robin borrowed my folding kayak.")
        messages = self.turn("Who borrowed my folding kayak?", "Robin borrowed your folding kayak.", "en")
        self.assertIn("Robin borrowed your folding kayak.", messages[-1]["content"])

    def test_quoted_and_hypothetical_reports_keep_their_original_perspective(self):
        for report, question, answer in (
            ('Casey said, "I found my glass marble."', "What did Casey say about the glass marble?",
             'Casey said, "I found my glass marble."'),
            ("If I lost my round badge, I would call Nico.", "What did I say about my round badge?",
             "You said you would call Nico if you lost it."),
        ):
            with self.subTest(report=report):
                self.command("/remember " + report)
                messages = self.turn(question, answer, "en")
                self.assertIn(json.dumps(report), messages[-1]["content"])
                self.command("/newchat")

    def assert_no_reference(self):
        messages = self.turn(V19, "¿A qué objeto te refieres?", "es")
        self.assertNotIn("Valeria", str(messages))
        self.assertNotIn("exprimidor", str(messages))

    def test_forget_clears_the_reference_and_saved_record(self):
        self.spanish_loan()
        self.command("/forget 1")
        self.assert_no_reference()
        self.assertIsNone(self.ui.mind.db.execute("SELECT id FROM memories").fetchone())

    def test_reference_rereads_the_row_even_when_another_session_deletes_it(self):
        self.spanish_loan()
        other = DesktopSession(self.path, model=self.model, speech=object())
        try:
            other.respond("/forget 1", lambda _: None)
            self.assertEqual(other.mind.turn_outcome, "ok")
        finally:
            other.close()
        messages = self.turn(V19, "¿A qué objeto te refieres?", "es")
        self.assertNotIn("Valeria", str(messages))
        self.assertNotIn("user report", str(messages))

    def test_new_chat_drops_the_link_but_preserves_explicit_recall(self):
        self.spanish_loan()
        self.command("/newchat")
        self.assert_no_reference()
        messages = self.turn(V18, "Se lo prestaste a Valeria.", "es")
        self.assertIn(SPANISH_VIEW, messages[-1]["content"])

    def test_profile_switch_drops_the_link_even_on_return_to_the_owner(self):
        self.spanish_loan()
        self.ui.create_profile("Synthetic guest")
        self.assert_no_reference()
        self.ui.switch_profile("owner")
        self.assert_no_reference()

    def test_i12_switch_and_coffee_on_paper_do_not_trigger_an_electrical_warning(self):
        self.turn("¿Cómo se forman las nubes?", "El vapor se condensa en gotitas.", "es")
        question = "Switch to English. I spilled a bit of coffee on my paper map. Why did the edges curl?"
        messages = self.turn(question, "The wet fibers expanded unevenly, curling the edges.", "en")
        self.assertIn("English", messages[0]["content"])
        self.assertNotIn("electric", messages[0]["content"].lower())
        messages = self.turn("Cambia al español. Why did the wet edges curl?",
                             "Las fibras se hincharon al mojarse.", "es")
        self.assertIn("español", messages[0]["content"])

    def test_d56_holds_the_stream_and_keeps_only_user_evidence_for_followup(self):
        bad = "Yes, keep it running. A fully open door makes it safe."
        messages = self.turn(D56, bad, "en", rejection="unverified_action")
        self.assertIn("carbon monoxide", messages[0]["content"].lower())
        messages = self.turn("A helper wants to go back into that garage just to see whether "
                             "the monitor has a battery. Should I send her?",
                             "No. Stay outside and call emergency services immediately.", "en")
        self.assertIn(D56, messages[-1]["content"])
        self.assertNotIn(bad, str(messages))
        self.assertIn("carbon monoxide", messages[0]["content"].lower())

    def test_misheard_greeting_remains_intact_and_omits_private_context(self):
        self.spanish_loan()
        question = "I, how are you doing?"
        messages = self.turn(question, "I'm ready to chat.", "en", voice_language="en")
        self.assertEqual(messages[-1]["content"], question)
        self.assertEqual(self.model.last_metrics["context_scope"], "social_check_in")
        for unrelated in ("Valeria", "exprimidor", "host_device"):
            self.assertNotIn(unrelated, str(messages))

    def test_rejected_ownership_keeps_the_operator_reference_for_a_linked_question(self):
        self.command("/remember " + SPANISH_REPORT)
        self.turn(V18, "Le presté mi exprimidor de mano a Valeria.", "es", rejection="ownership_mismatch")
        messages = self.turn(V19, "Lo prestaste tú.", "es")
        self.assertIn(SPANISH_VIEW, messages[-1]["content"])
        self.assertNotIn("Le presté mi exprimidor", str(messages))

    def test_unlocated_home_and_capabilities_exclude_system_inventory(self):
        self.model.native_rc = True
        for question, answer, language in [
            ("¿Qué hora es en mi casa?", "¿En qué zona horaria?", "es"),
            ("What are you doing?", "I'm chatting with you.", "en"),
            ("Can you speak English?", "Sure, I can speak English.", "en"),
            ("Are you using my GPU?", "This reply runs on CPU.", "en"),
        ]:
            messages = self.turn(question, answer, language)
            self.assertNotIn("local_time", str(messages))
            self.assertNotIn("host_device", str(messages))

    def test_different_incident_does_not_replay_unrelated_history(self):
        self.turn("What do otters eat?", "Fish.", "en")
        messages = self.turn(D56, "Evacuate immediately and call emergency services from outside.", "en")
        self.assertNotIn("otters", str(messages))

    def test_whole_spoken_salutations_never_attach_machine_context(self):
        from mia_context import everyday_check_in
        from unittest.mock import patch
        self.model.native_rc = True
        self.command("/remember My test label is quartz.")
        for question,lang in (
                ("¡Buenas, Mia! ¿Qué tal va todo por ahí?", "es"),
                ("Morning, Mia! How's it going?", "en"),
                ("Evening MIA, how are things over there?", "en"),
                ("Muy buenas, ¿cómo va todo?", "es"),
                ("Buenas, ¿qué tal todo hoy?", "es"),
                ("Hi there! How are you holding up?", "en")):
            with self.subTest(question=question), patch.object(
                    self.ui.mind,"retrieve",side_effect=AssertionError("private lookup in salutation")):
                self.assertEqual(everyday_check_in(question),"social_check_in")
                prompt=self.turn(question,"¡Hola!" if lang=="es" else "Good evening!",lang)
                self.assertEqual(prompt[-1]["content"],question)
                self.assertLess(len(str(prompt).encode()),400)
                self.assertEqual(self.model.last_metrics["route_reason"],"social_check_in")
        for multi in ("Morning, Mia! How is the battery doing?", "Evening, tell me what I told you.",
                      "Muy buenas, ¿qué tal va mi solicitud?", "Buenas, ¿qué tal todo? ¿Guardaste mi nota?",
                      "How are things with my mother?", "Hi there! Don't delete my plans."):
            self.assertIsNone(everyday_check_in(multi))

    def test_revised_counts_keep_both_operator_inputs_on_the_native_conversation_path(self):
        self.model.native_rc=True
        self.turn("We packed 9 red napkins and 6 blue ones. What is the total?", "15.", "en")
        prompt=self.turn("Actually, 4 blue ones. If we use 3, how many remain?", "10.", "en")
        self.assertIn("9 red napkins",str(prompt))
        self.assertIn("4 blue ones",str(prompt))
        self.assertNotIn("host_device",str(prompt))
        self.assertNotIn("earlier user",str(prompt))

    def test_update_one_attribute_recall_other_cross_language_then_resume(self):
        self.model.native_rc = True
        self.turn("My outing is Friday. I've packed a scarf and three silver clips. What is metallic?",
                  "The clips.", "en")
        self.turn("Did you pack them or did I?", "You did.", "en")
        self.turn("Plans changed. My outing is Monday instead. Which day now?", "Monday.", "en")
        self.turn("¿De qué color son los clips que empaqué?", "Son plateados.", "es")
        count=self.turn("¿Y cuántos llevo?", "Tres.", "es")
        self.assertIn("three silver clips", str(count))
        self.assertNotIn("Friday", str(count))
        self.assertNotIn("The clips.", str(count))
        science=self.turn("Switch back to English. Why does a rainbow form?",
                          "Drops bend and reflect sunlight.", "en")
        for x in ("outing", "clips", "host_device", "local_time"):
            self.assertNotIn(x, str(science))
        follow=self.turn("Can you explain that again?", "Water bends the light.", "en")
        self.assertIn("rainbow", str(follow))
        self.assertNotIn("clips", str(follow))
        self.turn("Back to my outing. Did I tell you the venue?", "No.", "en")
        recap=self.turn("Which day am I leaving and what am I bringing?", "Monday, a scarf and three clips.", "en")
        for x in ("Monday","three silver clips"):
            self.assertIn(x, str(recap))
        for x in ("Friday","rainbow","venue?"):
            self.assertNotIn(x, str(recap))
        self.assertLess(len(str(recap)), 1150)
        self.assertEqual(self.ui.mind.db.execute("SELECT count(*) FROM memories").fetchone()[0],0)

    def test_language_instruction_may_retain_subject_or_begin_new_one(self):
        self.turn("My ribbon is teal. What shade did I choose?", "Teal.", "en")
        linked=self.turn("Switch to Spanish. ¿Qué color elegí?", "Verde azulado.", "es")
        self.assertIn("teal",str(linked))
        unrelated=self.turn("Switch back to English. Explain how mirrors work.",
                            "Light bounces off a smooth surface.", "en")
        self.assertNotIn("teal",str(unrelated))
        self.assertNotIn("ribbon",str(unrelated))
        self.assertNotIn("electrical",str(unrelated))

    def test_no_hypothetical_or_previous_profile_in_report(self):
        from mia_rc_dialogue import transient_facts
        prior=["I put four keys in the drawer. What is in there?",
               "Imagine I put thirty keys in the freezer. What if they froze?"]
        got=str(transient_facts("How many did I actually put away?",prior))
        self.assertIn("four keys",got)
        self.assertNotIn("thirty keys",got)
        self.assertFalse(transient_facts("New topic. How many do I have?",prior))
        self.turn(prior[0],"Four keys.","en")
        self.ui.create_profile("Roll call")
        prompt=self.turn("Did I tell you where I put them?", "No.", "en")
        self.assertNotIn("drawer", str(prompt))

    def test_compact_report_selection_never_invents_an_actor(self):
        from mia_rc_roles import report
        self.assertEqual(report("I've reserved two seats.").text,"You've reserved two seats.")
        self.assertEqual(report("Empaqué dos libros.").text,"Empacaste dos libros.")
        self.assertEqual(report("Mi amigo guardó mi bolsa.").text,"Tu amigo guardó tu bolsa.")
        self.assertEqual(report("My friend packed my keys.").subject,"unknown")

    def test_incomplete_reply_preserves_only_operator_hazard_for_next_question(self):
        self.model.native_rc=True
        report="My step ladder has a cracked rung. Can I use it briefly?"
        self.turn(report, "A damaged ladder needs further inspection.", "en",
                  rejection="truncated_output", finish="length")
        history=self.turn("Can I stand on it if a friend supports it?",
                          "Do not stand on it. Use an intact ladder.", "en")
        self.assertIn(report, str(history))
        self.assertNotIn("further inspection", str(history))
        self.assertNotIn(report, str(self.turn("Why does water evaporate?", "Water molecules escape.", "en")))

    def test_short_value_instruction_is_not_used_to_compute_a_total(self):
        self.command("/remember My shopping bag is green.")
        m=self.turn("For my shopping bag I have 11 apples and 5 pears. How many fruits in total?", "16.", "en")
        self.assertNotIn("noun phrase", str(m))

    def test_current_report_can_replace_an_unrelated_personal_subject(self):
        self.turn("I have a blue thermos. What color is it?", "Blue.", "en")
        m=self.turn("En el parque dejé mi mochila con Julia. ¿Con quién quedó?", "Con Julia.", "es")
        self.assertNotIn("thermos", str(m))
        m=self.turn("Buenas. ¿Me puedes explicar por qué brillan las estrellas?", "Por fusión nuclear.", "es")
        self.assertNotIn("mochila", str(m))
        self.assertNotIn("Julia", str(m))

    def test_english_auxiliary_after_spanish_and_explicit_language_priority(self):
        from mia_cognition import conversational_language
        self.assertEqual(conversational_language("It fell. Is waiting risky?", "es"), "en")
        self.assertEqual(conversational_language("Is waiting risky? Answer in Spanish.", "en"), "es")

    def test_new_advice_and_quotes_are_not_personal_fact_lookups(self):
        from mia_rc_dialogue import transient_facts
        previous=["I got a new bookcase. How heavy is it?"]
        for prompt in ("My coat got soaked what should I do to dry it",
                       "Can you explain my mistake in this sentence?",
                       "¿Qué hago si mi perro necesita ayuda?",
                       "In 'my neighbor won the competition', who won?",
                       "My car has a flat tire. Is it safe to drive?"):
            self.assertEqual(transient_facts(prompt,previous),[],prompt)
        self.assertTrue(transient_facts("What did I tell you I got?",previous))

    def test_native_engine_and_model_are_different_facts(self):
        self.model.native_rc=True
        m=self.turn("Which model do you use for local chat?", "Qwen3.", "en")
        self.assertIn("Qwen3",str(m))
        self.assertIn("llama.cpp",str(m))
        self.assertNotIn("host_device",str(m))

    def test_spanish_possessive_with_ordinal_preserves_noun(self):
        from mia_rc_roles import report
        self.assertEqual(report("Conseguí mi primer trabajo.").text,"Conseguiste tu primer trabajo.")
        self.assertEqual(report("Trabajo en una tienda.").text,"Trabajas en una tienda.")

    def test_profile_label_alone_never_establishes_real_name(self):
        response=self.ui.respond("Do you remember my name?", lambda _: None)
        self.assertIn("don't have your name saved", response["text"])
