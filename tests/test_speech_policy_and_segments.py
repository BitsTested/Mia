import unittest
from threading import Event
from mia_auto_segments import detect_phrases,automatic_plan
from mia_speech_policy import recognition_plan,selective_repair_eligible

class SpeechPolicyTests(unittest.TestCase):
    def test_adaptive_admission_and_no_second_pass(self):
        for language in ("auto","en","es"):
            plan=recognition_plan(language=language,quality_requested=True,external_power=True,
                available_ram_bytes=8*1024**3,small_ready=True,small_admitted=True)
            self.assertEqual((plan.model,plan.language,plan.automatic_retry,plan.confirmation_required),("small",language,False,True))
        for power,ram,ready,admitted in [(False,8,True,True),(None,8,True,True),(True,4,True,True),(True,8,False,True),(True,8,True,False)]:
            self.assertEqual(recognition_plan(quality_requested=True,external_power=power,available_ram_bytes=ram*1024**3,
                small_ready=ready,small_admitted=admitted).model,"base")
        self.assertEqual(recognition_plan(external_power=True,available_ram_bytes=8*1024**3,small_ready=True,small_admitted=True).model,"base")
    def test_protect_sensitive_and_uncertain_inputs(self):
        for text,words,lang,prob,retry in [
           ("My name is Tom.",("tom",),"en",.99,False),("Explain why 17 files disappeared.",("files",),"en",.99,False),
           ("What is the reason for this?",("reason",),"en",.2,False),
           ("What is the reason for this?",("reason",),"en",.99,True),
           ("Explain why we should not move.",("move",),"en",.99,False),
           ("Explain why the plants grow.",("plants","grow"),"en",.99,False)]:
            self.assertFalse(selective_repair_eligible(text,words,language=lang,probability=prob,retry=retry),text)
    def test_selective_ordinary_question(self):
        self.assertTrue(selective_repair_eligible("Explain why the plants grow.",("plants",),language="en",probability=.95))

class AutoSegmentTests(unittest.TestCase):
    def test_exact_coverage_and_names_numbers(self):
        text="Please tell Rosa that the total is 12.50.  La cantidad es de 12,50 pesos."
        segments=detect_phrases(text)
        self.assertEqual([l for l,_ in segments],["en","es"])
        self.assertEqual("".join(t for _,t in segments),text)
        token=Event();plan=automatic_plan("owner",text,turn_token=token)
        self.assertIs(plan.turn_token,token)
        self.assertEqual(plan.text,text)
    def test_conservative_abstention(self):
        for text in ("Hi.", "Please tell me qué significa esto.", "Dr. Vera is here. La puerta está abierta.",
                     "Please visit https://example.com. La puerta está abierta.",
                     'He said "Hola". La puerta está abierta.',"The cat is here."):
            self.assertIsNone(automatic_plan("owner",text,turn_token=Event()),text)
    def test_monolingual_unchanged(self):
        for text,lang in (("The cat is here. We can go tomorrow.","en"),("La puerta está abierta. Podemos salir mañana.","es")):
            self.assertEqual(detect_phrases(text),((lang,text),))
            self.assertIsNone(automatic_plan("owner",text,turn_token=Event()))
