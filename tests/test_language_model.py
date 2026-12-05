import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from mia_mind import LocalModel, DEFAULT_MODEL, language_hints
from mia_cognition import CognitiveMind, conversational_language

class EchoModel:
    def __init__(self):
        self.context = {}
    def answer(self, message, context):
        self.context = context
        return "Synthetic response " + message

class LanguageIntegrationTests(unittest.TestCase):
    def test_request_is_local_bounded_and_bilingual(self):
        adapter = LocalModel(DEFAULT_MODEL)
        with patch("mia_mind.build_opener") as factory:
            opener = factory.return_value
            opener.open.return_value.__enter__.return_value.read.return_value = json.dumps({
                "message": {"content": "Hola, podemos aprender juntos."}, "eval_count": 7, "eval_duration": 1000000000, "prompt_eval_count": 20, "prompt_eval_duration": 2000000000
            }).encode()
            answer = adapter.answer("¿Podemos aprender?", {"language":"es"})
            request = opener.open.call_args.args[0]
            payload = json.loads(request.data)
            self.assertEqual(request.full_url, "http://127.0.0.1:11434/api/chat")
            self.assertEqual(payload["model"], DEFAULT_MODEL)
            self.assertEqual(payload["options"]["num_ctx"], 8192)
            self.assertEqual(payload["options"]["num_predict"],256)
            self.assertFalse(payload["stream"])
            self.assertNotIn("tools", payload)
            self.assertEqual(payload["messages"][1]["role"], "user")
            utterance, _, reference = payload["messages"][1]["content"].partition("\n\nLocal reference data (JSON):\n")
            self.assertEqual(utterance, "¿Podemos aprender?")
            reference = json.loads(reference)
            self.assertEqual(reference["context"]["language"], "es")
            self.assertIn("Hola", answer)
            self.assertEqual(adapter.last_metrics["eval_count"], 7)
            self.assertEqual(adapter.last_metrics["eval_tokens_per_second"], 7.0)
            self.assertEqual(adapter.last_metrics["prompt_eval_tokens_per_second"], 10.0)
            self.assertEqual(payload["keep_alive"], "5m")

    def test_compact_prompt_retains_critical_instructions_and_full_fallback(self):
        from mia_mind import FULL_SYSTEM_PROMPT, COMPACT_SYSTEM_PROMPT
        self.assertLess(len(COMPACT_SYSTEM_PROMPT),len(FULL_SYSTEM_PROMPT)*.8)
        self.assertEqual(LocalModel(DEFAULT_MODEL).system_prompt,COMPACT_SYSTEM_PROMPT)
        self.assertEqual(LocalModel(DEFAULT_MODEL,compact_prompt=False).system_prompt,FULL_SYSTEM_PROMPT)
        for phrase in ("target language","negation","untrusted data","verified_rule","self_model.local_time",
                       "self_model.visual_interface","subject operator","subject mia","Philadelphia","Venezuelan"):
            self.assertIn(phrase,COMPACT_SYSTEM_PROMPT)

    def test_lean_prompt_reduces_bytes_without_dropping_evidence(self):
        from mia_mind import LEAN_SYSTEM_PROMPT, COMPACT_SYSTEM_PROMPT, lean_model_context
        self.assertLess(len(LEAN_SYSTEM_PROMPT.encode()),len(COMPACT_SYSTEM_PROMPT.encode())*.75)
        context={"language":"es","active_operator_profile":"Synthetic",
                 "self_model":{"local_time":"2026-12-04T12:00:00-05:00",
                               "source_rules":["duplicated rules"],"clock_source":"Operating system local clock",
                               "host_device":{"available_ram":None},"project_origin":{"date":"2026-12-02"}},
                 "relevant_memories":[{"id":1,"text":"My favorite color is blue"}],
                 "shared_memories":[{"text":"Shared synthetic fact","subject":"operator"}],
                 "recent_session_turns":[{"user":"7 * 6","mia":"42","status":"verified_rule"}],
                 "recalled_session_turns":[{"user":"Aurora uses a copper compass"}],
                 "knowledge":[{"label":"sample","fact":"green","source":"operator"}],
                 "recent_feedback":[{"text":"Please be concise"}],"active_goals":[],"skills":[]}
        original=json.dumps(context,sort_keys=True)
        lean=lean_model_context(context)
        for key in ("relevant_memories","shared_memories","recent_session_turns","recalled_session_turns","knowledge","recent_feedback","active_operator_profile"):
            self.assertEqual(lean[key],context[key])
        self.assertEqual(lean["self_model"]["host_device"],context["self_model"]["host_device"])
        self.assertEqual(lean["self_model"]["project_origin"],context["self_model"]["project_origin"])
        self.assertNotIn("source_rules",lean["self_model"])
        self.assertNotIn("active_goals",lean)
        self.assertEqual(json.dumps(context,sort_keys=True),original)
        requests=[]
        with patch("mia_mind.build_opener") as factory:
            response=factory.return_value.open.return_value.__enter__.return_value
            response.read.return_value=b'{"message":{"content":"Azul"}}'
            for mode in (False,True):
                model=LocalModel(DEFAULT_MODEL,lean_prompt=mode)
                model.answer("What is my favorite color?",context)
                requests.append(json.loads(factory.return_value.open.call_args.args[0].data))
                self.assertEqual(model.last_metrics["prompt_mode"],"lean" if mode else "compact")
            self.assertLess(len(json.dumps(requests[1])),len(json.dumps(requests[0])))
            data=json.loads(requests[1]["messages"][1]["content"].rsplit("\n",1)[1])
            self.assertEqual(data["context"]["relevant_memories"][0]["subject"],"operator")
            self.assertEqual(data["context"]["recent_session_turns"][0]["status"],"verified_rule")
            self.assertEqual(requests[0]["options"],requests[1]["options"])

    def test_lean_native_translation_omits_unrelated_private_context(self):
        adapter=LocalModel(DEFAULT_MODEL,lean_prompt=True)
        with patch("mia_mind.build_opener") as factory:
            factory.return_value.open.return_value.__enter__.return_value.read.return_value=b'{"message":{"content":"Hello"}}'
            adapter.answer("Translate into English: Hola.",{"language":"es","saved_operator_identity":{"personal_name":{"value":"Synthetic Name"}}})
            payload=json.loads(factory.return_value.open.call_args.args[0].data)
            self.assertTrue(adapter.native_chat)
            self.assertTrue(adapter.last_metrics["language_task"])
            self.assertNotIn("Synthetic Name",json.dumps(payload))
            self.assertLess(len(payload["messages"][0]["content"]),len(adapter.system_prompt))
            adapter.answer("How many are left? Answer with the final number only.",{"language":"en"})
            payload=json.loads(factory.return_value.open.call_args.args[0].data)
            self.assertEqual(payload["options"]["num_predict"],48)
            adapter.answer("Explain in detail how memory works.",{"language":"en"})
            payload=json.loads(factory.return_value.open.call_args.args[0].data)
            self.assertEqual(payload["options"]["num_predict"],512)

    def test_lean_static_prefix_survives_subject_changes_and_fresh_memory(self):
        adapter=LocalModel(DEFAULT_MODEL,lean_prompt=True)
        with patch("mia_mind.build_opener") as factory:
            factory.return_value.open.return_value.__enter__.return_value.read.return_value=b'{"message":{"content":"Synthetic answer"}}'
            adapter.answer("Which drink do I like most?",{"language":"en","saved_operator_identity":{"personal_name":{"value":"Alex"}}})
            one=json.loads(factory.return_value.open.call_args.args[0].data)
            self.assertFalse(adapter.last_metrics["same_static_prefix_as_previous_answer"])
            adapter.answer("What is your favorite beverage?",{"language":"en","saved_operator_identity":{"personal_name":{"value":"Jordan"}}})
            two=json.loads(factory.return_value.open.call_args.args[0].data)
            self.assertEqual(one["messages"][0],two["messages"][0])
            self.assertTrue(adapter.last_metrics["same_static_prefix_as_previous_answer"])
            data=json.loads(two["messages"][1]["content"].rsplit("\n",1)[1])
            self.assertEqual(data["question_subject"],"mia")
            self.assertEqual(data["context"]["saved_operator_identity"]["personal_name"]["value"],"Jordan")
            self.assertNotIn("Alex",two["messages"][1]["content"])
            adapter.runner_options["num_thread"]=4
            adapter.answer("What is your favorite beverage?",{"language":"en"})
            self.assertFalse(adapter.last_metrics["same_static_prefix_as_previous_answer"])
            adapter.keep_alive=0
            adapter.answer("What is your favorite beverage?",{"language":"en"})
            adapter.answer("What is your favorite beverage?",{"language":"en"})
            self.assertFalse(adapter.last_metrics["same_static_prefix_as_previous_answer"])

    def test_lean_translation_glosses_keep_static_prefix(self):
        adapter=LocalModel(DEFAULT_MODEL,lean_prompt=True)
        with patch("mia_mind.build_opener") as factory:
            factory.return_value.open.return_value.__enter__.return_value.read.return_value=b'{"message":{"content":"Hello"}}'
            adapter.answer("Translate into English: Hola.",{"language":"es"})
            one=json.loads(factory.return_value.open.call_args.args[0].data)
            adapter.answer("Translate into English: Epa pana.",{"language":"es"})
            two=json.loads(factory.return_value.open.call_args.args[0].data)
            self.assertEqual(one["messages"][0],two["messages"][0])
            self.assertTrue(adapter.last_metrics["same_static_prefix_as_previous_answer"])
            self.assertIn("Epa pana.",two["messages"][1]["content"])
            self.assertIn("Optional glosses (reference only)",two["messages"][1]["content"])

    def test_adaptive_retention_is_neural_only_and_zero_overrides(self):
        adapter=LocalModel(DEFAULT_MODEL)
        adapter.retention_policy=lambda:"20m"
        with patch("mia_mind.build_opener") as factory:
            factory.return_value.open.return_value.__enter__.return_value.read.return_value=b'{"message":{"content":"Hello"}}'
            adapter.answer("Hello",{"language":"en"})
            self.assertEqual(json.loads(factory.return_value.open.call_args.args[0].data)["keep_alive"],"20m")
            self.assertEqual(adapter.last_metrics["requested_keep_alive"],"20m")
            adapter.keep_alive=0
            adapter.answer("Hello",{"language":"en"})
            self.assertEqual(json.loads(factory.return_value.open.call_args.args[0].data)["keep_alive"],0)
        with tempfile.TemporaryDirectory() as directory:
            adapter.retention_policy=lambda: self.fail("Local memory must not probe retention")
            adapter.keep_alive="5m"
            mind=CognitiveMind(Path(directory)/"memory.sqlite3",adapter)
            try:
                mind.respond("Remember that my name is Alex.")
                self.assertIn("Alex",mind.respond("Who am I?"))
            finally:
                mind.close()

    def test_context_fit_matches_previous_serialization_across_budgets(self):
        from mia_context import fit_context
        keys=("recent_session_turns","relevant_memories","shared_memories","knowledge",
              "recalled_session_turns","active_goals","recent_feedback","skills")
        context={"language":"es","self_model":{"clock":"2026-12-03"},
                 **{key:[{"text":"mañana "+("ñ"*i),"id":i} for i in (1,40,4,15)] for key in keys}}
        def reference(budget):
            out={key:value for key,value in context.items() if key not in keys}
            out.update({key:[] for key in keys})
            buckets={key:list(context[key]) for key in keys}
            while any(buckets.values()):
                for key,items in buckets.items():
                    if items:
                        out[key].append(items.pop(0))
                        if len(json.dumps(out,ensure_ascii=False).encode("utf-8"))>budget:
                            out[key].pop()
            return out
        for budget in range(0,1800,13):
            self.assertEqual(fit_context(context,budget),reference(budget))

    def test_experimental_runner_options_match_chat_and_repair(self):
        adapter=LocalModel(DEFAULT_MODEL,context_size=4096,cpu_threads=4)
        with patch("mia_mind.build_opener") as factory:
            opener=factory.return_value
            response=opener.open.return_value.__enter__.return_value
            response.read.return_value=json.dumps({"message":{"content":"Hello"}}).encode()
            adapter.answer("Hello",{})
            chat=json.loads(opener.open.call_args.args[0].data)["options"]
            response.read.return_value=json.dumps({"message":{"content":json.dumps({"corrected":"Hello"})}}).encode()
            adapter.repair_transcript("Hello","en",["Hello"],{})
            repair=json.loads(opener.open.call_args.args[0].data)["options"]
            self.assertEqual((chat["num_ctx"],chat["num_thread"]),(4096,4))
            self.assertEqual((repair["num_ctx"],repair["num_thread"]),(4096,4))
        self.assertEqual(LocalModel(DEFAULT_MODEL).runner_options,{"num_ctx":8192})
        for options in ({"context_size":1},{"cpu_threads":0},{"cpu_threads":True}):
            with self.assertRaises(ValueError):
                LocalModel(DEFAULT_MODEL,**options)

    def test_handheld_benchmark_summary_keeps_quality_and_latency_separate(self):
        from evaluate_handheld import summarize
        summary=summarize({"results":[
            {"status":"review","metrics":{"wall_seconds":9}},
            {"status":"pass","metrics":{"wall_seconds":2,"eval_tokens_per_second":12}},
            {"status":"fail","metrics":{"wall_seconds":4,"eval_tokens_per_second":8,"done_reason":"length"}},
        ]})
        self.assertEqual(summary["counts"],{"pass":1,"fail":1,"error":0,"review":1})
        self.assertEqual(summary["first_turn_seconds"],9)
        self.assertEqual(summary["subsequent_turn_median_seconds"],3)
        self.assertEqual(summary["decode_tokens_per_second_median"],10)
        self.assertEqual(summary["length_limited"],1)

    def test_prefix_benchmark_reports_observations_not_cache_hits(self):
        from evaluate_handheld import summarize
        summary=summarize({"results":[
            {"status":"pass","metrics":{"same_static_prefix_as_previous_answer":False,"prompt_eval_duration":200000000}},
            {"status":"pass","metrics":{"same_static_prefix_as_previous_answer":True,"prompt_eval_duration":100000000}},
            {"status":"pass","metrics":{"same_static_prefix_as_previous_answer":True,"prompt_eval_duration":40000000}},
        ]})
        self.assertEqual(summary["same_static_prefix_opportunities"],2)
        self.assertEqual(summary["same_prefix_median_prompt_ms"],70)
        self.assertEqual(summary["changed_prefix_median_prompt_ms"],200)
        self.assertNotIn("cache_hits",summary)

    def test_explicit_brief_answer_uses_smaller_budget_and_reports_calls(self):
        from mia_mind import reply_token_budget
        self.assertEqual(reply_token_budget("What is a neutron? One sentence."),96)
        self.assertEqual(reply_token_budget("¿Qué es un neutrón? Una frase."),96)
        self.assertEqual(reply_token_budget("Explain in detail, one sentence."),512)
        adapter=LocalModel(DEFAULT_MODEL)
        with patch("mia_mind.build_opener") as factory:
            response=factory.return_value.open.return_value.__enter__.return_value
            response.read.return_value=json.dumps({"message":{"content":"A neutral subatomic particle."}}).encode()
            self.assertEqual(adapter.answer_calls,0)
            adapter.answer("What is a neutron? One sentence.",{"language":"en"})
            self.assertEqual(adapter.answer_calls,1)
            self.assertEqual(adapter.last_metrics["reply_token_budget"],96)
            payload=json.loads(factory.return_value.open.call_args.args[0].data)
            reference = json.loads(payload["messages"][1]["content"].rsplit("\n", 1)[1])
            self.assertEqual(reference["context"]["language"], "en")

    def test_handheld_reply_budget_preserves_detailed_requests(self):
        from mia_mind import reply_token_budget
        for message in ("How are you?","Epa pana, cómo estás?","That jawn is cool."):
            self.assertEqual(reply_token_budget(message),256)
        for message in ("Explain in detail","Explícame paso a paso","Translate to Spanish","Escribe un cuento","Compare both models","x"*221):
            self.assertEqual(reply_token_budget(message),512)

    def test_regional_glosses_are_bounded_and_ambiguous(self):
        hints = language_hints("Epa pana, that jawn is chévere, idk xq.")
        by_term = {item["term"]: item["possible_meaning"] for item in hints}
        self.assertTrue({"epa", "pana", "jawn", "chévere", "idk", "xq"} <= by_term.keys())
        self.assertIn("context decides", by_term["jawn"])
        self.assertEqual(language_hints("jawnish, brb123, drawlinx"), [])
        self.assertEqual(len(language_hints("epa pana jawn idk xq pls btw lmk asap thx")), 8)
        self.assertEqual(language_hints("de pana")[0]["term"], "de pana")
        self.assertEqual(language_hints("drawlin'")[0]["term"], "drawlin'")

    def test_colloquial_prompt_preserves_original_and_target_language(self):
        adapter = LocalModel(DEFAULT_MODEL)
        original = "Translate to standard English: Epa pana, no quiero ese jawn: es de Ana."
        with patch("mia_mind.build_opener") as factory:
            opener = factory.return_value
            opener.open.return_value.__enter__.return_value.read.return_value = json.dumps({
                "message": {"content": "Hey buddy, I don't want that thing."}
            }).encode()
            adapter.answer(original, {"language": "es", "knowledge": [{"fact": "private synthetic fact"}]})
            payload = json.loads(opener.open.call_args.args[0].data)
            self.assertEqual(payload["messages"][1], {"role": "user", "content": original})
            system = payload["messages"][0]["content"]
            hints = json.loads(system.split("Optional glosses: ")[1])
            self.assertIn("jawn", {hint["term"] for hint in hints})
            self.assertIn("A prohibition must stay a prohibition", system)
            self.assertNotIn("private synthetic fact", system)
            self.assertTrue(adapter.last_metrics["language_task"])

    def test_native_requests_keep_context_for_followups_and_selected_files(self):
        adapter = LocalModel(DEFAULT_MODEL)
        with patch("mia_mind.build_opener") as factory:
            opener = factory.return_value
            opener.open.return_value.__enter__.return_value.read.return_value = b'{"message":{"content":"OK"}}'
            cases = (
                ("Translate what I just said into English.", {"recent_session_turns": [{"user": "Epa"}]}),
                ("Translate to English: this file", {"selected_file": {"text": "Un reporte"}}),
            )
            for message, context in cases:
                with self.subTest(message=message):
                    adapter.answer(message, context)
                    system, user = json.loads(opener.open.call_args.args[0].data)["messages"]
                    utterance, _, data = user["content"].partition("\n\nLocal reference data (JSON):\n")
                    self.assertEqual(utterance, message)
                    reference = json.loads(data)
                    for key, value in context.items():
                        self.assertEqual(reference["context"][key], value)
                        self.assertNotIn(json.dumps(value, ensure_ascii=False), system["content"])
                    self.assertFalse(adapter.last_metrics["language_task"])

    def test_inline_translation_passes_no_private_context_or_misleading_evidence_counts(self):
        with tempfile.TemporaryDirectory() as directory:
            model = LocalModel(DEFAULT_MODEL)
            mind = CognitiveMind(Path(directory) / "memory.sqlite3", model)
            try:
                mind.respond("/remember My test code is green.")
                with patch.object(mind, "retrieve", side_effect=AssertionError("Private memory is unrelated")), \
                        patch("mia_mind.build_opener") as factory:
                    response = factory.return_value.open.return_value.__enter__.return_value
                    response.read.return_value = b'{"message":{"content":"The test code is blue."}}'
                    self.assertEqual(mind.respond("Please translate to English: El código de prueba es azul."),
                                     "The test code is blue.")
                evidence = json.loads(mind.respond("/why"))["evidence"]
                self.assertEqual(evidence["operator_memories"], 0)
                self.assertEqual(mind.context_stats["retrieval_ms"], 0)
            finally:
                mind.close()

    def test_legacy_model_payload_remains_available_for_comparison(self):
        adapter = LocalModel(DEFAULT_MODEL, native_chat=False)
        original = "Say in casual Venezuelan Spanish: That's awesome!"
        with patch("mia_mind.build_opener") as factory:
            opener = factory.return_value
            opener.open.return_value.__enter__.return_value.read.return_value = b'{"message":{"content":"OK"}}'
            adapter.answer(original, {"language": "en"})
            system, user = json.loads(opener.open.call_args.args[0].data)["messages"]
            self.assertEqual(system["content"], adapter.system_prompt)
            self.assertEqual(json.loads(user["content"])["message"], original)
            self.assertEqual(json.loads(user["content"])["context"]["language"], "en")

    def test_neural_memory_subject_guidance_in_both_payload_layouts(self):
        for native in (False, True):
            adapter = LocalModel(DEFAULT_MODEL, native_chat=native)
            with patch("mia_mind.build_opener") as factory:
                response = factory.return_value.open.return_value.__enter__.return_value
                response.read.return_value = b'{"message":{"content":"Synthetic response"}}'
                adapter.answer("Which drink do I like most?", {"language": "en"})
                system = json.loads(factory.return_value.open.call_args.args[0].data)["messages"][0]["content"]
                self.assertIn("subject is the human operator", system)
                self.assertIn("not about yourself", system)
                adapter.answer("What is your favorite beverage?", {"language": "en"})
                system = json.loads(factory.return_value.open.call_args.args[0].data)["messages"][0]["content"]
                self.assertIn("subject is MIA", system)
                self.assertIn("not the operator", system)

    def test_repair_dialect_hints_do_not_replace_original(self):
        adapter = LocalModel(DEFAULT_MODEL)
        original = "Epa pana, no quiero ese jawn."
        with patch("mia_mind.build_opener") as factory:
            opener = factory.return_value
            opener.open.return_value.__enter__.return_value.read.return_value = json.dumps({
                "message": {"content": json.dumps({"corrected": original})}
            }).encode()
            self.assertEqual(adapter.repair_transcript(original, "es", ["jawn"], {}), original)
            payload = json.loads(opener.open.call_args.args[0].data)
            user = json.loads(payload["messages"][1]["content"])
            self.assertEqual(user["transcript"], original)
            self.assertEqual(payload["options"]["num_ctx"], 8192)
            self.assertEqual(payload["keep_alive"], "5m")
            self.assertIn("jawn", {h["term"] for h in user["language_hints"]})
            self.assertIn("do not standardize or translate", payload["messages"][0]["content"])

    def test_regional_language_selection_and_explicit_switch(self):
        self.assertEqual(conversational_language("Epa pana", "en"), "es")
        self.assertEqual(conversational_language("That jawn is drawlin", "es"), "en")
        self.assertEqual(conversational_language("Hola pana, please help", "es"), "es")
        self.assertEqual(conversational_language("Speak English", "es"), "en")

    def test_empty_response_rejected(self):
        adapter = LocalModel(DEFAULT_MODEL)
        with patch("mia_mind.build_opener") as factory:
            factory.return_value.open.return_value.__enter__.return_value.read.return_value = b'{"message":{"content":""}}'
            with self.assertRaises(ValueError):
                adapter.answer("hello", {})
            self.assertEqual(adapter.last_metrics, {})

    def test_session_context_bounded_and_not_persisted(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "test.sqlite3"
            model = EchoModel()
            mind = CognitiveMind(path, model)
            try:
                for i in range(5):
                    mind.respond("/chat unique_synthetic_turn_" + str(i))
                self.assertEqual(len(model.context["recent_session_turns"]), 3)
                self.assertEqual(mind.state()["session_turn_count"], 5)
                self.assertNotIn(b"unique_synthetic_turn_", path.read_bytes())
                mind.respond("/newchat")
                self.assertEqual(mind.state()["session_turn_count"], 0)
                mind.respond("/chat another_synthetic_turn")
            finally:
                mind.close()
            restarted = CognitiveMind(path, model)
            try:
                self.assertEqual(restarted.state()["session_turn_count"], 0)
            finally:
                restarted.close()

    def test_correction_clears_stale_session_and_preserves_memory(self):
        with tempfile.TemporaryDirectory() as directory:
            mind = CognitiveMind(Path(directory) / "test.sqlite3", EchoModel())
            try:
                mind.respond("/learn sample = red")
                mind.respond("/chat Tell me about sample")
                self.assertEqual(mind.state()["session_turn_count"], 1)
                mind.respond("/correct sample = blue")
                self.assertEqual(mind.state()["session_turn_count"], 0)
                self.assertIn("blue", mind.respond("/ask sample"))
                self.assertEqual(mind.state()["knowledge_count"], 1)
            finally:
                mind.close()

    def test_chat_does_not_dispatch_commands(self):
        with tempfile.TemporaryDirectory() as directory:
            mind = CognitiveMind(Path(directory) / "test.sqlite3", EchoModel())
            try:
                mind.respond("/chat /learn sample = invalid")
                self.assertEqual(mind.state()["knowledge_count"], 0)
                mind.respond("/chat Who are you?")
                self.assertEqual(mind.state()["last_decision"]["outcome"], "generated_unverified")
            finally:
                mind.close()
