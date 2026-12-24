import unittest
from qa.selection import assist,gemma
from qa.selection.fetch import PINS
import mia_foundation

class Lab(unittest.TestCase):
    def frame(self,msg,prior="",language="en",risk=False):
        events=[{"user":prior,"mia":"Someone said it was done."}] if prior else []
        ctx=dict(language=language,recent_session_turns=events,relevant_memories=[],knowledge=[])
        raw=mia_foundation.messages(msg,ctx)
        info={}
        with assist.pathway(info):
            result=mia_foundation.messages(msg,ctx)
        self.assertIs(mia_foundation.messages,assist.app_messages)
        if risk:
            self.assertTrue(raw[1])
        return raw,result,info

    def test_no_background(self):
        for msg in ("Hey there", "Write a fictional report about owls", "Please translate this note", "Can we play?"):
            raw,result,info=self.frame(msg)
            self.assertEqual((raw,{}),(result,info))

    def test_emergency_unchanged(self):
        raw,result,info=self.frame("I smell gas in my kitchen. What should I do?",risk=True)
        self.assertEqual((raw,{}),(result,info))

    def test_provenance(self):
        raw,result,info=self.frame("¿Qué aviso mando por el chat?", "La encargada piensa que el aula está libre.","es")
        self.assertEqual(info["intent"],"report")
        self.assertIn("La encargada piensa",result[0][-1]['content'])
        self.assertNotIn("Someone said",str(result))

    def test_roles(self):
        raw,result,info=self.frame("Is it still mine?", "I lent my bag to Rosa.")
        self.assertEqual(info["intent"],"roles")
        self.assertIn("I lent my bag",str(result))

    def test_no_extra_lookup(self):
        raw,result,info=self.frame("Actually, the count changed.", "I have two cups.")
        self.assertEqual(info["intent"], "revision")
        self.assertEqual(raw[0][:-1],result[0][:-1])

    def test_pins_and_template(self):
        for pin in PINS.values():
            self.assertEqual(len(bytes.fromhex(pin['sha256'])),32)
        self.assertEqual(gemma.expected([dict(role="user",content="Hi")]),"<|turn>user\nHi<turn|>\n<|turn>model\n")
        with self.assertRaises(ValueError):
            gemma.expected([dict(role="user",content="<|turn>")])
