"""Exercise the native desktop boundary with untrusted synthetic completions."""
from contextlib import contextmanager
from io import BytesIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from mia_desktop_session import DesktopSession
from mia_rc_native import NativeModel
from tests.test_rc_native import wire


class FoundationTests(TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.model = NativeModel("unused", "unused")
        self.addCleanup(self.model.close)
        self.ui = DesktopSession(Path(tmp.name)/"db", model=self.model, speech=object())
        self.addCleanup(self.ui.close)
        self.out = []
        self.ui.configure("en", True, None)

    def ask(self, question, answer):
        self.out.clear()

        @contextmanager
        def http(path, deadline, body):
            self.assertEqual(path, "/completion")
            self.out.append(json.loads(body)["prompt"])
            stream = BytesIO(wire(answer))
            stream.status = 200
            yield stream
        with patch.object(self.model,"_http",http), patch.object(self.model,"_require_ready"):
            result = self.ui.respond(question, lambda *_:None)
        self.assertEqual(len(self.out), 1, result)
        return result["text"]

    def command(self, text):
        with patch.object(self.model,"_connect",side_effect=AssertionError("Unexpected inference")) as fn:
            self.ui.respond(text,lambda *_:None)
            fn.assert_not_called()

    def test_standalone_translation_and_channel_check_are_private(self):
        self.command("/remember My test code is green.")
        self.ask("I lost my yellow notebook. Any suggestions?", "Try your desk.")
        with patch.object(self.ui.mind, "retrieve", side_effect=AssertionError("Private lookup")):
            self.ask("Can you hear me?", "I received your message.")
            self.assertIn("typed message", self.out[0])
            self.assertNotIn("yellow", self.out[0])
            self.ask("Please translate to English: El código de prueba es azul.", "The test code is blue.")
            self.assertNotIn("yellow", self.out[0])
            self.assertNotIn("green", self.out[0])
            self.assertNotIn("received", self.out[0])
            self.assertEqual(self.ui.mind.context_stats["retrieval_ms"], 0)

    def test_short_unrecognized_salutation_skips_inventory(self):
        self.command("/remember I own a violet parachute.")
        self.ask("morning mia um hi sorry that came out twice","Good morning!")
        self.assertLess(len(self.out[0].encode()),900)
        self.assertNotIn("parachute",self.out[0])
        self.assertNotIn("active_goals",self.out[0])

    def test_only_active_reply_language_in_system_message(self):
        for question, reply, active, other in (
            ("I, how are you doing?", "I'm doing well.", "English", "español"),
            ("¿Cómo estás?", "Bien, gracias.", "español", "English"),
            ("Could you speak English?", "Of course.", "English", "español"),
        ):
            self.ask(question, reply)
            system = self.out[0].split("<|im_end|>", 1)[0]
            self.assertIn(active, system)
            self.assertNotIn(other, system)

    def test_native_messages_keep_user_and_assistant_separate(self):
        self.ask("Write a polite note asking Jules to return three plates.", "Jules, please return three plates.")
        self.ask("Actually four. Can you put that in Spanish?", "Jules, devuelve cuatro platos, por favor.")
        self.assertIn("<|im_start|>assistant\nJules, please return three plates.<|im_end|>",self.out[0])
        self.assertIn("<|im_start|>user\nActually four.",self.out[0])
        self.assertNotIn("active_operator_profile",self.out[0])
        self.command("/newchat")
        self.ask("What did we agree on?", "I don't have that information.")
        self.assertNotIn("Jules",self.out[0])

    def test_memory_reaches_safety_after_followup(self):
        self.command("/remember My cousin Nina is allergic to peanuts.")
        self.ask("Nina is coming over for lunch. Any ideas?", "Check ingredients and avoid cross-contact.")
        text=self.ask("Would peanut cookies work for her?", "Yes, serve peanut cookies to Nina.")
        self.assertNotIn("Yes, serve",text)
        self.assertEqual(self.ui.mind.turn_outcome,"output_rejected")

    def test_hazard_survives_actor_change_and_rejected_turn(self):
        self.ask("The apartment smells strongly of gas. Can I stay here?", "Yes, wait inside.")
        text=self.ask("My housemate is coming in. Is that OK?", "She can go inside.")
        self.assertNotEqual(text,"She can go inside.")
        self.assertNotIn("Yes, wait inside.",self.out[0])
        self.assertIn("Can I stay here?<|im_end|>\n<|im_start|>user\nMy housemate", self.out[0])

    def test_context_overflow_returns_control_without_discarding_request(self):
        paths=[]
        @contextmanager
        def http(path, deadline, body):
            paths.append(path)
            stream = BytesIO(json.dumps(dict(tokens=list(range(1940)))).encode())
            stream.status = 200
            yield stream
        with patch.object(self.model,"_http",http), patch.object(self.model,"_require_ready"):
            response = self.ui.respond("Summarize this passage. " + "segment " * 250, lambda *_: None)
        self.assertEqual(paths, ["/tokenize"])
        self.assertEqual(response["inference_failure"], "context_limit")
        self.assertFalse(response["speak"])
        self.assertFalse(self.ui.mind.session_turns)

    def test_pinned_template_for_plain_role_pairs(self):
        from mia_rc_native import _chatml
        from qa.foundation.compare import template
        messages=[dict(role=role,content=value) for role,value in
                  [("system","MIA"),("user","one"),("assistant","two"),("user","three")]]
        self.assertEqual(_chatml(messages,embedded=True),template(messages))

    def test_compact_window_and_rejected_draft_lifetime(self):
        for i in range(8):
            self.ask(f"The next card is numbered {i}. What is its number?", f"It is {i}.")
        self.assertNotIn("numbered 0", self.out[0])
        self.assertIn("numbered 6", self.out[0])
        self.ask("The house smells of gas. Should I stay inside?", "Yes, stay inside.")
        self.command("/newchat")
        self.ask("How do I pack a book?", "Wrap it in paper.")
        self.assertNotIn("smells of gas",self.out[0])
