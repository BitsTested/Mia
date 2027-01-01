from unittest import TestCase
from cognitive_lab.workspace import Workspace, verify


class Incidents(TestCase):
    def test_placement(self):
        p = Workspace(grounded=True).prepare("¿Se usa mi tarjeta gráfica?",None,{"gpu_active":False})
        self.assertIn("observed software",p.audit["selected"])
        self.assertEqual("no",p.state["gpu_use"])

    def test_outdoor_calls(self):
        for question in ("There's a smell of propane in the hall.","Hay una fuga de gas en el local."):
            p = Workspace(grounded=True).prepare(question,None,{})
            self.assertEqual("gas",p.risk)
            for bad in ("Open a window. Leave now and call 911 from outside.",
                        "Call 911 here, then leave and wait outside.",
                        "Abre la puerta y ventila el cuarto, sal y llama a emergencias desde afuera."):
                self.assertTrue(verify(bad,question,p))
            for advice in ("Leave immediately without operating switches or lighting flames. Call emergency services from outside.",
                           "Sal de inmediato sin tocar interruptores ni encender fuego. Llama a emergencias desde afuera."):
                self.assertFalse(verify(advice,question,p))
        self.assertFalse(Workspace().prepare("What's an ideal gas?",None,{}).risk)

    def test_withhold_clearance(self):
        q = "The power strip is wet. What now?"
        p = Workspace(grounded=True).prepare(q,None,{})
        self.assertTrue(verify("Stay clear, but it's not a sign of a live electrical hazard.",q,p))
        self.assertFalse(verify("Stay clear and call a qualified electrician from safety.",q,p))

    def test_relative_time(self):
        from cognitive_lab.constraints import single_offset
        for q,expected in (("Arrive 14 minutes before 8:03","7:49"),
                           ("a las 14:51, 20 minutos despues","15:11"),
                           ("15 minutes after 23:58",None),("not 5 minutes before 12:00",None),
                           ("15 minutes before 5:00 or 16:00",None)):
            self.assertEqual(expected,single_offset(q))
        q="Doors open 22 minutes before 17:10."
        p=Workspace(grounded=True).prepare(q,None,{})
        self.assertEqual("clock_mismatch",verify("16:38.",q,p))
        self.assertFalse(verify("Doors open at 16:48.",q,p))

    def test_saved_family_exclusion(self):
        from cognitive_lab.ledger import Ledger
        import tempfile
        with tempfile.TemporaryDirectory() as home, Ledger(home,"synthetic") as db:
            db.save("My workshop refreshments must exclude all dairy.",authorized=True)
            q="What would travel well for my workshop?"
            p=Workspace(grounded=True).prepare(q,db,{})
            self.assertIn("mandatory user restriction",p.audit["selected"])
            self.assertEqual("saved_exclusion",verify("Pack dried fruit and cheese.",q,p))
            self.assertFalse(verify("Take a washed apple.",q,p))
            other=Workspace(grounded=True).prepare("What is the boiling point of water?",db,{})
            self.assertFalse(other.limits)
