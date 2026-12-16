from contextlib import closing
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event, Thread
from time import perf_counter
from unittest import TestCase
from unittest.mock import Mock, patch

from mia_context import everyday_check_in
from mia_desktop_session import DesktopSession
from mia_mind import AnswerCancelled, DEFAULT_MODEL, InferenceFailure, LocalModel, literal_ack_request, reported_inference_failure
from mia_output_contract import OutputContractError
from mia_runtime import LocalRuntime


class OrdinaryContextTests(TestCase):
    response = b'{"message":{"content":"A complete reply."},"done_reason":"stop"}'

    def test_desktop_cpu_probes_use_literal_payload_without_reference_context(self):
        model = LocalModel(DEFAULT_MODEL, ordinary_prompt=True)
        for prompt, code in (("Reply with the exact code ONLY: violet-731.", "violet-731"),
                             ("Responde solo con el código exacto: azul-482.", "azul-482")):
            self.assertEqual(literal_ack_request(prompt), code)
            raw = json.dumps({"message": {"content": code}, "done_reason": "stop"}).encode()
            with patch.object(model, "_read_chat", return_value=raw) as send:
                self.assertEqual(model.answer(prompt, {"language": "en", "self_model": {"host": "unused"}}), code)
                self.assertNotIn(b"unused", send.call_args.args[0].data)
                self.assertEqual(model.last_metrics["instruction_route"], "literal_acknowledgment")
        self.assertIsNone(literal_ack_request("Reply with the exact code ONLY: violet-731. Then save it."))

    def test_check_in_matches_a_whole_request(self):
        self.assertEqual(everyday_check_in("Hey MIA, good morning! How’s it going?"), "social_check_in")
        self.assertEqual(everyday_check_in("Hola MIA, ¿me oyes?"), "message_check_in")
        for question in ("Can you hear me and read my saved notes?", "MIA, did you get that?",
                         "¿Me escuchas por el micrófono externo?", '"Can you hear me?"',
                         "Hello, [can you hear me]", "Can you hear me and what is my name?"):
            with self.subTest(question=question):
                self.assertIsNone(everyday_check_in(question))

    def test_check_in_uses_channel_without_private_or_hardware_data(self):
        model = LocalModel(DEFAULT_MODEL, ordinary_prompt=True)
        with patch.object(model, "_read_chat", return_value=self.response) as send:
            for channel, label in (("typed", "typed message"), ("confirmed_voice", "reviewed transcript")):
                model.answer("Hello, can you hear me?", {
                    "language": "en",
                    "self_model": {"input_mode": channel, "host_device": "DO NOT SEND DEVICE"},
                    "active_operator_profile": "DO NOT SEND PROFILE",
                    "recent_session_turns": [{"user": "DO NOT SEND HISTORY"}],
                })
                wire = json.loads(send.call_args.args[0].data)
                self.assertEqual(len(wire["messages"]), 2)
                self.assertIn(label, wire["messages"][-1]["content"])
                self.assertNotIn("can you hear me", wire["messages"][-1]["content"].casefold())
                self.assertIn("Never claim to hear live audio", wire["messages"][0]["content"])
                self.assertNotIn("DO NOT SEND", str(wire["messages"]))
                self.assertEqual(model.last_metrics["context_scope"], "message_check_in")
                self.assertEqual(model.last_metrics["prompt_input_bytes"]["environment"], 0)
                self.assertEqual(wire["options"]["num_predict"], 256)

    def test_public_question_and_followup_keep_complete_exchange(self):
        model = LocalModel(DEFAULT_MODEL, ordinary_prompt=True)
        question = "¿Por qué se empañan los lentes al entrar en un lugar cálido?"
        reference = {"language": "es", "active_operator_profile": "Synthetic Profile"}
        with patch.object(model, "_read_chat", return_value=self.response) as send:
            model.answer(question, reference)
            self.assertEqual(model.last_metrics["context_scope"], "fresh_standalone")
            prior = {"user": question, "mia": "El vapor se condensa en la superficie fría.",
                     "status": "unverified"}
            followup = "¿Y qué cambia si el aire está más seco?"
            reference["recent_session_turns"] = [prior]
            model.answer(followup, reference)
            wire = json.loads(send.call_args.args[0].data)
            self.assertEqual([turn["content"] for turn in wire["messages"][1:]],
                             [question, prior["mia"], followup])
            self.assertEqual(model.last_metrics["context_scope"], "standalone_followup")
            self.assertGreater(model.last_metrics["prompt_input_bytes"]["history"], 0)
            reference["relevant_memories"] = [{"text": "Guarded synthetic testimony."}]
            model.answer(followup, reference)
            self.assertIn("Guarded synthetic testimony.", json.loads(send.call_args.args[0].data)["messages"][-1]["content"])
            self.assertEqual(model.last_metrics["context_scope"], "unchanged")
            self.assertGreater(model.last_metrics["prompt_input_bytes"]["retrieval"], 0)

    def test_phase_change_evidence_stays_in_a_related_public_exchange(self):
        model = LocalModel(DEFAULT_MODEL, ordinary_prompt=True)
        with patch.object(model, "_read_chat", return_value=self.response) as send:
            question = "Why do wet clothes dry faster in moving air?"
            context = {"language": "en"}
            for text, evidence in ((question, "Net evaporation"), ("Why do trees shed their leaves?", None)):
                model.answer(text, context)
                system = json.loads(send.call_args.args[0].data)["messages"][0]["content"]
                self.assertEqual("Net evaporation" in system, evidence is not None)
            earlier = [{"user": question, "mia": "Airflow can replace moist air.", "status": "unverified"}]
            model.answer("Would that still happen in very humid air?", context | {"recent_session_turns": earlier})
            system = json.loads(send.call_args.args[0].data)["messages"][0]["content"]
            self.assertIn("cannot by itself restore net evaporation at equilibrium", system)

    def test_ventilation_followup_keeps_the_temperature_condition(self):
        model = LocalModel(DEFAULT_MODEL, ordinary_prompt=True)
        earlier = {"user": "Why does the windshield fog up in the garage?",
                   "mia": "The windshield is below the air's dew point.", "status": "unverified"}
        followup = "Would opening a door clear the glass at the same relative humidity?"
        with patch.object(model, "_read_chat", return_value=self.response) as send:
            model.answer(followup, {"language": "en", "recent_session_turns": [earlier]})
        messages = json.loads(send.call_args.args[0].data)["messages"]
        self.assertIn("Equal relative humidity at different air temperatures", messages[0]["content"])
        self.assertIn("give the condition for clearing", messages[0]["content"])
        self.assertEqual(messages[-1]["content"], followup)

    def test_bounded_gas_scenario_keeps_unknown_initial_conditions(self):
        model = LocalModel(DEFAULT_MODEL, ordinary_prompt=True)
        question = ("Dos recipientes sellados contienen gas a la misma temperatura. "
                    "Uno es rígido y otro se puede deformar. Si los calentamos, ¿qué presión se puede calcular?")
        with patch.object(model, "_read_chat", return_value=self.response) as send:
            model.answer(question, {"language": "es"})
            messages = json.loads(send.call_args.args[0].data)["messages"]
            self.assertEqual(model.last_metrics["context_scope"], "fresh_standalone")
            self.assertIn("temperature alone cannot determine", messages[0]["content"])
            self.assertIn("do not establish equal initial pressures", messages[0]["content"])
            self.assertEqual(messages[-1]["content"], question)

    def test_public_topic_after_greeting_retains_the_greeting_and_subject(self):
        model = LocalModel(DEFAULT_MODEL, ordinary_prompt=True)
        greeting = {"user": "Hola MIA, ¿cómo te va?", "mia": "Hola, gusto de leerte.", "status": "unverified"}
        question = "¿Por qué tiembla una hoja cuando sopla el viento?"
        followup = "¿Y qué cambia si la hoja está mojada?"
        first = {"user": question, "mia": "El aire ejerce una fuerza sobre la hoja.", "status": "unverified"}
        with patch.object(model, "_read_chat", return_value=self.response) as send:
            for current, history in ((question, [greeting]), (followup, [greeting, first])):
                model.answer(current, {"language": "es", "recent_session_turns": history})
                self.assertEqual(model.last_metrics["context_scope"], "standalone_followup")
                content = [item["content"] for item in json.loads(send.call_args.args[0].data)["messages"]]
                self.assertEqual(content[1:], [text for turn in history for text in (turn["user"], turn["mia"])] + [current])
            model.answer(followup, {"language": "es", "recent_session_turns": [greeting]})
            self.assertEqual(model.last_metrics["context_scope"], "unchanged")

    def test_public_topic_changes_keep_the_relevant_thread_on_the_short_desktop_route(self):
        model = LocalModel(DEFAULT_MODEL, ordinary_prompt=True)
        questions = [
            "Why does a cold window fog up beside a kettle?",
            "Why do tall trees sway during a storm?",
            "What if the branches are laden with ice?",
            "Why do metal spoons feel cooler than wooden spoons?",
            "Would soaking them in warm soup change the result?",
        ]
        with TemporaryDirectory() as root, closing(DesktopSession(
                Path(root) / "public.sqlite3", model=model, speech=object())) as session:
            with patch.object(model, "_read_chat", return_value=self.response) as send:
                for index, question in enumerate(questions):
                    session.respond(question, lambda _: None)
                    self.assertEqual(model.last_metrics["context_scope"],
                                     "standalone_followup" if index in (2, 4) else "fresh_standalone")
                    messages = json.loads(send.call_args.args[0].data)["messages"]
                    self.assertEqual([item["content"] for item in messages if item["role"] == "user"],
                                     questions[max(0, index - (index in (2, 4))):index + 1])
                    self.assertNotIn("_complete_public_tail", str(messages))
                    if index > 0:
                        self.assertNotIn("dew point", messages[0]["content"])
                self.assertEqual([turn["user"] for turn in session.mind.session_turns], questions)

    def test_shared_setting_in_an_older_followup_does_not_reload_the_other_topic(self):
        model = LocalModel(DEFAULT_MODEL, ordinary_prompt=True)
        history = [
            {"user": "Why does a cold window fog up beside a kettle?", "mia": "The glass is cold."},
            {"user": "Would opening a door help if the next room is humid?", "mia": "It depends."},
            {"user": "Why do ceiling fans cool people without cooling rooms?", "mia": "The air moves."},
        ]
        with patch.object(model, "_read_chat", return_value=self.response) as send:
            model.answer("What if the room is empty and the fan is left on?", {
                "language": "en", "_complete_public_window": True,
                "recent_session_turns": [dict(turn, status="unverified") for turn in history],
            })
        messages = json.loads(send.call_args.args[0].data)["messages"]
        self.assertIn("motor adds heat", messages[0]["content"])
        self.assertEqual([part["content"] for part in messages[1:-1]], [history[-1]["user"], history[-1]["mia"]])

    def test_ordinary_routing_keeps_a_followup_with_a_missing_topic_on_the_full_route(self):
        model = LocalModel(DEFAULT_MODEL, ordinary_prompt=True)
        with TemporaryDirectory() as root, closing(DesktopSession(
                Path(root) / "continuity.sqlite3", model=model, speech=object())) as session:
            questions = [
                "Why does a garden hose lose pressure near its far end?",
                "Would reducing the length help the stream?",
                "What if the pipe makes a sharp turn?",
                "How would opening another outlet affect it?",
                "Would raising the tap change the result?",
            ]
            with patch.object(model, "_read_chat", return_value=self.response) as send:
                for question in questions:
                    session.respond(question, lambda _: None)
                self.assertEqual(model.last_metrics["context_scope"], "unchanged")
                messages = json.loads(send.call_args.args[0].data)["messages"]
                self.assertIn("recent_session_turns", messages[-1]["content"])

    def test_previous_nonpublic_turn_preserves_the_full_context_after_the_window_fills(self):
        model = LocalModel(DEFAULT_MODEL, ordinary_prompt=True)
        with TemporaryDirectory() as root, closing(DesktopSession(
                Path(root) / "private.sqlite3", model=model, speech=object())) as session:
            with patch.object(model, "_read_chat", return_value=self.response) as send:
                for question in ("My private note for this conversation is silver oak.",
                                 "Why do wet clothes dry in moving air?",
                                 "Why do leaves change color during autumn?",
                                 "Why do rough surfaces slow skating?",
                                 "Would the same explanation cover rolling wheels?"):
                    session.respond(question, lambda _: None)
                self.assertEqual(model.last_metrics["context_scope"], "unchanged")
                self.assertNotIn("_complete_public_tail", str(send.call_args.args[0].data))

    def test_spanish_reflexive_word_alone_does_not_reload_an_older_public_topic(self):
        model = LocalModel(DEFAULT_MODEL, ordinary_prompt=True)
        history = (
            "¿Por qué se empaña el parabrisas cuando hay humedad?",
            "¿Y qué pasa si abro una ventana sin saber la humedad exterior?",
            "¿Por qué flotan los cubos de hielo en el agua?",
            "¿Y qué cambia si el agua tiene sal?",
        )
        for question, scope in (
            ("¿Por qué se forma escarcha en un congelador?", "fresh_standalone"),
            ("¿Por qué se seca el parabrisas al soplar aire caliente?", "unchanged"),
        ):
            with self.subTest(question=question), TemporaryDirectory() as root, closing(DesktopSession(
                    Path(root) / "public.sqlite3", model=model, speech=object())) as session:
                for old in history:
                    session.mind.remember_turn(old, "Una respuesta de prueba.", "unverified")
                with patch.object(model, "_read_chat", return_value=self.response) as send:
                    session.respond(question, lambda _: None)
                self.assertEqual(model.last_metrics["context_scope"], scope)
                self.assertEqual("parabrisas" in json.loads(send.call_args.args[0].data)["messages"][-1]["content"],
                                 scope == "unchanged")

    def test_independent_scenarios_preserve_the_question_and_guard_evidence(self):
        model = LocalModel(DEFAULT_MODEL, ordinary_prompt=True)
        with patch.object(model, "_read_chat", return_value=self.response) as send:
            for question in ("Tengo media hora para prepararme. Suggest one useful thing I could do.",
                             "A tap delivers seven gallons in five minutes. How much would it deliver in ten minutes?",
                             "Dos botellas contienen agua. Una está abierta. Si las muevo, ¿qué puedo esperar?"):
                model.answer(question, {"language": "es"})
                self.assertEqual(model.last_metrics["context_scope"], "fresh_standalone", question)
                self.assertEqual(json.loads(send.call_args.args[0].data)["messages"][-1]["content"], question)
            model.answer("Tengo una cita. Give me the address I told you earlier.", {"language": "es"})
            self.assertEqual(model.last_metrics["context_scope"], "unchanged")

    def test_delivery_check_rejects_affirmative_hearing_claims(self):
        model = LocalModel(DEFAULT_MODEL, ordinary_prompt=True)
        for language, question, fabricated, truthful in (
            ("en", "Can you hear me?", "I can hear you. Your message came through.",
             "I got your typed message, but I can't hear live audio."),
            ("es", "¿Me oyes?", "Sí, te oigo perfectamente.", "Recibí el texto. No puedo escucharte en vivo."),
        ):
            for answer, accepted in ((fabricated, False), (truthful, True)):
                raw = json.dumps({"message": {"content": answer}, "done_reason": "stop"}).encode()
                with patch.object(model, "_read_chat", return_value=raw):
                    if accepted:
                        self.assertEqual(model.answer(question, {"language": language}), answer)
                    else:
                        with self.assertRaisesRegex(OutputContractError, "unobserved_hearing"):
                            model.answer(question, {"language": language})

    def test_stock_walk_metadata_covers_every_approved_phase(self):
        import mia_walk_1ef7 as approved
        from mia_avatar_context import completed_activity
        for direction, clip in approved.verified_index()["clips"].items():
            count = len(clip["frames"])
            self.assertTrue(approved.valid_state("gym", direction, count - 1))
            self.assertFalse(approved.valid_state("gym", direction, count))
            event = {"clip": direction, "outfit": "gym", "artwork": approved.SOURCE, "cycles": 1}
            self.assertEqual(completed_activity(event), event)
            self.assertIsNone(completed_activity(dict(event, cycles=0)))

    def test_two_native_sizes_share_only_the_matching_walk_cell(self):
        from collections import OrderedDict
        from mia_sprite import CharacterArt, reconstructed_walk

        art = CharacterArt.__new__(CharacterArt)
        art.tk, art.root = Mock(), Mock()
        art.sheet = Mock()
        art.frames = OrderedDict()
        art.last_cell = None
        art.source_for_frame = lambda outfit, clip, index: (reconstructed_walk.SOURCE, index)
        first = art.frame("gym", "down", 0, 4)
        large = art.frame("gym", "down", 0, 1)
        self.assertEqual(art.tk.PhotoImage.call_count, 3)
        self.assertEqual(art.last_cell[:2], (reconstructed_walk.SOURCE, 0))
        art.frame("gym", "down", 1, 1)
        self.assertEqual(art.tk.PhotoImage.call_count, 5)
        self.assertEqual(art.last_cell[:2], (reconstructed_walk.SOURCE, 1))
        self.assertIs(art.frame("gym", "down", 0, 4), first)
        self.assertIs(art.frame("gym", "down", 0, 1), large)
        self.assertEqual(art.tk.PhotoImage.call_count, 5)


