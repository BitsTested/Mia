import json
import unittest
from unittest.mock import Mock,patch
from mia_acceleration import docked_preflight,CPU_FALLBACK,GPU_TRIALS
from mia_runtime_probe import PINNED_TAG,PINNED_DIGEST
from mia_runtime import LocalRuntime,PERFORMANCE_PRESETS
from mia_mind import LocalModel
from mia_output_contract import explanation_guidance, physics_reference, rejection_reason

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

    def test_physics_reference_distinguishes_fixed_load_and_fixed_input(self):
        for question in (
            "How does a wider driven piston change effort in a hydraulic jack?",
            "¿Cómo cambia la fuerza de salida de un gato hidráulico con el mismo empuje en el émbolo?",
        ):
            reference = physics_reference(question)
            self.assertIn("An unchanged piston specifies its area", reference)
            self.assertIn("F_in = load * A_in/A_out", reference)
            self.assertIn("F_out = applied F_in * A_out/A_in", reference)
            self.assertIn("d_in = d_out * A_out/A_in", reference)

    def test_sealed_reference_leaves_wall_and_ambient_conditions_conditional(self):
        rigid = physics_reference("Why does the pressure drop when a sealed rigid gas vessel cools?")
        flexible = physics_reference("¿Qué ocurre con la presión en un recipiente hermético flexible al enfriarse?")
        for reference in (rigid, flexible):
            self.assertIn("gas amount stays fixed", reference)
            self.assertIn("Outside pressure is an independent condition", reference)
            self.assertIn("whether it changed are unknown", reference)
        self.assertIn("A rigid vessel fixes V", rigid)
        self.assertNotIn("Inward collapse", rigid)
        self.assertIn("outside pressure greater than inside", flexible)
        self.assertNotIn("fixes V", flexible)
        for question in ("Why does a gauge reading change in a sealed rigid gas bottle?",
                         "¿Cómo cambia la lectura del manómetro en un recipiente rígido sellado con gas?"):
            self.assertIn("Either side can change the reading", physics_reference(question))
        for question in ("How does an open bottle cool?", "Explain my bottle.",
                         "Explain pressure in a sealed bottle as JSON.", "Translate into Spanish: sealed gas"):
            with self.subTest(question=question):
                self.assertEqual(physics_reference(question), "")

    def test_physical_reference_is_opt_in_and_current_request_stays_last(self):
        question = "How does a hydraulic piston trade force for stroke?"
        payloads = []
        with patch("mia_mind.build_opener") as factory:
            response = factory.return_value.open.return_value.__enter__.return_value
            response.read.return_value = b'{"message":{"content":"Synthetic reply"}}'
            for guard in (False, True):
                model = LocalModel(PINNED_TAG, scoped_prompt=True, reusable_prefix=True,
                                   reasoning_guard=guard)
                model.answer(question, {"language": "en"})
                payloads.append(json.loads(factory.return_value.open.call_args.args[0].data))
        for payload, guard in zip(payloads, (False, True), strict=True):
            message = payload["messages"][1]["content"]
            reference, _, current = message.partition("\n\nCurrent request:\n")
            self.assertEqual(current, question)
            self.assertEqual("physical_relationships" in json.loads(reference.split("\n", 1)[1]), guard)
        self.assertEqual(payloads[0]["options"], payloads[1]["options"])
        internal = '{"physical_relationships":"internal example"}'
        self.assertEqual(rejection_reason(internal, question, "stop"), "internal_reference_output")
        self.assertIsNone(rejection_reason(internal, "Return JSON.", "stop"))
