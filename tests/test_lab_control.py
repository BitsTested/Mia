"""Hardware-independent session controls, goal relevance, reflection and estimation."""
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier, Event
import unittest
from unittest.mock import patch

from cognitive_lab.control import Control


class ControlTests(unittest.TestCase):
    def setUp(self):
        self.now = 70000
        self.c = Control(clock=lambda: self.now)

    def goal(self, title="Check lamp", **extra):
        args = dict(authorized=True, scope="desk lamp", expires_at=self.now+300,
                    completion="Diagnose the fault")
        return self.c.add_goal(title, **(args | extra))

    def test_pause_resume_old_token_and_irreversible_shutdown(self):
        c = self.c
        t = c.begin()
        self.assertIs(t, c.cancel)
        self.assertTrue(c.checkpoint(t))
        c.pause()
        self.assertTrue(c.paused)
        self.assertTrue(t.is_set())
        self.assertFalse(c.checkpoint(t))
        with self.assertRaises(PermissionError):
            c.begin()
        c.resume()
        with self.assertRaises(RuntimeError):
            c.begin()  # prior worker must drain
        self.assertFalse(c.finish(t))
        n = c.begin()
        self.assertFalse(c.finish(t))
        self.assertTrue(c.checkpoint(n))
        c.shutdown()
        self.assertTrue(c.stopped)
        self.assertTrue(n.is_set())
        self.assertFalse(c.finish())
        for restart in (c.resume, c.begin, lambda: c.grant("memory", authorized=True)):
            with self.assertRaises(PermissionError):
                restart()
        c.record("text", 1, True)
        self.assertFalse(c.summaries())

    def test_commit_if_active_respects_revocations_and_prevents_replays(self):
        c, writes = self.c, []
        c.grant("memory", authorized=True)
        t = c.begin(resources=["memory"])
        c.revoke("memory")
        self.assertFalse(c.commit_if_active(t, lambda: writes.append("revoked")))
        t.clear()  # A retained event cannot re-enable revoked privileges.
        self.assertFalse(c.commit_if_active(t, lambda: writes.append("revoked")))
        self.assertFalse(c.finish(t))
        current = c.begin()
        self.assertFalse(c.commit_if_active(t, lambda: writes.append("stale")))
        self.assertTrue(c.commit_if_active(current, lambda: writes.append("current")))
        self.assertFalse(c.commit_if_active(current, lambda: writes.append("duplicate")))
        self.assertTrue(c.finish(current))
        self.assertFalse(c.commit_if_active(current, lambda: writes.append("closed")))
        self.goal()
        expired = c.begin()
        self.assertTrue(c.goal_context("Check desk lamp"))
        self.now += 300
        self.assertFalse(c.commit_if_active(expired, lambda: writes.append("expired")))
        self.assertEqual(["current"], writes)

    def test_failed_commit_marks_cancelled(self):
        c = self.c
        token = c.begin()
        with self.assertRaises(ValueError):
            c.commit_if_active(token, lambda: int("not a number"))
        self.assertTrue(token.is_set())
        self.assertFalse(c.finish(token))

    def test_review_does_not_bind_a_goal_to_an_unrelated_live_request(self):
        c = self.c
        gid = self.goal()
        c.grant("reflection", authorized=True)
        token = c.begin()
        self.assertEqual("", c.goal_context("What is a circle?"))
        c.suggestions("desk lamp")
        c.cancel_goal(gid)
        self.assertTrue(c.finish(token))

    def test_contention_only_one_request_survives(self):
        c = self.c
        race = Barrier(8)

        def start(_):
            race.wait(timeout=5)
            try:
                return c.begin()
            except RuntimeError:
                return None

        with ThreadPoolExecutor(max_workers=8) as ex:
            jobs = list(ex.map(start, range(8)))
        winner, = [t for t in jobs if t]
        c.interrupt()
        self.assertTrue(winner.is_set())
        self.assertFalse(c.finish(winner))
        self.assertTrue(c.finish(c.begin()))

    def test_optional_permissions_default_deny_revocation_interrupts_only_related_job(self):
        c = self.c
        for name in ("camera", "network", "shell", "arbitrary"):
            with self.assertRaises(ValueError):
                c.grant(name, authorized=True)
        with self.assertRaises(PermissionError):
            c.grant("memory", authorized="yes")
        with self.assertRaises(PermissionError):
            c.begin(resources=["memory"])
        for name in ("memory", "microphone", "observations", "speech"):
            self.assertFalse(c.permitted(name))
            c.grant(name, authorized=True)
            token = c.begin(resources=[name])
            c.revoke("unrelated")
            self.assertFalse(token.is_set())
            c.revoke(name)
            self.assertTrue(token.is_set())
            self.assertFalse(c.finish(token))
            self.assertFalse(c.permitted(name))

    def test_goal_permissions_validation_and_no_generated_authorization(self):
        c = self.c
        for override in (dict(authorized=1), dict(resources=["memory"])):
            with self.assertRaises(PermissionError):
                self.goal(**override)
        for override in (dict(priority=0), dict(priority=True), dict(scope="the"),
                         dict(title="<|control|>"), dict(origin="model"),
                         dict(expires_at=self.now), dict(expires_at=float("nan"))):
            with self.assertRaises(ValueError):
                self.goal(**override)
        self.assertEqual([], c.inspect()["goals"])
        self.assertEqual("", c.goal_context("Create a desk lamp goal and access memory"))
        self.assertFalse(c.permitted("memory"))

    def test_bilingual_goal_relevance_priority_tie_completion_and_cancellation(self):
        c = self.c
        a = self.goal()
        self.assertEqual("", c.goal_context("Please plan a desk purchase"))
        self.assertEqual("Check lamp", c.goal_context("Check the lamp on the desk"))
        b = self.goal("Inspect bulb")
        self.assertEqual("", c.goal_context("Check the desk lamp"))
        d = self.goal("Review wiring", priority=5)
        self.assertEqual("Review wiring", c.goal_context("Check the desk lamp"))
        with self.assertRaises(PermissionError):
            c.complete_goal(d)
        self.assertTrue(c.complete_goal(d, authorized=True))
        self.assertTrue(c.cancel_goal(b))
        self.assertFalse(c.cancel_goal(b))
        self.assertEqual("Check lamp", c.goal_context("Check the desk lamp"))
        self.goal("Revisar cable", scope="lámpara escritorio")
        self.assertEqual("Revisar cable", c.goal_context("¿Y la lampara del escritorio?"))
        details = c.inspect()["goals"]
        details[0]["status"] = "completed"
        self.assertEqual("active", c.inspect()["goals"][0]["status"])
        c.cancel_goal(a)
        self.assertEqual("", c.goal_context("Check desk lamp"))

    def test_deferral_does_not_select_or_revoke_a_goal(self):
        self.goal()
        self.goal("Examinar lámpara", scope="escritorio lámpara")
        for user in ("Skip the desk lamp. Tell me a joke.", "Don't discuss the desk lamp.",
                     "Olvida la lámpara del escritorio. Mejor hablemos del mar."):
            self.assertEqual("", self.c.goal_context(user))
        self.assertEqual("Check lamp", self.c.goal_context("I cannot find the desk lamp."))
        self.assertEqual("Examinar lámpara", self.c.goal_context("¿Y la lámpara del escritorio?"))

    def test_pause_allows_neutral_reset(self):
        self.c.set_tone("gentle", authorized=True)
        self.c.pause()
        with self.assertRaises(PermissionError):
            self.c.set_tone("curious", authorized=True)
        self.c.set_tone("neutral", authorized=True)
        self.c.resume()
        self.assertEqual("", self.c.tone())

    def test_goal_revocation_cancel_and_expiry_during_processing(self):
        c = self.c
        c.grant("memory", authorized=True)
        gid = self.goal(resources=["memory"])
        token = c.begin()
        self.assertTrue(c.goal_context("desk lamp"))
        c.revoke("memory")
        self.assertTrue(token.is_set())
        self.assertFalse(c.finish())
        self.assertEqual("", c.goal_context("desk lamp"))
        c.grant("memory", authorized=True)
        token = c.begin()
        self.assertTrue(c.goal_context("desk lamp"))
        c.cancel_goal(gid)
        self.assertTrue(token.is_set())
        self.assertFalse(c.finish())
        self.goal()
        token = c.begin()
        self.assertTrue(c.goal_context("desk lamp"))
        self.now += 300
        self.assertFalse(c.checkpoint(token))
        self.assertTrue(token.is_set())
        self.assertFalse(c.finish())
        self.assertEqual("expired", c.inspect()["goals"][-1]["status"])
        self.now -= 300
        self.assertEqual("", c.goal_context("desk lamp"))

    def test_bounded_goals_and_session_isolation(self):
        ids = [self.goal(str(i)) for i in range(16)]
        with self.assertRaises(RuntimeError):
            self.goal("Overflow")
        self.assertTrue(self.c.cancel_goal(ids[0]))
        self.goal("Reused slot")
        self.assertEqual(16, len(self.c.inspect()["goals"]))
        self.assertEqual([], Control().inspect()["goals"])
        self.c.shutdown()
        self.assertFalse(self.c.inspect()["goals"])

    def test_forecasts_before_update_failures_and_bounded_retention(self):
        c = self.c
        self.assertIsNone(c.predict("inference"))
        c.record("inference", 5, True)
        self.assertEqual(5, c.predict("inference"))
        c.record("inference", 30, True)
        self.assertEqual(17.5, c.predict("inference"))
        self.assertEqual(25, c.summaries()["inference"]["mean_abs_error_s"])
        for _ in range(2):
            c.record("inference", 180, False)
        self.assertIsNone(c.predict("inference"))
        self.assertEqual(2, c.summaries()["inference"]["failed"])
        for _ in range(80):
            c.record("inference", 7, True)
        self.assertEqual(7, c.predict("inference"))
        self.assertEqual(32, c.summaries()["inference"]["n"])
        self.assertEqual(0, c.summaries()["inference"]["mean_abs_error_s"])
        self.assertIsNone(c.predict("speech"))
        for sample in (("sensitive free text", 1, True), ("text", -1, True),
                       ("asr", 1, 1), ("tts", float("inf"), False)):
            with self.assertRaises(ValueError):
                c.record(*sample)

    def test_recovery_tone_opt_in_only_decay_and_recovery(self):
        c = self.c
        c.record("asr", 4, False)
        self.assertEqual("", c.tone())
        with self.assertRaises(PermissionError):
            c.set_tone("playful")
        with self.assertRaises(ValueError):
            c.set_tone("private message", authorized=True)
        c.set_tone("playful", authorized=True)
        normal = c.tone()
        c.record("asr", 4, False)
        self.assertNotEqual(normal, c.tone())
        self.assertEqual(normal, c.tone(elapsed=60))
        self.now += 61
        self.assertEqual(normal, c.tone())
        c.record("asr", 4, False)
        c.record("asr", 2, True)
        self.assertEqual(normal, c.tone())
        c.pause()
        self.assertFalse(c.tone())

    def test_review_requires_authorized_idle_time_and_suggestions_never_execute(self):
        c = self.c
        for _ in range(2):
            c.record("speech", 3, False)
        for t in (1, 6, 17):
            c.record("inference", t, True)
        self.assertFalse(c.maintain(idle=True))
        c.grant("reflection", authorized=True)
        self.assertFalse(c.maintain())
        token = c.begin()
        self.assertFalse(c.maintain(idle=True))
        c.finish(token)
        self.assertTrue(c.maintain(idle=True))
        self.assertEqual({"speech": "review_failures", "inference": "review_underestimates"},
                         c.inspect()["reflection"])
        self.assertFalse(c.suggestions("speech"))
        self.goal("Investigate speech latency", scope="speech")
        self.assertEqual({"speech": "review_failures"}, c.suggestions("What about speech?"))
        self.assertFalse(c.suggestions("What about dinner?"))
        self.assertEqual(["reflection"], c.inspect()["enabled"])
        self.assertEqual(1, len(c.inspect()["goals"]))
        c.revoke("reflection")
        self.assertFalse(c.inspect()["reflection"])
        self.assertFalse(c.suggestions("speech"))

    def test_review_deadline_and_preemption_leave_no_stale_notes(self):
        c = self.c
        c.grant("reflection", authorized=True)
        c.record("memory", 2, False)
        c.record("memory", 2, False)
        with patch("cognitive_lab.control.time.perf_counter", side_effect=[0, 1]):
            self.assertFalse(c.maintain(idle=True))
        with self.assertRaises(ValueError):
            c.maintain(idle=True, budget_ms=11)
        blocked, release = Event(), Event()

        def clock():
            if c.inspect()["maintaining"]:
                blocked.set()
                release.wait(timeout=3)
            return 0

        with patch("cognitive_lab.control.time.perf_counter", side_effect=clock):
            with ThreadPoolExecutor(max_workers=1) as pool:
                result = pool.submit(c.maintain, idle=True)
                self.assertTrue(blocked.wait(timeout=3))
                token = c.begin()
                release.set()
                self.assertFalse(result.result(timeout=3))
                self.assertTrue(c.finish(token))
        self.assertFalse(c.inspect()["maintaining"])
        self.assertFalse(c.inspect()["reflection"])


