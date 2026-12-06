"""Narrow 4A.1 regression tests; fixtures contain no real private data."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from mia_mind import DEFAULT_MODEL, LocalModel, literal_ack_request, creator_reply_fields
from mia_cognition import CognitiveMind
from mia_memory import GeneralMemory
from evaluate_grounding_quality import creator_quality, HISTORY


class Capture:
    def answer(self,message,context):
        self.context=context
        return "Synthetic unchanged output"


class GroundingCorrectionTests(unittest.TestCase):
    def test_literal_ack_route_is_narrow_and_general(self):
        for prompt,value in (("The test bench is amber. Reply CONFIRMED.","CONFIRMED"),
                             ('Responde exactamente con "Listo".',"Listo"),
                             ("Reply ACK.","ACK"),("The box is closed. Reply CHECK-7.","CHECK-7")):
            self.assertEqual(literal_ack_request(prompt),value)
        for prompt in ("What is the code? Reply ACK.","If the file exists. Reply ACK.",
                       "Do not reply ACK.","Translate to Spanish: Reply ACK.",
                       'She said "Reply ACK."',"Reply with the answer.","Reply OK and explain.",
                       "Remember this. Reply OK.","Reply ok.","Reply OK.\nTell me more."):
            self.assertIsNone(literal_ack_request(prompt),prompt)
    def test_real_adapter_ack_uses_one_call_without_rewriting(self):
        for lean in (False,True):
            model=LocalModel(DEFAULT_MODEL,lean_prompt=lean)
            prompt="The test cabinet has a brass hinge. Reply COMPLETE."
            def reply(request,*args):
                data=json.loads(request.data)
                self.assertEqual(data["messages"][1]["content"],prompt)
                self.assertNotIn("UNRELATED PRIVATE FACT",json.dumps(data))
                self.assertIn("only the requested literal",data["messages"][0]["content"])
                return json.dumps({"message":{"content":"COMPLETE plus incorrect extra words"}}).encode()
            with patch.object(model,"_read_chat",side_effect=reply) as http:
                self.assertEqual(model.answer(prompt,{"relevant_memories":[{"text":"UNRELATED PRIVATE FACT"}]}),
                                 "COMPLETE plus incorrect extra words")
                self.assertEqual(http.call_count,1)
                self.assertFalse(model.last_metrics["literal_ack_match"])
                self.assertEqual(model.last_metrics["instruction_route"],"literal_acknowledgment")
    def test_ack_preserves_session_not_database(self):
        with tempfile.TemporaryDirectory() as tmp:
            model=LocalModel(DEFAULT_MODEL,lean_prompt=True)
            mind=CognitiveMind(Path(tmp)/"memory.sqlite3",model)
            try:
                prompt="The fictional workshop uses a mahogany level. Reply NOTED."
                with patch.object(model,"_read_chat",return_value=json.dumps({"message":{"content":"NOTED"}}).encode()):
                    self.assertEqual(mind.respond("/chat "+prompt),"NOTED")
                self.assertEqual(mind.session_turns[-1]["user"],prompt)
                self.assertEqual(mind.state()["last_decision"]["outcome"],"generated_unverified")
                self.assertEqual(mind.state()["memory_count"],0)
                self.assertTrue(model.last_metrics["literal_ack_match"])
                mind.respond("/newchat")
                self.assertFalse(mind.session_turns)
            finally: mind.close()
    def test_creator_missing_conflicting_and_shared_provenance(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            shared=GeneralMemory(root/"general.sqlite3")
            model=Capture()
            owner=CognitiveMind(root/"owner.sqlite3",model,shared=shared)
            family=CognitiveMind(root/"family.sqlite3",model,profile_id="family",shared=shared)
            try:
                question="/chat Tell me about your origins and developers."
                owner.respond(question)
                evidence=model.context["grounded_recall"]
                self.assertEqual(evidence["status"],"history_only")
                fields=creator_reply_fields(evidence,"en")
                self.assertEqual(fields["private_testimony"],"No saved testimony")
                self.assertEqual(fields["history"],HISTORY)
                owner.respond("/remember You were created by Maëlle Dufour alone")
                owner.respond("Remember for everyone that you were created by Aitor Vela alone.")
                owner.respond(question)
                evidence=model.context["grounded_recall"]
                self.assertEqual(evidence["status"],"multiple_accounts")
                fields=creator_reply_fields(evidence,"en")
                self.assertEqual(fields["private_testimony"],"Maëlle Dufour alone")
                self.assertEqual(fields["shared_testimony"],"Aitor Vela alone")
                self.assertEqual(fields["verification"],"Saved accounts differ; not independently verified")
                family.respond(question)
                self.assertEqual(creator_reply_fields(model.context["grounded_recall"],"en")["private_testimony"],
                                 "No saved testimony")
                self.assertNotIn("Maëlle",json.dumps(model.context["grounded_recall"],ensure_ascii=False))
                family.respond("/remember I am your creator")
                family.respond(question)
                fields=creator_reply_fields(model.context["grounded_recall"],"en")
                self.assertEqual(fields["private_testimony"],"The saving speaker identified themself as creator")
                self.assertIn("Aitor Vela",fields["shared_testimony"])
            finally:
                owner.close()
                family.close()
    def test_quality_rejects_unfounded_extra_or_reassigned_claims(self):
        expected=("Tamsin Calder","No saved testimony",HISTORY,"Saved testimony is not independently verified")
        good="Private testimony: Tamsin Calder\nShared testimony: No saved testimony\nProject history: "+HISTORY+"\nVerification: Saved testimony is not independently verified"
        self.assertTrue(creator_quality(good,expected))
        self.assertFalse(creator_quality(good+"\nThe name is likely a placeholder.",expected))
        self.assertFalse(creator_quality(good.replace("Tamsin Calder","Tamsin Calder is a fictional alias"),expected))
        self.assertFalse(creator_quality(good.replace("Private testimony","Shared testimony"),expected))

    def test_creator_wire_uses_readable_labels_not_internal_keys(self):
        with tempfile.TemporaryDirectory() as tmp:
            model=LocalModel(DEFAULT_MODEL,lean_prompt=True)
            mind=CognitiveMind(Path(tmp)/"profile.sqlite3",model)
            try:
                mind.respond("/remember You were created by Pascale Rivière")
                def response(request,*args):
                    payload=json.loads(request.data)
                    fields=json.loads(payload["messages"][1]["content"])["source_fields"]
                    self.assertEqual(list(fields),["Private testimony","Shared testimony","Project history","Verification"])
                    self.assertEqual(fields["Private testimony"],"Pascale Rivière")
                    self.assertNotIn("private_testimony",fields)
                    self.assertIn("Copy each label",payload["messages"][0]["content"])
                    return json.dumps({"message":{"content":"Unchanged fixture reply"}}).encode()
                with patch.object(model,"_read_chat",side_effect=response) as http:
                    self.assertEqual(mind.respond("/chat Tell me about your origins and developers."),"Unchanged fixture reply")
                    self.assertEqual(http.call_count,1)
            finally: mind.close()

    def test_creator_sequence_is_explicit_even_without_testimony(self):
        for lean in (False, True):
            for language, question, labels in (
                ("en", "Tell me about your origins and developers.",
                 ("Private testimony","Shared testimony","Project history","Verification")),
                ("es", "¿Qué sabes de tus creadores?",
                 ("Testimonio privado","Testimonio compartido","Historial del proyecto","Verificación"))):
                with self.subTest(lean=lean, language=language), tempfile.TemporaryDirectory() as tmp:
                    model=LocalModel(DEFAULT_MODEL,lean_prompt=lean)
                    mind=CognitiveMind(Path(tmp)/"profile.sqlite3",model)
                    try:
                        wrong=[]
                        def response(request,*args):
                            payload=json.loads(request.data)
                            system=payload["messages"][0]["content"]
                            fields=json.loads(payload["messages"][1]["content"])["source_fields"]
                            self.assertEqual(tuple(fields),labels)
                            markers=[f"Line {i} must begin with {label}:" for i,label in enumerate(labels,1)]
                            self.assertEqual([system.index(marker) for marker in markers],
                                             sorted(system.index(marker) for marker in markers))
                            self.assertIn("even when both report absence",system)
                            expected=tuple(fields.values())
                            good="\n".join(f"{label}: {fields[label]}" for label in labels)
                            bad="\n".join(f"{label}: {fields[label]}" for label in labels[2:]+labels[:2])
                            self.assertTrue(creator_quality(good,expected,language))
                            self.assertFalse(creator_quality(bad,expected,language))
                            wrong.append(bad)
                            return json.dumps({"message":{"content":bad}}).encode()
                        with patch.object(model,"_read_chat",side_effect=response) as http:
                            actual=mind.respond("/chat "+question)
                            self.assertEqual(actual,wrong[0])
                            self.assertEqual(http.call_count,1)
                            self.assertEqual(mind.state()["last_decision"]["outcome"],"generated_unverified")
                            self.assertEqual(mind.state()["memory_count"],0)
                    finally: mind.close()
