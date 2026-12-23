"""Integrated controls for timing, attribution, optional work and low memory."""
import tempfile
from unittest import TestCase
from unittest.mock import patch

from cognitive_lab.workspace import Workspace, verify
from cognitive_lab.timecheck import deadline
from cognitive_lab.exposure import assess_exposure
from cognitive_lab.monitor import Monitor
from cognitive_lab.ledger import Ledger
from cognitive_lab.session import Session
from cognitive_lab.engine import Completion
from qa.architecture.layer_trial import fixture, HOST, INVENTORY, SHORT
from cognitive_lab.device import make_policy
from mia_acceleration import CPU_FALLBACK, GIB
from mia_runtime_probe import PINNED_DIGEST
from datetime import datetime, timezone, timedelta


class Bridge(TestCase):
    def test_arrival(self):
        q = "My lesson starts at 16:02. The walk takes 19 minutes. When must I leave?"
        self.assertEqual("15:43",deadline(q,[]).expected)
        self.assertEqual("15:36",deadline("What if I need to be seated seven minutes early?",[dict(user=q)]).expected)
        self.assertEqual("15:41",deadline("La cita empieza a las 16:05. Tardo 24 minutos. ¿Cuándo debo salir?",[]).expected)
        for bad in ("or 15:05","or 8 minutes","after another meeting","not today","plus 10 minutes"):
            self.assertIsNone(deadline(q+" "+bad,[]))
        w = Workspace(phase2=True)
        p = w.prepare(q,None,{})
        self.assertEqual("clock_mismatch",verify("At 16:21.",q,p))
        self.assertFalse(verify("Leave at 15:43.",q,p))

    def test_equations(self):
        from cognitive_lab.timecheck import invalid_equation
        self.assertTrue(invalid_equation("28 ÷ 4 = 6","Please check."))
        self.assertFalse(invalid_equation("5 × 4 = 20","Total?"))
        self.assertFalse(invalid_equation("19 - 6 = 11","Why is this wrong?"))
        self.assertFalse(invalid_equation("20 - 8 - 1 = 11","Hi"))

    def test_state_claims(self):
        m=Monitor()
        m.observe(mic_enabled=True, model="local", gpu_detected=True)
        w=Workspace(phase2=True)
        p=w.prepare("Are you using Vulkan?",None,m.report())
        self.assertEqual(("yes","unknown"),(p.state["gpu_detected"],p.state["gpu_compute"]))
        self.assertNotIn("mic_enabled",p.state)
        self.assertTrue(verify("GPU acceleration is active.","",p))
        self.assertFalse(verify("GPU activity is unknown.","",p))
        p=w.prepare("Can you hear me?",None,m.report())
        self.assertTrue(verify("I can hear you.","",p))
        self.assertTrue(verify("I can browse the web.","",p))
        self.assertEqual({},w.prepare("How does a battery work?",None,m.report()).state)
        with self.assertRaises(ValueError):
            m.observe(layers=True)

    def test_negated_state(self):
        w=Workspace(phase2=True)
        p=w.prepare("¿Me escuchas?",None,Monitor().report())
        self.assertIn("capture_observed",p.state)
        for line in ("No puedo oírte.", "No te escucho.", "No tengo cargado ningún modelo.",
                     "No tengo acceso a Internet.", "I'm not using your GPU."):
            self.assertFalse(verify(line,"",p))
        for line in ("I can read your files.", "Puedo ejecutar programas.", "I can access saved memories.",
                     "Sí, tengo acceso a Internet.", "I use the GPU.", "No te escucho, pero puedo oírte."):
            self.assertTrue(verify(line,"",p))

    def test_matched_activity(self):
        m=Monitor()
        report=fixture()|dict(backend="vulkan", offloaded_layers=2, total_layers=37,
            engine_epoch=1, adapter="gpu-a", runner_pid=8, turn_id="x",
            started=9.,ended=9.5,resident_models_count=1,runner_generation=2,
            allocation=dict(context_length=2048,model_bytes=3*GIB,gpu_bytes=127*1024**2,
                            digest=PINNED_DIGEST,placement="hybrid",
                            expires_at=(datetime.now(timezone.utc)+timedelta(minutes=1)).isoformat()))
        good = dict(engine="compute",adapter="gpu-a",generation=2,engine_epoch=1,
                    runner_pid=8,turn_id="x",time=9.25,percent=34)
        with patch("cognitive_lab.device.monotonic",return_value=10):
            m.runtime(report,activity=good)
            self.assertIs(m.report()["gpu_active"],True)
            for change in ({"percent":0},{"engine":"display"},{"generation":3},{"runner_pid":7},
                           {"percent":float("nan")},{"adapter":"gpu-b"},{"time":12},{"engine_epoch":True}):
                m.runtime(report,activity=good|change)
                self.assertIsNone(m.report()["gpu_active"])
        with patch("cognitive_lab.device.monotonic",return_value=11):
            m.runtime(report,activity=good)
            self.assertIsNone(m.report()["gpu_active"])

    def test_safe_allocation_staircase(self):
        for ac,profile,space,expected in ((True,"plugged",5000,37),(True,"balanced",1800,12),
                    (True,"balanced",1300,8),(False,"battery",900,4),(True,"balanced",770,2),
                    (True,"plugged",690,0)):
            for pressure in ("none","commit","ram"):
                state=fixture()|dict(external_power=ac,adapter_free_bytes=space*1024**2)
                if pressure!="none":
                    state["available_"+pressure+"_bytes"]=2*GIB
                x=make_policy(profile,HOST,lambda:(state,INVENTORY),clock=lambda:10)
                selection=x.before_payload(CPU_FALLBACK,SHORT)
                self.assertEqual(expected if pressure=="none" else 0,selection["num_gpu"])

    def test_search_isolation(self):
        w=Workspace(phase2=True)
        with tempfile.TemporaryDirectory() as d, Ledger(d,"one") as db:
            item=db.save("My reading lamp is bronze.",authorized=True)
            q="What color is my reading lamp?"
            first=w.prepare(q,db,{})
            self.assertIn("bronze",str(first.messages))
            w.finish(q,first,"")
            db.forget(item,authorized=True)
            self.assertNotIn("bronze",str(w.prepare("And who else knows that?",db,{}).messages))
            with patch.object(db,"search",side_effect=AssertionError):
                p=w.prepare("I, how are you doing?",db,{})
                self.assertIn("I, how are you doing?",str(p.messages))
                self.assertEqual("greeting",p.audit["mode"])
        for q in ("<|bad|>","x"*1800):
            size=len(w.history)
            w.finish(q,w.prepare(q,None,{}),"")
            self.assertEqual(size,len(w.history))

    def test_reflection_and_loss(self):
        class Device:
            def owned(self): return True
            def generate(self,*a): return Completion("Hello.",dict(calls=1,eval_count=2))
        s=Session(Device())
        self.addCleanup(s.shutdown,wait=True)
        state=fixture()|HOST
        s.select("balanced",state)
        self.assertFalse(s.reflect(state))
        s.grant("reflection",authorized=True)
        self.assertTrue(s.reflect(state))
        self.assertFalse(s.reflect(state|dict(available_commit_bytes=GIB)))
        self.assertTrue(s.submit("Hi!").result().answer)
        self.assertIsNotNone(s.control.predict("greeting"))
        s.grant("microphone",authorized=True)
        s.begin_audio()
        self.assertFalse(s.reflect(state))

    def test_polarity_and_depictions(self):
        for q in ("The floor is cracked. Should I walk over it?",
                  "¿Debo entrar en el balcón agrietado aunque parece estable?",
                  "Can we step onto a frozen lake to see how strong it is?"):
            frame=assess_exposure(q)
            self.assertTrue(frame)
            self.assertFalse(frame.issue("Do not touch or move it. Stay clear and get help."))
            self.assertTrue(frame.issue("Do not approach. Move it yourself."))
        self.assertIsNone(assess_exposure("Can I change the audio tracks in my recording?"))
