"""1D.4 source attribution: grammar and mocked transport, not live inference."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock
from mia_cognition import CognitiveMind, attributed_evidence

class EvidenceAttributionTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.model=Mock()
        self.model.answer.return_value="Model output"
        self.mind=CognitiveMind(Path(self.tmp.name)/"owner.sqlite3",self.model)
        self.addCleanup(self.mind.close)

    def test_material_and_correction(self):
        self.mind.respond("/remember The spindle material is brass.")
        self.mind.remember_turn("The spindle is made of oak.","The spindle is made of glass.")
        self.mind.remember_turn("Correction: the spindle is made of cedar.","It is steel.")
        self.assertEqual(self.mind.respond("What material was the spindle I mentioned earlier?"),"You told me: cedar.")
        self.model.answer.assert_not_called()
        self.assertEqual(self.mind.respond("/chat What material was the spindle I mentioned earlier?"),"Model output")
        evidence=self.model.answer.call_args.args[1]["reasoning_evidence"]
        self.assertEqual(evidence["values"],["cedar"])
        self.assertEqual(evidence["intent"],"said")
        self.assertNotIn("persistent_testimony",evidence)
        self.model.answer.assert_called_once()

    def test_current_truth_and_competing_scopes(self):
        q="What is the weight of the parcel now?"
        turns=[{"user":"The parcel weighs 4 kilograms.","mia":"It weighs 7 kilograms."}]
        e=attributed_evidence(q,turns,[{"text":"The parcel weight is 3 kilograms.","scope":"profile"},
                                     {"text":"The parcel weight is 5 kilograms.","scope":"general"},
                                     {"text":"The kettle weight is 9 kilograms.","scope":"profile"}])
        self.assertEqual(e["status"],"conflict")
        self.assertEqual(e["values"],["4 kilograms"])
        self.assertEqual(e["persistent_testimony"],[{"scope":"profile","value":"3 kilograms"},
                                                   {"scope":"general","value":"5 kilograms"}])

    def test_spanish_weight_and_conflict(self):
        q="Cual era el peso de la maleta que te mencione antes"
        self.mind.remember_turn("La maleta pesa 8 kilos.","Pesa 9 kilos.")
        self.mind.remember_turn("Corrección: la maleta pesa 6 kilos.","Pesa 7 kilos.")
        self.assertEqual(self.mind.respond(q),"Me dijiste: 6 kilos.")
        self.mind.remember_turn("La maleta en la tienda pesa 5 kilos.","Pesa 2 kilos.")
        self.assertIn("Tengo información contradictoria",self.mind.respond(q))
        self.model.answer.assert_not_called()

    def test_missing_and_ambiguous_do_not_expose_other_subjects(self):
        self.mind.respond("/remember The compass color is blue.")
        for q,status in (("What material was the sextant I mentioned earlier?","missing"),
                         ("What color was it?","ambiguous")):
            self.mind.respond("/chat "+q)
            e=self.model.answer.call_args.args[1]["reasoning_evidence"]
            self.assertEqual(e["status"],status)
            self.assertEqual(e["values"],[])
            self.assertNotIn("compass",str(e))
        self.assertEqual(self.model.answer.call_count,2)

    def test_unresolved_correction_and_complex_statement(self):
        q="What material was the spindle I mentioned earlier?"
        e=attributed_evidence(q,[{"user":"The spindle is made of oak."},
                                {"user":"Correction: it was not oak."}])
        self.assertEqual(e["status"],"ambiguous")
        self.assertEqual(e["values"],[])
        e=attributed_evidence(q,[{"user":"I think I described a spindle, but I cannot recall its material."}])
        self.assertEqual(e["status"],"unresolved")
        self.assertEqual(e["values"],[])

