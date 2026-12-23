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
