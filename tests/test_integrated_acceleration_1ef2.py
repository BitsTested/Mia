import unittest
from unittest.mock import Mock,patch
from mia_acceleration import docked_preflight,CPU_FALLBACK,GPU_TRIALS
from mia_runtime_probe import PINNED_TAG,PINNED_DIGEST
from mia_runtime import LocalRuntime,PERFORMANCE_PRESETS
from mia_mind import LocalModel
from mia_output_contract import explanation_guidance

class IntegratedAccelerationTests(unittest.TestCase):
    def setUp(self):
        self.host={"device":"ASUS ROG Xbox Ally (2025, Z2 A)"}
        self.report={"runtime_verified_owned":True,"external_power":True,
            "available_ram_bytes":8*1024**3,"ollama_version":"0.12.11",
            "owned_launch_vulkan_setting":"1","radeon_vulkan_discovered":True,
            "resident_models_count":0,"allocation":{"placement":"not_loaded"}}
        self.inventory={"models":[{"name":PINNED_TAG,"digest":PINNED_DIGEST}]}
    def test_preflight_and_explicit_vulkan_selection(self):
        self.assertTrue(docked_preflight(self.host,self.report,self.inventory))
        for field,val in (("external_power",False),("available_ram_bytes",None),
                          ("runtime_verified_owned",False),("ollama_version","0.0")):
            self.assertFalse(docked_preflight(self.host,{**self.report,field:val},self.inventory))
        rt=LocalRuntime();rt.verified_owned=Mock(return_value=True)
        rt.status="ready";rt.performance_snapshot=Mock(return_value=self.report)
        rt.request_vulkan=Mock()
        model=LocalModel(PINNED_TAG)
        with patch("mia_runtime._local_json",return_value=self.inventory):
            ok,detail=rt.activate_docked_acceleration(self.host,model,Mock(),Mock())
        self.assertTrue(ok,detail)
        self.assertEqual(model.runner_options,GPU_TRIALS["gpu-first-parallel"])
        self.assertTrue(model.request_policy.active)
        self.assertTrue(model.stream)
        rt.request_vulkan.assert_not_called()
    def test_external_and_busy_never_restart_or_change(self):
        rt=LocalRuntime();rt.verified_owned=Mock(return_value=False)
        rt.request_vulkan=Mock();model=LocalModel(PINNED_TAG)
        before=dict(model.runner_options)
        self.assertFalse(rt.activate_docked_acceleration(self.host,model,Mock(),Mock())[0])
        self.assertEqual(before,model.runner_options)
        rt.request_vulkan.assert_not_called()
        with model.engine_gate:
            self.assertFalse(rt.activate_docked_acceleration(self.host,model,Mock(),Mock())[0])
        rt.request_vulkan.assert_not_called()
    def test_docked_restart_and_failed_admission_latches_cpu(self):
        rt=LocalRuntime();rt.verified_owned=Mock(return_value=True);rt.status="ready"
        rt.performance_snapshot=Mock(side_effect=[{**self.report,"owned_launch_vulkan_setting":"0"},
             {**self.report,"radeon_vulkan_discovered":False}])
        rt.request_vulkan=Mock(return_value="restart fixture")
        model=LocalModel(PINNED_TAG)
        with patch("mia_runtime._local_json",return_value=self.inventory):
            ok,detail=rt.activate_docked_acceleration(self.host,model,Mock(),Mock())
        self.assertFalse(ok)
        rt.request_vulkan.assert_called_once()
        self.assertEqual(model.runner_options,CPU_FALLBACK)
        self.assertFalse(model.request_policy.active)
    def test_semantic_guidance_no_format_or_topic_hardcoding(self):
        for question in ("Why does a bell ring?", "Explica cómo se mueve una rueda."):
            rule=explanation_guidance(question)
            self.assertIn("same equation",rule)
            self.assertIn("remains fixed",rule)
        self.assertEqual(explanation_guidance("Return JSON."),"")
        self.assertEqual(explanation_guidance("Explain the result in JSON."),"")
        self.assertEqual(explanation_guidance("What is my name?"),"")
        self.assertEqual(PERFORMANCE_PRESETS["cpu-4-wide-batch"]["num_batch"],1024)
