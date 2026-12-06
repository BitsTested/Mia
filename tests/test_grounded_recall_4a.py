"""Novel synthetic examples for 4A; no private facts or model substitution."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from mia_cognition import CognitiveMind
from mia_context import grounding_request, question_subject
from mia_mind import LocalModel, DEFAULT_MODEL

class Capture:
    def answer(self, message, context):
        self.context=context
        return "Unverified fixture response"

class GroundingTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.path=Path(self.tmp.name)/"profile.sqlite3"
        self.model=Capture()
        self.mind=CognitiveMind(self.path,self.model)
    def tearDown(self):
        self.mind.close()
        self.tmp.cleanup()
    def evidence(self, question):
        self.mind.respond("/chat "+question)
        return self.model.context.get("grounded_recall")
    def test_exact_subject_and_relation_correction_restart_deletion(self):
        for statement in ("My favorite drink is rooibos","Your favorite drink is seltzer",
                          "Lucía's favorite drink is horchata","My favorite book is Dune"):
            self.mind.respond("/remember "+statement)
        for q,subject,value in (("Which drink do I prefer?","operator","rooibos"),
                                ("¿Cuál es tu bebida favorita?","mia","seltzer"),
                                ("What is Lucía's favorite beverage?","person:lucia","horchata")):
            evidence=self.evidence(q)
            self.assertEqual(evidence["subject"],subject)
            self.assertEqual(evidence["status"],"saved")
            self.assertEqual([f["value"] for f in evidence["facts"]],[value])
        self.mind.respond("/revise 1 My favorite drink is ginger tea")
        self.mind.close()
        self.mind=CognitiveMind(self.path,self.model)
        self.assertEqual(self.evidence("Which drink do I like most?")["facts"][0]["value"],"ginger tea")
        self.mind.respond("/forget 1")
        self.assertEqual(self.evidence("What is my favorite drink?")["status"],"missing")
        self.assertEqual(self.mind.state()["memory_count"],3)
    def test_conflict_negation_and_ambiguous_subject(self):
        self.mind.respond("/remember My favorite food is not rice")
        self.assertEqual(self.evidence("What is my favorite food?")["status"],"ambiguous")
        self.assertIn("doesn't establish",self.mind.respond("What is my favorite food?"))
        self.mind.respond("/remember My favorite food is soup")
        self.assertEqual(self.evidence("What is my favorite food?")["status"],"conflict")
        self.assertIsNone(grounding_request("What is his favorite food?"))
        self.assertIsNone(grounding_request("What is my favorite food? What is yours?"))
        self.assertIsNone(question_subject("What is my favorite food? What is yours?"))
        self.assertIsNone(grounding_request("Translate into Spanish: What is my favorite food?"))
    def test_named_creator_and_language(self):
        self.mind.respond("/remember You were created by Sol Vega and River Quinn")
        self.mind.respond("/remember My favorite color is yellow")
        evidence=self.evidence("Tell me about your origins and developers.")
        self.assertEqual(evidence["facts"][0]["value"],"Sol Vega and River Quinn")
        self.assertEqual(evidence["facts"][0]["verification"],"operator_testimony")
        self.assertEqual(self.evidence("¿Cuál es mi color favorito? Responde en español.")["facts"][0]["value"],"amarillo")
        other=CognitiveMind(Path(self.tmp.name)/"other.sqlite3",self.model)
        try:
            other.respond("/chat What is my favorite color?")
            self.assertEqual(self.model.context["grounded_recall"]["status"],"missing")
        finally: other.close()
    def test_narrow_neural_prompt_excludes_distractors_without_scripted_reply(self):
        self.mind.respond("/remember My favorite color is yellow")
        self.mind.respond("/remember Your favorite color is purple")
        context=self.evidence("¿Cuál es mi color favorito?")
        captured=self.model.context
        for lean in (False,True):
            adapter=LocalModel(DEFAULT_MODEL,lean_prompt=lean)
            def respond(request,*args):
                payload=json.loads(request.data)
                data=json.loads(payload["messages"][1]["content"])
                self.assertEqual(data["saved_value"],context["facts"][0]["value"])
                self.assertEqual(data["subject"],"operator")
                self.assertEqual(data["relation"],"favorite_color")
                self.assertNotIn("purple",payload["messages"][1]["content"])
                self.assertIn("Return only the saved value",payload["messages"][0]["content"])
                self.assertEqual(data["saved_value"],"amarillo")
                return json.dumps({"message":{"content":"Synthetic model wording"},"done_reason":"stop"}).encode()
            with patch.object(adapter,"_read_chat",side_effect=respond) as http:
                result=adapter.answer("¿Cuál es mi color favorito?",captured)
                self.assertEqual(result,"Synthetic model wording")
                self.assertEqual(http.call_count,1)
                self.assertEqual(adapter.last_metrics["grounding_route"],"exact_saved_evidence")
                self.assertEqual(adapter.last_metrics["grounding_status"],"saved")

    def test_mixed_subjects_and_explicit_json_format(self):
        self.mind.respond("/remember My favorite exercise is swimming")
        self.mind.respond("/remember Your favorite exercise is walking")
        self.mind.respond("/remember Nerea's favorite exercise is rowing")
        question="What is my favorite exercise and what is your favorite exercise?"
        self.assertIsNone(question_subject(question))
        self.assertIsNone(self.evidence(question))
        self.assertEqual(len(self.model.context["relevant_memories"]),3)
        question="What is Nerea's favorite exercise? Reply only with a JSON object whose key is nerea."
        self.assertEqual(question_subject(question),"person:nerea")
        self.assertIsNone(self.evidence(question))
        self.assertEqual(len(self.model.context["relevant_memories"]),1)
        self.assertIn("rowing",self.model.context["relevant_memories"][0]["text"])

    def test_session_testimony_is_not_persistent_and_new_chat_removes_it(self):
        self.mind.respond("My favorite food is gnocchi.")
        evidence=self.evidence("What is my favorite food?")
        self.assertEqual(evidence["status"],"session")
        self.assertEqual(evidence["facts"][0]["scope"],"session")
        self.assertEqual(evidence["facts"][0]["value"],"gnocchi")
        self.assertEqual(self.mind.state()["memory_count"],0)
        self.mind.respond("/newchat")
        self.assertEqual(self.evidence("What is my favorite food?")["status"],"missing")

    def test_oversized_exact_evidence_keeps_context_budget(self):
        for i in range(4):
            self.mind.respond("/remember My favorite book is "+str(i)+"é"*800)
        self.assertIsNone(self.evidence("What is my favorite book?"))
        self.assertLessEqual(len(json.dumps(self.model.context,ensure_ascii=False).encode("utf-8")),10000)

    def test_creator_neural_payload_distinguishes_named_testimony_and_history(self):
        self.mind.respond("/remember You were created by Élodie Park and Niko Reed")
        self.evidence("¿Qué sabes de tus creadores?")
        context=self.model.context
        adapter=LocalModel(DEFAULT_MODEL)
        def reply(request,*args):
            payload=json.loads(request.data)
            data=json.loads(payload["messages"][1]["content"])
            self.assertEqual(data["saved_creator_testimony"],["Élodie Park and Niko Reed"])
            self.assertIn("canonical_project_history",data)
            self.assertIn("First identify every name",payload["messages"][0]["content"])
            self.assertIn("Spanish",payload["messages"][0]["content"])
            return json.dumps({"message":{"content":"Synthetic model wording"}}).encode()
        with patch.object(adapter,"_read_chat",side_effect=reply) as http:
            self.assertEqual(adapter.answer("¿Qué sabes de tus creadores?",context),"Synthetic model wording")
            self.assertEqual(http.call_count,1)
