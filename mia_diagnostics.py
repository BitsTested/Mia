"""Export bounded, privacy-safe measurements from the desktop worker."""
from pathlib import Path
import json
import math
import os
import re
import subprocess
import tempfile

from mia_release import installed_version
from mia_update import load_manifest


PIPELINE = (
    "submission_to_worker_ms", "asr_model_cold", "asr_init_ms", "asr_total_ms",
    "record_total_ms", "review_backend_ready_ms", "confirmation_queue_ms",
    "transcript_repair_ms", "repair_attempts", "routing_context_and_reply_ms",
    "reply_ready_from_input_ms", "worker_complete_from_input_ms",
    "speech_prepare_and_play_ms", "reply_to_playback_ready_ms",
    "playback_ready_from_input_ms", "speech_cancelled", "cancel_request_to_worker_complete_ms",
)
VOICE = ("first_text_queued_ms", "first_audio_ready_ms", "first_playback_ready_ms", "total_response_ms")
MODEL = (
    "wall_seconds", "http_first_text_seconds", "request_build_ms", "engine_gate_wait_seconds",
    "load_duration", "total_duration", "eval_count", "eval_duration", "eval_tokens_per_second",
    "prompt_eval_count", "prompt_eval_duration", "prompt_eval_tokens_per_second",
    "same_static_prefix_as_previous_answer", "stream_preview_held_after_length",
    "stream_preview_held_after_interruption",
)
OPTIONS = ("num_ctx", "num_thread", "num_gpu", "num_batch")
RUNTIME = (
    "runtime_verified_owned", "runtime_trial", "external_power", "available_ram_bytes",
    "os_visible_ram_bytes", "battery_percent", "logical_cpus", "resident_models_count",
    "requested_vulkan", "cpu_fallback_observed", "offloaded_layers", "total_layers",
    "runner_threads", "runner_generation", "radeon_vulkan_discovered",
)
FALLBACK = (
    "undocked_or_power_unknown", "insufficient_or_unknown_memory", "runtime_eligibility_lost",
    "runtime_evidence_unavailable", "pinned_inventory_unverified", "request_failed",
    "cpu_allocation_observed", "accelerator_allocation_unverified", "post_request_eligibility_lost",
    "post_request_evidence_unavailable", "docked_admission_failed",
)
REJECTION = ("truncated_output", "internal_reference_output", "malformed_structured_output",
             "stream_text_before_prefill")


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
        "audio_pipeline": choice(voice.get("audio_pipeline"), ("silent", "coordinated", "concurrent", "sequential")),
        "pipeline": metrics(pipeline, PIPELINE),
        "response": metrics(voice, VOICE),
        "inference": metrics(model, MODEL),
        "requested_options": metrics(policy.get("effective_options") or options, OPTIONS),
        "done_reason": choice(model.get("done_reason"), ("stop", "length")),
        "transport_failure": choice(model.get("transport_failure"), ("timeout", "unavailable", "invalid_response", "cancelled")),
        "output_rejection": choice(model.get("output_rejection"), REJECTION),
        "fallback_reason": choice(policy.get("fallback_reason"), FALLBACK),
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


def export(path, root, snapshot, turns):
    version = snapshot.get("ollama_version")
    allocation = snapshot.get("allocation") or {}
    report = {
        "schema": 1,
        "application_version": installed_version(root),
        "application_checkpoint": application_checkpoint(root),
        "runtime": {
            **metrics(snapshot, RUNTIME),
            "version": version if isinstance(version, str) and re.fullmatch(r"\d+\.\d+\.\d+", version) else None,
            "backend": choice(snapshot.get("backend"), ("cpu", "vulkan", "rocm", "cuda", "metal")),
            "backend_evidence": choice(snapshot.get("backend_evidence"),
                                       ("resident model reports zero GPU bytes", "loaded runner weights and resident GPU allocation")),
            "placement": choice(allocation.get("placement"), ("cpu", "gpu", "hybrid", "not_loaded")),
            "kv_cache_type": choice(snapshot.get("kv_cache_type"), ("f16", "q8_0", "q4_0")),
            **metrics(allocation, ("model_bytes", "cpu_bytes", "gpu_bytes", "context_length")),
            "scope": "Export-time runner and placement sample. Unknown fields are unverified.",
        },
        "turns": list(turns),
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
