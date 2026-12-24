from unittest import TestCase
from unittest.mock import Mock, patch


from mia_sprite import WalkingSprite, reconstructed_walk


class TclError(Exception):
    """Stand-in for headless runners without Tk installed."""


class WalkPreparation(TestCase):
    def create(self, approved, error=None):
        with patch("mia_sprite.CharacterArt") as cls, patch.object(WalkingSprite,"render") as render, \
                patch.object(reconstructed_walk,"load_verified",return_value=approved):
            art=cls.return_value
            art.activities.return_value=("down",)
            art.reconciled_084_data=b"base"
            art.tk.TclError=TclError
            art.gba_available=True
            art.sheet.side_effect=error
            sprite=WalkingSprite(Mock(),Mock())
            render.assert_called_once_with()
            self.assertTrue(sprite.available)
            return art.sheet

    def test_approved_walk_ready_before_first_conversation(self):
        sheet=self.create((b"walk", {"down":{"frames":[1]}}))
        sheet.assert_called_once_with(reconstructed_walk.SOURCE)

    def test_no_preload_on_missing_asset_or_lost_idle_on_cache_error(self):
        self.create(None).assert_not_called()
        self.create((b"walk", {"down":{"frames":[1]}}), TclError("allocation failed")).assert_called_once()


class ConversationEvidence(TestCase):
    def test_selective_focus_preserves_users_and_edits(self):
        from tests.test_qualification import prompt
        p, risk = prompt("The producer says the lights work. Can you update the text?",
                         ["The sound hasn't been tested. What should I text the organiser?"])
        self.assertFalse(risk)
        self.assertEqual(["system", "user", "user"], [m["role"] for m in p])
        self.assertIn("sound hasn't been tested", p[1]["content"])
        self.assertIn("producer says", p[-1]["content"])
        self.assertNotIn("old answer", str(p))
        p, _ = prompt("Summarize your previous answer.", ["The sound hasn't been checked."])
        self.assertIn("old answer", str(p))

    def test_status_in_spanish_and_unrelated_contexts(self):
        from tests.test_qualification import prompt
        p,_ = prompt("¿Qué aviso pongo en el grupo?", ["El equipo sigue sin revisar."], language="es")
        self.assertIn("fuente",p[-1]["content"])
        p,_ = prompt("Could you translate your previous message?", ["The deadline is unconfirmed."])
        self.assertIn("old answer",str(p))
        p,_ = prompt("Switch to English.", ["It's dark."])
        self.assertEqual(p[-1]["content"],"Switch to English.")

    def test_followup_never_discards_original_loan_or_change(self):
        from tests.test_qualification import prompt
        from mia_foundation import PREFIX
        history=["Ruth borrowed my scarf and lent me her coat.", "Correction, it was her jacket."]
        p,_=prompt("¿Qué le debo devolver?",history,language="es")
        self.assertTrue(p[0]["content"].startswith(PREFIX))
        self.assertEqual(history, [m["content"] for m in p[:-1] if m["role"]=="user"])
        p,_=prompt("I, how are you doing?")
        self.assertEqual(len(p), 2)
        self.assertNotIn("jacket",str(p))

    def test_false_assurance_caught_for_status_update(self):
        from mia_foundation_relay import unsupported
        self.assertTrue(unsupported("The bridge is now safe.", "Can you update the text?",
                                    ["Nobody inspected the bridge."]))


    def test_tentative_plans_do_not_become_inspection_reports(self):
        from tests.test_qualification import prompt
        for q in ("They think it might move, but no one checked. Write a message for my team.",
                  "The singer has not been confirmed. Write a short update for our group.",
                  "Quizás lo cambien. Sigue sin revisar. ¿Qué aviso pongo en el grupo?"):
            payload,_=prompt(q)
            self.assertEqual(q,payload[-1]["content"])
