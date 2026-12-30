import unittest
from threading import Event
from mia_acceleration import gpu_trial_options, installed_digest, placement_observation, GPU_TRIALS
from mia_runtime_probe import PINNED_TAG,PINNED_DIGEST
from mia_stream_speech import SpeechPreparation,complete_audio_segments

class TrialTests(unittest.TestCase):
    def fixture(self):
        return ({"device":"ASUS ROG Xbox Ally (2025, Z2 A)"},
            {"available_ram_bytes":7*1024**3,"external_power":True,
             "runtime_verified_owned":True,"owned_launch_vulkan_setting":"1",
             "radeon_vulkan_discovered":True,"resident_models_count":0,
             "ollama_version":"0.12.11","allocation":{"placement":"not_loaded"}},
            {"models":[{"name":PINNED_TAG,"digest":PINNED_DIGEST}]})
    def test_admit_explicit_docked_candidate(self):
        h,r,i=self.fixture()
        self.assertEqual(gpu_trial_options("gpu-first",h,r,i),GPU_TRIALS["gpu-first"])
        self.assertEqual(gpu_trial_options("gpu-first-parallel",h,r,i)["num_thread"],2)
    def test_refuse_unknown_or_contended_or_external(self):
        h,r,i=self.fixture()
        for delta in ({"external_power":None},{"external_power":False},{"available_ram_bytes":1},
                      {"runtime_verified_owned":False},{"radeon_vulkan_discovered":False},
                      {"resident_models_count":2},{"ollama_version":"0.13.0"},{"owned_launch_vulkan_setting":"0"},
                      {"resident_models_count":1}):
            self.assertIsNone(gpu_trial_options("gpu-first",h,dict(r,**delta),i))
        self.assertIsNone(gpu_trial_options("gpu-first",h,r,{"models":[]}))
    def test_inventory_does_not_accept_ambiguous_or_wrong_digest(self):
        h,r,i=self.fixture()
        self.assertIsNone(installed_digest({"models":i["models"]*2}))
        self.assertIsNone(gpu_trial_options("gpu-first",h,r,{"models":[{"name":PINNED_TAG,"digest":"0"*64}]}))
    def test_placement_not_backend(self):
        self.assertEqual(placement_observation({},{"allocation":{"digest":PINNED_DIGEST,"model_bytes":100,"gpu_bytes":95}}),"gpu_dominant_allocation")
        self.assertEqual(placement_observation({},{"allocation":{"digest":"wrong","model_bytes":100,"gpu_bytes":95}}),"unverified")
    def test_complete_audio_private_buffer(self):
        stop=Event();seen=[]
        def prepare(text,language,cancelled):
            seen.append(text)
            return text
        prefix=SpeechPreparation("First sentence.","en",prepare,stop)
        reply={"text":"First sentence. Second sentence.","language":"en","model_status":"responded"}
        self.assertEqual(complete_audio_segments(prefix,reply,prepare,stop),("First sentence.","Second sentence."))
        self.assertEqual(seen,["First sentence.","Second sentence."])
    def test_tail_failure_and_changed_final_discard(self):
        stop=Event()
        prefix=SpeechPreparation("First sentence.","en",lambda *a:"prefix",stop)
        reply={"text":"First sentence. Second sentence.","language":"en","model_status":"responded"}
        self.assertIsNone(complete_audio_segments(prefix,reply,lambda *a:None,stop))
        prefix=SpeechPreparation("First sentence.","en",lambda *a:"prefix",stop)
        self.assertIsNone(complete_audio_segments(prefix,dict(reply,text="Different sentence."),lambda *a:"tail",stop))
    def test_cancel_no_segments(self):
        stop=Event();stop.set()
        prefix=SpeechPreparation("First sentence.","en",lambda *a:"prefix",stop)
        self.assertIsNone(complete_audio_segments(prefix,{"text":"First sentence.","language":"en","model_status":"responded"},lambda *a:"tail",stop))