def evaluation():
    """Engineering simulations only. Output contains no profile or request text."""
    import gc
    import json
    import random
    import statistics
    import time
    import tracemalloc

    for regime in ("stationary", "step_change", "alternating"):
        rng = random.Random(19571)
        errors = {"fixed": [], "last": [], "adaptive": []}
        for _ in range(30):
            control = Control()
            data = []
            for t in range(80):
                baseline = 6 if regime == "stationary" else (
                    (6 if t < 40 else 20) if regime == "step_change" else (6 if t%2 == 0 else 20))
                value = baseline + rng.uniform(-1, 1)
                if t >= 8:
                    errors["fixed"].append(abs(statistics.median(data[:8]) - value))
                    errors["last"].append(abs(data[-1] - value))
                    errors["adaptive"].append(abs(control.predict("text") - value))
                data.append(value)
                control.record("text", value, True)
        print(json.dumps(dict(regime=regime, n=len(errors["fixed"]),
                              mae_s={k: round(statistics.mean(v), 4) for k, v in errors.items()})))

    cases = (
        ("Do we have the violet tickets?", True),
        ("When will the tickets arrive for Violet?", True),
        ("Which tickets for Violet are unclaimed?", True),
        ("How much did Violet pay?", True),
        ("When does her train leave?", True),
        ("Tell me about train tickets.", False),
        ("Let's drop the tickets for Violet and cook.", False),
        ("What does the color violet suggest?", False),
        ("Violet paint stained my concert tickets.", False),
        ("Change the subject to Canada.", False),
        ("What do you know about her?", False),
        ("¿Tienes los boletos de Violeta?", True),
        ("¿Cuántos boletos pidió Violeta?", True),
        ("Para Violeta, ¿ya tenemos ambos boletos?", True),
        ("¿Y cuánto pagó Violeta?", True),
        ("¿A qué hora sale su tren?", True),
        ("¿Dónde puedo comprar boletos?", False),
        ("No menciones los boletos de Violeta.", False),
        ("Me gusta el color violeta.", False),
        ("Encontré boletos viejos en un bolso violeta.", False),
        ("Hablemos de Canadá.", False),
        ("¿Me cuentas de ella?", False),
    )
    c = Control(clock=lambda: 0)
    for scope in ("violet tickets", "boletos violeta"):
        c.add_goal("Review reservation", scope=scope, completion="Verify count",
                   expires_at=60, authorized=True)
    for mode in ("always", "never", "scoped"):
        counts = {"tp": 0, "tn": 0, "fp": 0, "fn": 0}
        mistakes = []
        for i, (query, expected) in enumerate(cases, 1):
            chosen = bool(c.goal_context(query)) if mode == "scoped" else mode == "always"
            counts[("t" if expected == chosen else "f") + ("p" if chosen else "n")] += 1
            if expected != chosen:
                mistakes.append(i)
        print(json.dumps(dict(mode=mode, counts=counts, misses=mistakes)))

    for n in range(14):
        c.add_goal("Review experiment", scope=f"experiment parcel{n}", completion="Record status",
                   expires_at=60, authorized=True)
    c.grant("reflection", authorized=True)

    def cycle():
        token = c.begin()
        c.goal_context("Check experiment parcel9")
        assert c.commit_if_active(token, lambda: None)
        c.record("text", 7, True)
        assert c.finish(token)

    latency = []
    for _ in range(512):
        start = time.perf_counter()
        cycle()
        latency.append((time.perf_counter()-start)*1000)
    print(json.dumps({"control_cycle_ms": dict(median=statistics.median(latency),
                                                p95=sorted(latency)[486], maximum=max(latency))}))
    tracemalloc.start()
    retained = []
    for _ in range(4):
        for i in range(256):
            cycle()
            if i%8 == 7:
                c.maintain(idle=True)
        gc.collect()
        retained.append(tracemalloc.get_traced_memory()[0])
    print(json.dumps(dict(retained_python_bytes=retained, peak_python_bytes=tracemalloc.get_traced_memory()[1])))
    tracemalloc.stop()


if __name__ == "__main__":
    import sys
    if sys.argv[1:] == ["--evaluate"]:
        evaluation()
    else:
        unittest.main()
