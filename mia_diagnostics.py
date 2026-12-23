"""Export bounded, privacy-safe measurements from the desktop worker."""
from pathlib import Path
import json
import math
import os
import re
import statistics
import subprocess
import tempfile

from mia_release import installed_version
from mia_update import load_manifest


PIPELINE = (
    "submission_to_worker_ms", "asr_model_cold", "asr_init_ms", "asr_total_ms",
    "record_total_ms", "review_backend_ready_ms", "confirmation_queue_ms",
    "transcript_repair_ms", "repair_attempts", "repair_deferred", "routing_context_and_reply_ms",
    "reply_ready_from_input_ms", "worker_complete_from_input_ms",
    "speech_prepare_and_play_ms", "reply_to_playback_ready_ms",
    "playback_ready_from_input_ms", "speech_cancelled", "speech_failed", "cancel_request_to_worker_complete_ms",
    "neural_answer_attempts",
    "record_return_ms", "microphone_setup_ms", "capture_including_cues_ms", "audio_preprocess_ms",
    "asr_setup_vad_ms", "asr_decode_ms", "unsupported_language_decode_skipped",
    "context_ms", "retrieval_ms", "backend_review_to_confirmation_submit_ms",
)
VOICE = ("first_text_queued_ms", "first_audio_ready_ms", "first_playback_ready_ms", "total_response_ms",
         "voice_engine_reused", "Dora_readiness_check_ms", "Dora_synthesis_ms", "Dora_viseme_ms",
         "Claude_readiness_check_ms", "Claude_synthesis_ms", "Claude_viseme_ms")
MODEL = (
    "cache_n", "context_bytes", "prompt_content_bytes", "prompt_token_estimate",
    "wall_seconds", "http_first_text_seconds", "request_build_ms", "engine_gate_wait_seconds",
    "load_duration", "total_duration", "eval_count", "eval_duration", "eval_tokens_per_second",
    "prompt_eval_count", "prompt_eval_duration", "prompt_eval_tokens_per_second",
    "same_static_prefix_as_previous_answer", "stream_preview_held_after_length",
    "stream_preview_held_after_interruption", "response_validation_ms", "backend_admission_ms",
    "backend_observation_ms", "reply_token_budget", "request_bytes", "system_prompt_bytes",
)
PROMPT_INPUT = ("identity", "personality", "retrieval", "history", "environment", "user_input", "other")
OPTIONS = ("num_ctx", "num_thread", "num_gpu", "num_batch")
BACKENDS = ("cpu", "vulkan", "rocm", "cuda", "metal")
ALLOCATION = ("model_bytes", "cpu_bytes", "gpu_bytes", "context_length")
RUNTIME = (
    "runtime_verified_owned", "runtime_trial", "external_power", "available_ram_bytes",
    "os_visible_ram_bytes", "available_commit_bytes", "battery_percent", "logical_cpus", "resident_models_count",
    "requested_vulkan", "cpu_fallback_observed", "offloaded_layers", "total_layers",
    "runner_threads", "runner_generation", "radeon_vulkan_discovered", "ambiguous_vulkan_devices",
    "runner_flash_attention", "flash_attention", "runner_batch",
    "devices_before_filtering", "vulkan_disabled_by_runtime", "discovery_runner_error",
    "duplicate_vulkan_filtered", "integrated_radeon_vulkan", "software_vulkan",
)
FALLBACK = (
    "undocked_or_power_unknown", "insufficient_or_unknown_memory", "runtime_eligibility_lost",
    "runtime_evidence_unavailable", "pinned_inventory_unverified", "request_failed",
    "cpu_allocation_observed", "accelerator_allocation_unverified", "post_request_eligibility_lost",
    "post_request_evidence_unavailable", "docked_admission_failed",
    "battery_reserve", "resource_cooldown", "vulkan_disabled", "radeon_not_discovered", "resize_needs_headroom",
    "software_vulkan",
)
REJECTION = ("truncated_output", "internal_reference_output", "malformed_structured_output",
             "stream_text_before_prefill", "unobserved_hearing", "unverified_action", "ownership_mismatch", "unsafe_exposure")


def metrics(source, names):
    return {name: value for name in names if (value := source.get(name)) is not None
            and (type(value) in (int, bool) or type(value) is float and math.isfinite(value))}


