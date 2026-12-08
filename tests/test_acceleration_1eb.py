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
