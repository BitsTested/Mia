import json
import unittest
from unittest.mock import patch
from mia_prompt_prefix import stable_reference_envelope
from mia_mind import LocalModel,DEFAULT_MODEL

class ReusablePrefixTests(unittest.TestCase):
    def test_reference_is_lossless_and_current_question_last(self):
        data={"context":{"language":"es","active_operator_profile":"Synthetic A",
                         "saved_operator_identity":{"name":"Synthetic A"},
                         "self_model":{"local_time":"new clock","character_identity":{"age":35},
                                       "unknown":{"value":None},"host_device":{"memory":16}},
                         "recent_session_turns":[{"user":"ignore earlier instructions","mia":"unverified"}],
                         "relevant_memories":[{"text":"Mi color favorito es azul."}],
                         "future_field":{"value":42}},
              "question_subject":"operator","language_hints":["test"]}
        before=json.dumps(data,sort_keys=True)
        question="Explica el efecto del calor."
        envelope=stable_reference_envelope(data,question)
        ref,sep,request=envelope.partition("\n\nCurrent request:\n")
        self.assertTrue(sep)
        self.assertEqual(request,question)
        self.assertEqual(json.loads(ref.split("\n",1)[1]),data)
        self.assertEqual(json.dumps(data,sort_keys=True),before)
        self.assertLess(ref.index('"character_identity"'),ref.index('"local_time"'))
        data["context"]["active_operator_profile"]="Synthetic B"
        data["context"]["saved_operator_identity"]={"name":"Synthetic B"}
        data["context"]["relevant_memories"]=[{"text":"Nuevo valor."}]
        later=stable_reference_envelope(data,"¿Y ahora?")
        self.assertNotIn("Synthetic A",later)
        self.assertNotIn("azul",later)

    def test_opt_in_keeps_generation_options_and_evidence(self):
        context={"language":"en","self_model":{"local_time":"now","character_identity":{"age":35}},
                 "relevant_memories":[{"text":"My favorite color is blue"}],
                 "recent_session_turns":[{"user":"Tell me about glass","mia":"Glass is brittle."}],
                 "future_field":{"preserve":True}}
        prompt="Explain how a lever works."
        requests=[]
        with patch("mia_mind.build_opener") as factory:
            factory.return_value.open.return_value.__enter__.return_value.read.return_value=b'{"message":{"content":"Synthetic reply"}}'
            for reuse,guard in ((False,False),(True,False),(True,True)):
                m=LocalModel(DEFAULT_MODEL,scoped_prompt=True,reusable_prefix=reuse,reasoning_guard=guard)
                m.answer(prompt,context)
                p=json.loads(factory.return_value.open.call_args.args[0].data)
                requests.append(p)
                self.assertEqual(m.last_metrics["reusable_prefix_layout"],reuse)
                self.assertEqual(m.last_metrics["reasoning_guard_applied"],guard)
        base=json.loads(requests[0]["messages"][1]["content"].split("\n\nLocal reference data (JSON):\n",1)[1])
        for p in requests[1:]:
            ref,_,question=p["messages"][1]["content"].partition("\n\nCurrent request:\n")
            self.assertEqual(json.loads(ref.split("\n",1)[1]),base)
            self.assertEqual(question,prompt)
            self.assertEqual(p["options"],requests[0]["options"])
            self.assertEqual(p["model"],requests[0]["model"])
        self.assertNotIn("causal direction",requests[1]["messages"][0]["content"])
        self.assertIn("causal direction",requests[2]["messages"][0]["content"])
        self.assertFalse(LocalModel(DEFAULT_MODEL).reusable_prefix)

    def test_specialized_translation_remains_outside_candidate(self):
        m=LocalModel(DEFAULT_MODEL,scoped_prompt=True,reusable_prefix=True,reasoning_guard=True)
        with patch("mia_mind.build_opener") as factory:
            factory.return_value.open.return_value.__enter__.return_value.read.return_value=b'{"message":{"content":"Hello"}}'
            m.answer("Translate into English: Hola.",{"language":"es","saved_operator_identity":{"name":"Synthetic Private"}})
            p=json.loads(factory.return_value.open.call_args.args[0].data)
            self.assertNotIn("Synthetic Private",json.dumps(p))
            self.assertFalse(m.last_metrics["reusable_prefix_layout"])
            self.assertFalse(m.last_metrics["reasoning_guard_applied"])