def choice(value, allowed):
    return value if isinstance(value, str) and value in allowed else None


def turn_measurements(pipeline, voice, model, options, cache=None, *, invalidated=False,
                      runner_before=None, runner_after=None):
    policy = model.get("acceleration") or {}
    return {
        "input": choice(pipeline.get("input"), ("typed", "voice", "confirmed_voice")),
        "repair_policy": choice(pipeline.get("repair_policy"), ("selective", "review_first", "legacy")),
        "audio_pipeline": choice(voice.get("audio_pipeline"), ("silent", "coordinated", "concurrent", "sequential")),
        "pipeline": metrics(pipeline, PIPELINE),
        "response": metrics(voice, VOICE),
        "inference": metrics(model, MODEL),
        "prompt_input_bytes": metrics(model.get("prompt_input_bytes") or {}, PROMPT_INPUT),
        "route_reason": choice(model.get("route_reason"), ("social_check_in", "message_check_in", "fresh_standalone",
                                                           "standalone_followup", "dialogue", "specialized", "language_hints",
                                                           "file_or_format", "prompt_mode", "matched_evidence", "context_required")),
        "transport_stage": choice(model.get("transport_stage"), ("queued", "awaiting_response", "headers_received", "streaming", "completed")),
        "context_scope": choice(model.get("context_scope"), ("social_check_in", "message_check_in", "fresh_standalone",
                                                             "standalone_followup", "fresh_explanation",
                                                             "evidence_retained", "focused_evidence", "unchanged")),
        "requested_options": metrics(policy.get("requested_options") or options, OPTIONS),
        "effective_options": (metrics(policy.get("effective_options") or {}, OPTIONS) if policy
                              else metrics(options, OPTIONS) if model else {}),
        "done_reason": choice(model.get("done_reason"), ("stop", "length")),
        "transport_failure": choice(model.get("transport_failure"), ("busy", "timeout", "unavailable", "invalid_response",
                                                                   "cancelled", "missing_model", "startup_failed",
                                                                   "memory_exhausted", "engine_crashed")),
        "output_rejection": choice(model.get("output_rejection"), REJECTION),
        "fallback_reason": choice(policy.get("fallback_reason"), FALLBACK),
        "selected_tier": choice(policy.get("selected_tier"), ("cpu", "hybrid", "gpu")),
        "resource_samples": metrics(policy, ("available_ram_before", "available_ram_after", "external_power",
                                             "attributed_gpu", "resident_context_before", "resident_bytes_before",
                                             "radeon_discovered_before", "vulkan_requested_before", "battery_percent_before",
                                             "available_commit_before", "available_commit_after",
                                             "integrated_radeon_before", "compact_hybrid",
                                             "engine_cpu_slots_before")),
        "post_request_sample": ({
            "backend": choice(policy.get("sampled_runner_backend"), BACKENDS),
            "offloaded_layers": metrics({"offloaded_layers": policy.get("runtime_reported_layers")}, ("offloaded_layers",)).get("offloaded_layers"),
            **metrics(policy.get("allocation_after") or {}, ALLOCATION),
        } if policy.get("allocation_after") else None),
        "invalidated": bool(invalidated),
        "runner_generation_before": runner_before,
        "runner_generation_after": runner_after,
        "runner_cache_sample": ({"retained_tokens": cache[1], "remaining_tokens": cache[2]}
                                if cache is not None else None),
    }


def application_checkpoint(root):
    try:
        manifest = load_manifest(root)
        if manifest:
            return manifest["commit"]
        if (root / ".git").exists():
            sha = subprocess.check_output(
                ["git", "rev-parse", "HEAD"], cwd=root, timeout=2, stderr=subprocess.DEVNULL,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            ).decode("ascii").strip()
            if re.fullmatch(r"[a-f0-9]{40}", sha):
                return sha
    except (OSError, ValueError, subprocess.SubprocessError):
        pass
    return None


