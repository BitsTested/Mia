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

    def test_only_one_allocation_variable_changes(self):
        from qa.selection.pressure import experiment
        flags="server -ctk f16 -ctv f16 -ub 512 -b 512 -ngl 0".split()
        self.assertEqual(experiment(flags,"K"), "server -ctk q8_0 -ctv q8_0 -ub 512 -b 512 -ngl 0".split())
        self.assertEqual(experiment(flags,"U"), "server -ctk f16 -ctv f16 -ub 128 -b 512 -ngl 0".split())
        with self.assertRaises(ValueError):
            experiment(flags+["-ctk","f16"],"K")
        with self.assertRaises(ValueError):
            experiment(["-ub","64"],"U")

    def test_experimental_routing(self):
        from qa.selection.switch import choose
        for q in ("How many birds?", "¿Cuántas mesas?", "Suma el importe", "Room 8"):
            self.assertEqual(choose(q),"q3")
        self.assertEqual(choose("Buenas tardes"),"gemma")

    def test_native_thread_probe(self):
        from qa.selection.pressure import experiment
        for n in ("2","3"):
            args=experiment("server -t 4 -c 2048 -tb 4 -ngl 0".split(),"T"+n)
            self.assertEqual(args, ["server","-t",n,"-c","2048","-tb",n,"-ngl","0"])
