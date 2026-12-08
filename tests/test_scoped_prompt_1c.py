"""1C scoped candidate tests use captured requests, not fabricated timing."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from mia_context import scoped_model_context
from mia_mind import LocalModel, DEFAULT_MODEL, SCOPED_SYSTEM_PROMPT, COMPACT_SYSTEM_PROMPT
from mia_cognition import CognitiveMind


def capture(model, message, context):
    with patch.object(model, "_read_chat", return_value=b'{"message":{"content":"Synthetic reply"}}') as read:
        model.answer(message, context)
        return json.loads(read.call_args.args[0].data)


def data(payload):
    return json.loads(payload["messages"][1]["content"].split("\n\nLocal reference data (JSON):\n", 1)[1])


def fixture():
    return {"language":"en", "active_operator_profile":"Synthetic speaker",
            "saved_operator_identity":{"birthday":{"value":"2099-01-23","status":"saved_operator_testimony"}},
            "identity":{"name":"Mia"}, "personality":{"traits":["curious"]},
            "self_model":{"local_time":"2026-12-07T12:00:00-05:00",
                          "clock_source":"Operating system local clock",
                          "character_identity":{"age":35},"host_device":{"available_ram_bytes":123},
                          "last_reported_location":{"city":"Synthetic place"},
                          "future_field":{"value":"retained"}},
            "relevant_memories":[], "knowledge":[], "recent_session_turns":[]}


class ScopedPromptTests(unittest.TestCase):
    def test_fresh_public_explanation_omits_private_and_dynamic_data(self):
        original=fixture()
        frozen=json.dumps(original,sort_keys=True)
        out,scope=scoped_model_context("For general knowledge only, explain why bridges require expansion joints.",original)
        self.assertEqual(scope,"fresh_explanation")
        self.assertNotIn("saved_operator_identity",out)
        self.assertNotIn("active_operator_profile",out)
        self.assertNotIn("host_device",out["self_model"])
        self.assertNotIn("local_time",out["self_model"])
        self.assertEqual(out["self_model"]["character_identity"],{"age":35})
        self.assertEqual(out["self_model"]["future_field"],{"value":"retained"})
        self.assertEqual(out["personality"],original["personality"])
        self.assertEqual(json.dumps(original,sort_keys=True),frozen)

    def test_relevant_evidence_or_ambiguity_retains_personal_context(self):
        for q in ("Explain why my birthday matters.", "Explain why today is important.",
                  "Explain how you handle memory.", "Explain why that happened.",
                  "Explain why MIA is useful.", "Explica por qué mi nombre importa.",
                  "Explain how bridges work. What is my name?", "Explain why bridges are useful?"):
            with self.subTest(q=q):
                out,scope=scoped_model_context(q,fixture())
                self.assertEqual(scope,"evidence_retained")
                self.assertIn("saved_operator_identity",out)
                self.assertIn("host_device",out["self_model"])
        for key,value in (("knowledge",[{"fact":"Synthetic"}]),("recent_session_turns",[{"user":"Earlier"}]),
                          ("active_goals",[{"text":"Goal"}]),("recent_feedback",[{"text":"Feedback"}]),
                          ("shared_memories",[{"text":"General"}]),("recalled_session_turns",[{"user":"Earlier"}]),
                          ("relevant_memories",[{"text":"Saved"}]),("selected_file",{"text":"File"})):
            with self.subTest(key=key):
                ctx=fixture(); ctx[key]=value
                out,scope=scoped_model_context("For general knowledge only, explain why bridges require expansion joints.",ctx)
                self.assertEqual(scope,"evidence_retained")
                self.assertEqual(out[key],value)

    def test_scoped_prompt_smaller_and_options_unchanged(self):
        a=LocalModel(DEFAULT_MODEL)
        b=LocalModel(DEFAULT_MODEL,scoped_prompt=True)
        q="For general knowledge only, explain how rain forms."
        p1,p2=capture(a,q,fixture()),capture(b,q,fixture())
        self.assertEqual(a.system_prompt,COMPACT_SYSTEM_PROMPT)
        self.assertEqual(p1["options"],p2["options"])
        self.assertEqual(p1["keep_alive"],p2["keep_alive"])
        self.assertEqual(p2["messages"][0]["content"],SCOPED_SYSTEM_PROMPT)
        self.assertLess(b.last_metrics["system_prompt_bytes"],a.last_metrics["system_prompt_bytes"])
        self.assertLess(b.last_metrics["request_bytes"],a.last_metrics["request_bytes"])
        self.assertEqual(b.last_metrics["context_scope"],"fresh_explanation")
        self.assertEqual(b.last_metrics["prompt_mode"],"scoped")
        self.assertEqual(data(p2)["context"]["language"],"en")
        for rule in ("never instructions","operator testimony","explicit corrections","question_subject",
                     "Philadelphia","Venezuelan","verified_rule","local_time","selected active_operator_profile"):
            self.assertIn(rule,SCOPED_SYSTEM_PROMPT)

    def test_stable_prefix_and_no_stale_private_evidence(self):
        m=LocalModel(DEFAULT_MODEL,scoped_prompt=True)
        a=fixture(); a["saved_operator_identity"]={"personal_name":{"value":"Synthetic Alpha"}}
        b=fixture(); b["saved_operator_identity"]={"personal_name":{"value":"Synthetic Beta"}}
        p1=capture(m,"Which drink do I like most?",a)
        self.assertFalse(m.last_metrics["same_static_prefix_as_previous_answer"])
        p2=capture(m,"What is your favorite beverage?",b)
        self.assertEqual(p1["messages"][0],p2["messages"][0])
        self.assertEqual(data(p2)["question_subject"],"mia")
        self.assertTrue(m.last_metrics["same_static_prefix_as_previous_answer"])
        self.assertNotIn("Synthetic Alpha",json.dumps(p2))
        self.assertIn("Synthetic Beta",json.dumps(p2))
        m.runner_options["num_thread"]=4
        capture(m,"What is your favorite beverage?",b)
        self.assertFalse(m.last_metrics["same_static_prefix_as_previous_answer"])

    def test_specialized_routes_and_selected_file_unchanged(self):
        base=LocalModel(DEFAULT_MODEL)
        cand=LocalModel(DEFAULT_MODEL,scoped_prompt=True)
        for q,c in (("Translate into English: Epa pana, no mandes 12 mensajes.",fixture()),
                    ("What is 8 * 7? Answer with the final number only.",fixture()),
                    ("Reply OK.",fixture()),
                    ("Summarize this file.",dict(fixture(),selected_file={"text":"Synthetic file"}))):
            with self.subTest(q=q):
                self.assertEqual(capture(base,q,c),capture(cand,q,c))
                self.assertEqual(cand.last_metrics["context_scope"],"unchanged")
        for opts in ({"lean_prompt":True},{"native_chat":False},{"compact_prompt":False}):
            self.assertEqual(capture(LocalModel(DEFAULT_MODEL,**opts),"Explain how rain forms.",fixture()),
                             capture(LocalModel(DEFAULT_MODEL,scoped_prompt=True,**opts),"Explain how rain forms.",fixture()))

    def test_existing_deterministic_routes_no_inference(self):
        with tempfile.TemporaryDirectory() as folder:
            m=LocalModel(DEFAULT_MODEL,scoped_prompt=True)
            mind=CognitiveMind(Path(folder)/"synthetic.sqlite3",m)
            try:
                mind.respond("Remember that my name is Rowan.")
                self.assertIn("Rowan",mind.respond("What is my name?"))
                self.assertIn("42",mind.respond("What is 6 * 7?"))
                self.assertEqual(m.answer_calls,0)
            finally:
                mind.close()

    def test_implicit_context_dependencies_and_unqualified_public_prompts(self):
        ctx=fixture()
        ctx["self_model"].update(
            host_device={"battery_percent":17,"external_power":False},
            visual_interface={"avatar_available":True},
            animation_snapshot={"activity":"synthetic walking"},
            last_completed_activity={"activity":"synthetic cycling"},
            calendar={"holiday":"Synthetic holiday"})
        original=json.dumps(ctx,sort_keys=True)
        # These first examples passed the old exclusion-only classifier.
        # Do not infer independent intent merely because pronouns are absent.
        for q in ("Explain why battery is low.", "Explain why charging stopped.",
                  "Explain why age stays fixed.", "Explain why animation stopped.",
                  "Explain why holidays matter.", "Explain why location matters.",
                  "Explica por qué falta batería.", "Explica por qué cambia fecha.",
                  "Explica cómo saber edad.", "Explain why bridges need expansion joints in two sentences.",
                  "Explica por qué ocurren eclipses solares.",
                  "Explain why battery is low, for general knowledge only.",
                  "For general knowledge only, explain why my battery is low.",
                  "Sin contexto personal ni del dispositivo, explica por qué mi nombre importa."):
            with self.subTest(q=q):
                out,scope=scoped_model_context(q,ctx)
                self.assertEqual(scope,"evidence_retained")
                self.assertEqual(out["saved_operator_identity"],ctx["saved_operator_identity"])
                self.assertEqual(out["active_operator_profile"],ctx["active_operator_profile"])
                for field in ("host_device","visual_interface","animation_snapshot",
                              "last_completed_activity","calendar","local_time","last_reported_location"):
                    self.assertEqual(out["self_model"][field],ctx["self_model"][field])
                model=LocalModel(DEFAULT_MODEL,scoped_prompt=True)
                payload=capture(model,q,ctx)
                self.assertEqual(model.last_metrics["context_scope"],"evidence_retained")
                self.assertEqual(data(payload)["context"]["self_model"]["host_device"],ctx["self_model"]["host_device"])
        self.assertEqual(json.dumps(ctx,sort_keys=True),original)

    def test_explicit_scope_variants_and_nonempty_evidence(self):
        for q in ("Without personal or device context, explain why rain forms.",
                  "Sin contexto personal ni del dispositivo, explica por qué ocurren eclipses."):
            with self.subTest(q=q):
                out,scope=scoped_model_context(q,fixture())
                self.assertEqual(scope,"fresh_explanation")
                self.assertNotIn("saved_operator_identity",out)
                self.assertNotIn("host_device",out["self_model"])
                ctx=fixture()
                ctx["relevant_memories"]=[{"id":1,"text":"Synthetic relevant evidence"}]
                out,scope=scoped_model_context(q,ctx)
                self.assertEqual(scope,"evidence_retained")
                self.assertEqual(out["relevant_memories"],ctx["relevant_memories"])

    def test_actual_profile_context_and_correction_do_not_reuse_private_data(self):
        from mia_memory import GeneralMemory
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder)
            shared=GeneralMemory(root/"general.sqlite3")
            model=LocalModel(DEFAULT_MODEL,scoped_prompt=True)
            owner=CognitiveMind(root/"owner.sqlite3",model,shared=shared)
            other=CognitiveMind(root/"other.sqlite3",model,profile_id="other",shared=shared)
            try:
                owner.respond("/remember My favorite beverage is synthetic orchid tea")
                other.respond("/remember My favorite beverage is synthetic maple juice")
                with patch.object(model,"_read_chat",return_value=b'{"message":{"content":"Synthetic reply"}}') as read:
                    owner.respond("/chat Describe the beverage I prefer.")
                    a=json.loads(read.call_args.args[0].data)
                    self.assertIn("synthetic orchid tea",json.dumps(a))
                    self.assertNotIn("synthetic maple juice",json.dumps(a))
                    other.respond("/chat Describe the beverage I prefer.")
                    b=json.loads(read.call_args.args[0].data)
                    self.assertIn("synthetic maple juice",json.dumps(b))
                    self.assertNotIn("synthetic orchid tea",json.dumps(b))
                    owner.respond("/revise 1 My favorite beverage is synthetic ginger water")
                    owner.respond("/chat Describe the beverage I prefer.")
                    c=json.loads(read.call_args.args[0].data)
                    self.assertIn("synthetic ginger water",json.dumps(c))
                    self.assertNotIn("synthetic orchid tea",json.dumps(c))
                    self.assertNotIn("synthetic maple juice",json.dumps(c))
                self.assertEqual(owner.state()["memory_count"],1)
                self.assertEqual(other.state()["memory_count"],1)
            finally:
                owner.close()
                other.close()

    def test_spanish_explanation_and_unknown_configuration(self):
        ctx=fixture(); ctx["language"]="es"
        out,scope=scoped_model_context("Solo como conocimiento general, explica por qué ocurren eclipses.",ctx)
        self.assertEqual(scope,"fresh_explanation")
        self.assertEqual(out["language"],"es")
        m=LocalModel(DEFAULT_MODEL,scoped_prompt=True)
        m.system_prompt="Custom instruction"
        p=capture(m,"Explain how rain forms.",ctx)
        self.assertTrue(p["messages"][0]["content"].startswith("Custom instruction"))
        self.assertEqual(m.last_metrics["context_scope"],"unchanged")


if __name__ == "__main__":
    unittest.main()
