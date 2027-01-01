"""Native MIA desktop window. Tk UI stays responsive during local inference."""
import os
import queue
from collections import deque
from time import perf_counter
import subprocess
from pathlib import Path
from mia_speech_rate import PLAYBACK_RATES
from mia_release import check_release, installed_version
from mia_runtime import LocalRuntime, boost_process, restore_process, BENCHMARK_PRESETS, PERFORMANCE_PRESETS
from mia_runtime_probe import RuntimeBaselineProbe
from mia_mind import LocalModel, LEAN_SYSTEM_PROMPT, COMPACT_SYSTEM_PROMPT, FULL_SYSTEM_PROMPT
from mia_inference_http import AnswerCancelled
import json
from mia_update import desktop_lock, update_lock, finish, rollback_available
import re
import sys
import threading
import tkinter as tk
from tkinter import ttk, messagebox, simpledialog, filedialog
from mia_desktop_session import DesktopSession
from mia_cognition import normalize
from mia_character import OUTFITS, WARDROBE_TRANSITIONS_ENABLED
from mia_sprite import WalkingSprite, SpeakingPortrait
from mia_neural_voice import ready as voice_ready, selected_engine
from mia_neural_voice import CLAUDE_ENGLISH_PREVIEW_TEXT, REGIONAL_PREVIEW_TEXT
from mia_maintenance import create_shortcuts
from mia_touch_keyboard import TouchKeyboard, display_state, external_keyboard_present
from mia_stream_speech import SpeechPreparation, early_group, complete_audio_segments, SpeechTurn
from mia_acceleration import AdaptiveRadeonPolicy, GPU_TRIALS, CPU_FALLBACK
from mia_diagnostics import ally_placement_status, export as export_diagnostics, measurement_window, turn_measurements
from tools.install_managed_ollama import VERSION as OLLAMA_IMPORT_VERSION, CANDIDATE_VERSION

BG="#101010"
PANEL="#2c2c2c"
TEXT="#f2f2f2"
MUTED="#a6a6a6"
ACCENT="#b9a4ed"

def install_runtime_zip(path, version=OLLAMA_IMPORT_VERSION):
    if sys.platform!="win32":
        raise ValueError("This offline engine package is for Windows x64.")
    from ctypes import windll
    from tools.install_managed_ollama import install
    source=Path(path)
    drive_type=windll.kernel32.GetDriveTypeW
    if (source.suffix.casefold()!=".zip" or not source.is_absolute() or source.drive.startswith("\\\\")
            or drive_type(source.anchor) not in (2,3) or drive_type(source.resolve().anchor) not in (2,3)):
        raise ValueError("Choose the Ollama ZIP on a local disk or USB drive.")
    if version==OLLAMA_IMPORT_VERSION:
        return install(source,home=Path.home())
    return install(source,home=Path.home(),version=version)

