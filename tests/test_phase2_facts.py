"""Functional evidence checks. No language model and no profile writes."""
from unittest import TestCase

from cognitive_lab.facts import SessionFacts, ownership_issue, report


class Attribution(TestCase):
    def test_person_and_owner_are_different(self):
        for source, expected in (
            ("I left the spare shed key inside the green teapot.", "You left the spare shed key inside the green teapot."),
            ("My picnic blanket is wool.", "Your picnic blanket is wool."),
            ("Los miércoles practico el clarinete.", "Los miércoles practicas el clarinete."),
            ("Guardé mis botas en la entrada.", "Guardaste tus botas en la entrada."),
            ("I usually travel by bicycle.", "You usually travel by bicycle."),
            ("I was carrying my lunch.", "You were carrying your lunch."),
            ("Mi juego es de colores.", "Tu juego es de colores."),
            ("Voy a mi clase de baile.", "Vas a tu clase de baile."),
        ):
            with self.subTest(source=source):
                c = report(source, when=300.5)
                self.assertEqual(expected,c.text)
                self.assertEqual(source,c.raw)
                self.assertEqual(300.5,c.when)
                self.assertEqual("ownership_mismatch",ownership_issue(source,[c]))
                self.assertFalse(ownership_issue(expected,[c]))
                self.assertFalse(ownership_issue(f'You said, "{source}"',[c]))
        self.assertEqual("unknown",report("My friend put my shoes away.").subject)
        self.assertEqual("unknown",report("I moved Ana's coat.").owner)

    def test_untrusted_provenance(self):
        for raw, source, status in (
            ('Nora said, "I like my tea hot."',"user","unverified"),
            ("What if I moved to a caravan?","user","hypothetical"),
            ("Si yo comprara mi bicicleta","user","hypothetical"),
            ("Your backpack was fine.","user","unverified"),
            ("I observed the system stop.","observed_tool","observed"),
            ("I think I knew you.","model","unverified"),
            ("I moved the desk.","unknown","unverified"),
        ):
            c = report(raw,source=source)
            self.assertEqual(raw,c.text)
            self.assertEqual(status,c.status)
            self.assertEqual("unknown",c.owner)
            self.assertFalse(ownership_issue(raw,[c]))

    def test_negation_and_scope(self):
        self.assertEqual("You never lost your flute.",report("I never lost my flute.").text)
        claims = (report("I left my coat beside the mirror."),)
        self.assertFalse(ownership_issue("I left my pen at home.",claims))
        self.assertFalse(ownership_issue("I don't know who left the coat.",claims))
        self.assertFalse(ownership_issue("My records mention the school. Your coat is there.",claims))


class Quantities(TestCase):
    def setUp(self):
        self.state = SessionFacts()
        self.state.commit("I have 5 red tickets and 9 blue tickets. How many in total?")

    def test_preview_is_pure(self):
        status = self.state.select("Actually 7 red tickets. If we give away 2, how many are left?")
        self.assertIn("red tickets=7",status.text)
        self.assertIn("blue tickets=9",status.text)
        self.assertIn("16-2=14",status.text)
        self.assertEqual(1,len(self.state.revisions))
        self.assertIn("red tickets=5",self.state.select("Total?").text)

    def test_identity_of_untouched_entry(self):
        self.state.commit("Corrección, son 4 boletos azules.")
        self.state.commit("Actually the red tickets are 3.")
        a,b,c = self.state.revisions
        self.assertIs(a.entries[0],b.entries[0])
        self.assertIs(b.entries[1],c.entries[1])
        self.assertEqual(a.revision,b.entries[1].previous)
        self.assertEqual("red tickets=3, blue tickets=4. Sum=7",self.state.select("Total?").text)

    def test_ellipsis_and_conditional(self):
        self.state.commit("Para el picnic llevo 8 empanadas de queso y 7 de pollo. ¿Cuántas llevo en total?")
        q = "En realidad son 4 de pollo. Si comemos 3 entre todos, ¿cuántas quedan?"
        self.assertIn("12-3=9",self.state.select(q).text)
        self.state.commit(q)
        self.assertIn("Sum=12",self.state.select("¿Cuántas empanadas hay?").text)

    def test_topic_and_reopening(self):
        self.state.commit("Cambio de tema. Tengo 2 cajas blancas y 3 negras.")
        self.assertFalse(self.state.select("What do the colors of a rainbow mean?").text)
        self.assertIn("Sum=14", self.state.select("Earlier, how many tickets?").text)
        self.assertFalse(self.state.select("New topic. What is the total?").text)

    def test_no_unconditional_projection(self):
        for q in ("Correction: 22 tickets.", "Correction: no red tickets.",
                  "Correction: 5.2 red tickets.", "Correction: 2 or 3 blue tickets.",
                  "Suppose I have 3 red tickets and 2 blue tickets.",
                  "Do I have 20 red tickets and 50 blue tickets?",
                  "Correction: minus 2 red tickets.", "Actually, 4 more red tickets.",
                  "Correction: 3 blue bags."):
            with self.subTest(q=q):
                self.assertFalse(self.state.select(q).text)

    def test_ambiguous_correction_suppresses_stale(self):
        self.state.commit("Correction: 11 tickets.")
        self.assertFalse(self.state.select("How many tickets in total?").text)

    def test_different_units(self):
        self.state.commit("I have 7 hours and 8 minutes.")
        self.assertNotIn("Sum=",self.state.select("How many hours in total?").text)

    def test_no_cross_instance(self):
        self.state.commit("My wrench is near the patio.")
        self.assertEqual("Your wrench is near the patio.", self.state.select("Where is my wrench?").text)
        self.assertFalse(SessionFacts().select("Where is my wrench?").text)
        self.state.commit("Maybe my wrench is in the pantry.")
        self.assertEqual("Your wrench is near the patio.", self.state.select("Where is my wrench?").text)
        for i in range(26):
            self.state.commit(f"I have {i} crates and 6 tins.")
        self.assertEqual(24,len(self.state.revisions))
        self.assertFalse(self.state.select("Where is my wrench?").text)

    def test_checked_endpoint_and_suppression(self):
        probe = self.state.select("Actually 7 red tickets. How many altogether?")
        self.assertEqual(16,probe.expected)
        self.assertEqual((self.state.revisions[-1].source,),probe.superseded)
        self.assertIsNone(self.state.select("Actually 7 red tickets. How many blue tickets?").expected)
        self.state.commit("I have 4 red bags and 2 white bags. Keep one aside.")
        self.assertFalse(self.state.select("Correction: 8 white bags. Total?").superseded)


class Boundary(TestCase):
    def test_rejected_answer_does_not_erase_facts_or_enter_history(self):
        from cognitive_lab.workspace import Workspace
        w = Workspace(phase2=True)
        q = "I packed 7 wool scarves and 10 silk scarves."
        p = w.prepare(q,None,{})
        w.finish(q,p,"")
        follow = "Correction: 4 silk scarves. How many altogether?"
        self.assertIn("Sum=11",w.prepare(follow,None,{}).messages[-1]["content"])
        self.assertEqual(1,len(w.facts.revisions))
        self.assertFalse(w.history[-1]["assistant"])
