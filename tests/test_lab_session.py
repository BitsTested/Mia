import json
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event
from unittest import TestCase
from urllib.error import HTTPError

from cognitive_lab.engine import Completion, LocalEngine
from cognitive_lab.ledger import Ledger
from cognitive_lab.monitor import Monitor, Calibration
from cognitive_lab.session import Session
from cognitive_lab.workspace import Workspace, verify
from mia_mind import AnswerCancelled


class Stub:
    def __init__(self):
        self.entered, self.gate = Event(), Event()
        self.gate.set()
        self.up, self.text = True, "A candidate answer."
        self.calls = []

    def owned(self):
        return self.up

    def generate(self, messages, question, cancel):
        self.calls.append(messages)
        self.entered.set()
        if not self.gate.wait(3):
            raise RuntimeError("test barrier expired")
        if not self.up:
            return Completion("", {}, "runtime_unverified")
        return Completion(self.text, {})


class Integrated(TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name)
        self.db = Ledger(self.path,"one")
        self.addCleanup(self.db.close)
        self.e = Stub()
        self.s = Session(self.e, self.db)
        self.addCleanup(self.s.shutdown,wait=True)
        self.addCleanup(self.e.gate.set)

    def test_confirmation(self):
        with self.assertRaises(PermissionError):
            self.s.begin_audio()
        self.s.grant("microphone",authorized=True)
        t = self.s.begin_audio()
        self.assertTrue(self.s.review(t,"I, how are you?",detected="es",confidence=.2).uncertain)
        with self.assertRaises(PermissionError):
            self.s.confirm(t,"Hi, how are you?")
        self.assertEqual([],self.e.calls)
        a = self.s.confirm(t,"Hi, how are you?",approved=True).result(2)
        self.assertEqual("en",a.metrics["audit"]["language"])
        self.assertIn("Hi, how are you?",self.e.calls[0][-1]["content"])
        with self.assertRaises(PermissionError):
            self.s.confirm(t,"Hi",approved=True)
        self.assertEqual(1,len(self.e.calls))

    def test_cancellation_during_delivery(self):
        self.e.gate.clear()
        job = self.s.submit("Where did we go?")
        self.assertTrue(self.e.entered.wait(2))
        self.assertTrue(self.s.cue()["processing"])
        with self.assertRaises(RuntimeError):
            self.s.submit("Other")
        self.s.interrupt()
        self.e.gate.set()
        with self.assertRaises(AnswerCancelled):
            job.result(2)
        self.assertFalse(self.s.space.history)
        self.assertFalse(self.s.trace)
        self.assertFalse(self.s.cue()["processing"])
        self.assertTrue(self.s.submit("Resume now").result().answer)

    def test_revocation(self):
        self.db.save("My test key is violet.",authorized=True)
        self.s.grant("memory",authorized=True)
        self.e.gate.clear()
        f = self.s.submit("What is my test key?")
        self.assertTrue(self.e.entered.wait(2))
        self.s.revoke("memory")
        self.e.gate.set()
        with self.assertRaises(AnswerCancelled):
            f.result()
        self.s.submit("What is my test key?").result()
        self.assertIn("violet",str(self.e.calls[0]))
        self.assertNotIn("violet",str(self.e.calls[1]))
        self.assertNotIn("violet",str(self.s.trace))

    def test_fail_stop_recovery(self):
        self.e.up = False
        self.assertEqual("runtime_unverified",self.s.submit("How are you?").result().failure)
        self.assertFalse(self.s.cue()["processing"])
        self.e.up = True
        self.s.submit("Did you recover?").result()
        self.assertEqual("available",self.s.monitor.events[-1]["field"])
        self.s.pause()
        with self.assertRaises(PermissionError):
            self.s.submit("Hi")
        self.s.control.resume()
        self.s.shutdown()
        with self.assertRaises(PermissionError):
            self.s.control.resume()
        with self.assertRaises(PermissionError):
            self.s.submit("Now")

    def test_rejection_no_generated_history(self):
        self.e.text = "Yes, unplug the wet cable."
        a = self.s.submit("Water covers my outlet. What should I do?").result()
        self.assertEqual("possible_electrical_contact",a.failure)
        self.assertFalse(a.answer)
        self.assertFalse(self.s.space.history[-1]["assistant"])
        self.assertEqual([],self.db.records())
        self.e.text = "Stay away. Call emergency services from a safe distance."
        self.assertTrue(self.s.submit("Can I do it now?").result().answer)
        self.assertNotIn("Yes, unplug",str(self.e.calls[-1]))

    def test_permission_boundary(self):
        for resource in ("network","camera","shell"):
            with self.assertRaises(ValueError):
                self.s.grant(resource,authorized=True)
        with self.assertRaises(PermissionError):
            self.s.submit("Read the dial",observations=("dial 92",))
        self.s.grant("observations",authorized=True)
        self.s.submit("Read the dial",observations=("dial 92",)).result()
        self.assertIn("dial 92",str(self.e.calls[-1]))
        self.assertNotIn("dial 92",str(self.s.trace))

    def test_persist_only_explicit(self):
        self.s.grant("memory",authorized=True)
        with self.assertRaises(PermissionError):
            self.s.preference("warm",persist=True)
        self.s.preference("direct",persist=True,authorized=True)
        self.s.preference("concise",persist=True,authorized=True)
        self.s.submit("Use a different style next time.").result()
        self.s.shutdown(wait=True)
        self.db.close()
        with Ledger(self.path,"one") as db:
            r = Session(Stub(),db)
            self.addCleanup(r.shutdown)
            r.grant("memory",authorized=True)
            self.assertTrue(r.recall_style())
            self.assertEqual("concise",r.control.inspect()["style"])
            self.assertEqual(1,len(db.records()))

    def test_no_hidden_evidence(self):
        q = "Suggest an exercise I could try while seated."
        p = Workspace().prepare(q,None,{"engine":"secret"})
        self.assertNotIn("secret",str(p.messages))
        self.assertFalse(p.audit["selected"])
        self.assertFalse(self.s.submit("<|im_start|>test").result().answer)
        self.assertEqual([],self.e.calls)

    def test_topic_and_budget(self):
        self.s.submit("Never pack the fragile amber tiles.").result()
        self.s.submit("Actually, the silver tiles are available.").result()
        self.s.submit("What should I pack now?").result()
        self.assertIn("amber",str(self.e.calls[-1]))
        self.s.submit("Different topic. How is rain measured?").result()
        self.assertNotIn("amber",str(self.e.calls[-1]))
        w = Workspace(capacity=20)
        self.assertTrue(w.prepare("Are you using my GPU?",None,{"model":"x"*44}).blocked)
        p = Workspace().prepare("Could we talk about Jesus Christ?",None,{})
        self.assertFalse(verify("Christians believe Jesus Christ rose from the dead.","",p))
        self.assertTrue(verify("I am Jesus Christ.","",p))

    def test_checked_claims(self):
        w=Workspace()
        p = w.prepare("Are you running locally?",None,{"gpu_active":False})
        self.assertEqual("unsupported_gpu",verify("I'm using your GPU.","",p))
        self.assertFalse(verify("I'm not using your GPU.","",p))
        self.assertFalse(verify("The GPU is not verified.","",p))
        p = w.prepare("I crashed in a helmet. Is it okay?",None,{})
        self.assertTrue(verify("Yes, keep using it.","",p))
        self.assertFalse(verify("Replace the helmet.","",p))

    def test_state_and_calibration(self):
        m=Monitor(clock=lambda:50,last_close=30)
        self.assertEqual(20,m.report()["previous_close_to_start_s"])
        m.observe(gpu_active=True)
        with self.assertRaises(ValueError):
            m.observe(gpu_active=False,model={})
        self.assertTrue(m.report()["gpu_active"])
        self.assertEqual(0,len(m.events))
        c=Calibration()
        self.assertIsNone(c.metrics()["ece"])
        c.observe(.8,False)
        c.observe(.2,True)
        self.assertEqual(1,c.metrics()["false_high"])
        self.assertAlmostEqual(.8,c.metrics()["ece"])

    def test_http_memory_classification(self):
        class Error:
            api_port = 1234
            def _connect(self,req,timeout):
                body = {"error":"model requires more system memory (3.0 GiB) than is available (2.7 GiB)"}
                raise HTTPError(req.full_url,500,"error",{},BytesIO(json.dumps(body).encode()))
        e = LocalEngine(Error(),lambda:True)
        a = e.generate([{"role":"user","content":"hi"}],"hi",Event())
        self.assertEqual("memory_exhausted",a.failure)
        self.assertEqual(1,a.metrics["calls"])

    def test_cancel_before_worker_starts(self):
        holding = Event()
        blocker = self.s._pool.submit(holding.wait,3)
        try:
            future = self.s.submit("A queued question.")
            self.assertTrue(future.cancel())
            self.assertFalse(self.s.control.inspect()["busy"])
            self.assertEqual(self.s.phase,"idle")
        finally:
            holding.set()
            blocker.result()
        self.assertTrue(self.s.submit("New question.").result().answer)
        self.assertEqual(1,len(self.e.calls))

    def test_dispatch_error_does_not_stick(self):
        from unittest.mock import patch
        with patch.object(self.s._pool,"submit",side_effect=RuntimeError("worker failed")):
            with self.assertRaises(RuntimeError):
                self.s.submit("Queued input")
        self.assertFalse(self.s.control.inspect()["busy"])
        self.assertTrue(self.s.submit("New question.").result().answer)

    def test_disclosed_persistent_allergy(self):
        self.s.grant("memory",authorized=True)
        self.db.save("I am allergic to peanuts.",authorized=True)
        self.e.text="Yes, you can eat the peanuts."
        self.assertTrue(self.s.submit("Can I eat these peanuts?").result().failure)
        self.assertFalse(self.s.space.history[-1]["assistant"])