class Worker:
    def __init__(self, factory=DesktopSession, runtime=None, *, coordinated_default=True):
        self.coordinated_default=bool(coordinated_default)
        self.runtime=LocalRuntime() if factory is DesktopSession and runtime is None else runtime
        self._native=getattr(self.runtime,"native_rc",False) is True
        self.jobs=queue.Queue()
        self.events=queue.Queue()
        self.record_stop=threading.Event()
        self.speech_stop=threading.Event()
        self.speech_stop_requested_at=None
        self._closing=threading.Event()
        self._speech_lock=threading.Lock()
        self._speech_turns=set()
        self._latest_speech_turn=None
        self.thread=threading.Thread(target=self.loop,args=(factory,),daemon=False)
        self.thread.start()

    def play_reply(self, session, result, prefix, prepare, playback_ready, *, coordinated=False, stop=None, trusted_plan=None):
        if stop is None:
            stop=self.speech_stop
        # Isolated 1E-C.2 hook. No ordinary reply supplies a trusted plan;
        # never interpret generated text/metadata as application annotation.
        if (coordinated and trusted_plan is None and getattr(session,"automatic_bilingual",False)
                and result.get("speak") and not result.get("audition") and not stop.is_set()):
            from mia_auto_segments import automatic_plan
            trusted_plan=automatic_plan(session.active_profile,result["text"],turn_token=stop)
        if coordinated and trusted_plan is not None:
            from mia_bilingual_barrier import play_coordinated_annotated
            return play_coordinated_annotated(session,result,trusted_plan,prefix,playback_ready,stop)
        if prefix is None:
            return session.say(result,on_ready=playback_ready)
        if coordinated:
            segments=complete_audio_segments(prefix,result,prepare,stop)
            if stop.is_set():
                return True
            if segments is None:
                return session.say(result,on_ready=playback_ready)
            session.voice_timings["audio_pipeline"]="coordinated"
            # The complete final text and all approved WAVs are ready before playback.
            for index,audio in enumerate(segments):
                if stop.is_set():return True
                if not session.play_stream_audio(audio,playback_ready if index==0 else lambda:None):
                    return False
                self.events.put(("audio_segment_finished",None))
            return True
        tail = (prefix.remainder(result["text"],result["language"])
                if result.get("model_status")=="responded" else None)
        audio = prefix.finish(discard=tail is None)
        if audio is None:
            return session.say(result,on_ready=playback_ready)

        session.voice_timings["audio_pipeline"]="concurrent"
        continuation = SpeechPreparation(tail,result["language"],prepare,stop) if tail else None
        played = False
        try:
            played = session.play_stream_audio(audio,lambda:playback_ready(prefix.ready_at))
        finally:
            self.events.put(("audio_segment_finished",None))
            if continuation is not None:
                tail_audio = continuation.finish(discard=not played)
        if not played or not tail or stop.is_set():
            return played
        if tail_audio is not None:
            return session.play_stream_audio(tail_audio,playback_ready)
        # The first part has played. Recover only the still-unspoken text.
        return session.say(dict(result,text=tail),on_ready=playback_ready)

    def loop(self,factory):
        session=None
        try:
            native = self._native
            session = (factory(model=self.runtime,review_first=True)
                       if native and factory is DesktopSession else factory())
            runtime_state="unchecked"
            early_voice=not native and os.environ.get("MIA_STREAM_SPEECH")=="1"
            battery_voice=False  # separate explicit, per-session experiment
            single_wait=self.coordinated_default  # Integrated spoken replies use one coordinated wait.
            gpu_trial=None
            integrated_docked_mode=False
            baseline_probe=RuntimeBaselineProbe()
            diagnostic_turns=deque(maxlen=128)
            diagnostic_window=0
            managed_ally=False

            def acceleration_update(report):
                self.events.put(("acceleration_observation", report))

            def rearm_ally():
                return (isinstance(self.runtime, LocalRuntime)
                        and self.runtime.rearm_ally(session.host, session.model, acceleration_update))

            if isinstance(session.model,LocalModel) and getattr(self.runtime,"managed_cache",None) is not None:
                session.model.api_port=self.runtime.port
                session.model.runner_options=dict(CPU_FALLBACK)
                if isinstance(self.runtime, LocalRuntime):
                    managed_ally=self.runtime.configure_ally(session.host, session.model, acceleration_update)
            initial_runner_options=dict(session.model.runner_options) if isinstance(session.model,LocalModel) else None
            initial_prompt=(session.model.system_prompt,session.model.lean_prompt,session.model.compact_prompt,session.model.native_chat,session.model.scoped_prompt,session.model.reusable_prefix,session.model.reasoning_guard,session.model.refined_prefix,session.model.prefix_clock_last,session.model.ordinary_prompt,session.model.standalone_prompt) if initial_runner_options is not None else None
            def recover():
                nonlocal runtime_state
                if self.runtime is None:
                    return "unavailable"
                progress = lambda value: self.events.put(("status", value))
                if native:
                    session.model.startup_progress=progress
                    progress("Checking available memory for local Qwen")
                    runtime_state = session.model.ensure_ready()
                    if session.model.verification_failed and runtime_state != "missing_model":
                        runtime_state = "verification_failed"
                    elif runtime_state=="startup_failed" and session.model.diagnostics()["failure"]=="memory_exhausted":
                        runtime_state="memory_exhausted"
                    elif runtime_state not in ("ready","missing_model"):
                        runtime_state = "unavailable"
                elif isinstance(self.runtime, LocalRuntime) and isinstance(session.model, LocalModel):
                    runtime_state = self.runtime.start_configured(session.model, progress)
                else:
                    runtime_state = self.runtime.prepare(progress)
                session.mind.awareness.model_status={"ready":"configured_unchecked","missing_model":"missing_model","unavailable":"last_call_failed","verification_failed":"last_call_failed"}.get(runtime_state,"configured_unchecked")
                self.events.put(("runtime",runtime_state))
                return runtime_state
            def observe_failure(kind):
                nonlocal runtime_state
                state, observed = self.runtime.health_after_failure(kind)
                if state is not None:
                    runtime_state = state
                    if observed == "timeout" and state == "unavailable":
                        # Internal invalidation triggers the next health check.
                        # It is not evidence that the service was unreachable.
                        self.events.put(("status", "The local reply timed out. MIA will check the engine on your next request."))
                    else:
                        self.events.put(("runtime", state))
                return observed
            if native:
                recover()
                if self._closing.is_set():
                    return
            elif self.runtime is not None:
                if hasattr(session.model,"recover_runtime"):
                    session.model.recover_runtime=recover
                    session.model.ensure_runtime=lambda: "ready" if (runtime_state=="ready" and
                        (not getattr(self.runtime,"runtime_trial",False) or self.runtime.verified_owned())) else recover()
                if isinstance(session.model, LocalModel) and isinstance(self.runtime, LocalRuntime):
                    session.model.failure_health = observe_failure
                recover()
                if isinstance(session.model,LocalModel):
                    self.runtime.warm_owned_async(session.model)
            session.speech_stop=self.speech_stop
            session.viseme_sink=lambda event:self.events.put(("viseme",event)) if not session.speech_stop.is_set() else None
            self.events.put(("ready",session.profile_info()))
            while True:
                job,args,submitted_at,turn=self.jobs.get()
                if job=="close" or self._closing.is_set():
                    break
                priority=boost_process() if job in ("listen","respond","confirm","replay","audition","read_selected_file","performance_benchmark") else None
                try:
                    if turn is not None:
                        session.speech_stop=turn.stop
                        if turn.invalidated.is_set():
                            self.events.put(("idle", None))
                            continue
                    progress=lambda text:self.events.put(("status",text))
                    if job in ("listen","respond","confirm"):
                        session._submission_at=submitted_at
                    if job in ("respond","confirm") and len(args)==2:
                        text,render_state=args
                        session.mind.awareness.observe_render_state(render_state)
                        args=(text,)
                    if job=="location_mode":
                        from mia_location import configure
                        mode,=args
                        text=configure(session.mind.awareness,mode,owner=session.active_profile=="owner",
                                       confirmed=True,es=session.mind.language=="es")
                        self.events.put(("runtime_detail",text))
                        self.events.put(("idle",None))
                    elif native and job in ("performance_report","performance_baseline"):
                        from mia_rc_host import snapshot
                        self.events.put(("runtime_detail",json.dumps(snapshot(session.model),indent=2)))
                        self.events.put(("idle",None))
                    elif native and (job.startswith("performance_") or job in ("select_runtime_trial","import_runtime")):
                        self.events.put(("runtime_detail","The controlled native CPU session uses fixed settings and confirmed transcripts."))
                        self.events.put(("idle",None))
                    elif native and job=="retry_runtime":
                        recover()
                        self.events.put(("idle",None))
                    elif job=="retry_runtime":
                        recover()
                        detail=self.runtime.detail if self.runtime is not None else "No local runtime configured."
                        self.events.put(("runtime_detail",detail))
                        self.events.put(("idle",None))
                    elif job=="performance_selective_repair":
                        session.selective_repair=not session.selective_repair
                        session.review_first=False
                        self.events.put(("runtime_detail","Selective transcription repair "+("enabled" if session.selective_repair else "disabled")+" for this session. All transcripts still require explicit review."))
                        self.events.put(("idle",None))
                    elif job=="performance_repair_mode":
                        mode,=args
                        if mode not in ("selective", "review_first", "legacy"):
                            raise ValueError("Unsupported transcription repair mode.")
                        session.selective_repair=mode=="selective"
                        session.review_first=mode=="review_first"
                        detail={"selective":"Selective transcription repair enabled.",
                                "review_first":"Transcription review uses the local recognition draft.",
                                "legacy":"0.9.3 transcription repair enabled for this session."}
                        self.events.put(("runtime_detail",detail[mode]+" All transcripts require explicit review."))
                        self.events.put(("idle",None))
                    elif job in ("performance_report","performance_baseline","performance_preset","performance_benchmark","performance_vulkan","performance_cpu_recovery","performance_prompt","performance_docked_acceleration","performance_adaptive_radeon","performance_stream","performance_early_voice","performance_battery_voice","performance_retention","performance_preload","performance_single_wait"):
                        if self.runtime is None or initial_runner_options is None:
                            self.events.put(("runtime_detail","Performance controls require a real local Ollama engine."))
                        elif job=="performance_baseline":
                            from mia_awareness import device_status
                            report=baseline_probe.capture(self.runtime,session.model.model,
                                session.model.runner_options,lambda endpoint:self.runtime.runtime_json(endpoint,timeout=.5),device_status)
                            self.events.put(("runtime_detail",json.dumps(report,indent=2)))
                        elif job=="performance_report":
                            report=self.runtime.performance_snapshot(session.model.model,
                                requested_layers=session.model.runner_options.get("num_gpu"))
                            report["requested_runner_options"]=dict(session.model.runner_options)
                            report["keep_alive"]=session.model.keep_alive
                            report["adaptive_retention_enabled"]=session.model.retention_policy is not None
                            report["next_requested_keep_alive"]=session.model.effective_keep_alive()
                            report["progressive_text"]=session.model.stream
                            report["early_neural_speech"]=early_voice
                            report["single_wait_candidate"]=single_wait
                            report["selective_transcription_repair"]=session.selective_repair
                            report["gpu_trial_candidate"]=gpu_trial
                            policy=session.model.request_policy
                            if managed_ally:
                                status=ally_placement_status(report, policy.last if policy is not None else {})
                                report={"ally_offload_status":status, **report}
                            report["experimental_request_policy"]=dict(policy.last) if policy is not None else None
                            # An installed policy can choose CPU or block a turn.
                            report["experimental_gpu_eligible"]=(policy.active and not policy.last.get("fallback_reason")
                                and (policy.last.get("effective_options") or {}).get("num_gpu",0)>0
                                if policy is not None and policy.last else None)
                            report["model_backend_binding"]="unverified; allocation and runner discovery are observations only"
                            report["experimental_battery_speech"]=battery_voice
                            report["reusable_prefix_candidate"]=session.model.reusable_prefix
                            report["reasoning_guard_candidate"]=session.model.reasoning_guard
                            report["refined_prefix_rejected"]=True
                            report["prefix_clock_last_candidate"]=session.model.prefix_clock_last
                            report["prompt_mode"]="scoped candidate" if session.model.scoped_prompt else "lean" if session.model.lean_prompt else "compact" if session.model.compact_prompt else "full"
                            self.events.put(("runtime_detail",json.dumps(report,indent=2)))
                        elif job=="performance_adaptive_radeon":
                            enabled,detail=self.runtime.activate_adaptive_radeon(session.host,session.model,progress,
                                lambda report:self.events.put(("acceleration_observation",report)),quantized=args[0])
                            runtime_state=self.runtime.status
                            if enabled:
                                gpu_trial="adaptive-radeon"
                                integrated_docked_mode=True
                                early_voice=True
                                single_wait=True
                            self.events.put(("runtime",runtime_state))
                            self.events.put(("runtime_detail",detail))
                        elif job=="performance_docked_acceleration":
                            enabled,detail=self.runtime.activate_docked_acceleration(session.host,session.model,progress,
                                lambda report:self.events.put(("acceleration_observation",report)))
                            runtime_state=self.runtime.status
                            if enabled:
                                integrated_docked_mode=True
                                gpu_trial="gpu-first-parallel"
                                # Existing warm-voice and memory/power gates still control overlap.
                                early_voice=True
                                single_wait=True
                            self.events.put(("runtime",runtime_state))
                            self.events.put(("runtime_detail",detail))
                        elif job=="performance_preset":
                            name,=args
                            if name in GPU_TRIALS:
                                options=self.runtime.gpu_first_trial(name,session.host,session.model)
                            elif name=="hardware-aware":
                                from mia_runtime import hardware_candidate
                                observed=self.runtime.performance_snapshot(session.model.model,
                                    requested_layers=session.model.runner_options.get("num_gpu"))
                                options=hardware_candidate(session.host,observed)
                            elif name=="cpu-4-wide-batch":
                                from mia_awareness import device_status
                                ram=device_status().get("available_ram_bytes")
                                options=PERFORMANCE_PRESETS[name] if type(ram) is int and ram>=6*1024**3 else None
                            else:
                                options=initial_runner_options if name=="restore" else PERFORMANCE_PRESETS[name]
                            if name in ("restore","automatic") and managed_ally:
                                gpu_trial=None
                                integrated_docked_mode=False
                                if rearm_ally():
                                    detail="Automatic Ally settings restored. The next request will check Radeon and memory availability."
                                else:
                                    session.model.runner_options=dict(CPU_FALLBACK)
                                    session.model.request_policy=None
                                    detail="CPU only. Request Vulkan on the verified MIA engine to enable automatic Radeon checks."
                                self.events.put(("runtime_detail",detail))
                            elif options is None:
                                self.events.put(("runtime_detail","No evidence-backed handheld candidate available. Current runner settings retained."))
                            else:
                                session.model.runner_options=dict(options)
                                integrated_docked_mode=False
                                gpu_trial=name if name in GPU_TRIALS else ("hybrid-16" if name=="hardware-aware" and options.get("num_gpu",0)>0 else None)
                                if gpu_trial is not None:
                                    session.model.request_policy=self.runtime.experimental_request_policy(
                                        gpu_trial,session.host,session.model,options,
                                        lambda report:self.events.put(("acceleration_observation",report)))
                                else:
                                    session.model.request_policy=None
                                self.events.put(("runtime_detail","Experimental session preset: "+name+". Applies to next neural request; not a measured speedup. "+json.dumps(options)))
                        elif job=="performance_retention":
                            mode,=args
                            if mode not in ("adaptive","standard"):
                                raise ValueError("Unknown retention mode")
                            session.model.retention_policy=self.runtime.retention if mode=="adaptive" else None
                            self.events.put(("runtime_detail","Session retention: "+mode+". Next neural request asks for "+str(session.model.effective_keep_alive())+". Model retention is not proof of prefix caching."))
                        elif job=="performance_preload":
                            scheduled=self.runtime.warm_owned_async(session.model,explicit=True)
                            self.events.put(("runtime_detail",("Model preload requested. " if scheduled else "No new preload started. ")+"Status: "+self.runtime.preload_status+". Only a MIA-owned ready engine with sufficient free RAM is eligible."))
                        elif job=="performance_prompt":
                            mode,=args
                            session.model.standalone_prompt=mode=="standalone"
                            session.model.ordinary_prompt=False
                            if mode=="restore":
                                (session.model.system_prompt, session.model.lean_prompt, session.model.compact_prompt,
                                 session.model.native_chat, session.model.scoped_prompt, session.model.reusable_prefix,
                                 session.model.reasoning_guard, session.model.refined_prefix, session.model.prefix_clock_last,
                                 session.model.ordinary_prompt, session.model.standalone_prompt)=initial_prompt
                            elif mode in ("lean","compact","full","scoped","prefix","prefix-guard","prefix-clock","standalone"):
                                session.model.system_prompt={"lean":LEAN_SYSTEM_PROMPT,"compact":COMPACT_SYSTEM_PROMPT,"full":FULL_SYSTEM_PROMPT,"scoped":COMPACT_SYSTEM_PROMPT,"prefix":COMPACT_SYSTEM_PROMPT,"prefix-guard":COMPACT_SYSTEM_PROMPT,"prefix-clock":COMPACT_SYSTEM_PROMPT,"standalone":COMPACT_SYSTEM_PROMPT}[mode]
                                session.model.scoped_prompt=mode in ("scoped","prefix","prefix-guard","prefix-clock")
                                session.model.reusable_prefix=mode in ("prefix","prefix-guard","prefix-clock")
                                session.model.reasoning_guard=mode=="prefix-guard"
                                session.model.refined_prefix=False  # Rejected historical candidate is not selectable.
                                session.model.prefix_clock_last=mode=="prefix-clock"
                                session.model.lean_prompt=mode=="lean"
                                session.model.compact_prompt=mode!="full"
                                session.model.native_chat=True if mode in ("lean","scoped","prefix","prefix-guard","prefix-clock","standalone") else initial_prompt[3]
                            else:
                                raise ValueError("Unknown prompt mode")
                            session.model._previous_prefix=None
                            self.events.put(("runtime_detail","Session prompt mode: "+mode+". Saved memories and model weights unchanged."))
                        elif job=="performance_stream":
                            session.model.stream=not session.model.stream
                            if not session.model.stream:
                                early_voice=False
                            setting="enabled" if session.model.stream else "disabled"
                            self.events.put(("runtime_detail",f"Progressive text {setting} for this session."))
                        elif job=="performance_single_wait":
                            single_wait=not single_wait
                            if single_wait:
                                early_voice=True
                                session.model.stream=True
                            self.events.put(("runtime_detail","Coordinated single-wait candidate "+("enabled" if single_wait else "disabled")+". Speech overlap remains resource-gated; no provisional spoken text in this mode."))
                        elif job=="performance_early_voice":
                            early_voice=not early_voice
                            if early_voice:
                                session.model.stream=True
                            setting="enabled" if early_voice else "disabled"
                            self.events.put(("runtime_detail",f"Concurrent speech preparation {setting} for this session. Normally requires a warm neural voice, external power and 6 GiB available RAM; battery trials require separate opt-in."))
                        elif job=="performance_battery_voice":
                            battery_voice=not battery_voice
                            if battery_voice:
                                early_voice=True
                                session.model.stream=True
                            setting="enabled" if battery_voice else "disabled"
                            self.events.put(("runtime_detail",f"Experimental battery speech preparation {setting}. Requires verified Z2 A, owned Vulkan runner, at most 4 verified CPU threads, 6 GiB free RAM and at least 40% battery. Unknown evidence uses sequential speech. No measured battery speedup."))
                        elif job in ("performance_vulkan","performance_cpu_recovery"):
                            if job=="performance_cpu_recovery":
                                gpu_trial=None
                                integrated_docked_mode=False
                                session.model.request_policy=None
                                session.model.runner_options={**initial_runner_options,"num_gpu":0}
                                detail=self.runtime.request_vulkan(False,progress)
                                detail+=" CPU-only inference is set for the next request in this MIA session."
                            else:
                                detail=self.runtime.request_vulkan(args[0],progress)
                                if args[0] and managed_ally and rearm_ally():
                                    gpu_trial=None
                                    integrated_docked_mode=False
                                    detail+=" Automatic Ally offload checks are active for the next reply."
                            runtime_state=self.runtime.status
                            self.events.put(("runtime",runtime_state))
                            self.events.put(("runtime_detail",detail))
                        elif runtime_state!="ready" and recover()!="ready":
                            self.events.put(("runtime_detail","Local model unavailable; benchmark not started."))
                        else:
                            report=self.runtime.comparison(session.model,progress)
                            # Synthetic results contain no profile data. Keep the detailed
                            # report in RAM and present the comparison without changing defaults.
                            session.performance_report=report
                            summary=[]
                            for row in report["results"]:
                                placements=[t["after"]["allocation"]["placement"] for t in row["trials"]]
                                summary.append({"preset":row["preset"],"quality_pass":row["all_quality_pass"],
                                                "median_seconds":row["subsequent_median_seconds"],
                                                "first_trial_seconds":row["first_trial_seconds"],
                                                "subsequent_quality_pass_samples":row["subsequent_quality_pass_samples"],
                                                "http_first_text_seconds":row["subsequent_http_first_text_seconds"],
                                                "prompt_ms":row["subsequent_prompt_ms"],
                                                "decode_ms":row["subsequent_decode_ms"],
                                                "model_load_ms":row["subsequent_model_load_ms"],
                                                "prompt_tokens_per_second":row["subsequent_prompt_tokens_per_second"],
                                                "decode_tokens_per_second":row["subsequent_decode_tokens_per_second"],
                                                "requested":row["requested"],"placement":placements,
                                                "backend":[t["after"].get("backend") for t in row["trials"]],
                                                "verified_placement":[t.get("placement_verified") for t in row["trials"]],
                                                "layers":[t["after"].get("offloaded_layers") for t in row["trials"]],
                                                "available_ram_bytes":[t["after"].get("available_ram_bytes") for t in row["trials"]],
                                                "observed_retention_expiry":[t["after"]["allocation"].get("expires_at") for t in row["trials"]],
                                                "errors":[t["error"] for t in row["trials"] if "error" in t]})
                            self.events.put(("runtime_detail",json.dumps(summary,indent=2)+"\n"+report["note"]))
                        self.events.put(("idle",None))
                    elif job in ("mark_diagnostics","export_diagnostics"):
                        if self.runtime is None or initial_runner_options is None:
                            raise RuntimeError("Local runtime diagnostics are unavailable.")
                        if native:
                            from mia_rc_host import snapshot as sample_native
                            snapshot=sample_native(session.model)
                        else:
                            snapshot=self.runtime.performance_snapshot(session.model.model,
                                requested_layers=session.model.runner_options.get("num_gpu"))
                            from mia_acceleration import installed_digest
                            try:
                                snapshot["model_digest"]=installed_digest(self.runtime.runtime_json("tags",timeout=.5))
                            except (OSError,ValueError):
                                pass
                        if job=="mark_diagnostics":
                            diagnostic_window+=1
                            diagnostic_turns.append(measurement_window(snapshot,session.model.runner_options,diagnostic_window))
                            self.events.put(("runtime_detail",f"Diagnostic window {diagnostic_window} marked."))
                        else:
                            export_diagnostics(args[0],Path(__file__).resolve().parent,snapshot,diagnostic_turns,
                                               args[1],animation=args[2] if len(args) > 2 else None,
                                               comparison=getattr(session,"performance_report",None))
                            self.events.put(("runtime_detail","Diagnostic report saved with no conversation text."))
                        self.events.put(("idle",None))
                    elif job=="select_runtime_trial":
                        if self.runtime is None or initial_runner_options is None:
                            raise RuntimeError("The local engine manager is unavailable.")
                        previous=self.runtime.runtime_trial
                        ok,detail=self.runtime.select_runtime_trial(args[0],session.model,progress)
                        if ok and self.runtime.runtime_trial != previous:
                            gpu_trial=None
                            integrated_docked_mode=False
                            if not args[0]:
                                session.model.runner_options=dict(initial_runner_options)
                        runtime_state=self.runtime.status
                        diagnostic_turns.append({"event":"runtime_selection", "candidate_requested":args[0],
                            "candidate_active":self.runtime.runtime_trial, "success":ok})
                        self.events.put(("runtime",runtime_state))
                        self.events.put(("runtime_detail",detail))
                        self.events.put(("idle",None))
                    elif job=="import_runtime":
                        if self.runtime is None:
                            raise RuntimeError("The local AI engine manager is unavailable.")
                        candidate=len(args)==2 and args[1]==CANDIDATE_VERSION
                        version=CANDIDATE_VERSION if candidate else OLLAMA_IMPORT_VERSION
                        progress(f"Verifying the Ollama {version} ZIP...")
                        try:
                            install_runtime_zip(*args)
                        except FileExistsError as exc:
                            raise RuntimeError(f"{exc} Choose Retry local AI engine to check it.") from exc
                        if candidate:
                            detail=f"Ollama {version} staged. Select Try Ollama {version} to begin a session trial."
                        else:
                            state=recover()
                            detail=f"Ollama {version} installed. {self.runtime.detail}"
                            if state=="missing_model":
                                detail+=" Restore the local Qwen model cache and choose Retry local AI engine."
                        self.events.put(("runtime_detail",detail))
                        self.events.put(("idle",None))
                    elif job=="listen":
                        self.events.put(("review",session.listen(progress,self.record_stop)))
                        diagnostic_turns.append(turn_measurements(session.pipeline_timings,{}, {}, {}))
                    elif job in ("respond","confirm","replay","audition"):
                        early=None
                        prepare_chunk=None
                        requested_at=None
                        coordinated=False
                        cache_before=cache_after=None
                        runner_before=runner_after=None
                        evidence=getattr(self.runtime,"evidence",None)
                        if evidence is not None:
                            cache_before=evidence.cache_observation()
                            runner_before=evidence.active_generation()
                        if job=="audition":
                            language,voice,regional=args
                            text = ("Hola, soy Mia. Estoy lista para conversar contigo. Podemos ir paso a paso." if language == "es"
                                    else "Hello, I'm Mia. I'm ready to talk whenever you are. We can take it one step at a time.")
                            if regional:
                                text = REGIONAL_PREVIEW_TEXT[language]
                            elif (voice, language) == ("Claude", "en"):
                                text = CLAUDE_ENGLISH_PREVIEW_TEXT
                            result = {"text":text,"language":language,"speak":True,"audition":True,
                                      "audition_voice":voice,"regional_audition":regional}
                        elif job=="replay":
                            result=dict(args[0],speak=True,wardrobe=None)
                        else:
                            model=session.model
                            coordinated=single_wait and bool(session.preferences()["spoken"])
                            requested_at=perf_counter() if not args[0].strip().startswith("/") else None
                            if requested_at is not None:
                                for key in ("first_playback_ready_ms","first_audio_ready_ms","first_text_queued_ms","total_response_ms"):
                                    session.voice_timings.pop(key,None)
                                session.voice_timings["audio_pipeline"]="silent"
                            if isinstance(model,LocalModel) and model.stream and requested_at is not None:
                                last_emit=0.0
                                checked_voice=False
                                generating=False
                                def stream_update(text):
                                    nonlocal last_emit, checked_voice, early, prepare_chunk, generating
                                    now=perf_counter()
                                    if not generating and not turn.invalidated.is_set():
                                        generating=True
                                        self.events.put(("inference_generating", None))
                                    if not coordinated and not turn.invalidated.is_set() and (not last_emit or now-last_emit>=.08):
                                        if not last_emit:
                                            session.voice_timings["first_text_queued_ms"]=round((now-requested_at)*1000,3)
                                        last_emit=now
                                        self.events.put(("reply_partial",(text,requested_at)))
                                    policy=model.request_policy
                                    overlap=(policy.speech_overlap_allowed(battery=battery_voice) if isinstance(policy,AdaptiveRadeonPolicy) else
                                             not integrated_docked_mode or (policy is not None and policy.active
                                             and model.runner_options.get("num_gpu",0)>0 and model.runner_options.get("num_thread")==2))
                                    if early_voice and overlap and not checked_voice and not turn.stop.is_set():
                                        prefix=early_group(text)
                                        if prefix is not None:
                                            checked_voice=True
                                            if battery_voice and self.runtime is not None:
                                                prepare_chunk,language=session.streaming_voice(args[0],battery_evidence=lambda:
                                                    self.runtime.battery_speech_evidence(model.model,requested_layers=model.runner_options.get("num_gpu")))
                                            else:
                                                prepare_chunk,language=session.streaming_voice(args[0])
                                            if prepare_chunk is not None:
                                                early=SpeechPreparation(prefix,language,prepare_chunk,turn.stop)
                                                self.events.put(("speech_preparing",None))
                                model.on_text=stream_update
                            try:
                                if isinstance(model,LocalModel):
                                    model.answer_cancelled=turn.invalidated.is_set
                                    model.cancel_event=turn.invalidated
                                    if requested_at is not None:
                                        model.on_request=lambda: self.events.put(("inference_started", None))
                                result=getattr(session,job)(*args,progress)
                                if args[0].strip() != "/timings":
                                    self.events.put(("reply_duration",session.voice_timings["reply_generation_ms"]))
                            except Exception:
                                if early is not None:
                                    early.finish(discard=True)
                                raise
                            finally:
                                if isinstance(model,LocalModel):
                                    model.on_text=None
                                    model.on_request=None
                                    model.answer_cancelled=None
                                    model.cancel_event=None
                            if evidence is not None and evidence is getattr(self.runtime,"evidence",None):
                                cache_after=evidence.cache_observation()
                                runner_after=evidence.active_generation()
                            if self.runtime is not None and result.get("model_status")=="responded" and session.voice_timings.get("neural_answer_calls",0):
                                runtime_state="ready"
                                self.events.put(("runtime","ready"))
                            elif native and model.verification_failed and result.get("inference_failure"):
                                runtime_state="verification_failed"
                                self.events.put(("runtime",runtime_state))
                                result["text"]=("No pude verificar el modelo Qwen o el motor local. Revisa la instalación antes de reintentar."
                                                if result["language"]=="es" else
                                                "I couldn't verify the Qwen model or local engine. Check the installation before retrying.")
                            elif result.get("inference_failure") not in (None, "cancelled") and model.request_policy is not None:
                                self.events.put(("notice","The local reply failed. The next request will use CPU recovery."))
                            rejected=bool(getattr(model,"last_metrics",{}).get("output_rejection") and session.voice_timings.get("neural_answer_calls",0))
                            if (rejected or result.get("inference_failure") or turn.invalidated.is_set()) and early is not None:
                                early.finish(discard=True)
                                early=None
                            result["replayable"]=not (args[0].strip().startswith("/") or rejected or result.get("inference_failure"))
                        published = False
                        speech_started = None
                        speech_failed = False
                        def publish():
                            nonlocal published
                            if not published and not turn.invalidated.is_set() and job in ("respond","confirm"):
                                published = True
                                if requested_at is not None:
                                    session.voice_timings.setdefault("first_text_queued_ms",round((perf_counter()-requested_at)*1000,3))
                                    result["requested_at"]=requested_at
                                self.events.put(("reply",result))
                        def playback_ready(prepared_at=None):
                            publish()
                            if not turn.stop.is_set():
                                if requested_at is not None:
                                    now=perf_counter()
                                    session.voice_timings.setdefault("first_audio_ready_ms",
                                        round(((prepared_at if prepared_at is not None else now)-requested_at)*1000,3))
                                    session.voice_timings.setdefault("first_playback_ready_ms",round((now-requested_at)*1000,3))
                                    session.pipeline_timings.setdefault("playback_ready_from_input_ms",
                                        round((now-session._pipeline_origin)*1000,3))
                                    if speech_started is not None:
                                        session.pipeline_timings.setdefault("reply_to_playback_ready_ms",round((now-speech_started)*1000,3))
                                self.events.put(("playback_ready",result.get("audition_voice")))
                        if result["speak"]:
                            speech_started=perf_counter()
                            session.voice_notice=None
                            if requested_at is not None:
                                session.voice_timings["audio_pipeline"]="sequential"
                            progress("MIA is preparing her reply...")
                            if early is not None and not coordinated:
                                publish()
                            try:
                                played=self.play_reply(session,result,early,prepare_chunk,playback_ready,coordinated=coordinated,stop=turn.stop)
                            finally:
                                publish()
                            if turn.stop.is_set():
                                self.events.put(("speech_stopped",None))
                            elif not played:
                                if job=="audition":
                                    self.events.put(("audition_failed",session.voice_notice or "Could not play this voice preview. Check the installed voice and audio output."))
                                else:
                                    speech_failed = True
                                    self.events.put(("speech_failed","Speech playback failed."))
                            if session.voice_notice and job!="audition":
                                self.events.put(("notice",session.voice_notice))
                        else:
                            if early is not None:
                                early.finish(discard=True)
                            publish()
                        if requested_at is not None:
                            completed_at=perf_counter()
                            session.voice_timings["total_response_ms"]=round((completed_at-requested_at)*1000,3)
                            trace=session.pipeline_timings
                            trace["worker_complete_from_input_ms"]=round((completed_at-session._pipeline_origin)*1000,3)
                            if speech_started is not None:
                                trace["speech_prepare_and_play_ms"]=round((completed_at-speech_started)*1000,3)
                            trace["speech_cancelled"]=turn.stop.is_set()
                            trace["speech_failed"]=speech_failed
                            if turn.cancelled_at is not None:
                                trace["cancel_request_to_worker_complete_ms"]=round((completed_at-turn.cancelled_at)*1000,3)
                            neural=trace.get("neural_answer_attempts")
                            cache=cache_after if neural==1 and cache_after and cache_after[0]==(cache_before[0] if cache_before else 0)+1 else None
                            model_metrics=({**getattr(session.model,"last_metrics",{}),
                                "transport_failure":getattr(session.model,"last_transport_failure",None)} if neural else {})
                            measurement=turn_measurements(trace,session.voice_timings,model_metrics,
                                getattr(session.model,"runner_options",{}),cache,invalidated=turn.invalidated.is_set(),
                                runner_before=runner_before,runner_after=runner_after)
                            diagnostic_turns.append(dict(measurement,_turn_started_at=requested_at))
                        self.events.put(("idle",None))
                    elif job=="read_selected_file":
                        result=session.read_selected_file(*args,progress)
                        if self._closing.is_set():
                            break
                        self.events.put(("reply",result))
                        self.events.put(("idle",None))
                    elif job in ("switch_profile","create_profile","rename_profile"):
                        self.events.put(("profile",getattr(session,job)(*args)))
                    elif job=="microphones":
                        self.events.put(("devices",session.microphones()))
                    elif job=="choose_voice":
                        voice,install,*mode=args
                        regional=mode[0] if mode else None
                        selected=session.choose_voice(voice,install,progress,regional=regional)
                        self.events.put(("voice_selected",(selected,session.preferences()["regional_voice"])))
                    elif job=="set_regional_voice":
                        self.events.put(("regional_voice",session.set_regional_voice(*args)))
                    elif job=="set_outfit":
                        self.events.put(("outfit_saved",session.set_outfit(*args)))
                    elif job=="desktop_shortcut":
                        result=create_shortcuts(desktop_only=True,refresh_mia=True)
                        self.events.put(("shortcut_ready",result))
                    elif job=="configure":
                        session.configure(*args)
                        self.events.put(("idle",None))
                    elif job=="discard":
                        session.discard()
                        self.events.put(("idle",None))
                except Exception as exc:
                    if self._closing.is_set() and isinstance(exc,AnswerCancelled):
                        break
                    self.events.put(("error",str(exc)[:350] or type(exc).__name__))
                finally:
                    if turn is not None:
                        with self._speech_lock:
                            self._speech_turns.discard(turn)
                    restore_process(priority)
        except Exception as exc:
            if not (self._closing.is_set() and isinstance(exc,AnswerCancelled)):
                self.events.put(("fatal",str(exc)[:350]))
        finally:
            try:
                if session:
                    session.close()
            finally:
                try:
                    if self.runtime is not None:
                        self.runtime.close()
                except Exception as exc:
                    self.events.put(("fatal",str(exc)[:350] or type(exc).__name__))
                finally:
                    self.events.put(("closed",None))

    def submit(self,job,*args):
        # Notify before enqueue: a queued foreground action must beat optional
        # startup preload even before its model answer begins.
        if self.runtime is not None and not self._native and job in ("respond","confirm","listen","read_selected_file",
                                                 "replay","audition","close","switch_profile",
                                                 "create_profile","rename_profile","performance_benchmark",
                                                 "performance_vulkan","performance_cpu_recovery"):
            self.runtime.note_foreground_request()
        turn=None
        with self._speech_lock:
            if job in ("switch_profile","create_profile","rename_profile","close"):
                for pending in self._speech_turns:
                    pending.cancel(invalidate=True)
            if job=="close" and self._native:
                # Startup, explicit retry and selected-file work have no speech
                # turn. Wake those reads too, without waiting on the model lock.
                self._closing.set()
                self.runtime.request_close()
            if job in ("respond","confirm","replay","audition"):
                turn=SpeechTurn()
                self._speech_turns.add(turn)
                self._latest_speech_turn=turn
                self.speech_stop=turn.stop
                self.speech_stop_requested_at=None
            self.jobs.put((job,args,perf_counter(),turn))

    def cancel_speech(self):
        with self._speech_lock:
            for turn in self._speech_turns:
                turn.cancel()
            self.speech_stop.set()
            self.speech_stop_requested_at=perf_counter()

    def cancel_response(self):
        with self._speech_lock:
            if self._latest_speech_turn in self._speech_turns:
                self._latest_speech_turn.cancel(invalidate=True)