def ally_placement_status(snapshot, last):
    """Explain the current sample in the existing diagnostics. Never infer utilization."""
    from mia_acceleration import GIB, verified_vulkan_generation
    if snapshot.get("runtime_verified_owned") is not True:
        return "Managed engine ownership unverified. Radeon use is unknown."
    if snapshot.get("software_vulkan"):
        return "Software Vulkan detected. No Radeon acceleration verified."
    if snapshot.get("ambiguous_vulkan_devices"):
        return "Multiple Vulkan adapters detected. Radeon placement is unverified."
    if not snapshot.get("requested_vulkan"):
        return "Vulkan discovery is off for this engine."
    if not snapshot.get("radeon_vulkan_discovered"):
        return "Vulkan was requested. Ollama did not discover a Radeon Vulkan device."
    if snapshot.get("resident_models_count") == 0:
        return "Radeon detected. No model is loaded yet."
    if snapshot.get("backend") == "cpu":
        if last.get("fallback_reason") in ("insufficient_or_unknown_memory", "resize_needs_headroom"):
            return "CPU only. The last Radeon request lacked verified memory headroom."
        return "Radeon detected. The current model is on CPU."
    generation = verified_vulkan_generation(snapshot)
    if (generation is not None and snapshot.get("total_layers") == 37 and last.get("attributed_gpu")
            and generation == last.get("runner_generation_after") and not last.get("request_failed")
            and snapshot["offloaded_layers"] == last.get("runtime_reported_layers")):
        return (f'Radeon Vulkan · {snapshot["offloaded_layers"]}/37 layers · '
                f'{snapshot["allocation"]["gpu_bytes"]/GIB:.2f} GiB allocated on the GPU. '
                'This is placement, not utilization.')
    return "Radeon detected. A completed reply on this Vulkan runner is unverified."


def runtime_measurements(snapshot):
    version = snapshot.get("ollama_version")
    allocation = snapshot.get("allocation") or {}
    from mia_runtime_probe import PINNED_DIGEST, PINNED_TAG
    model = snapshot.get("model_digest") or allocation.get("digest")
    visible = snapshot.get("os_visible_ram_bytes")
    installed = snapshot.get("installed_ram_bytes")
    # This difference cannot be attributed to the GPU or any single
    # reservation. Invalid firmware or OS readings leave it unknown.
    if type(installed) is not int or installed <= 0:
        installed = None
    comparable = installed is not None and type(visible) is int and 0 < visible <= installed
    return {
        **metrics(snapshot, RUNTIME),
        **({"engine": "llama.cpp-b13171", **metrics(snapshot, ("native_requests","native_startup_s"))}
           if snapshot.get("engine")=="llama.cpp-b13171" else {}),
        "installed_ram_bytes": installed,
        "installed_minus_visible_bytes": installed - visible if comparable else None,
        "gpu_utilization_percent": None,
        "version": version if isinstance(version, str) and re.fullmatch(r"\d+\.\d+\.\d+", version) else None,
        "backend": choice(snapshot.get("backend"), BACKENDS),
        "backend_evidence": choice(snapshot.get("backend_evidence"),
                                   ("resident model reports zero GPU bytes", "loaded runner weights and resident GPU allocation")),
        "placement": choice(allocation.get("placement"), ("cpu", "gpu", "hybrid", "not_loaded")),
        "model_identity": {"tag": PINNED_TAG, "manifest_sha256": PINNED_DIGEST}
                          if isinstance(model,str) and model.removeprefix("sha256:") == PINNED_DIGEST else None,
        "kv_cache_type": choice(snapshot.get("kv_cache_type"), ("f16", "q8_0", "q4_0")),
        "runner_kv_cache_type": choice(snapshot.get("runner_kv_cache_type"), ("f16", "q8_0", "q4_0")),
        **metrics(allocation, ALLOCATION),
        "scope": "Runner and placement sample for the recorded instant.",
    }


def measurement_window(snapshot, options, number):
    return {"event": "measurement_window", "number": number,
            "runtime": runtime_measurements(snapshot), "requested_options": metrics(options, OPTIONS)}


def _distribution(values):
    sample = sorted(v for v in values if type(v) in (int, float) and math.isfinite(v) and v >= 0)
    if not sample:
        return {"count": 0}
    return {"count": len(sample), "median": statistics.median(sample),
            "p95": sample[math.ceil(.95 * len(sample)) - 1], "max": sample[-1]}