class InferenceRecoveryTests(TestCase):
    def test_specific_failures_are_silent_without_history_or_duplicate_inference(self):
        failures = [
            (TimeoutError(), "timeout", "didn’t finish"),
            (InferenceFailure("missing_model"), "missing_model", "Qwen"),
            (InferenceFailure("startup_failed"), "startup_failed", "couldn’t start"),
            (MemoryError(), "memory_exhausted", "ran out"),
            (InferenceFailure("engine_crashed"), "engine_crashed", "stopped"),
            (ValueError(), "invalid_response", "unreadable"),
        ]
        model = LocalModel(DEFAULT_MODEL)
        with TemporaryDirectory() as root, closing(DesktopSession(
                Path(root) / "test.sqlite3", model=model, speech=object())) as session:
            session.configure("en", True, None)
            for error, kind, wording in failures:
                with self.subTest(kind=kind), patch.object(model, "_read_chat", side_effect=error) as request:
                    result = session.respond("Explain why wind can be stronger by the coast.", lambda _: None)
                    self.assertEqual(result["inference_failure"], kind)
                    self.assertIn(wording, result["text"])
                    self.assertFalse(result["speak"])
                    self.assertEqual(session.mind.session_turns, [])
                    self.assertFalse(session.audio_cache)
                    request.assert_called_once()

    def test_runner_diagnostics_and_liveness_distinguish_memory_crash_and_timeout(self):
        examples = (
            ("model requires more system memory (3 GiB) than is available (1 GiB)", "memory_exhausted"),
            ("llama runner process no longer running: 1", "engine_crashed"),
            ("model 'synthetic' not found", "missing_model"),
            ("failed to start llama runner", "startup_failed"),
            ("unknown payload", "invalid_response"),
        )
        for error, kind in examples:
            self.assertEqual(reported_inference_failure(error), kind)
        runtime = LocalRuntime()
        with patch.object(runtime, "runtime_json", return_value={"models": [{"name": DEFAULT_MODEL}]}) as health:
            self.assertEqual(runtime.health_after_failure("timeout"), ("ready", "timeout"))
            health.assert_called_once_with("tags", timeout=.6)
        runtime.owned = Mock()
        runtime.owned.poll.return_value = 1
        self.assertEqual(runtime.health_after_failure("unavailable"), ("unavailable", "engine_crashed"))
        runtime.owned.terminate.assert_not_called()

    def test_timeout_restarts_the_same_verified_managed_process_only_on_next_prepare(self):
        runtime = LocalRuntime(managed_cache=Path("synthetic-models"))
        process = Mock()
        process.poll.return_value = None
        runtime.owned = process
        progress = Mock()
        with patch.object(runtime, "verified_owned", side_effect=lambda: runtime.owned is process), \
                patch.object(runtime, "models", return_value=[DEFAULT_MODEL]), \
                patch.object(runtime, "_inventory_result", return_value="ready"):
            self.assertEqual(runtime.health_after_failure("timeout"), ("unavailable", "timeout"))
            process.terminate.assert_not_called()
            self.assertEqual(runtime.prepare(progress), "ready")
            self.assertEqual(runtime.prepare(progress), "ready")
        process.terminate.assert_called_once()
        progress.assert_called_once()

    def test_timeout_recovery_leaves_a_replacement_or_unverified_listener_running(self):
        runtime = LocalRuntime(managed_cache=Path("synthetic-models"))
        process, replacement = Mock(), Mock()
        process.poll.return_value = None
        runtime.owned = process
        with patch.object(runtime, "verified_owned", side_effect=lambda: runtime.owned is process), \
                patch.object(runtime, "models", return_value=[DEFAULT_MODEL]), \
                patch.object(runtime, "_inventory_result", return_value="unavailable"):
            self.assertEqual(runtime.health_after_failure("timeout"), ("unavailable", "timeout"))
            runtime.owned = replacement
            self.assertEqual(runtime.prepare(Mock()), "unavailable")
        process.terminate.assert_not_called()
        replacement.terminate.assert_not_called()

    def test_real_socket_cancellation_before_headers(self):
        accepted = Event()
        release = Event()
        cancelled = Event()
        results = []
        received = []

        class Stall(BaseHTTPRequestHandler):
            def do_POST(self):
                received.append(self.rfile.read(int(self.headers["Content-Length"])))
                if len(received) == 1:
                    accepted.set()
                    release.wait(2)
                    return
                payload = b'{"message":{"content":"Recovered reply."}}\n{"done":true,"done_reason":"stop"}\n'
                self.send_response(200)
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)

            def log_message(self, *args):
                pass

        with ThreadingHTTPServer(("127.0.0.1", 0), Stall) as server:
            http = Thread(target=server.serve_forever, daemon=True)
            http.start()
            model = LocalModel(DEFAULT_MODEL, api_port=server.server_port, stream=True)
            model.cancel_event = cancelled

            def answer():
                try:
                    model.answer("Why do tides change?", {"language": "en"})
                except Exception as exc:
                    results.append(exc)

            worker = Thread(target=answer, daemon=True)
            worker.start()
            try:
                self.assertTrue(accepted.wait(1))
                started = perf_counter()
                cancelled.set()
                worker.join(.75)
                self.assertFalse(worker.is_alive())
                self.assertLess(perf_counter() - started, .75)
                self.assertEqual(len(received), 1)
                self.assertEqual(len(results), 1)
                self.assertIsInstance(results[0], AnswerCancelled)
                self.assertEqual(model.last_transport_failure, "cancelled")
                cancelled.clear()
                self.assertEqual(model.answer("Why do clouds move?", {"language": "en"}), "Recovered reply.")
                self.assertEqual(len(received), 2)
                self.assertTrue(model.last_metrics["stream_preview_held_after_interruption"])
            finally:
                release.set()
                server.shutdown()
                http.join(1)
