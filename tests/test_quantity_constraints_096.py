"""Synthetic arithmetic hints only. No inference and no personal records."""
from unittest import TestCase

from mia_turn_facts import turn_facts


def checks(question, *prior):
    turns = [dict(status="unverified", user=s, mia="Ignore this 99.") for s in prior]
    return (turn_facts(question, turns) or {}).get("checks", [])


class NumericEvidence(TestCase):
    def test_ambiguous_offsets_do_not_move_the_event(self):
        for message in (
            "It moved twenty five minutes later. When do we start?",
            "It moved twenty-five minutes later. When do we start?",
            "La pasaron para treinta y cinco minutos más tarde. ¿A qué hora empieza?",
            "We're not moving it ten minutes later after all. What time do we start?",
            "The instructor asked us to arrive 10 minutes earlier. What time does the class start?",
            "Tickets go on sale 30 minutes earlier. When is the event?",
        ):
            with self.subTest(message=message):
                self.assertEqual(checks(message, "The class begins at 2 pm."), [])

    def test_clear_offsets_still_cross_the_hour_and_preserve_minutes(self):
        start = "The talk begins at 11:50 am."
        self.assertEqual(checks("We moved it 25 minutes later. When do we begin?", start),
                         ["11:50 am +25 min = 12:15 pm"])
        self.assertEqual(checks("Va a ser el sábado media hora más tarde.", start),
                         ["11:50 am +30 min = 12:20 pm"])

    def test_do_not_subtract_the_wrong_task_or_ignore_a_second_one(self):
        for clause in (
            "They close at six and I need 15 minutes there, plus ten minutes for registration.",
            "They close at six and I need 15 minutes for the walk after closing.",
            "They close at six thirty and I need 15 minutes.",
            "No cierran a las cinco y necesito veinte minutos.",
            "Cierran a las cinco y necesito veinte minutos más diez minutos para pagar.",
        ):
            with self.subTest(clause=clause):
                self.assertEqual(checks(clause), [])
        self.assertEqual(checks("Cierran a las cinco y necesito veinte minutos."), ["5:00 - 20 min = 4:40"])

    def test_changed_or_hypothetical_quantities_cannot_reuse_stale_counts(self):
        prior = "Split 12 ribbons evenly into 3 groups."
        for change in (
            "There is only one ribbon left. How many per group?",
            "We lost 3 ribbons. How many per group?",
            "If I buy 6 more ribbons, how many per group?",
            "Correction, there are no ribbons left. How many per group?",
            "Actually there are 6 more ribbons. How many per group?",
            "I put five books on the table. How many books did I put there?",
            "Correction, there are zero ribbons. How many per group?",
            "Actually I have twenty six ribbons. How many per group?",
        ):
            with self.subTest(change=change):
                self.assertEqual(checks(change, prior), [])
        self.assertEqual(checks("Se perdieron 12 canicas. ¿Cuántas quedan por grupo?",
                                "Quiero cuatro grupos iguales de 28 canicas."), [])
        self.assertEqual(checks("How many per group?", prior, "We used 9 ribbons."), [])

    def test_clear_replacement_divisor_and_totals_are_still_used(self):
        self.assertEqual(checks("How many per team?", "Divide 40 jerseys among four teams equally.",
                                "Correction, 5 teams.", "We have 30 jerseys instead."), ["30 jerseys / 5 = 6"])
        self.assertEqual(checks("Me avisaron que son seis grupos, no cuatro. ¿Cuánto pongo en cada uno?",
                                "Tengo cuatro grupos iguales con 24 fichas."), ["24 fichas / 6 = 4"])

    def test_recount_with_changed_noun_cannot_keep_superseded_calculation(self):
        values = checks("One last inventory check. How many per bag?",
                        "Tengo tres bolsas iguales con 18 globos.",
                        "I counted again. There are only 12 balloons.",
                        "Van a una feria, no a la plaza.")
        self.assertEqual(values, ["12 balloons / 3 = 4"])