def summarize_window(events):
    start = None
    groups = {"runner_started": [], "same_runner": [], "unknown_residency": [], "local": []}
    transcription = []
    attempted = []
    failed = cancelled = 0
    for event in events:
        if event.get("event") == "measurement_window":
            start = event
            for group in groups.values():
                group.clear()
            transcription.clear()
            attempted.clear()
            failed = cancelled = 0
        if start is None or "pipeline" not in event:
            continue
        pipeline = event["pipeline"]
        if "asr_total_ms" in pipeline and "worker_complete_from_input_ms" not in pipeline:
            transcription.append(pipeline["asr_total_ms"])
        if event.get("invalidated") or pipeline.get("speech_cancelled"):
            cancelled += 1
            continue
        if pipeline.get("neural_answer_attempts") == 1:
            attempted.append(event.get("inference", {}).get("wall_seconds"))
        if event.get("output_rejection") or event.get("transport_failure") or pipeline.get("speech_failed"):
            failed += 1
            continue
        attempts = pipeline.get("neural_answer_attempts")
        if attempts == 0:
            groups["local"].append(event)
        elif attempts == 1 and "wall_seconds" in event["inference"]:
            before, after = event.get("runner_generation_before"), event.get("runner_generation_after")
            group = ("runner_started" if after is not None and before != after else
                     "same_runner" if after is not None else "unknown_residency")
            groups[group].append(event)
    if start is None:
        return None
    return {
        "start": start, "failures": failed, "cancellations": cancelled,
        "transcription_ms": _distribution(transcription),
        "neural_attempt_wait_seconds": _distribution(attempted),
        "completed": {name: {
            "count": len(rows),
            "reply_ready_from_input_ms": _distribution(r["pipeline"].get("reply_ready_from_input_ms") for r in rows),
            "first_visible_reply_ms": _distribution(r["response"].get("first_visible_reply_ms") for r in rows),
            "first_audio_ready_ms": _distribution(r["response"].get("first_audio_ready_ms") for r in rows),
            "worker_complete_from_input_ms": _distribution(r["pipeline"].get("worker_complete_from_input_ms") for r in rows),
            "prompt_tokens_per_second": _distribution(r["inference"].get("prompt_eval_tokens_per_second") for r in rows),
            "decode_tokens_per_second": _distribution(r["inference"].get("eval_tokens_per_second") for r in rows),
        } for name, rows in groups.items()},
    }


def comparison_measurements(comparison):
    """Export only fixed presets and numeric observations from the manual comparison."""
    if not comparison:
        return None
    return [{"preset":choice(arm.get("preset"), ("cpu-4","hybrid-4","hybrid-16","gpu-first")),
             "requested":metrics(arm.get("requested", {}),OPTIONS),
             "trials":[{"before":runtime_measurements(trial.get("before", {})),
                        "after":runtime_measurements(trial.get("after", {})),
                        "inference":metrics(trial.get("metrics", {}),MODEL),
                        "unverified_or_blocked":"error" in trial,
                        **metrics(trial,("placement_verified","quality_pass"))}
                       for trial in arm["trials"][:3]]}
            for arm in comparison.get("results",[])[:16]]


def export(path, root, snapshot, turns, first_visible=None, *, animation=None, comparison=None):
    from mia_installation import lifecycle
    first_visible = first_visible or {}
    events = []
    for turn in turns:
        event = dict(turn)
        visible = first_visible.get(event.pop("_turn_started_at", None))
        if visible is not None:
            event["response"] = dict(event["response"], first_visible_reply_ms=visible)
        events.append(event)
    report = {
        "schema": 2,
        "application_version": installed_version(root),
        "application_checkpoint": application_checkpoint(root),
        "runtime": runtime_measurements(snapshot),
        "latest_measurement_window": summarize_window(events),
        "latest_installation": lifecycle(),
        "synthetic_comparison": comparison_measurements(comparison),
        "animation": animation,
        "turns": events,
    }
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=Path(path).parent,
                                     prefix=".mia-diagnostics-", delete=False) as output:
        scratch = Path(output.name)
        try:
            json.dump(report, output, indent=2, allow_nan=False)
            output.write("\n")
            output.close()
            os.replace(scratch, path)
        finally:
            scratch.unlink(missing_ok=True)