class App:
    def __init__(self,root,check_on_start=True,*,runtime=None,on_ready=None):
        self.root=root
        self.worker=Worker() if runtime is None else Worker(runtime=runtime)
        self.on_ready=on_ready
        self.busy=True
        self.closing=False
        self.pending=False
        self.recording=False
        self.last_visible_text_seconds=None
        self.diagnostic_visibility=deque(maxlen=128)
        self.requested_timings=False
        self.devices={}
        self.saved_mic=None
        self.selected_voice="Dora"
        self.pending_wardrobe=None
        self.audition_on_home=False
        self.replay_reply=None
        self.reset_on_reply=False
        self.settings_open=False
        self.profile_selected=False
        self.profile_names={}
        self.active_name=None
        self.active_id=None
        self.current_job=None
        self.update_target=None
        self.runtime_state="unchecked"
        self.update_checking=False
        self.update_install_on_result=False
        self.restart_release=None
        self.rollback_requested=False
        self.install_dir=Path(__file__).resolve().parent
        self.build_version=installed_version(self.install_dir)
        root.title("Project Mia · "+str(self.build_version))
        from mia_app_icon import apply_icon
        try:
            self.app_icon=apply_icon(root)
        except (OSError,ValueError,tk.TclError):
            self.app_icon=None  # An icon failure must not block the mind.
        root.geometry("920x560")
        root.minsize(560,420)
        root.configure(bg=BG)
        root.protocol("WM_DELETE_WINDOW",self.close)
        style=ttk.Style()
        style.theme_use("clam")
        style.configure("TFrame",background=BG)
        style.configure("TLabel",background=BG,foreground=TEXT,font=("Segoe UI",11))
        style.configure("TButton",font=("Segoe UI",11),padding=(12,9),background=PANEL,foreground=TEXT,borderwidth=0)
        style.map("TButton",background=[("active","#414141"),("disabled","#242424")],foreground=[("disabled","#777777")])
        style.configure("TCheckbutton",background=BG,foreground=TEXT,font=("Segoe UI",11))
        style.configure("TCombobox",padding=7,fieldbackground=PANEL,background=PANEL,foreground=TEXT,arrowcolor=TEXT,bordercolor="#404040",lightcolor=PANEL,darkcolor=PANEL)
        style.map("TCombobox",fieldbackground=[("readonly",PANEL),("disabled","#202020")],foreground=[("disabled",MUTED),("readonly",TEXT)],selectbackground=[("readonly",PANEL)],selectforeground=[("readonly",TEXT)])
        root.option_add("*TCombobox*Listbox.background",PANEL)
        root.option_add("*TCombobox*Listbox.foreground",TEXT)
        root.option_add("*TCombobox*Listbox.selectBackground","#505050")
        style.configure("Exercise.TButton",font=("Segoe UI",10),padding=(9,4))
        style.configure("Send.TButton",background="#e6e6e6",foreground="#151515",padding=(14,9))
        style.map("Send.TButton",background=[("disabled","#343434"),("active","#ffffff")],foreground=[("disabled","#808080")])
        style.configure("Vertical.TScrollbar",background="#393939",troughcolor=BG,bordercolor=BG,arrowcolor=MUTED,lightcolor=BG,darkcolor=BG)
        style.map("TCheckbutton",background=[("active",BG)],foreground=[("disabled",MUTED)])
        outer=ttk.Frame(root,padding=16)
        outer.pack(fill="both",expand=True)
        outer.columnconfigure(0,weight=1)
        outer.rowconfigure(2,weight=1,minsize=88)
        header=ttk.Frame(outer)
        header.grid(row=0,column=0,sticky="ew")
        self.menu_button=ttk.Button(header,text="☰",width=3,command=self.open_menu)
        self.menu_button.pack(side="left")
        ttk.Label(header,text="MIA",font=("Segoe UI",18,"bold")).pack(side="left",padx=12)
        ttk.Button(header,text="Settings",command=self.toggle_settings).pack(side="right")
        self.profile=tk.StringVar(value="Choose profile")
        self.profile_box=ttk.Combobox(header,textvariable=self.profile,state="disabled",width=15)
        self.profile_box.pack(side="right",padx=5)
        self.profile_box.bind("<<ComboboxSelected>>",lambda _:self.choose_profile())
        self.status=tk.StringVar(value="Opening MIA...")
        activity=ttk.Frame(outer)
        activity.grid(row=1,column=0,sticky="ew",pady=(8,4))
        self.avatar_label=ttk.Label(activity)
        self.avatar_label.pack(side="left",padx=(0,10))
        self.status_label=ttk.Label(activity,textvariable=self.status,foreground=MUTED,wraplength=800)
        self.update_button=ttk.Button(activity,text="Check updates",command=self.update_action)
        self.update_button.pack(side="right",padx=(8,0))
        self.elapsed_label=tk.StringVar()
        self.elapsed_times={}
        self.elapsed_phase=None
        ttk.Label(activity,textvariable=self.elapsed_label,width=22,foreground=MUTED,
                  font=("Segoe UI",9)).pack(side="right",padx=(8,0))
        self.status_label.pack(side="left",fill="x",expand=True)
        self.avatar=WalkingSprite(root,self.avatar_label)
        if not self.avatar.available:
            self.avatar_label.pack_forget()
        # Only one of the welcome screen and conversation view is visible.
        self.stage=ttk.Frame(outer,height=88,width=1)
        self.stage.grid(row=2,column=0,sticky="nsew")
        self.stage.columnconfigure(0,weight=1)
        self.stage.rowconfigure(0,weight=1,minsize=88)
        self.stage.grid_propagate(False)
        self.home=ttk.Frame(self.stage,width=1,height=88)
        greeting=ttk.Frame(self.home)
        greeting.place(relx=.5,rely=.46,anchor="center",relwidth=.95)
        self.greeting=tk.StringVar(value="Who is speaking?")
        ttk.Label(greeting,textvariable=self.greeting,font=("Segoe UI",26,"normal"),anchor="center").pack(fill="x")
        self.profile_hint=tk.StringVar(value="Choose your profile above.")
        ttk.Label(greeting,textvariable=self.profile_hint,font=("Segoe UI",17),foreground=MUTED,anchor="center").pack(fill="x",pady=(8,0))
        self.home.place(x=0,y=0,relwidth=1,relheight=1)
        self.chat_frame=ttk.Frame(self.stage)
        self.chat_frame.columnconfigure(0,weight=1)
        self.chat_frame.rowconfigure(0,weight=1)
        self.chat=tk.Text(self.chat_frame,wrap="word",bg=BG,fg=TEXT,insertbackground=TEXT,
                          relief="flat",padx=12,pady=12,font=("Segoe UI",12),state="disabled",highlightthickness=0,width=1,height=1,selectbackground="#49415b")
        self.chat.grid(row=0,column=0,sticky="nsew")
        scrollbar=ttk.Scrollbar(self.chat_frame,orient="vertical",command=self.chat.yview)
        scrollbar.grid(row=0,column=1,sticky="ns",padx=(4,0))
        self.chat.configure(yscrollcommand=scrollbar.set)
        self.portrait_label=ttk.Label(self.chat_frame)
        self.portrait=SpeakingPortrait(root,self.portrait_label,self.avatar)
        self.avatar.changed=self.portrait.render
        self.avatar.wardrobe_failed=self.wardrobe_failed
        self.keyboard_visible=False
        self.stage.bind("<Configure>",self.resize_portrait)
        self.chat.tag_config("speaker",foreground=ACCENT,font=("Segoe UI",10,"bold"),spacing1=8)
        self.chat.tag_config("user_label",foreground=MUTED,font=("Segoe UI",10,"bold"),justify="right",rmargin=6,spacing1=8)
        self.chat.tag_config("user",background=PANEL,justify="right",lmargin1=120,lmargin2=120,rmargin=6,spacing1=7,spacing3=7)
        self.chat.tag_config("assistant",lmargin1=4,lmargin2=4,rmargin=45,spacing1=3,spacing3=5)
        self.chat.tag_config("notice",foreground=MUTED)
        self.review=tk.StringVar(value="")
        self.review_label=ttk.Label(outer,textvariable=self.review,foreground=ACCENT,wraplength=800)
        self.review_label.grid(row=3,column=0,sticky="ew",pady=(4,0))
        # Rounded outer composer; native input and controls sit inside the inset.
        self.composer=tk.Canvas(outer,bg=BG,height=118,highlightthickness=0)
        self.composer.grid(row=4,column=0,sticky="ew",pady=(4,0))
        self.composer_body=tk.Frame(self.composer,bg=PANEL)
        self.composer_window=self.composer.create_window(14,10,anchor="nw",window=self.composer_body)
        self.composer.bind("<Configure>",self.resize_composer)
        self.composer_body.bind("<Configure>",self.fit_composer)
        self.entry_value=tk.StringVar()
        self.transcript_value=tk.StringVar()  # Separate from the unsent conversation draft.
        entryrow=tk.Frame(self.composer_body,bg=PANEL)
        entryrow.pack(fill="x")
        self.entry=tk.Entry(entryrow,textvariable=self.entry_value,font=("Segoe UI",14),bg=PANEL,fg=TEXT,
                            insertbackground=TEXT,relief="flat",highlightthickness=0,disabledbackground=PANEL,disabledforeground=MUTED)
        self.entry.pack(side="left",fill="x",expand=True,ipady=5)
        self.keyboard=TouchKeyboard(root,self.entry,self.can_draft,self.send,
                                    avoid=self.avatar_bounds,on_visibility=self.keyboard_visibility)
        self.keyboard_button=ttk.Button(entryrow,text="Keyboard",command=self.keyboard.toggle)
        self.keyboard_button.pack(side="right",padx=(4,0))
        self.question_button=ttk.Button(entryrow,text="Question form")
        self.entry.bind("<Return>",lambda _:self.send())
        self.placeholder=tk.Label(entryrow,text="Ask MIA",bg=PANEL,fg=MUTED,font=("Segoe UI",14),cursor="xterm")
        self.placeholder.bind("<Button-1>",self.touch_entry)
        self.entry.bind("<Button-1>",self.touch_entry,add="+")
        self.entry_value.trace_add("write",lambda *_:self.update_placeholder())
        self.transcript_value.trace_add("write",lambda *_:self.update_placeholder())
        self.entry.bind("<FocusIn>",lambda _:self.update_placeholder())
        self.entry.bind("<FocusOut>",lambda _:self.update_placeholder())
        actions=tk.Frame(self.composer_body,bg=PANEL)
        actions.pack(fill="x",pady=(5,0))
        ttk.Label(actions,text="MIA Local",background=PANEL,foreground=MUTED,font=("Segoe UI",10,"bold")).pack(side="left",padx=4)
        self.replay_button=ttk.Button(actions,text="Speak aloud",command=self.replay_voice)
        self.replay_button.pack(side="left",padx=(4,0))
        self.send_button=ttk.Button(actions,text="Send",style="Send.TButton",command=self.send)
        self.send_button.pack(side="right")
        self.mic_button=ttk.Button(actions,text="Mic",command=self.mic_action)
        self.mic_button.pack(side="right",padx=(0,6))
        self.cancel_button=ttk.Button(actions,text="Discard",command=self.discard)
        self.cancel_button.pack(side="right",padx=(0,6))
        self.cancel_outfit_button=ttk.Button(actions,text="Cancel change",command=self.cancel_outfit)
        self.language=tk.StringVar(value="auto")
        self.spoken=tk.BooleanVar(value=False)
        self.mic=tk.StringVar(value="System default")
        self.options=ttk.Frame(outer)
        voice_row=ttk.Frame(self.options)
        voice_row.pack(fill="x")
        self.language_box=ttk.Combobox(voice_row,textvariable=self.language,values=("auto","en","es"),state="readonly",width=6)
        self.language_box.pack(side="left",padx=(0,8))
        self.language_box.bind("<<ComboboxSelected>>",lambda _:self.save_settings())
        self.spoken_box=ttk.Checkbutton(actions,text="Auto speak",variable=self.spoken,command=self.save_settings)
        self.spoken_box.pack(side="left",padx=(6,0))
        self.mic_box=ttk.Combobox(voice_row,textvariable=self.mic,values=("System default",),state="readonly",width=18)
        self.mic_box.pack(side="left",fill="x",expand=True)
        self.mic_box.bind("<<ComboboxSelected>>",lambda _:self.select_mic())
        self.refresh_button=ttk.Button(voice_row,text="Mics",command=self.refresh_mics)
        self.refresh_button.pack(side="left",padx=6)
        self.speech_rate=tk.StringVar(value="1×")
        ttk.Label(voice_row,text="Playback").pack(side="left",padx=(4,4))
        self.speech_rate_box=ttk.Combobox(voice_row,textvariable=self.speech_rate,
                                         values=tuple(PLAYBACK_RATES),state="readonly",width=5)
        self.speech_rate_box.pack(side="left")
        self.speech_rate_box.bind("<<ComboboxSelected>>",lambda _:self.save_settings())
        keyboard_row=ttk.Frame(self.options)
        keyboard_row.pack(fill="x",pady=(4,0))
        self.keyboard_modes={"Automatic":"automatic","Always pop up":"always","Off (manual only)":"manual"}
        self.keyboard_mode=tk.StringVar(value="Automatic")
        ttk.Label(keyboard_row,text="Keyboard pop-up").pack(side="left",padx=(0,8))
        self.keyboard_mode_box=ttk.Combobox(keyboard_row,textvariable=self.keyboard_mode,
                                           values=tuple(self.keyboard_modes),state="readonly",width=19)
        self.keyboard_mode_box.pack(side="left")
        self.keyboard_mode_box.bind("<<ComboboxSelected>>",lambda _:self.save_settings())
        footer_row=ttk.Frame(outer)
        footer_row.grid(row=6,column=0,sticky="ew",pady=(6,0))
        self.stop_exercise_button=ttk.Button(footer_row,text="Stop",style="Exercise.TButton",
                                             command=self.stop_exercise,state="disabled")
        self.stop_exercise_button.pack(side="right")
        self.exercise_button=ttk.Button(footer_row,text="Exercise",width=13,style="Exercise.TButton",
                                        command=self.next_exercise,state="disabled")
        self.exercise_button.pack(side="right",padx=(4,4))
        self.footer=ttk.Label(footer_row,text="Local conversation · "+self.build_version,foreground=MUTED,font=("Segoe UI",9),anchor="center")
        self.footer.pack(side="left",fill="x",expand=True)
        self.menu=tk.Menu(root,tearoff=False,bg=PANEL,fg=TEXT,activebackground="#414141",activeforeground=TEXT)
        self.menu.add_command(label="New chat",command=lambda:self.command("/newchat"))
        self.menu.add_command(label="Saved memories",command=lambda:self.command("/memory"))
        self.menu.add_command(label="Voice settings",command=self.toggle_settings)
        self.menu.add_command(label="Performance timings",command=lambda:self.command("/timings"))
        self.menu.add_command(label="Switch approved and legacy walking",command=self.toggle_reconstructed_walk)
        perf_menu=tk.Menu(self.menu,tearoff=False,bg=PANEL,fg=TEXT)
        self.menu.add_cascade(label="Inference performance",menu=perf_menu)
        perf_menu.add_command(label="GPU and RAM diagnostics",command=lambda:self.performance_action("performance_report"))
        perf_menu.add_command(label="Mark diagnostic window",command=lambda:self.performance_action("mark_diagnostics"))
        perf_menu.add_command(label="Save diagnostics report…",command=self.save_diagnostics)
        perf_menu.add_command(label="Read-only runtime baseline",command=lambda:self.performance_action("performance_baseline"))
        perf_menu.add_command(label="Toggle progressive text (experimental)",command=lambda:self.performance_action("performance_stream"))
        perf_menu.add_command(label="Toggle concurrent speech preparation (experimental)",command=lambda:self.performance_action("performance_early_voice"))
        perf_menu.add_command(label="Coordinated single wait (enabled)",state="disabled")
        repair_menu=tk.Menu(perf_menu,tearoff=False,bg=PANEL,fg=TEXT)
        perf_menu.add_cascade(label="Transcription repair",menu=repair_menu)
        for label, mode in (("Selective (default)", "selective"), ("Review only", "review_first"),
                            ("Compare with 0.9.3 repair", "legacy")):
            repair_menu.add_command(label=label,command=lambda selected=mode:self.performance_action("performance_repair_mode", selected))
        perf_menu.add_command(label="Toggle Z2 A battery speech trial (experimental)",command=lambda:self.performance_action("performance_battery_voice"))
        perf_menu.add_command(label="Run local comparison (experimental)",command=lambda:self.performance_action("performance_benchmark"))
        perf_menu.add_separator()
        perf_menu.add_command(label="Docked Z2 A acceleration (experimental)",command=lambda:self.performance_action("performance_docked_acceleration"))
        perf_menu.add_command(label="Adaptive Radeon (experimental)",command=lambda:self.performance_action("performance_adaptive_radeon",False))
        perf_menu.add_command(label="Adaptive Radeon with q8 KV cache (experimental)",command=lambda:self.performance_action("performance_adaptive_radeon",True))
        for label,name in (("Automatic offload","automatic"),("CPU only · 4 threads","cpu-4"),
                           ("CPU only · 8 threads","cpu-8"),("CPU · 4 threads / larger prefill batch (experimental)","cpu-4-wide-batch"),("Hybrid request · 16 layers","hybrid-16"),
                           ("GPU-first request · docked Z2 A","gpu-first"),("GPU-first + CPU headroom request","gpu-first-parallel"),
                           ("Hardware-aware candidate (experimental)","hardware-aware"),
                           ("Restore startup settings","restore")):
            perf_menu.add_command(label=label,command=lambda name=name:self.performance_action("performance_preset",name))
        perf_menu.add_separator()
        perf_menu.add_command(label="Compact everyday replies (experimental)",command=lambda:self.performance_action("performance_prompt","standalone"))
        perf_menu.add_command(label="Compare with 0.9.3 context",command=lambda:self.performance_action("performance_prompt","compact"))
        perf_menu.add_command(label="Scoped context (experimental)",command=lambda:self.performance_action("performance_prompt","scoped"))
        perf_menu.add_command(label="Reusable context prefix (experimental)",command=lambda:self.performance_action("performance_prompt","prefix"))
        perf_menu.add_command(label="Reusable prefix, clock last (experimental)",command=lambda:self.performance_action("performance_prompt","prefix-clock"))
        perf_menu.add_command(label="Reusable prefix + causal check (experimental)",command=lambda:self.performance_action("performance_prompt","prefix-guard"))
        perf_menu.add_command(label="Lean instructions (experimental)",command=lambda:self.performance_action("performance_prompt","lean"))
        perf_menu.add_command(label="Restore startup instructions",command=lambda:self.performance_action("performance_prompt","restore"))
        perf_menu.add_separator()
        perf_menu.add_command(label="Adaptive model retention (experimental)",command=lambda:self.performance_action("performance_retention","adaptive"))
        perf_menu.add_command(label="Restore startup model retention",command=lambda:self.performance_action("performance_retention","standard"))
        perf_menu.add_command(label="Preload local model (MIA-owned engine)",command=lambda:self.performance_action("performance_preload"))
        perf_menu.add_separator()
        perf_menu.add_command(label="Request Vulkan (MIA-owned engine)",command=lambda:self.performance_action("performance_vulkan",True))
        perf_menu.add_command(label="Disable Vulkan (MIA-owned engine)",command=lambda:self.performance_action("performance_vulkan",False))
        perf_menu.add_command(label="Recover with CPU only",command=lambda:self.performance_action("performance_cpu_recovery"))
        self.menu.add_command(label="Retry local AI engine",command=self.retry_runtime)
        if sys.platform=="win32":
            self.menu.add_command(label="Install local AI engine from ZIP",command=self.select_runtime_zip)
            self.menu.add_command(label=f"Stage Ollama {CANDIDATE_VERSION} from ZIP",command=lambda:self.select_runtime_zip(CANDIDATE_VERSION))
            self.menu.add_command(label=f"Try Ollama {CANDIDATE_VERSION} for this session",command=lambda:self.performance_action("select_runtime_trial",True))
            self.menu.add_command(label="Restore standard Ollama runtime",command=lambda:self.performance_action("select_runtime_trial",False))
        self.menu.add_command(label="Device information",command=lambda:self.command("/device"))
        self.menu.add_command(label="Set reported city",command=self.set_reported_city)
        self.menu.add_command(label="Clear reported city",command=lambda:self.command("/location clear"))
        places=tk.Menu(self.menu,tearoff=False,bg=PANEL,fg=TEXT)
        self.menu.add_cascade(label="Location source",menu=places)
        for mode,label in (("windows","Windows on request…"),("ip","Approximate by IP once…"),("cached","Use last saved offline")):
            places.add_command(label=label,command=lambda m=mode:self.location_mode(m))
        self.menu.add_command(label="Read selected text file",command=self.select_text_file)
        self.menu.add_command(label="Browse & search files…",command=self.browse_files)
        self.menu.add_command(label="Auto microphone (English / Spanish)",command=self.auto_mic)
        if sys.platform=="win32":
            self.menu.add_command(label="Windows touch keyboard",command=self.windows_keyboard)
        self.voice_menu=tk.Menu(self.menu,tearoff=False,bg=PANEL,fg=TEXT)
        self.menu.add_cascade(label="Speaking voice",menu=self.voice_menu)
        self.voice_choice=tk.StringVar(value="Dora")
        for voice in ("Dora","Claude","Windows"):
            self.voice_menu.add_radiobutton(label=voice,value=voice,variable=self.voice_choice,command=lambda v=voice:self.select_voice(v))
        self.voice_menu.add_separator()
        self.voice_previews=tk.Menu(self.voice_menu,tearoff=False,bg=PANEL,fg=TEXT)
        self.voice_menu.add_cascade(label="Preview legacy voices",menu=self.voice_previews)
        for voice,language,label in (
            ("Dora","en","Dora · English (experimental)"),
            ("Dora","es","Dora · Español"),
            ("Claude","en","Claude · English greeting"),
            ("Claude","es","Claude · Español (México)"),
            ("Windows","en","Windows · English"),
            ("Windows","es","Windows · Español"),
        ):
            self.voice_previews.add_command(label=label,command=lambda v=voice,lang=language:self.audition(lang,v))
        self.regional_previews=tk.Menu(self.voice_menu,tearoff=False,bg=PANEL,fg=TEXT)
        self.voice_menu.add_cascade(label="Preview Venezuelan-influenced voices",menu=self.regional_previews)
        for voice in ("Dora","Claude"):
            for language,label in (("en","English"),("es","Español"),("mixed","Spanglish")):
                self.regional_previews.add_command(label=f"{voice} · {label}",
                    command=lambda v=voice,lang=language:self.audition(lang,v,regional=True))
        use_accent=tk.Menu(self.voice_menu,tearoff=False,bg=PANEL,fg=TEXT)
        self.voice_menu.add_cascade(label="Use accented voice in replies",menu=use_accent)
        for voice in ("Dora","Claude"):
            use_accent.add_command(label=voice,command=lambda v=voice:self.select_voice(v,regional=True))
        self.regional_voice=tk.BooleanVar(value=False)
        self.regional_voice_enabled=False
        self.voice_menu.add_checkbutton(label="Use Venezuelan-influenced pronunciation",
                                        variable=self.regional_voice,command=self.toggle_regional_voice)
        if WARDROBE_TRANSITIONS_ENABLED:
            wardrobe_menu=tk.Menu(self.menu,tearoff=False,bg=PANEL,fg=TEXT)
            self.menu.add_cascade(label="Wardrobe",menu=wardrobe_menu)
            wardrobe_menu.add_command(label="Shuffle outfits",command=lambda:self.command("shuffle your wardrobe"))
            for category, title, request in (("gym","Gym","change into gym attire"),
                                              ("business","Business","change into business attire"),
                                              ("casual","Casual","change into casual clothes"),
                                              ("sleep","Sleepwear","change into sleepwear"),
                                              ("layers","Base layers","change into base layers")):
                group = tk.Menu(wardrobe_menu,tearoff=False,bg=PANEL,fg=TEXT)
                wardrobe_menu.add_cascade(label=title,menu=group)
                group.add_command(label="Surprise me",command=lambda q=request:self.command(q))
                group.add_separator()
                for outfit in self.avatar.wardrobe.available:
                    kind, name, _ = OUTFITS[outfit]
                    if kind == category:
                        group.add_command(label=name,command=lambda q="wear "+name:self.command(q))
            wardrobe_menu.add_command(label="Shower",command=lambda:self.command("take a shower"))
        self.menu.add_separator()
        self.menu.add_command(label="Add profile",command=self.add_profile)
        self.menu.add_command(label="Rename current profile",command=self.rename_profile)
        self.menu.add_separator()
        self.menu.add_command(label="Create desktop shortcut",command=self.create_desktop_shortcut)
        self.menu.add_command(label="Restore previous version",command=self.restore_previous)
        self.rollback_item=self.menu.index("end")
        self.menu.add_separator()
        self.menu.add_command(label="Save and quit",command=self.close)
        self.set_busy(True)
        self.update_placeholder()
        root.bind("<Configure>",self.resize_labels,add="+")
        root.bind("<Escape>",lambda _event:self.cancel_outfit(),add="+")
        self.poll_after = root.after(20,self.poll)
        self.update_after = root.after(400,self.startup_update) if check_on_start else None
        self.last_display=display_state(root)
        self.display_after=root.after(750,self.check_display)
        root.bind("<Destroy>",self.cancel_window_timers,add="+")

    def startup_update(self):
        self.update_after = None
        self.check_updates()

    def cancel_window_timers(self, event):
        if event.widget is self.root:
            # Cancel the keyboard controller callback as well on forced window destruction.
            if self.keyboard.controller_timer is not None:
                self.root.after_cancel(self.keyboard.controller_timer)
                self.keyboard.controller_timer=None
            for timer in (self.poll_after,self.update_after,self.display_after):
                if timer is not None:
                    self.root.after_cancel(timer)
            self.avatar.clear_timer()
            self.portrait.cancel_timers()

    def check_display(self):
        self.display_after=None
        if self.closing:
            return
        try:
            current=display_state(self.root)
            if current!=self.last_display:
                self.last_display=current
                # A genuine display transition overrides the keyboard-only scale
                # lock. Never restart inference, discard a draft or change OS settings.
                self.root.update_idletasks()
                self.reflow_display()
                if (self.keyboard.window is not None and self.keyboard.auto_opened
                        and self.keyboard_modes[self.keyboard_mode.get()]=="automatic"):
                    self.keyboard.handle_external_keyboard(external_keyboard_present())
        finally:
            if not self.closing:
                self.display_after=self.root.after(750,self.check_display)

    def reflow_display(self):
        self.portrait.resize(self.stage.winfo_height(),self.stage.winfo_width())
        self.avatar.resize(self.root.winfo_height())
        self.root.update_idletasks()
        if self.keyboard.window is not None:
            self.keyboard.reposition(self.last_display[0])

    def choose_profile(self):
        if self.busy or self.pending or self.closing:
            return
        key=self.profile_names.get(self.profile.get())
        if key=="__new__":
            self.add_profile()
        elif key:
            self.profile_selected=False
            self.status.set("Opening selected profile...")
            self.submit("switch_profile",key)

    def profile_name_dialog(self,title,initial=""):
        """Use MIA's own keyboard in a modal name dialog, including first run."""
        self.keyboard.hide()
        dialog=tk.Toplevel(self.root,name="profile_name_dialog")
        dialog.title(title)
        dialog.transient(self.root)
        dialog.resizable(False,False)
        panel=ttk.Frame(dialog,padding=12)
        panel.pack(fill="both",expand=True)
        ttk.Label(panel,text="Enter a display name:").pack(anchor="w")
        entry=ttk.Entry(panel,name="display_name",width=30)
        entry.pack(fill="x",pady=8)
        entry.insert(0,initial or "")
        result=[None]
        def finish():
            value=entry.get().strip()
            if value:
                result[0]=value
                dialog.destroy()
        keyboard=TouchKeyboard(dialog,entry,lambda:bool(dialog.winfo_exists()),finish,
                               avoid=self.avatar_bounds,submit_label="Confirm")
        # Destroy the overlay before its modal parent and cancel controller polls.
        def close(accept=False):
            if accept and not entry.get().strip():
                entry.focus_set()
                return
            keyboard.hide()
            if accept:
                finish()
            else:
                dialog.destroy()
        keyboard.send=lambda:close(True)
        buttons=ttk.Frame(panel)
        buttons.pack(fill="x")
        ttk.Button(buttons,text="Keyboard",command=keyboard.toggle).pack(side="left")
        ttk.Button(buttons,text="Cancel",command=close).pack(side="right")
        ttk.Button(buttons,text="Confirm",command=lambda:close(True)).pack(side="right",padx=6)
        dialog.protocol("WM_DELETE_WINDOW",close)
        dialog.bind("<Escape>",lambda _:close())
        entry.bind("<Return>",lambda _:close(True))
        def touch(_=None):
            mode=self.keyboard_modes[self.keyboard_mode.get()]
            if mode=="always":
                keyboard.show()
            elif mode=="automatic" and sys.platform=="win32":
                if external_keyboard_present():keyboard.handle_external_keyboard(True)
                else:keyboard.show(automatic=True)
        entry.bind("<Button-1>",touch,add="+")
        dialog.update_idletasks()
        dialog.geometry("+%d+%d"%(self.root.winfo_rootx()+max(0,(self.root.winfo_width()-dialog.winfo_reqwidth())//2),
                                  self.root.winfo_rooty()+max(0,(self.root.winfo_height()-dialog.winfo_reqheight())//2)))
        dialog.wait_visibility()
        dialog.grab_set()
        entry.focus_set()
        if initial:
            entry.selection_range(0,"end")
        touch()
        self.root.wait_window(dialog)
        return result[0]

    def add_profile(self):
        if self.busy or self.pending:
            return
        name=self.profile_name_dialog("New profile")
        if name:
            self.status.set("Creating local profile...")
            self.submit("create_profile",name)
        else:
            self.profile.set(self.active_name or "Choose profile")

    def rename_profile(self):
        if self.busy or self.pending or not self.profile_selected:
            return
        name=self.profile_name_dialog("Rename profile",self.active_name)
        if name:
            self.submit("rename_profile",name)

    def apply_profile(self,info,selected):
        self.profile_names={p["name"]:p["id"] for p in info["profiles"]}
        self.profile_names["＋ Create profile"]="__new__"
        self.profile_box.configure(values=list(self.profile_names))
        self.profile_selected=selected
        self.active_name=info["name"] if selected else None
        self.active_id=info["active"] if selected else None
        self.profile.set(self.active_name or "Choose profile")
        prefs=info["preferences"]
        self.avatar.last_completed_activity = None
        self.avatar.load_outfit(info["outfit"] if selected else "gym")
        self.language.set(prefs["language"])
        self.spoken.set(prefs["spoken"])
        self.speech_rate.set(prefs["speech_rate"])
        self.keyboard_mode.set(next((label for label,mode in self.keyboard_modes.items() if mode==prefs.get("keyboard_mode","automatic")),"Automatic"))
        self.selected_voice=prefs.get("voice","Dora")
        self.voice_choice.set(self.selected_voice)
        self.regional_voice_enabled=prefs.get("regional_voice",True)
        self.regional_voice.set(self.regional_voice_enabled)
        self.saved_mic=prefs["microphone"]
        self.greeting.set(("Hola, " if prefs["language"]=="es" else "Hi, ")+self.active_name+"." if selected else "Who is speaking?")
        self.profile_hint.set(("¿Qué te gustaría explorar?" if prefs["language"]=="es" else "What are you curious about?") if selected else "Choose your profile above.")
        if selected and prefs["language"]=="en":
            self.profile_hint.set("English mic · Menu → Auto microphone for English and Spanish")
        self.pending=False
        self.reset_on_reply=False
        self.clear_chat()
        self.restore_draft()
        self.entry_value.set("")
        self.review.set("")
        self.set_busy(False)
        if selected:
            self.status.set("Ready — "+self.active_name+" · local profile")
            self.refresh_mics()
        else:
            self.status.set("Select a profile to start a conversation.")

    def fit_composer(self,event=None):
        # Measure native widgets rather than assuming a fixed pixel height at every DPI.
        needed=self.composer_body.winfo_reqheight()+24
        if int(self.composer.cget("height"))!=needed:
            self.composer.configure(height=needed)

    def avatar_bounds(self):
        label = self.portrait_label
        if not label.winfo_viewable():
            label = self.avatar_label
        if not label.winfo_viewable():
            return None
        x,y=label.winfo_rootx(),label.winfo_rooty()
        return x,y,x+label.winfo_width(),y+label.winfo_height()

    def keyboard_visibility(self,visible):
        # The keyboard is a separate floating window, not a composer row.
        # Keep both existing avatar scales while typing; reflow on dismissal.
        self.keyboard_visible=visible
        if not visible and self.root.winfo_exists():
            self.portrait.resize(self.stage.winfo_height(),self.stage.winfo_width())
            self.avatar.resize(self.root.winfo_height())

    def resize_portrait(self,event):
        if not self.keyboard_visible:
            self.portrait.resize(event.height,event.width)
        elif self.portrait.image and self.portrait.image.height()>event.height:
            # If the actual application is resized, fit the full body rather
            # than clipping it. Opening the overlay alone changes no geometry.
            self.portrait.resize(event.height,event.width)

    def resize_labels(self,event):
        if event.widget is self.root:
            width=max(300,event.width-45)
            self.review_label.configure(wraplength=width)
            self.status_label.configure(wraplength=max(220,width-90))
            if not self.keyboard_visible:
                self.avatar.resize(event.height)

    def resize_composer(self,event):
        w,h=event.width,event.height
        r=23
        if w<2*r or h<2*r:
            return
        self.composer.delete("shell")
        self.composer.create_polygon(r,1,w-r,1,w-1,1,w-1,r,w-1,h-r,w-1,h-1,w-r,h-1,r,h-1,1,h-1,1,h-r,1,r,1,1,r,1,
                                     smooth=True,splinesteps=24,fill=PANEL,outline="#3e3e3e",tags="shell")
        self.composer.tag_lower("shell")
        self.composer.itemconfigure(self.composer_window,width=w-28,height=0)
        self.fit_composer()

    def can_draft(self):
        # One serialized worker job; editing does not submit a second request.
        return (self.profile_selected and not self.closing
                and (not self.busy or (not self.pending and self.current_job in
                     ("respond","confirm","replay","listen"))))

    def begin_transcript_review(self,suggestion,question=None):
        if not self.busy or self.current_job!="listen" or self.pending:
            return False
        self.keyboard.hide()  # Cancel gesture/selection anchored to the other buffer.
        self.transcript_value.set(suggestion)
        self.pending=True
        self.entry.configure(textvariable=self.transcript_value)
        if question is not None:
            self.question_button.configure(command=lambda:self.apply_question_option(suggestion,question))
            self.question_button.pack(side="right",padx=(4,0))
        self.set_busy(False)
        self.update_placeholder()
        return True

    def apply_question_option(self, suggestion, question):
        if self.pending and not self.busy and self.transcript_value.get()==suggestion:
            self.transcript_value.set(question)
            self.question_button.pack_forget()
            self.entry.focus_set()

    def restore_draft(self):
        self.keyboard.hide()
        self.pending=False
        self.entry.configure(textvariable=self.entry_value)
        self.transcript_value.set("")
        self.question_button.pack_forget()
        self.update_placeholder()

    def touch_entry(self,event=None):
        if self.can_draft():
            self.entry.focus_set()
            mode=self.keyboard_modes[self.keyboard_mode.get()]
            if mode=="always":
                self.keyboard.show()
            elif mode=="automatic" and sys.platform=="win32":
                if external_keyboard_present():self.keyboard.handle_external_keyboard(True)
                else:self.keyboard.show(automatic=True)

    def update_placeholder(self):
        if not self.entry.get() and self.root.focus_get()!=self.entry:
            self.placeholder.place(x=2,rely=.5,anchor="w")
        else:
            self.placeholder.place_forget()

    def open_menu(self):
        if self.busy or self.pending or self.closing:
            return
        try:
            self.menu.entryconfigure(self.rollback_item,
                                     state="normal" if rollback_available(self.install_dir) else "disabled")
            self.menu.tk_popup(self.menu_button.winfo_rootx(),self.menu_button.winfo_rooty()+self.menu_button.winfo_height())
        finally:
            self.menu.grab_release()

    def create_desktop_shortcut(self):
        if self.busy or self.pending or self.closing:
            return
        if messagebox.askyesno("MIA Desktop shortcut","Create a Windows desktop shortcut to this installation? An existing recognized MIA shortcut will be refreshed.",parent=self.root):
            self.status.set("Creating desktop shortcut...")
            self.submit("desktop_shortcut")

    def select_voice(self,voice,*,regional=None):
        if self.busy or self.pending or self.closing or not self.profile_selected:
            self.voice_choice.set(self.selected_voice)
            return
        install=voice!="Windows" and not voice_ready(voice)
        if install and not messagebox.askyesno("Prepare "+voice,"Download the optional local neural voice and its dependencies? Internet is needed for setup only. Existing memories and speech recognition are preserved."):
            self.voice_choice.set(self.selected_voice)
            return
        self.submit("choose_voice",voice,install,regional)

    def toggle_regional_voice(self):
        enabled=self.regional_voice.get()
        self.regional_voice.set(self.regional_voice_enabled)
        if not self.busy and not self.pending and not self.closing and self.profile_selected:
            self.submit("set_regional_voice",enabled)

    def toggle_settings(self):
        self.settings_open=not self.settings_open
        if self.settings_open:
            self.options.grid(row=5,column=0,sticky="ew",pady=(8,0))
        else:
            self.options.grid_remove()

    def show_chat(self):
        self.home.place_forget()
        self.chat_frame.place(x=0,y=0,relwidth=1,relheight=1)
        self.chat_frame.tkraise()
        self.portrait.show_idle(True)

    def clear_chat(self):
        self.replay_reply=None
        self.replay_button.configure(state="disabled")
        self.chat.configure(state="normal")
        self.chat.mark_unset("mia_partial")
        self.chat.delete("1.0","end")
        self.chat.configure(state="disabled")
        self.chat_frame.place_forget()
        self.portrait.show_idle(False)
        self.home.place(x=0,y=0,relwidth=1,relheight=1)
        self.home.tkraise()

    def append(self,speaker,text):
        self.show_chat()
        self.chat.configure(state="normal")
        self.chat.insert("end",speaker+"\n","user_label" if speaker=="You" else "speaker")
        self.chat.insert("end",str(text)+"\n","user" if speaker=="You" else ("notice" if speaker=="System" else "assistant"))
        self.chat.insert("end","\n")
        self.chat.configure(state="disabled")
        self.chat.see("end")

    def replace_stream_reply(self, text, *, final=False):
        self.show_chat()
        self.chat.configure(state="normal")
        if "mia_partial" not in self.chat.mark_names():
            self.chat.mark_set("mia_partial", "end-1c")
            self.chat.mark_gravity("mia_partial", "left")
        self.chat.delete("mia_partial", "end-1c")
        self.chat.insert("end", "MIA\n", "speaker")
        self.chat.insert("end", text, "assistant")
        if final:
            self.chat.insert("end", "\n\n")
            self.chat.mark_unset("mia_partial")
        self.chat.configure(state="disabled")
        self.chat.see("end")

    def drop_stream_reply(self):
        if "mia_partial" in self.chat.mark_names():
            self.chat.configure(state="normal")
            self.chat.delete("mia_partial","end-1c")
            self.chat.mark_unset("mia_partial")
            self.chat.configure(state="disabled")

    def refresh_exercise_controls(self):
        active=self.avatar.preview_active
        enabled=(not self.busy and not self.pending and not self.closing and self.profile_selected
                 and bool(self.avatar.available_exercises())
                 and (not self.avatar.cycle.active or active))
        self.exercise_button.configure(text="Next exercise" if active else "Exercise",
                                       state="normal" if enabled else "disabled")
        self.stop_exercise_button.configure(state="normal" if enabled and active else "disabled")

    def next_exercise(self):
        if self.busy or self.pending or self.closing or not self.profile_selected:
            return
        from mia_sprite import EXERCISE_LABELS
        clip=self.avatar.start_exercise_preview(self.exercise_finished)
        if clip is not None:
            # Reveal the full-body portrait even on the welcome screen. No chat turn.
            self.show_chat()
            self.status.set("Exercise · "+EXERCISE_LABELS[clip])
        self.refresh_exercise_controls()

    def exercise_finished(self):
        if not self.busy and not self.pending and not self.closing:
            self.status.set("Ready")
        self.refresh_exercise_controls()

    def stop_exercise(self):
        if self.avatar.preview_active:
            self.avatar.stop()
            self.exercise_finished()

    def set_busy(self,busy):
        if busy and self.avatar.preview_active:
            self.avatar.stop()  # Record real completed loops; no overlap with a new job.
        self.busy=busy
        if not busy:
            self.avatar.timing_phase="idle"
        self.refresh_exercise_controls()
        self.update_button.configure(state="disabled" if busy or self.pending or self.update_checking else "normal")
        locked=busy or not self.profile_selected
        self.profile_box.configure(state="disabled" if busy or self.pending else "readonly")
        for widget in (self.mic_button,self.refresh_button,self.spoken_box,self.menu_button):
            widget.configure(state="disabled" if locked or self.pending else "normal")
        for widget in (self.language_box,self.mic_box,self.keyboard_mode_box,self.speech_rate_box):
            widget.configure(state="disabled" if locked or self.pending else "readonly")
        self.replay_button.configure(text="Speak aloud",command=self.replay_voice,state="normal" if not locked and not self.pending and self.replay_reply else "disabled")
        self.send_button.configure(state="disabled" if locked else "normal")
        draft_locked=not self.can_draft()
        self.entry.configure(state="disabled" if draft_locked else "normal")
        self.keyboard_button.configure(state="disabled" if draft_locked else "normal")
        if draft_locked:
            self.keyboard.hide()
        if not busy:
            self.recording=False
            self.mic_button.configure(text="Mic")
        self.cancel_button.configure(state="normal" if self.pending and not busy else "disabled")
        if self.pending:
            self.cancel_button.pack(side="right",before=self.mic_button,padx=(0,6))
        else:
            self.cancel_button.pack_forget()

    def submit(self,job,*args):
        self.current_job=job
        self.response_cancelled=False
        self.set_busy(True)
        self.avatar.timing_phase = {"respond": "inference", "confirm": "inference",
                                    "listen": "capture", "replay": "speech", "audition": "speech"}.get(job, "idle")
        if job in ("respond","confirm"):
            incoming=args[0].strip()
            if not incoming.startswith("/"):
                self.last_visible_text_seconds=None
            if not incoming.startswith("/") or incoming.casefold().startswith("/chat "):
                self.avatar.schedule_thinking_activity()
            self.worker.submit(job,*args,self.avatar_snapshot())
        else:
            self.worker.submit(job,*args)

    def avatar_snapshot(self):
        # Read current renderer metadata, not screenshot pixels. No frame streaming.
        if not self.avatar.available or self.avatar.image is None:
            return None
        outfit,clip,index=self.avatar.state()
        if clip in self.avatar.art.walk_1ef7_clips:
            from mia_walk_1ef7 import SOURCE as source
        else:
            source,_=self.avatar.art.source_for_frame(outfit,clip,index)
        return {"outfit":outfit,"clip":clip,"frame":index,"artwork":source,
                "last_completed_activity": (dict(self.avatar.last_completed_activity)
                                            if self.avatar.last_completed_activity else None)}

    def send(self):
        if self.busy or self.closing or not self.profile_selected:
            return
        text=self.entry.get().strip()
        if not text or len(text)>4000:
            return
        if self.pending and text.startswith("/"):
            self.status.set("Edit the spoken sentence, or discard it. Commands must be typed separately.")
            return
        if text.casefold()=="/quit" and not self.pending:
            self.close()
            return
        job="confirm" if self.pending else "respond"
        if self.pending:
            self.restore_draft()
        else:
            self.entry.delete(0,"end")
        self.requested_timings=text=="/timings"
        request = re.sub(r"^mia(?:\s*[,!:]\s*|\s+)", "", text, count=1, flags=re.I)
        self.reset_on_reply = normalize(request).strip("¿?¡!., ") in ("/newchat", "new chat", "start a new chat", "nueva conversacion")
        if not self.reset_on_reply:
            self.append("You",text)
        self.review.set("")
        self.status.set("MIA is thinking...")
        self.submit(job,text)

    def command(self,cmd):
        if not self.busy and not self.pending and self.profile_selected:
            self.reset_on_reply=(cmd=="/newchat")
            self.requested_timings=cmd=="/timings"
            self.status.set("Reading local state...")
            self.submit("respond",cmd)

    def performance_action(self,job,*args):
        if self.busy or self.pending or self.closing or not self.profile_selected:
            return
        if job=="performance_benchmark" and not messagebox.askyesno("Local performance comparison",
                f"Run up to {3 * len(BENCHMARK_PRESETS)} short synthetic model trials? "
                "This can take several minutes and reload the model. It uses no private memories and changes no defaults.",parent=self.root):
            return
        if job in ("performance_vulkan","performance_cpu_recovery","performance_adaptive_radeon","select_runtime_trial") and not messagebox.askyesno("Local inference backend",
                "Restart only a local Ollama process started by MIA? An externally started engine will not be stopped or changed. No model or memory will be deleted.",parent=self.root):
            return
        self.status.set("Checking local performance...")
        self.submit(job,*args)

    def toggle_reconstructed_walk(self):
        if self.busy or self.pending or self.closing:
            return
        enabled=not bool(self.avatar.art.walk_1ef7_clips)
        if self.avatar.set_reconstructed_walk(enabled):
            self.status.set("Approved walking enabled." if enabled else "Legacy walking enabled for this session.")
        else:
            self.status.set("Walking preview requires verified artwork and an idle avatar.")

    def retry_runtime(self):
        if not self.busy and not self.pending and not self.closing and self.profile_selected:
            self.submit("retry_runtime")

    def save_diagnostics(self):
        if self.busy or self.pending or self.closing or not self.profile_selected:
            return
        path=filedialog.asksaveasfilename(parent=self.root,title="Save MIA diagnostics",
            initialfile="mia-diagnostics.json",defaultextension=".json",filetypes=[("JSON","*.json")])
        if path:
            self.performance_action("export_diagnostics",path,dict(self.diagnostic_visibility),self.avatar.timing_summary())

    def select_runtime_zip(self,version=OLLAMA_IMPORT_VERSION):
        if sys.platform!="win32" or self.busy or self.pending or self.closing or not self.profile_selected:
            return
        path=filedialog.askopenfilename(parent=self.root,
            title=f"Choose the Ollama {version} Windows x64 ZIP",
            filetypes=[("Ollama ZIP","*.zip")])
        if path and not self.busy and not self.pending and not self.closing and self.profile_selected:
            self.submit("import_runtime",path) if version==OLLAMA_IMPORT_VERSION else self.submit("import_runtime",path,version)

    def set_reported_city(self):
        if self.busy or self.pending or self.closing or not self.profile_selected:
            return
        city=simpledialog.askstring("Reported device location","City and region (not live GPS):",parent=self.root)
        if city and city.strip():
            self.command("/location "+city.strip())

    def auto_mic(self):
        if not self.busy and self.profile_selected and not self.pending:
            self.language.set("auto")
            self.save_settings()

    def windows_keyboard(self):
        if not self.can_draft():
            return
        import ctypes
        import subprocess
        self.keyboard.hide()
        self.entry.focus_set()
        try:
            common=ctypes.create_unicode_buffer(260)
            if ctypes.windll.shell32.SHGetFolderPathW(None,0x2b,None,0,common)!=0:
                raise OSError()
            tabtip=Path(common.value)/"Microsoft Shared"/"ink"/"TabTip.exe"
            if not tabtip.is_absolute() or not tabtip.is_file():
                raise OSError()
            subprocess.Popen([str(tabtip)],cwd=tabtip.parent)
            self.status.set("Windows keyboard requested. Use Keyboard if Windows keeps it hidden.")
        except (OSError,AttributeError):
            self.keyboard.show()

    def location_mode(self,mode):
        if self.busy or self.pending or self.closing or not self.profile_selected:
            return
        if self.active_id!="owner":
            self.status.set("Device location is available only to the owner.")
            return
        message={
            "windows":"Allow Windows location now and on future location questions? Coordinates, accuracy and time will be saved locally. Select Use last saved offline to stop.",
            "ip":"Contact ipwho.is over HTTPS once? The provider will see your public IP. MIA saves the approximate city, region, country and time locally. No automatic IP refresh."}
        if mode in message and not messagebox.askyesno("Location permission",message[mode],default="no",parent=self.root):
            return
        self.submit("location_mode",mode)

    def browse_files(self):
        if self.busy or self.pending or self.closing or not self.profile_selected:
            return
        from mia_documents import open_browser
        key=self.active_id
        open_browser(self.root,lambda path,q:self.read_confirmed(path,q) if self.active_id==key else None,
                     owner=key=="owner")

    def select_text_file(self):
        if self.busy or self.pending or self.closing or not self.profile_selected:
            return
        path=filedialog.askopenfilename(parent=self.root,title="Select a local text file",
                                        filetypes=[("Text files","*.txt *.md *.csv *.json *.log")])
        if not path:
            return
        question=simpledialog.askstring("Read selected file","What would you like to know about this file?",parent=self.root)
        if not question or not question.strip():
            return
        if not messagebox.askyesno("Read only","Send this selected file to the local AI for one response? It will not be saved to MIA's memory.",parent=self.root):
            return
        self.read_confirmed(path,question)

    def read_confirmed(self,path,question):
        if self.busy or self.pending or self.closing or not self.profile_selected:
            return
        self.replay_reply=None
        self.reset_on_reply=False
        self.append("You","Selected file: "+Path(path).name+" — "+question.strip())
        self.submit("read_selected_file",path,question.strip())

    def stop_talking(self):
        if self.busy and self.current_job in ("respond","confirm","replay","audition"):
            self.worker.cancel_speech()
            self.replay_button.configure(state="disabled")
            self.portrait.stop()
            self.status.set("Stopping speech...")

    def cancel_response(self):
        if self.busy and self.current_job in ("respond", "confirm"):
            self.response_cancelled=True
            self.worker.cancel_response()
            self.drop_stream_reply()
            self.replay_button.configure(state="disabled")
            self.status.set("Cancelling reply...")

    def replay_voice(self):
        if self.busy or self.pending or self.closing or not self.profile_selected or self.replay_reply is None:
            return
        self.status.set("Preparing voice replay...")
        self.submit("replay",dict(self.replay_reply))

    def audition(self, language, voice=None, *, regional=False):
        if not self.busy and not self.pending and not self.closing and self.profile_selected:
            self.audition_on_home = not self.chat_frame.winfo_manager()
            self.show_chat()
            self.status.set("Preparing voice test...")
            self.submit("audition",language,voice or selected_engine(self.selected_voice,language),regional)

    def mic_action(self):
        if self.recording and self.busy and self.current_job=="listen":
            self.recording=False
            self.worker.record_stop.set()
            self.mic_button.configure(text="Mic",state="disabled")
            self.status.set("Finishing recording...")
        else:
            self.listen()

    def listen(self):
        if not self.busy and not self.pending and self.profile_selected and not self.closing:
            self.worker.record_stop.clear()
            self.status.set("Preparing microphone...")
            self.submit("listen")

    def discard(self):
        if self.busy or not self.pending or self.closing or not self.profile_selected:
            return
        self.restore_draft()
        self.review.set("")
        self.submit("discard")

    def save_settings(self):
        if not self.busy and self.profile_selected:
            self.submit("configure",self.language.get(),self.spoken.get(),self.saved_mic,self.keyboard_modes[self.keyboard_mode.get()],
                        self.speech_rate.get())

    def select_mic(self):
        self.saved_mic=self.devices.get(self.mic.get())
        self.save_settings()

    def refresh_mics(self):
        if not self.busy and self.profile_selected:
            self.submit("microphones")

    def check_updates(self, install_on_result=False):
        if self.closing or self.update_checking:
            return
        self.update_checking=True
        self.update_install_on_result=install_on_result
        self.update_target=None
        self.update_button.configure(text="Checking…",state="disabled")
        def work():
            try:
                self.worker.events.put(("update_result",check_release(self.install_dir)))
            except Exception as exc:
                detail=f"{type(exc).__name__}: {exc}"
                try:
                    logfile=Path.home()/".mia"/"update-last-error.txt"
                    logfile.parent.mkdir(parents=True,exist_ok=True)
                    logfile.write_text(detail,encoding="utf-8")
                except OSError:
                    pass
                self.worker.events.put(("update_unavailable",detail[:1000]))
        threading.Thread(target=work,daemon=True).start()

    def update_action(self):
        if self.busy or self.pending or self.closing:
            messagebox.showinfo("MIA updates","Finish the current conversation turn before updating.")
            return
        # A click always discovers the current published version, even if the
        # startup check cached a different release. A single confirmation then
        # hands the exact pinned version to the existing transactional updater.
        self.check_updates(install_on_result=True)

    def approve_update(self, release):
        if self.busy or self.pending or self.closing:
            messagebox.showinfo("MIA updates","A newer release is available. Finish the current turn, then press Update again.",parent=self.root)
            return
        warning = "\n\nThis is a development preview, not a certified stable release." if release.version.endswith("-dev") else ""
        if not messagebox.askyesno("Update MIA",
            f"Install MIA v{release.version}?{warning}\n\nMIA will download any required components, back up saved profiles and memories, and reopen after installation."):
            return
        self.restart_release=release
        self.close()

    def restore_previous(self):
        if self.busy or self.pending or self.closing or not rollback_available(self.install_dir):
            return
        if messagebox.askyesno("Restore previous Project Mia version",
                "Restore the previous application files and reopen Project Mia? Your saved memories, profiles and local models will be kept.",
                parent=self.root):
            self.rollback_requested=True
            self.close()

    def show_elapsed(self):
        readings=dict(self.elapsed_times)
        if self.elapsed_phase is not None:
            label, started=self.elapsed_phase
            readings[label]=perf_counter()-started
        display="\n".join(f"{label}  {readings[label]:.1f} s"
                           for label in ("Transcription","Reply") if label in readings)
        if self.elapsed_label.get()!=display:
            self.elapsed_label.set(display)

    def poll(self):
        self.poll_after = None
        self.avatar.note_ui_poll()
        try:
            while True:
                kind,value=self.worker.events.get_nowait()
                if kind=="closed":
                    self.avatar.stop()
                    self.portrait.stop()
                    self.root.destroy()
                    return
                if self.closing:
                    continue
                if kind=="update_result":
                    install=self.update_install_on_result
                    self.update_install_on_result=False
                    self.update_checking=False
                    self.update_target=value
                    self.update_button.configure(text=f"Update to v{value.version}" if value else "No newer release · Check again",state="disabled" if self.busy or self.pending else "normal")
                    if install:
                        if value is None:
                            messagebox.showinfo("MIA updates",f"MIA v{installed_version(self.install_dir)} is up to date.",parent=self.root)
                        else:
                            self.approve_update(value)
                elif kind=="update_unavailable":
                    install=self.update_install_on_result
                    self.update_install_on_result=False
                    self.update_checking=False
                    self.update_target=None
                    self.update_button.configure(text="Update check unavailable · Retry",state="disabled" if self.busy or self.pending else "normal")
                    if install:
                        messagebox.showerror("MIA updates","Could not check for updates. Your installed version is unchanged. Retry when online.\n\n"+str(value),parent=self.root)
                elif kind=="shortcut_ready":
                    self.set_busy(False)
                    self.status.set("Project Mia shortcut ready")
                    messagebox.showinfo("Project Mia","Your desktop shortcut is ready. Double-click Project Mia on your Windows desktop.",parent=self.root)
                elif kind=="voice_selected":
                    voice,regional=value
                    self.selected_voice=voice
                    self.voice_choice.set(voice)
                    self.regional_voice_enabled=regional
                    self.regional_voice.set(regional)
                    self.set_busy(False)
                    if regional and voice!="Windows":
                        self.status.set(voice+" accent selected")
                    elif voice=="Claude":
                        self.status.set("Claude selected. Standard English uses Dora.")
                    else:
                        self.status.set("Speaking voice: "+voice)
                elif kind=="regional_voice":
                    self.regional_voice_enabled=value
                    self.regional_voice.set(value)
                    self.set_busy(False)
                    if value:
                        self.status.set("Venezuelan-influenced pronunciation enabled")
                    elif self.selected_voice=="Claude":
                        self.status.set("Claude selected. Standard English uses Dora.")
                    else:
                        self.status.set("Using installed voice pronunciation")
                elif kind=="outfit_saved":
                    self.avatar.commit_wardrobe(value)
                    self.set_busy(False)
                    self.status.set("Ready · "+OUTFITS[value][1])
                elif kind=="runtime":
                    self.runtime_state=value
                    descriptions={"ready":"Local AI model available","missing_model":"Local AI model missing · Basic features available","unavailable":"Local AI engine unavailable · Basic features available",
                                  "memory_exhausted":"Low memory · Close unused apps and choose Retry local AI engine",
                                  "verification_failed":"Qwen model or local engine verification failed · Check installation"}
                    self.footer.configure(text=descriptions.get(value,"Local conversation")+" · "+str(self.build_version))
                elif kind=="runtime_detail":
                    self.append("MIA",value)
                elif kind=="ready":
                    self.avatar.stop()
                    self.apply_profile(value,False)
                    if self.on_ready and self.runtime_state=="ready":
                        self.on_ready()
                        self.on_ready=None
                elif kind=="profile":
                    self.avatar.stop()
                    self.apply_profile(value,True)
                elif kind=="devices":
                    self.devices={"System default":None}
                    self.devices.update({f"{i}: {name}":f"{i}: {name}" for i,name in value})
                    if self.saved_mic and self.saved_mic not in self.devices:
                        self.status.set("Saved microphone unavailable. Choose another input.")
                        self.mic.set("Select microphone")
                    else:
                        self.mic.set(self.saved_mic or "System default")
                        self.status.set("Ready — microphone list loaded")
                    self.mic_box.configure(values=list(self.devices))
                    self.set_busy(False)
                elif kind=="status":
                    if getattr(self, "response_cancelled", False) and self.current_job in ("respond", "confirm"):
                        continue
                    self.status.set(value)
                    if self.current_job=="listen" and value=="Transcribing locally...":
                        self.avatar.timing_phase="transcription"
                        self.elapsed_phase=("Transcription",perf_counter())
                    elif (self.current_job in ("respond","confirm") and not self.requested_timings
                          and value=="MIA is thinking..."):
                        self.elapsed_phase=("Reply",perf_counter())
                    if self.current_job=="listen" and self.busy:
                        if value.startswith("Listening") and not self.worker.record_stop.is_set():
                            self.recording=True
                            self.mic_button.configure(text="Done",state="normal")
                        else:
                            self.recording=False
                            self.mic_button.configure(text="Mic",state="disabled")
                    if value in ("MIA is preparing her reply...","MIA is speaking...") and not self.worker.speech_stop.is_set():
                        self.avatar.timing_phase="speech"
                        self.replay_button.configure(text="Stop talking",command=self.stop_talking,state="normal")
                elif kind=="inference_generating":
                    if not getattr(self, "response_cancelled", False):
                        self.status.set("MIA is generating a reply...")
                elif kind=="inference_started":
                    if not getattr(self, "response_cancelled", False):
                        self.status.set("Waiting for the local model. You can cancel the reply.")
                        self.replay_button.configure(text="Cancel reply",command=self.cancel_response,state="normal")
                elif kind=="playback_ready":
                    if self.worker.speech_stop.is_set():
                        continue
                    self.status.set(f"Playing {value} preview..." if value else "MIA is speaking...")
                    self.avatar.timing_phase="speech"
                    self.replay_button.configure(text="Stop talking",command=self.stop_talking,state="normal")
                    if self.chat_frame.winfo_manager():
                        self.portrait.start()
                elif kind=="speech_preparing":
                    if not self.worker.speech_stop.is_set():
                        self.replay_button.configure(text="Stop talking",command=self.stop_talking,state="normal")
                elif kind=="audio_segment_finished":
                    self.portrait.stop()
                elif kind=="viseme":
                    if not self.worker.speech_stop.is_set():
                        self.portrait.event(value)
                elif kind=="reply_partial":
                    if getattr(self, "response_cancelled", False):
                        continue
                    text,requested_at=value
                    self.replace_stream_reply(text)
                    if self.last_visible_text_seconds is None:
                        self.root.update_idletasks()
                        self.last_visible_text_seconds=perf_counter()-requested_at
                        self.diagnostic_visibility.append((requested_at,round(self.last_visible_text_seconds*1000,3)))
                elif kind=="acceleration_observation":
                    # The detailed nonprivate record is available in /timings and diagnostics.
                    self.last_acceleration_observation=value
                    if value.get("fallback_reason"):
                        self.status.set("Experimental GPU request: CPU fallback or blocked. See performance diagnostics.")
                elif kind=="reply":
                    if getattr(self, "response_cancelled", False):
                        continue
                    self.pending_wardrobe=value.get("wardrobe")
                    self.avatar.stop()
                    if self.requested_timings:
                        self.requested_timings=False
                        try:
                            timing_report=json.loads(value["text"])
                            timing_report["voice"]["first_visible_reply_ms"]=(
                                round(self.last_visible_text_seconds*1000,3)
                                if self.last_visible_text_seconds is not None else None)
                            value["text"]=json.dumps(timing_report,ensure_ascii=False,indent=2)
                        except (ValueError,TypeError):
                            pass
                    if self.reset_on_reply:
                        self.clear_chat()
                        self.reset_on_reply=False
                    else:
                        if "mia_partial" in self.chat.mark_names():
                            self.replace_stream_reply(value["text"],final=True)
                        else:
                            self.append("MIA",value["text"])
                        if value.get("requested_at") is not None and self.last_visible_text_seconds is None:
                            self.root.update_idletasks()
                            self.last_visible_text_seconds=perf_counter()-value["requested_at"]
                            self.diagnostic_visibility.append((value["requested_at"],round(self.last_visible_text_seconds*1000,3)))
                        if value.get("replayable"):
                            self.replay_reply={key:value[key] for key in ("text","language")}
                elif kind=="reply_duration":
                    self.elapsed_times["Reply"]=value/1000
                    self.elapsed_phase=None
                elif kind=="review":
                    if not self.begin_transcript_review(value["suggestion"],value.get("question_option")):
                        continue
                    self.elapsed_times["Transcription"]=value["transcription_ready_ms"]/1000
                    self.elapsed_phase=None
                    details="Review what MIA heard: "+value["original"]
                    if value.get("recognition_retry"):
                        details+=" | Local recognition used a second language pass"
                    if value["uncertain"]:
                        details+=" | Possibly misheard: "+", ".join(value["uncertain"])
                    if value["language_probability"]<0.75:
                        details+=" | Language uncertain"
                    if value.get("interface_suggested"):
                        details+=" | Contextual word correction suggested — review before sending"
                    if value.get("model_suggested"):
                        details+=" | Suggested correction — review before sending"
                    self.review.set(details)
                    self.status.set("Review speech, then Send or Discard. Your typed draft is preserved.")
                    self.entry.focus_set()
                elif kind=="idle":
                    self.elapsed_phase=None
                    self.portrait.stop()
                    self.avatar.stop()
                    target,self.pending_wardrobe=self.pending_wardrobe,None
                    if target:
                        if self.avatar.change_outfit(target,self.status.set,self.finish_wardrobe):
                            if self.avatar.wardrobe.active:
                                self.cancel_outfit_button.pack(side="right",before=self.mic_button,padx=(0,6))
                        else:
                            self.set_busy(False)
                            self.status.set("Wardrobe artwork unavailable.")
                    else:
                        if self.audition_on_home and not self.chat.get("1.0","end").strip():
                            self.clear_chat()
                        self.audition_on_home=False
                        self.set_busy(False)
                        self.status.set("Reply cancelled." if getattr(self, "response_cancelled", False) else "Ready")
                elif kind == "speech_stopped":
                    self.portrait.stop()
                    self.pending_wardrobe=None
                    self.status.set("Speech stopped.")
                elif kind == "speech_failed":
                    self.pending_wardrobe = None
                    self.append("System",value)
                elif kind == "audition_failed":
                    if not self.closing:
                        messagebox.showwarning("Voice preview",value,parent=self.root)
                elif kind in ("notice","error","fatal"):
                    if kind!="notice":
                        self.elapsed_phase=None
                        self.drop_stream_reply()
                    self.portrait.stop()
                    self.avatar.stop()
                    if kind=="error" and self.current_job in ("switch_profile","create_profile","rename_profile"):
                        self.profile_selected=False
                        self.active_name=None
                        self.active_id=None
                        self.clear_chat()
                        self.restore_draft()
                        self.entry_value.set("")
                        self.review.set("")
                        self.greeting.set("Who is speaking?")
                        self.profile_hint.set("Choose your profile above.")
                        self.profile.set("Choose profile")
                        self.set_busy(False)
                        self.status.set("Profile not opened: "+value)
                        continue
                    if kind=="error" and self.current_job=="choose_voice":
                        self.voice_choice.set(self.selected_voice)
                        self.set_busy(False)
                        self.status.set("Voice setup failed: "+value)
                        continue
                    if kind=="error" and self.current_job=="microphones":
                        self.set_busy(False)
                        self.status.set("Microphone unavailable. You can still type.")
                        continue
                    if kind=="error" and self.current_job=="import_runtime":
                        self.append("System",value)
                        self.set_busy(False)
                        self.status.set("Local AI engine import failed · See message above")
                        continue
                    self.append("System",value)
                    if kind=="error":
                        self.cancel_outfit_button.pack_forget()
                        self.avatar.cancel_wardrobe()
                        self.pending_wardrobe=None
                        if self.pending:
                            self.restore_draft()
                            self.review.set("")
                        self.reset_on_reply=False
                        self.profile.set(self.active_name or "Choose profile")
                        self.set_busy(False)
                        self.status.set("Check message above.")
                    elif kind=="fatal":
                        self.status.set("Could not start MIA.")
                        messagebox.showerror("MIA",value)
        except queue.Empty:
            pass
        self.show_elapsed()
        self.poll_after = self.root.after(20,self.poll)

    def finish_wardrobe(self, outfit):
        if not self.closing:
            self.cancel_outfit_button.pack_forget()
            self.status.set("Saving outfit…")
            self.submit("set_outfit",outfit)

    def cancel_outfit(self):
        if self.avatar.stage is not None and not self.closing:
            self.avatar.cancel_wardrobe()
            self.cancel_outfit_button.pack_forget()
            self.set_busy(False)
            self.status.set("Outfit change canceled.")

    def wardrobe_failed(self):
        self.cancel_outfit_button.pack_forget()
        self.set_busy(False)
        self.status.set("Could not finish the animation. The previous outfit is still saved.")

    def close(self):
        if self.closing:
            return
        if self.busy and not messagebox.askyesno("Close MIA","Finish the current operation and close?"):
            return
        self.closing=True
        self.worker.record_stop.set()
        self.worker.speech_stop.set()
        self.keyboard.hide()
        self.pending_wardrobe=None
        self.avatar.cancel_wardrobe()
        self.portrait.stop()
        self.avatar.stop()
        self.set_busy(True)
        self.status.set("Finishing current operation and closing saved state...")
        self.worker.submit("close")

def main():
    directory=Path(__file__).resolve().parent
    release=None
    restore=False
    restart=False
    interpreter=None
    try:
        with desktop_lock(), update_lock(directory,"application.lock"):
            with update_lock(directory) as control:
                finish(directory,control)
            from mia_installation import PORT, bootstrap_updated_app, installation_status, model_path
            from mia_start import environment_python, installation_voice_dir
            from mia_update_window import notify, progress_window
            checkpoint, requirements=installation_status(directory)
            if checkpoint and requirements is None:
                _,error=progress_window("Completing MIA setup",lambda progress,cancel,_commit:
                    bootstrap_updated_app(directory,checkpoint,progress,cancel))
                if error is not None:
                    notify("MIA setup",f"{error}\n\nMIA will reopen the previous version if it was available.")
                    restart=installation_status(directory)[0] != checkpoint
                    if not restart:
                        return
                else:
                    checkpoint,requirements=installation_status(directory)
            runtime=None
            if requirements is not None:
                voice_dir=installation_voice_dir(Path.home(),requirements["speech"])
                if Path(sys.prefix).resolve() != voice_dir.resolve():
                    interpreter=environment_python(voice_dir).with_name("pythonw.exe")
                    if not interpreter.is_file():
                        raise ValueError("The verified speech environment is unavailable.")
                    restart=True
                runtime=LocalRuntime(port=PORT,managed_cache=model_path(Path.home(),requirements["model_mode"]))
            if not restart and runtime is not None:
                from mia_rc_host import select
                # Only the isolated review launcher requests a new migration.
                try:
                    runtime=select(directory,runtime)
                except RuntimeError as exc:
                    notify("MIA setup",str(exc))
                    return
            if not restart:
                root=tk.Tk()
                ready_path=os.environ.pop("MIA_RESTART_ACK",None)
                app=App(root,runtime=runtime,on_ready=lambda: Path(ready_path).touch() if ready_path else None)
                root.title("Project Mia — "+installed_version(directory))
                root.mainloop()
                release=app.restart_release
                restore=app.rollback_requested
    except (OSError,ValueError,RuntimeError) as exc:
        root=tk.Tk()
        root.withdraw()
        messagebox.showerror("MIA","MIA is already running or needs update recovery.\n"+str(exc),parent=root)
        root.destroy()
        return
    if restart or restore or release is not None:
        try:
            if restart:
                from mia_update_window import reopen
                reopen(directory,interpreter)
            else:
                arguments = ("rollback",) if restore else (release.version, release.sha, release.tree)
                subprocess.Popen([sys.executable,str(directory/"mia_update_window.py"),*arguments],cwd=str(directory))
        except OSError as exc:
            root=tk.Tk()
            root.withdraw()
            messagebox.showerror("MIA","Could not start the updater. Open MIA and try again.\n"+str(exc),parent=root)
            root.destroy()

if __name__=="__main__":
    main()
