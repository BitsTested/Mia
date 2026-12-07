"""6.1 targeted prompt isolation, no generated answer modification."""
import json,unittest
from unittest.mock import patch
from mia_mind import LocalModel,DEFAULT_MODEL

class NumericTransformTests(unittest.TestCase):
    def test_full_legacy_numeric_source_only(self):
        model=LocalModel(DEFAULT_MODEL,compact_prompt=False,native_chat=False)
        for text,expected in (
            ("Translate into standard English: No muevas 007 cajas a las 14:30. Preserve the tone.",["007","14:30"]),
            ("Traduce al español: Keep 6.25 liters and 19 bottles.",["6.25","19"]),
            ("Rewrite in standard English: The temperature is -4.5 C.",["4.5"]),
        ):
            def reply(request,*args):
                system,user=json.loads(request.data)["messages"]
                data=json.loads(user["content"])
                self.assertEqual(data["source_fidelity"]["exact_digit_strings"],expected)
                self.assertNotIn("context",data);self.assertNotIn("message",data)
                self.assertNotIn("PRIVATE_SENTINEL",user["content"])
                self.assertEqual(system["content"].count("source_fidelity requirements"),1)
                self.assertIn("never spell those digits out",system["content"])
                self.assertIn("source",data["language_transform"])
                return b'{"message":{"content":"Wrong raw fixture: seven."}}'
            with patch.object(model,"_read_chat",side_effect=reply) as http:
                self.assertEqual(model.answer(text,{"language":"en","relevant_memories":[{"statement":"PRIVATE_SENTINEL"}]}),"Wrong raw fixture: seven.")
                self.assertEqual(http.call_count,1)
    def test_other_layouts_and_non_numeric_legacy_unchanged(self):
        for compact,lean,native,prompt in (
            (True,False,False,"Translate into standard English: Guarda 27 cajas."),
            (False,False,True,"Translate into standard English: Guarda 27 cajas."),
            (True,True,False,"Translate into standard English: Guarda 27 cajas."),
            (False,False,False,"Translate into standard English: Guarda las cajas."),
        ):
            model=LocalModel(DEFAULT_MODEL,compact_prompt=compact,lean_prompt=lean,native_chat=native)
            def reply(request,*args):
                system,user=json.loads(request.data)["messages"]
                self.assertNotIn("Every written digit string in source_fidelity",system["content"])
                return b'{"message":{"content":"Raw fixture."}}'
            with patch.object(model,"_read_chat",side_effect=reply):
                self.assertEqual(model.answer(prompt,{"language":"en"}),"Raw fixture.")
    def test_selected_file_not_routed(self):
        model=LocalModel(DEFAULT_MODEL,compact_prompt=False,native_chat=False)
        def reply(request,*args):
            system,user=json.loads(request.data)["messages"]
            self.assertNotIn("Every written digit string in source_fidelity",system["content"])
            return b'{"message":{"content":"Raw fixture."}}'
        with patch.object(model,"_read_chat",side_effect=reply):
            self.assertEqual(model.answer("Translate into standard English: 38 cajas.",{"language":"en","selected_file":{"name":"example.txt","text":"file content"}}),"Raw fixture.")

    def test_target_register_constraints_in_instruction_role(self):
        model=LocalModel(DEFAULT_MODEL,compact_prompt=False,native_chat=False)
        for prompt,check in (
            ("Translate into standard English: Epa chamo, no copies 37 carpetas hoy.","do not leave a Spanish common noun"),
            ("Say in casual Venezuelan Spanish: Hey friend, keep 05 receipts.","corresponding regional vocative"),
        ):
            def reply(request,*args):
                system,user=json.loads(request.data)["messages"]
                data=json.loads(user["content"])
                self.assertIn(check,system["content"])
                self.assertIn("Use language_hints as reference",system["content"])
                self.assertIn("never spell those digits out",system["content"])
                self.assertTrue(data["language_hints"])
                return b'{"message":{"content":"Incorrect raw fixture."}}'
            with patch.object(model,"_read_chat",side_effect=reply) as http:
                self.assertEqual(model.answer(prompt,{"language":"en"}),"Incorrect raw fixture.")
                self.assertEqual(http.call_count,1)
