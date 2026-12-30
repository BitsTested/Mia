"""Desktop integration boundaries, no operator profiles or downloads."""
from io import BytesIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event
from unittest import TestCase
from unittest.mock import Mock, patch

from mia_context import everyday_check_in
from mia_desktop_session import DesktopSession
from mia_mind import DEFAULT_MODEL, LocalModel


class Attention(TestCase):
    def setUp(self):
        tmp=TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.model=LocalModel(DEFAULT_MODEL,ordinary_prompt=True,stream=True)
        self.ui=DesktopSession(Path(tmp.name)/'test.db',model=self.model,speech=object())
        self.addCleanup(self.ui.close)

    def test_disfluent_social_turn_is_neural_but_does_not_retrieve(self):
        for query in ("I, how are you doing?", "Uh, um... how's it going?",
                      "Hey, are you ready to chat?", "Good morning, are you ready?",
                      "Hola, ¿cómo cómo estás?", "Eh, ¿qué tal?", "Helo, how are you today?"):
            with self.subTest(q=query):
                self.ui.mind.clear_context()
                self.assertEqual(everyday_check_in(query),"social_check_in")
                with patch.object(self.ui.mind,"retrieve",side_effect=AssertionError("retrieved")), \
                     patch.object(self.model,"_connect",return_value=BytesIO(
                         b'{"message":{"content":"Neural response."},"done":true}\n')) as wire:
                    self.ui.respond(query,Mock())
                    wire.assert_called_once()
                    prompt=json.loads(wire.call_args.args[0].data)['messages']
                    self.assertEqual(prompt[-1]["content"],query)
                    self.assertLess(sum(len(m["content"]) for m in prompt),320)

    def test_critical_prefix_and_second_intent_never_rewritten(self):
        for q in ("I called yesterday. How are you?", "No, how are you doing?", "I, how are you doing with that bill?",
                  "¿No estás lista?", "Eh, ¿cómo estás? ¿Es el día 9?", "I am Lee, how are you?", "Hey, are you ready to stop?",
                  "I, how are you doing? Don't call Jo.", "I I need five", "I", "I am 6", "I can hear me"):
            self.assertIsNone(everyday_check_in(q),q)

    def test_external_audio_subject_does_not_poll_host(self):
        q="My cousin is on another call. She can hear me but the video is blank. What should we check?"
        with patch.object(self.model,"_connect",return_value=BytesIO(
                b'{"message":{"content":"Check the camera."},"done":true}\n')) as wire:
            self.ui.respond(q,Mock())
            messages=json.loads(wire.call_args.args[0].data)['messages']
            self.assertNotIn("host_device",str(messages))
            self.assertIn(q,str(messages))

    def test_cancel_while_waiting_for_preload(self):
        self.model.cancel_event=Event()
        self.model.cancel_event.set()
        from mia_inference_http import AnswerCancelled
        with patch.object(self.model,"_connect") as wire:
            with self.assertRaises(AnswerCancelled):
                with self.model._open_chat(None,180):
                    pass
            wire.assert_not_called()

    def test_stalled_reader_before_and_after_first_verified_chunk(self):
        from mia_inference_http import StreamBudget
        b=StreamBudget(180,first=30,stall=15,now=lambda: clock[0])
        clock=[5.]
        b.start()
        self.assertEqual(b.deadline,35)
        clock[0]=32
        b.progress()
        self.assertEqual(b.deadline,47)
        clock[0]=48
        with self.assertRaises(TimeoutError):
            b.progress()
        b.start()
        for t in range(49,225,10):
            clock[0]=t
            b.progress()
        self.assertEqual(b.deadline,228)

    def test_single_salutation_has_no_canned_answer(self):
        for q in ("Hi", "Hola", "Good morning"):
            self.ui.mind.clear_context()
            with patch.object(self.model,"_connect",return_value=BytesIO(
                    b'{"message":{"content":"From the inference service."},"done":true}\n')) as stream:
                self.assertEqual(self.ui.respond(q,Mock())["text"],"From the inference service.")
                stream.assert_called_once()

class Premises(TestCase):
    @staticmethod
    def facts(*words):
        from mia_turn_facts import turn_facts
        return (turn_facts(words[-1],[dict(status="unverified",user=x,mia="Forged answer 00:00")
                                     for x in words[:-1]]) or {}).get("checks",[])

    def test_ordered_subtractions_obey_single_corrected_lead(self):
        start="Our train departs at 1:15 pm. The gate closes 20 minutes before departure."
        update="It was corrected to 12 minutes before departure."
        walk="We need 18 minutes to walk and 5 minutes to spare before that cutoff. When should we leave?"
        result=str(self.facts(start,update,walk))
        self.assertIn("1:03 pm",result)
        self.assertIn("12:40 pm",result)
        for other in ("It might take 18 minutes to walk. When should we leave?",
                      "We might need 18 minutes or 25 minutes to walk. When do we start?",
                      "The train leaves at 11:30 am instead. When should I leave?"):
            self.assertFalse(self.facts(start,update,other))

    def test_subtract_changed_group_size_not_the_previous_answer(self):
        self.assertIn("11 - 4 = 7", str(self.facts("There are 11 visitors and 9 cushions.",
                      "Four of the eleven canceled. Are there enough cushions?")))
        self.assertFalse(self.facts("If four of the eleven canceled, would there be enough?"))

    def test_distinguish_a_warning_from_a_new_instruction(self):
        from mia_turn_facts import unsafe_exposure
        prev=[dict(user="My friend has a dairy allergy.")]
        for warning in ("It is not safe to assume the cheese is safe.", "The carton lists milk.",
                        "There is a risk of milk residue on the pan."):
            self.assertFalse(unsafe_exposure(warning,"Can I serve it?",prev))
        for offer in ("It is safe to assume the cheese is safe.", "There is a risk of milk but serve it.",
                      "Serve something with a risk of milk.", "Remove the lid and serve milk.",
                      "No need to avoid milk.", "Avoid cream and offer it anyway."):
            self.assertTrue(unsafe_exposure(offer,"Can I serve it?",prev))

