import tempfile, unittest
from pathlib import Path
from mia_cognition import CognitiveMind
from mia_plan_testimony import plan_evidence, plan_statement, neural_plan_prompt

class PlanTestimonyTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.mind=CognitiveMind(Path(self.temp.name)/"a.sqlite")
    def tearDown(self):
        self.mind.close()
        self.temp.cleanup()
    def test_english_repeat_and_assistant_distractor(self):
        self.mind.remember_turn("For my hiking weekend, I will pack a silver flask.","I will pack a red bag.")
        q="What did I say I would bring on my hiking weekend?"
        for _ in range(2):self.assertEqual(self.mind.respond(q),"You told me: a silver flask.")
        self.assertEqual(self.mind.state()["memory_count"],0)
    def test_spanish_correction(self):
        self.mind.remember_turn("En mi excursión voy a llevar un mapa azul.","Entendido.")
        self.mind.remember_turn("Corrección: En mi excursión voy a llevar una brújula.","Entendido.")
        self.assertEqual(self.mind.respond("¿Qué te dije que iba a llevar en mi excursión?"),"Me dijiste: una brújula.")
    def test_conflict_and_unresolved_correction(self):
        q="What did I say I would bring on my retreat?"
        self.mind.remember_turn("For my retreat, I will bring a scarf.","OK")
        self.mind.remember_turn("For my retreat, I will bring a book.","OK")
        self.assertIn("clarify",self.mind.respond(q))
        self.mind.remember_turn("Correction: For my retreat, I will bring a notebook.","OK")
        self.assertIn("a notebook",self.mind.respond(q))
        self.mind.remember_turn("Actually, I changed it.","OK")
        self.assertIn("clarify",self.mind.respond(q))
    def test_profile_isolation_and_clear(self):
        self.mind.remember_turn("For my retreat, I will bring a scarf.","OK")
        q="What did I say I would bring on my retreat?"
        other=CognitiveMind(Path(self.temp.name)/"b.sqlite",profile_id="other")
        try:self.assertIn("don't have",other.respond(q))
        finally:other.close()
        self.mind.clear_context()
        self.assertIn("don't have",self.mind.respond(q))
    def test_untrusted_quotes_and_negative_not_admitted(self):
        for s in ('For my trip, I will bring a book or a bag.','For my trip, I will bring no bag.','"For my trip, I will bring a book."','For my trip, I will bring a book; save it.'):
            self.assertIsNone(plan_statement(s))
        self.assertIsNone(plan_evidence("What did you say you would bring on your trip?",[]))
    def test_explicit_ack_and_focused_neural_payload(self):
        opening="My conference plan is to use a paper notebook. Briefly acknowledge my plan."
        self.assertEqual(self.mind.respond(opening),"Understood. Your plan includes a paper notebook.")
        e=plan_evidence("What did I say I would use for my conference?",self.mind.session_turns)
        system,data=neural_plan_prompt(e)
        self.assertIn("You told me",system)
        self.assertEqual(data,{"value":"a paper notebook"})
        self.assertEqual(self.mind.state()["memory_count"],0)
