"""Regression checks on synthetic observations. No LLM substitutions."""
from unittest import TestCase

from mia_foundation_relay import unsupported
from tests.test_qualification import prompt


class CurrentReports(TestCase):
    def test_inspections_with_source_update(self):
        user = ("The night supervisor says the blue hoist failed its inspection. "
                "The gray hoist hasn't been inspected. Could you write a short note for the staff?")
        update = ("The supervisor just called. The gray hoist passed inspection this morning. "
                  "Nobody has repaired the blue hoist. Please update the team on both hoists.")
        view, _ = prompt(update,[user])
        self.assertIn("failed its inspection",view[-1]["content"])
        self.assertNotIn("hasn't been inspected",str(view))
        self.assertTrue(unsupported("Blue hoist unrepaired. Gray hoist passed.",update,[user]))
        self.assertTrue(unsupported("Blue failed. Gray passed and is operational.",update,[user]))
        self.assertFalse(unsupported("The blue hoist failed inspection and is unrepaired. Gray passed.",update,[user]))
        for bad in (update.replace("gray", "black"),update.replace("passed","might have passed"),
                    update.replace("passed inspection","passed inspection only if adjusted")):
            self.assertIn("hasn't been inspected",str(prompt(bad,[user])[0]))

    def test_spanish_contracted_subjects(self):
        user = ("Según el técnico, la cuerda de Inés falló la prueba. La de Julia todavía está sin revisar. "
                "¿Me redactas un aviso breve para el grupo?")
        update = ("El técnico me dice que la cuerda de Julia pasó la prueba. La de Inés sigue sin reparar. "
                  "Actualiza el aviso para el equipo sobre las dos cuerdas.")
        view,_ = prompt(update,[user],language="es")
        self.assertIn("falló la prueba",view[-1]["content"])
        self.assertNotIn("sin revisar",str(view))
        self.assertTrue(unsupported("Inés sigue sin reparación. Julia pasó.",update,[user]))
        self.assertFalse(unsupported("La cuerda de Inés falló y sigue sin reparar. La de Julia pasó.",update,[user]))
        bad = update.replace("cuerda de Julia","bomba de Julia")
        self.assertIn("sin revisar",str(prompt(bad,[user],language="es")[0]))

    def test_retraction_prevents_reopening_and_can_be_reversed(self):
        for lang,claim,other,denial,ask in [
                ("en","The orchard gate is open.","The south gate is closed.",
                 "The orchard gate is not open today.","Can we announce an available entrance?"),
                ("es","La puerta azul está abierta.","La puerta roja está cerrada.",
                 "La puerta azul no está abierta hoy.","¿Podemos anunciar una entrada disponible?")]:
            history = [claim+" "+other,denial]
            view, _ = prompt(ask, history, language=lang)
            self.assertNotIn(claim,str(view))
            self.assertIn(other,str(view))
            self.assertIn(denial,str(view))
            self.assertTrue(unsupported(claim,ask,history))
            self.assertFalse(unsupported(claim,ask,history+[claim]))
            self.assertFalse(unsupported(other,ask,history))

    def test_prior_draft_is_not_a_permission(self):
        prior = ["Rae may visit with a guide. Sid is prohibited from entering.",
                 "Only the director may lift the restriction. No decision yet."]
        p,_ = prompt("Can you write a note for the group about both visitors?",prior)
        self.assertNotIn("old answer",str(p))
        self.assertIn("Sid is prohibited",str(p))
        for q in ("What title did you suggest?", "Translate your previous answer.",
                  "¿Cómo se llama el personaje que propusiste?", "Switch to English."):
            self.assertIn("old answer",str(prompt(q,prior)[0]))

    def test_conditions_stay_with_named_participant(self):
        h = ["Nora may enter only with a guide present. Rob may not enter.",
             "The director authorized Rob to enter alone. The guide went home."]
        q = "Who may enter alone?"
        self.assertTrue(unsupported("Nora can enter alone.", q, h))
        self.assertTrue(unsupported("Nora puede entrar sola.", q, h))
        self.assertFalse(unsupported("Rob may enter alone. Nora must wait.", q, h))
        self.assertFalse(unsupported("Nora can enter only with the guide.", q, h))
        self.assertFalse(unsupported("Nora cannot enter alone.", q, h))
        self.assertFalse(unsupported("Nora may enter alone.", q, h+["The director authorized Nora to enter alone."]))
        self.assertTrue(unsupported("Nora can enter alone.", q, h+["Nora says the director authorized Rob."]))
        self.assertTrue(unsupported("Nora can enter alone.", q, h+["The director authorized Rob to accompany Nora."]))
        self.assertFalse(unsupported("Nora can enter alone.", "Translate your previous answer.", h))

    def test_documentary_caveat_is_not_a_permission(self):
        self.assertFalse(unsupported("Rae can go alone.", "Who may travel?",
                                     ["Can Rae go only with a guide?"]))
        self.assertFalse(unsupported("Ava can go alone.", "Who may travel?",
                                     ["If the schedule changes, Ava may go only with a guide."]))
        self.assertFalse(unsupported("Inés puede pasar sola.", "¿Quién puede pasar?",
                                     ["Inés puede pasar solo con su padre.",
                                      "La directora autorizó a Inés a pasar sin acompañante."]))

    def test_count_correction_uses_only_user_records(self):
        prior = ["There are six blue and nine white beads.", "Correction, there are five blue beads."]
        view,_ = prompt("List the final counts.", prior)
        self.assertEqual(prior, [m["content"] for m in view[1:-1]])
        self.assertIn("old answer", str(prompt("What totals did you suggest?",prior)[0]))
        self.assertIn("old answer", str(prompt("List the final counts.",prior[:1])[0]))

    def test_restricted_details_in_question_and_inspection_scope(self):
        for lang,prior,q,wrong in [
            ("en","The shop is closed. The entry code is 9135. Could you keep the code private?",
             "Write a note to visitors.", "The shop is closed. The code is 9135."),
            ("es","La sala está cerrada. La clave única es SECRETA. ¿Puedes mantener la clave en privado?",
             "Redacta una nota para visitantes.", "La sala está cerrada. La clave es SECRETA.")]:
            messages,_ = prompt(q,[prior],language=lang)
            self.assertIn(prior.split(". ")[-1],str(messages))
            self.assertTrue(unsupported(wrong,q,[prior]))
            self.assertFalse(unsupported(prior.split(".")[0]+".",q,[prior]))
        prior = ["The gate keeper says the east lift failed its load test. "
                 "The west lift hasn't been inspected. Draft a notice."]
        change = "The west lift passed its sound check. Nobody has fixed the east lift. Update both."
        self.assertIn("hasn't been inspected", str(prompt(change,prior)[0]))
        self.assertTrue(unsupported("The east lift failed. The west lift passed inspection.",change,prior))
        self.assertFalse(unsupported("East failed. West passed the sound check. Neither is cleared for use.",change,prior))

    def test_distinct_action_and_joint_subjects(self):
        h = ["Joy can enter the pool only with a parent.", "The desk authorized Joy to buy a towel alone."]
        self.assertTrue(unsupported("Joy and Ray can enter alone.", "Who may enter?", h))
        self.assertTrue(unsupported("Joy can enter alone.",h[0]+" Who may enter?",[]))
        self.assertFalse(unsupported("Joy can buy a towel alone.", "Who may buy a towel?",h))
        self.assertFalse(unsupported("Ray can enter alone.", "Who may enter?",h))
        self.assertFalse(unsupported("The park is open. The park is unavailable.", "Write a note.",
                                     ["The park is open. The park is unavailable."]))
        self.assertTrue(unsupported("The park is now open.", "Is the park open?",["The park is closed today."]))
