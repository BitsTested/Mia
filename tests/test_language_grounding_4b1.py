"""Independent 4B.1 checks: translation boundaries, action semantics and scope."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from mia_mind import LocalModel, DEFAULT_MODEL, separate_language_source, language_hints, transformation_hints, full_legacy_translation_fidelity
from mia_cognition import CognitiveMind, contextual_reasoning_evidence


class FinalLanguageTests(unittest.TestCase):
    def test_terminal_constraint_and_quote_negative_controls(self):
        for source,expected,instruction in (
            (" Move the box. Preserve the meaning."," Move the box.","Preserve the meaning"),
            (" «Mantén el tono.» Preserve the register."," «Mantén el tono.»","Preserve the register"),
            (' "Keep it. Preserve the meaning."',' "Keep it. Preserve the meaning."',None),
            (" «Move it. Preserve the meaning."," «Move it. Preserve the meaning.",None),
            (" Please preserve the meaning."," Please preserve the meaning.",None),
            (" Move the box and preserve the meaning."," Move the box and preserve the meaning.",None)):
            self.assertEqual(separate_language_source(source),(expected,instruction))
    def test_action_glosses_distinguish_move_delete_lose_and_copy(self):
        hints={x["term"]:x["possible_meaning"] for x in language_hints("No muevas, borres, pierdas ni copies los archivos.")}
        self.assertIn("move",hints["muevas"])
        self.assertIn("delete",hints["borres"])
        self.assertIn("lose",hints["pierdas"])
        self.assertIn("copy",hints["copies"])
    def test_transform_routes_keep_constraints_separate_and_raw_output(self):
        prompt="Translate into standard English: Pana, no muevas 27 carpetas. Preserve the tone."
        for native in (False,True):
            for lean in (False,True):
                model=LocalModel(DEFAULT_MODEL,native_chat=native,lean_prompt=lean)
                def reply(request,*args):
                    payload=json.loads(request.data)
                    system,user=payload["messages"]
                    if native:
                        self.assertNotIn("Preserve the tone.",user["content"])
                        self.assertIn("Additional transformation constraint: Preserve the tone",system["content"])
                        self.assertIn("no muevas 27 carpetas",user["content"])
                    else:
                        data=json.loads(user["content"])
                        self.assertEqual(data["message"],"Translate into standard English: Pana, no muevas 27 carpetas.")
                        self.assertNotIn("Preserve the tone",data["message"])
                        transform=data["language_transform"]
                        self.assertEqual(transform["source"],"Pana, no muevas 27 carpetas.")
                        self.assertEqual(transform["additional_constraint"],"Preserve the tone")
                        self.assertIn("deliberate action",transform["constraints"])
                    self.assertNotIn("private-synthetic-needle",json.dumps(payload))
                    return b'{"message":{"content":"Incorrect fixture: remove 27 folders."}}'
                with tempfile.TemporaryDirectory() as directory:
                    mind=CognitiveMind(Path(directory)/"profile.sqlite3",model)
                    try:
                        mind.respond("/remember My favorite code is private-synthetic-needle")
                        with patch.object(model,"_read_chat",side_effect=reply) as http:
                            self.assertEqual(mind.respond("/chat "+prompt),"Incorrect fixture: remove 27 folders.")
                            self.assertEqual(http.call_count,1)
                            self.assertEqual(mind.state()["last_decision"]["outcome"],"generated_unverified")
                        self.assertEqual(mind.state()["memory_count"],1)
                        self.assertEqual(mind.session_turns[-1]["user"],prompt)
                    finally: mind.close()
    def test_session_usage_only_matches_original_current_subject(self):
        question="What tool does lab Solstice use?"
        turns=[{"user":"The lab Solstice uses a brass level. Reply OK.","mia":"OK","status":"unverified"},
               {"user":"The lab Meridian uses a wooden ruler.","mia":"Solstice uses a tape measure.","status":"unverified"}]
        evidence=contextual_reasoning_evidence(question,turns)
        self.assertEqual(evidence["value"],"a brass level")
        self.assertEqual(evidence["source"],"operator_statement_in_current_session")
        self.assertIsNone(contextual_reasoning_evidence(question,turns[1:]))
        self.assertIsNone(contextual_reasoning_evidence(question,[]))
        self.assertIsNone(contextual_reasoning_evidence(question,[{"user":"Does the lab Solstice use a brass level?","mia":"Yes","status":"unverified"}]))
        turns.append({"user":"The lab Solstice uses a steel square.","mia":"OK","status":"unverified"})
        self.assertEqual(contextual_reasoning_evidence(question,turns)["value"],"a steel square")
    def test_session_usage_neural_call_no_persistence_or_rewrite(self):
        model=LocalModel(DEFAULT_MODEL,lean_prompt=True)
        with tempfile.TemporaryDirectory() as directory:
            mind=CognitiveMind(Path(directory)/"profile.sqlite3",model)
            try:
                with patch.object(model,"_read_chat",return_value=b'{"message":{"content":"OK"}}'):
                    mind.respond("/chat The lab Solstice uses a brass level. Reply OK.")
                for n in range(4): mind.respond(f"Calculate {n+3} * 2.")
                def answer(request,*args):
                    payload=json.loads(request.data)
                    data=json.loads(payload["messages"][1]["content"])
                    self.assertEqual(data["evidence"]["value"],"a brass level")
                    self.assertIn("this same current conversation",payload["messages"][0]["content"])
                    self.assertNotIn("local_time",payload["messages"][1]["content"])
                    return b'{"message":{"content":"Wrong fixture from a prior session."}}'
                with patch.object(model,"_read_chat",side_effect=answer) as http:
                    self.assertEqual(mind.respond("/chat What tool does lab Solstice use?"),"Wrong fixture from a prior session.")
                    self.assertEqual(http.call_count,1)
                    self.assertEqual(model.last_metrics["reasoning_route"],"session_statement")
                self.assertEqual(mind.state()["memory_count"],0)
                mind.respond("/newchat")
                self.assertEqual(mind.session_turns,[])
            finally: mind.close()

    def test_register_hints_preserve_actual_sentiment_and_address(self):
        positive={x["term"]:x["possible_meaning"] for x in transformation_hints(
            "Hey buddy, this is awesome!","casual venezuelan spanish")}
        negative={x["term"]:x["possible_meaning"] for x in transformation_hints(
            "Hey buddy, this is frustrating.","casual venezuelan spanish")}
        self.assertIn("preserve the address",positive["buddy"])
        self.assertIn("positive",positive["awesome"])
        self.assertIn("negative",negative["frustrating"])
        self.assertNotIn("awesome",negative)
        standard={x["term"]:x["possible_meaning"] for x in transformation_hints(
            "Pana, no guardes 32 archivos.","standard english")}
        self.assertIn("translate to friend or buddy",standard["pana"])
        self.assertIn("save",standard["guardes"])
        self.assertLessEqual(len(standard),8)

    def test_full_legacy_fidelity_preserves_source_digits_and_direct_address(self):
        for prompt in ("Say in casual Venezuelan Spanish: Hey friend, this is awesome!",
                       "Translate into standard English: Pana, no copies 007 archivos a las 14:30."):
            for compact,lean in ((False,False),(True,False),(True,True)):
                model=LocalModel(DEFAULT_MODEL,compact_prompt=compact,lean_prompt=lean,native_chat=False)
                def reply(request,*args):
                    payload=json.loads(request.data)
                    data=json.loads(payload["messages"][1]["content"])
                    if compact or lean:
                        self.assertNotIn("source_fidelity",data)
                    else:
                        fidelity=data["source_fidelity"]
                        self.assertIn("source_fidelity requirements",payload["messages"][0]["content"])
                        if "007" in prompt:
                            self.assertEqual(fidelity["exact_digit_strings"],["007","14:30"])
                            self.assertIn("rather than spelling numbers out",fidelity["numeric_instruction"])
                            self.assertNotIn("address_senses",fidelity)
                        else:
                            self.assertEqual(fidelity["address_senses"][0]["term"],"friend")
                            self.assertIn("pana or chamo",fidelity["address_instruction"])
                            self.assertNotIn("exact_digit_strings",fidelity)
                    return b'{"message":{"content":"Unmodified incorrect synthetic output."}}'
                with patch.object(model,"_read_chat",side_effect=reply) as http:
                    self.assertEqual(model.answer(prompt,{"language":"en"}),"Unmodified incorrect synthetic output.")
                    self.assertEqual(http.call_count,1)
        self.assertEqual(full_legacy_translation_fidelity("The sky is blue.","standard english",[]),{})

    def test_native_regional_address_requirement_uses_source_only(self):
        model=LocalModel(DEFAULT_MODEL,native_chat=True)
        prompt="Say in casual Venezuelan Spanish: Hey friend, this is frustrating."
        def reply(request,*args):
            payload=json.loads(request.data)
            system,user=payload["messages"]
            self.assertEqual(user["content"],prompt)
            self.assertIn("corresponding regional vocative",system["content"])
            self.assertIn("pana or chamo",system["content"])
            self.assertIn("negative evaluation",system["content"])
            self.assertNotIn("positive evaluation",system["content"])
            return b'{"message":{"content":"Incorrect fixture."}}'
        with patch.object(model,"_read_chat",side_effect=reply) as http:
            self.assertEqual(model.answer(prompt,{"language":"en"}),"Incorrect fixture.")
            self.assertEqual(http.call_count,1)
