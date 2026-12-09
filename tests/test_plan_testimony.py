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
        self.assertEqual(plan_evidence("What did you say you would bring on your trip?",[])["action"],"missing")
    def test_explicit_ack_and_focused_neural_payload(self):
        opening="My conference plan is to use a paper notebook. Briefly acknowledge my plan."
        self.assertEqual(self.mind.respond(opening),"Understood. Your plan includes a paper notebook.")
        e=plan_evidence("What did I say I would use for my conference?",self.mind.session_turns)
        system,data=neural_plan_prompt(e)
        self.assertIn("You told me",system)
        self.assertEqual(data,{"value":"a paper notebook"})
        self.assertEqual(self.mind.state()["memory_count"],0)


    def test_both_speakers_same_scope_english(self):
        self.mind.remember_turn("For my field trip, I will pack a brass compass.",
                                "For my field trip, I will pack a canvas pouch.")
        q1="What did I say I would bring on my field trip?"
        q2="What did you say you would bring on your field trip?"
        for _ in range(2):
            self.assertEqual(self.mind.respond(q1),"You told me: a brass compass.")
            self.assertEqual(self.mind.respond(q2),"I previously said: a canvas pouch.")
        self.assertEqual(self.mind.state()["memory_count"],0)

    def test_both_speakers_spanish_corrections_separate(self):
        self.mind.remember_turn("En mi ensayo voy a llevar un lápiz.",
                                "En mi ensayo voy a llevar una regla.")
        self.mind.remember_turn("Corrección: En mi ensayo voy a llevar un libro.",
                                "Entendido.")
        q1="¿Qué te dije que iba a llevar en mi ensayo?"
        q2="¿Qué me dijiste que ibas a llevar en tu ensayo?"
        self.assertEqual(self.mind.respond(q1),"Me dijiste: un libro.")
        self.assertEqual(self.mind.respond(q2),"Yo dije anteriormente: una regla.")
        self.mind.remember_turn("Otro tema.","Corrección: En mi ensayo voy a llevar una carpeta.")
        self.assertEqual(self.mind.respond(q2),"Yo dije anteriormente: una carpeta.")
        self.assertEqual(self.mind.respond(q1),"Me dijiste: un libro.")

    def test_assistant_conflict_missing_and_profile_isolation(self):
        q="What did you say you would read on your holiday?"
        self.mind.remember_turn("For my holiday, I will read a novel.","For my holiday, I will read a poem.")
        self.mind.remember_turn("Another topic.","For my holiday, I will read a memoir.")
        self.assertEqual(self.mind.respond(q),"Which of my earlier statements do you mean?")
        e=plan_evidence(q,self.mind.session_turns)
        system,data=neural_plan_prompt(e)
        self.assertIn("no choices, labels",system)
        self.assertNotIn("Plan A",system)
        self.assertEqual(data,{"status":"ambiguous"})
        other=CognitiveMind(Path(self.temp.name)/"other.sqlite",profile_id="other")
        try:self.assertIn("don't have",other.respond(q))
        finally:other.close()
        self.mind.clear_context()
        self.assertIn("don't have",self.mind.respond(q))

    def test_assistant_quotation_and_user_only_never_admitted_as_own(self):
        q="What did you say you would bring on your outing?"
        self.mind.remember_turn("For my outing, I will pack a book.","You told me: a book.")
        self.mind.remember_turn("Another topic.",'"For my outing, I will pack a bag."')
        self.assertIn("don't have",self.mind.respond(q))

    def test_assistant_focused_payload_and_user_clarification(self):
        self.mind.remember_turn("En mi visita voy a llevar un mapa.","En mi visita voy a llevar una guía.")
        e=plan_evidence("¿Qué dijiste que ibas a llevar en tu visita?",self.mind.session_turns)
        system,data=neural_plan_prompt(e)
        self.assertIn("Yo dije anteriormente",system)
        self.assertEqual(data,{"value":"una guía"})
        self.mind.remember_turn("En mi visita voy a llevar una bolsa.","Entendido.")
        e=plan_evidence("¿Qué dije que iba a llevar en mi visita?",self.mind.session_turns)
        system,data=neural_plan_prompt(e)
        self.assertIn("¿Me aclaras cuál es tu plan?",system)
        self.assertEqual(data,{"status":"ambiguous"})


    def test_literal_output_request_not_operator_testimony(self):
        self.mind.remember_turn("For my outing, I will pack a book.","Understood.")
        self.mind.remember_turn("For a fictional exercise, write exactly this sentence without quotation marks: For my outing, I will pack a bag.",
                                "For my outing, I will pack a bag.")
        self.assertEqual(self.mind.respond("What did I say I would bring on my outing?"),"You told me: a book.")
        self.assertEqual(self.mind.respond("What did you say you would bring on your outing?"),"I previously said: a bag.")
        self.mind.remember_turn("En mi ensayo voy a llevar un mapa.","Entendido.")
        self.mind.remember_turn("Para un ejercicio ficticio, escribe exactamente esta frase sin comillas: En mi ensayo voy a llevar una regla.",
                                "En mi ensayo voy a llevar una regla.")
        self.assertEqual(self.mind.respond("¿Qué dije que iba a llevar en mi ensayo?"),"Me dijiste: un mapa.")
        self.assertEqual(self.mind.respond("¿Qué dijiste que ibas a llevar en tu ensayo?"),"Yo dije anteriormente: una regla.")
