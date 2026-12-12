import json
import unittest
from unittest.mock import patch
from mia_mind import LocalModel,DEFAULT_MODEL,SCOPED_SYSTEM_PROMPT,REFINED_PREFIX_SYSTEM_PROMPT
from mia_prompt_prefix import stable_reference_envelope
from mia_speech_policy import selective_repair_eligible

class RefinedPrefixTests(unittest.TestCase):
    def test_clock_last_and_all_data_preserved(self):
        data={"context":{"language":"es","self_model":{"local_time":"2026-12-12T08:01:00",
              "calendar":{"today":"Saturday"},"host_device":{"battery":90},"future_field":None},
              "saved_operator_identity":{"name":"Synthetic One"},"relevant_memories":[{"text":"blue"}]},
              "question_subject":"operator"}
        one=stable_reference_envelope(data,"Pregunta uno",refined=True)
        self.assertLess(one.index('"calendar"'),one.index('"local_time"'))
        self.assertLess(one.index('"host_device"'),one.index('"local_time"'))
        ref=one.partition("\n\nCurrent request:\n")[0]
        self.assertEqual(json.loads(ref.split("\n",1)[1]),data)
        data["context"]["self_model"]["local_time"]="2026-12-12T08:02:00"
        data["context"]["saved_operator_identity"]["name"]="Synthetic Two"
        two=stable_reference_envelope(data,"Pregunta dos",refined=True)
        self.assertNotIn("Synthetic One",two)
        self.assertNotIn("08:01",two)
        self.assertIn("08:02",two)

    def test_refinement_is_opt_in_and_keeps_settings(self):
        context={"language":"en","self_model":{"local_time":"now","calendar":{}},
                 "relevant_memories":[{"text":"My favorite color is blue"}],
                 "recent_session_turns":[{"user":"What is glass?","mia":"Glass can be brittle."}]}
        requests=[]
        with patch("mia_mind.build_opener") as factory:
            factory.return_value.open.return_value.__enter__.return_value.read.return_value=b'{"message":{"content":"Synthetic answer"}}'
            for refined in (False,True):
                m=LocalModel(DEFAULT_MODEL,scoped_prompt=True,reusable_prefix=True,refined_prefix=refined)
                m.answer("Explain how a pulley works.",context)
                requests.append(json.loads(factory.return_value.open.call_args.args[0].data))
                self.assertEqual(m.last_metrics["refined_prefix_applied"],refined)
        for field in ("options","model","keep_alive","stream"):
            self.assertEqual(requests[0][field],requests[1][field])
        def evidence(p):
            return json.loads(p["messages"][1]["content"].partition("\n\nCurrent request:\n")[0].split("\n",1)[1])
        self.assertEqual(evidence(requests[0]),evidence(requests[1]))
        self.assertEqual(requests[1]["messages"][0]["content"],REFINED_PREFIX_SYSTEM_PROMPT)
        self.assertFalse(LocalModel(DEFAULT_MODEL).refined_prefix)
        # This is an instruction-size observation, not a latency assertion.
        self.assertLess(len(REFINED_PREFIX_SYSTEM_PROMPT),len(SCOPED_SYSTEM_PROMPT))

    def test_spanish_question_and_sensitive_exclusions(self):
        kw=dict(language="es",probability=.95)
        self.assertTrue(selective_repair_eligible("¿Cómo funciona el motor de madera?",("motor",),**kw))
        self.assertFalse(selective_repair_eligible("¿Cómo funciona el motor de madera?",("motor",),retry=True,**kw))
        self.assertFalse(selective_repair_eligible("¿Cómo se llama mi amigo Pedro?",("pedro",),**kw))
        self.assertFalse(selective_repair_eligible("¿Cómo funciona una rueda de 12 pulgadas?",("motor",),**kw))

    def test_recognition_retry_identical_text_is_still_a_retry(self):
        from types import SimpleNamespace
        from unittest.mock import Mock
        from mia_desktop_session import DesktopSession
        from mia_voice import Transcript
        speech=SimpleNamespace(model=object(),record=Mock(return_value=b"synthetic audio"),
            transcribe=Mock(side_effect=[Transcript("Same recognized words","fr",.8,()),
                                         Transcript("Same recognized words","en",.9,())]))
        session=SimpleNamespace(_submission_at=None,speech=speech,
            preferences=lambda:{"microphone":None,"language":"auto"},
            mind=SimpleNamespace(language="en"),corrections=SimpleNamespace(suggest=lambda x:x),
            model=object(),selective_repair=True)
        review=DesktopSession.listen(session,lambda _:None)
        self.assertTrue(review["recognition_retry"])
        self.assertEqual(review["original"],review["suggestion"])
        self.assertEqual(review["language_probability"],0.0)
        self.assertEqual(len(session.pipeline_timings["asr_passes_ms"]),2)
        self.assertEqual(speech.transcribe.call_count,2)
        self.assertIsNotNone(session.pending)