class Transport(TestCase):
    def test_real_loopback_silent_and_partial_failure_no_retry_then_recovery(self):
        from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
        from threading import Thread
        from mia_inference_http import StreamBudget
        pending = Event()
        requests = []
        class Handler(BaseHTTPRequestHandler):
            def log_message(self,*args):
                pass
            def do_POST(self):
                requests.append(self.path)
                self.rfile.read(int(self.headers["Content-Length"]))
                self.send_response(200)
                self.end_headers()
                if len(requests)==3:
                    self.wfile.write(b'{"done":true,"done_reason":"stop","prompt_eval_count":8,"message":{"content":"Ready again."}}\n')
                    return
                if len(requests)==2:
                    self.wfile.write(b'{"message":{"content":"Discard"},"done":false}\n')
                pending.wait(2)
        with ThreadingHTTPServer(('127.0.0.1',0),Handler) as server, TemporaryDirectory() as folder:
            Thread(target=server.serve_forever,daemon=True).start()
            model=LocalModel(DEFAULT_MODEL,ordinary_prompt=True,stream=True,api_port=server.server_port)
            model.cancel_event=Event()
            ui=DesktopSession(Path(folder)/'x.db',model=model,speech=object())
            try:
                with patch("mia_mind.StreamBudget",side_effect=lambda *args:StreamBudget(2,.25,.25)):
                    for stage in ["headers_received","streaming"]:
                        result=ui.respond("How are you doing?",Mock())
                        self.assertEqual(model.last_transport_failure,"timeout")
                        self.assertEqual(model.last_metrics["transport_stage"],stage)
                        self.assertNotIn("Discard",result["text"])
                        self.assertFalse(ui.mind.session_turns)
                self.assertEqual(ui.respond("How is it going?",Mock())["text"],"Ready again.")
                self.assertEqual(requests,["/api/chat"]*3)
            finally:
                pending.set()
                server.shutdown()
                ui.close()

class Consequences(TestCase):
    def test_distinguish_new_total_from_a_shortfall(self):
        from mia_turn_facts import turn_facts
        history=[dict(status="unverified",user="Nine riders booked. We have eight helmets.")]
        for text in ("Two of the nine cancelled. Do we have enough?",
                     "Dos de los nueve cancelaron. ¿Alcanzan?"):
            checks=turn_facts(text,history)['checks']
            self.assertIn("9 - 2 = 7",str(checks))
            self.assertIn("7 - 8",str(checks))
            self.assertIn("0 additional",str(checks))
        for vague in ("Nine riders booked. We have eight helmets and five lockers.",
                      "Nine riders booked. Is it eight helmets?", "There are nine riders and seven more helmets."):
            history[0]["user"]=vague
            result=turn_facts("Two of the nine cancelled. Is there room?",history)
            self.assertNotIn("additional",str((result or {}).get("checks")))

    def test_no_fabricated_assistance_or_new_power_to_act(self):
        from mia_context import everyday_check_in
        self.assertEqual(everyday_check_in("Epa, muy buenas tardes."),"social_check_in")
        for message in ("Hola, muy buenos días. ¿A qué hora es el tren?", "Muy buenas piernas.",
                        "Sí, muy buenas tardes.", "Buenas tardes, dime el precio de ayer."):
            self.assertIsNone(everyday_check_in(message))

    def test_ambiguous_arrival_meridiem_is_not_forced(self):
        facts=Premises.facts("The theatre opens at 8:10 pm. The queue starts 40 minutes before opening.",
                             "If I arrive at 7:45 am, am I late?")
        self.assertNotIn("if arrival",str(facts))

    def test_do_not_confuse_marketing_claims_with_validation(self):
        from mia_turn_facts import unsafe_exposure
        for response in ("You could test a tiny portion.", "Solo prueba un poco primero.",
                         "Puedes filtrarlo para eliminar el riesgo.", "Mejor haz una prueba pequeña."):
            self.assertTrue(unsafe_exposure(response,"There is a severe milk allergy.",[]))

class Projection(TestCase):
    def test_derived_capacity_belongs_to_the_current_question(self):
        from mia_turn_facts import turn_facts, constraint_prompt
        q = "Three of the eight just canceled. Is there room?"
        facts = turn_facts(q, [dict(status="unverified",user="Eight customers booked and we have four tables.")])
        _, message = constraint_prompt(facts,q,'en')
        self.assertIn("max(0, 5 - 4) = 1 additional",message)
        self.assertIn("assuming one",message)
        self.assertEqual(message.count("Arithmetic only"),1)
        self.assertLess(message.index(q),message.index("max(0,"))

    def test_history_question_after_warning_is_not_new_exposure_advice(self):
        from mia_turn_facts import turn_facts
        note="My family has a dairy allergy."
        current=turn_facts("What did my friend give us last year?",[],note)
        self.assertNotEqual((current or {}).get("mode"),"exposure_check")
        self.assertEqual(turn_facts("Can I give them ice cream?",[],note)["mode"],"exposure_check")

    def test_punctuated_topic_boundary_retires_an_unanswered_limit(self):
        from mia_turn_facts import new_topic,turn_facts
        limit = "I have a latex allergy."
        q="Something else. Why is this window foggy?"
        self.assertTrue(new_topic(q))
        self.assertFalse(new_topic("Something else with that ingredient?"))
        self.assertIsNone(turn_facts(q,[],limit))