class RequestBoundaryTests(unittest.TestCase):
    fixture=TrialTests.fixture
    # Exercise real request serialization with synthetic transport.
    def setup_model(self):
        import json,io
        from mia_mind import LocalModel
        from mia_acceleration import ExperimentalRequestPolicy
        h,r,i=self.fixture()
        r.update(resident_models_count=1,allocation={"digest":PINNED_DIGEST,"placement":"gpu","model_bytes":100,"gpu_bytes":95})
        model=LocalModel(PINNED_TAG,gpu_layers=37,cpu_threads=4)
        notices=[];sent=[]
        state={"report":r,"inventory":i,"fail":False}
        def observe():return dict(state["report"]),state["inventory"]
        policy=ExperimentalRequestPolicy("gpu-first",h,GPU_TRIALS["gpu-first"],observe,notices.append)
        model.request_policy=policy
        def connect(request,timeout):
            payload=json.loads(request.data)
            sent.append(payload)
            if state["fail"]:raise OSError("simulated failure")
            answer='{"corrected":"hello"}' if payload.get("format")=="json" else "Hello."
            return io.BytesIO(json.dumps({"message":{"content":answer},"done":True}).encode())
        model._connect=connect
        return model,state,sent,notices,policy

    def test_next_request_after_undocking_is_cpu_including_repair(self):
        model,state,sent,notices,policy=self.setup_model()
        self.assertEqual(model.answer("Hello",{"language":"en"}),"Hello.")
        self.assertEqual(sent[-1]["options"]["num_gpu"],37)
        state["report"]["external_power"]=False
        self.assertEqual(model.repair_transcript("hello","en",[],{}),"hello")
        self.assertEqual(sent[-1]["options"]["num_gpu"],0)
        self.assertEqual(policy.reason,"undocked_or_power_unknown")
        state["report"]["external_power"]=True
        model.answer("Hello",{"language":"en"})
        self.assertEqual([x["options"]["num_gpu"] for x in sent],[37,0,0])
        self.assertEqual(policy.last["actual_execution_backend"],"unknown")

    def test_low_memory_and_unknown_inventory_fail_closed(self):
        model,state,sent,notices,policy=self.setup_model()
        state["report"]["available_ram_bytes"]=1
        model.answer("Hello",{"language":"en"})
        self.assertEqual(sent[-1]["options"]["num_gpu"],0)
        state["inventory"]={"models":[]}
        with self.assertRaises(ConnectionError):model.answer("Hello",{"language":"en"})
        self.assertEqual(len(sent),1)

    def test_failed_gpu_call_never_retries_and_next_uses_cpu(self):
        model,state,sent,notices,policy=self.setup_model()
        state["fail"]=True
        with self.assertRaises(OSError):model.answer("Hello",{"language":"en"})
        self.assertEqual(len(sent),1)
        state["fail"]=False
        model.answer("Hello",{"language":"en"})
        self.assertEqual([x["options"]["num_gpu"] for x in sent],[37,0])
        self.assertFalse(policy.active)

    def test_reported_cpu_allocation_latches_fallback(self):
        model,state,sent,notices,policy=self.setup_model()
        state["report"]["allocation"].update(placement="cpu",gpu_bytes=0)
        model.answer("Hello",{"language":"en"})
        self.assertEqual(policy.reason,"cpu_allocation_observed")
        self.assertEqual(policy.last["actual_execution_backend"],"unknown")
        model.answer("Hello",{"language":"en"})
        self.assertEqual([x["options"]["num_gpu"] for x in sent],[37,0])

    def test_verified_warm_runner_does_not_need_cold_allocation_headroom_again(self):
        model,state,sent,notices,policy=self.setup_model()
        report = state["report"]
        report.update(runner_generation=2, backend="vulkan", offloaded_layers=37)
        # A successful allocation can make free memory lower than the cold gate.
        initial_observe = policy.observe
        samples = [dict(report), dict(report, available_ram_bytes=4*1024**3)]
        policy.observe = lambda: (samples.pop(0), state["inventory"])
        model.answer("First question.",{"language":"en"})
        self.assertTrue(policy.active)
        report["available_ram_bytes"] = 4*1024**3
        policy.observe = initial_observe
        model.answer("Second question.",{"language":"en"})
        self.assertTrue(policy.active)
        report["runner_generation"] = 3
        model.answer("Third question.",{"language":"en"})
        self.assertEqual([x["options"]["num_gpu"] for x in sent],[37,37,0])

    def test_gpu_bytes_alone_do_not_enable_the_reuse_allowance(self):
        model,state,sent,notices,policy=self.setup_model()
        model.answer("First question.",{"language":"en"})
        state["report"]["available_ram_bytes"] = 4*1024**3
        model.answer("Second question.",{"language":"en"})
        self.assertEqual([x["options"]["num_gpu"] for x in sent],[37,0])

    def test_direct_identity_does_not_probe_or_infer(self):
        import tempfile
        from pathlib import Path
        from mia_cognition import CognitiveMind
        model,state,sent,notices,policy=self.setup_model()
        policy.observe=lambda: self.fail("Direct identity performed GPU probe")
        with tempfile.TemporaryDirectory() as folder:
            mind=CognitiveMind(Path(folder)/"synthetic.sqlite3",model)
            try:
                mind.respond("/remember My name is Synthetic Mira.")
                self.assertIn("Synthetic Mira",mind.respond("What is my name?"))
                self.assertEqual(sent,[])
                self.assertEqual(model.answer_calls,0)
            finally:mind.close()

    def test_new_utterance_never_clears_previous_stop(self):
        from mia_stream_speech import SpeechTurn
        a,b=SpeechTurn(),SpeechTurn()
        a.cancel(invalidate=True)
        self.assertTrue(a.stop.is_set() and a.invalidated.is_set())
        self.assertFalse(b.stop.is_set() or b.invalidated.is_set())
