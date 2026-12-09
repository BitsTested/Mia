"""Opt-in, read-only baseline capture. Never starts or changes inference.

A bounded caller wait is not a socket deadline. A late probe remains single-flight
and is discarded. Allocation is a server report, not proof of utilization,
continuous residency, or the backend that ran a previous turn.
"""
import os
import re
from datetime import datetime, timezone
from http.client import HTTPException
from threading import Event, Lock, Thread
from time import perf_counter

PINNED_TAG = "qwen3:4b-instruct-2507-q4_K_M"
PINNED_DIGEST = "0edcdef34593eac1aa2be9c7d06c432dcf81945adca5eca2f27662c18f168ba0"
SCHEMA = "mia-runtime-baseline-v2"
READ_ERRORS = (OSError, HTTPException, ValueError, TypeError, KeyError, AttributeError)


def _int(value, lo=0, hi=2**63-1):
    return value if type(value) is int and lo <= value <= hi else None


def _digest(value):
    if not isinstance(value, str):
        return None
    value = value.removeprefix("sha256:").lower()
    return value if re.fullmatch(r"[0-9a-f]{64}", value) else None


def _digest_status(value):
    return "unknown" if value is None else "match" if value == PINNED_DIGEST else "mismatch"


def _version(value):
    # Only the numeric version core is exported; arbitrary suffix text is omitted.
    match = re.fullmatch(r"([0-9]{1,4}\.[0-9]{1,4}\.[0-9]{1,4})(?:[-+][a-zA-Z0-9.-]{1,32})?", value) if isinstance(value, str) else None
    return match[1] if match else None


def _rows(payload, model):
    """Reject malformed inventory and ambiguous matching rows."""
    rows = payload.get("models") if isinstance(payload, dict) else None
    if not isinstance(rows, list) or any(not isinstance(row, dict) for row in rows):
        return "unknown", None, None
    if any(not any(isinstance(row.get(k), str) and row[k].strip() for k in ("name", "model")) for row in rows):
        return "unknown", None, None
    matches = [row for row in rows if model in (row.get("name"), row.get("model"))]
    if len(matches) > 1:
        return "ambiguous", None, len(rows)
    if not matches:
        return "absent", None, len(rows)
    row = matches[0]
    if any(key in row and row[key] != model for key in ("name", "model")):
        return "ambiguous", None, len(rows)
    return "present", row, len(rows)


def _expiry(value):
    if isinstance(value, str) and len(value) <= 64:
        try:
            dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
            if dt.tzinfo is not None:
                return dt.isoformat()
        except (ValueError, OverflowError):
            pass
    return None


def _resident(payload, model):
    state, row, count = _rows(payload, model)
    result = {"state": state, "resident_count": count}
    if row is None:
        return result
    size, gpu = _int(row.get("size"), 1), _int(row.get("size_vram"))
    if size is None or gpu is None or gpu > size:
        size = gpu = None
    return {**result, "digest": _digest(row.get("digest")),
            "model_bytes": size, "gpu_bytes": gpu,
            "cpu_bytes": size-gpu if size is not None else None,
            "placement": ("unknown" if size is None else
                          "cpu" if gpu == 0 else "gpu" if gpu == size else "hybrid"),
            "context_length": _int(row.get("context_length"), 1),
            "expires_at": _expiry(row.get("expires_at"))}


def _ownership(runtime):
    """Existing listener evidence, not OS-level port/PID attestation."""
    child, evidence = runtime.owned, runtime.evidence
    if not runtime.verified_owned():
        state = "child_alive_unverified" if child is not None and child.poll() is None else "not_mia_owned"
        return state, child, evidence, None
    return "owned_listener_observed", child, evidence, evidence.active_generation()


def _resident_validity(sample):
    state = sample["state"]
    if state == "absent":
        return "valid_absence"
    if state != "present":
        return "ambiguous" if state == "ambiguous" else "invalid"
    if sample.get("digest") is None or sample.get("placement") == "unknown":
        return "invalid"
    return "valid" if sample["digest"] == PINNED_DIGEST else "digest_mismatch"


def _installed_validity(state, digest):
    if state == "absent":
        return "valid_absence"
    if state != "present":
        return "ambiguous" if state == "ambiguous" else "invalid"
    if digest is None:
        return "invalid"
    return "valid" if digest == PINNED_DIGEST else "digest_mismatch"


def collect(runtime, model, options, read, host_status):
    """One bounded-size, read-only observation; no prompt, profile or raw log data."""
    started = perf_counter()
    if model != PINNED_TAG:
        return {"schema": SCHEMA, "status": "unsupported_model", "tuning_allowed": False}
    before_owner = _ownership(runtime)
    endpoints = {}
    def get(endpoint, label):
        try:
            value = read(endpoint)
            endpoints[label] = "received"
            return value if isinstance(value, dict) else {}
        except READ_ERRORS:
            endpoints[label] = "unavailable"
            return {}
    version = _version(get("version", "version").get("version"))
    first = _resident(get("ps", "resident_before"), model)
    tags_state, tag, _ = _rows(get("tags", "installed"), model)
    installed = _digest(tag.get("digest")) if tag is not None else None
    try:
        host = host_status()
        if not isinstance(host, dict):
            host = {}
    except READ_ERRORS:
        host = {}
    second = _resident(get("ps", "resident_after"), model)
    last_owner = _ownership(runtime)
    same_owner = (before_owner[0] == last_owner[0] and before_owner[1] is last_owner[1]
                  and before_owner[2] is last_owner[2] and before_owner[3] == last_owner[3])
    matching_residency = (first == second and first["state"] == "present"
                          and first.get("digest") is not None
                          and first.get("placement") in ("cpu", "gpu", "hybrid"))
    digest_ok = installed == PINNED_DIGEST and first.get("digest") == PINNED_DIGEST
    validity = {"version": "valid" if version is not None else "invalid",
                "resident_before": _resident_validity(first),
                "installed": _installed_validity(tags_state, installed),
                "resident_after": _resident_validity(second)}
    for label in validity:
        if endpoints[label] != "received":
            validity[label] = "unavailable"
    backend, basis = "unknown", None
    # A matching /ps snapshot proves reported allocation, not a runner identity.
    # Existing EngineEvidence captures the latest runner, without model binding.
    # Never attach those model-specific fields to this report.
    if matching_residency and digest_ok and same_owner and second["placement"] == "cpu":
        backend, basis = "cpu_allocation_reported", "zero_gpu_bytes_in_both_samples"
    discovery = None
    if same_owner and last_owner[0] == "owned_listener_observed":
        evidence = last_owner[2]
        observed = evidence.server_discovery()
        final_owner = _ownership(runtime)
        if (final_owner[0] == last_owner[0] and final_owner[1] is last_owner[1]
                and final_owner[2] is evidence and final_owner[3] == last_owner[3]):
            discovery = {"backends": sorted(set(observed.get("backends", ())) &
                          {"cpu", "vulkan", "rocm", "cuda", "metal"}),
                         "radeon_vulkan_discovered": observed.get("radeon_vulkan_discovered") is True}
        else:
            same_owner = False
            backend, basis = "unknown", None
    valid_states = {"valid", "valid_absence"}
    consistent = (first == second and same_owner
                  and not (tags_state == "absent" and second["state"] == "present"))
    status = "observed" if consistent and all(v in valid_states for v in validity.values()) else "partial"
    requested = {key: _int(options.get(key), 0, 8192) for key in
                 ("num_ctx", "num_thread", "num_gpu", "num_batch")}
    launch = runtime.launched_vulkan if same_owner and last_owner[0] == "owned_listener_observed" else None
    requested_vulkan = (launch.strip().lower() in ("1", "true")
                        if isinstance(launch, str) and launch.strip().lower() in ("0", "1", "true", "false")
                        else None)
    power = host.get("external_power")
    return {"schema": SCHEMA,
            "status": status,
            "captured_utc": datetime.now(timezone.utc).isoformat(),
            "elapsed_ms": round((perf_counter()-started)*1000, 3),
            "endpoint_status": endpoints, "endpoint_validity": validity, "ollama_version": version,
            "model_tag": PINNED_TAG, "installed_state": tags_state,
            "installed_digest_status": _digest_status(installed),
            "resident_before": first, "resident_after": second,
            "resident_digest_status": _digest_status(second.get("digest")),
            "matching_residency_samples": matching_residency,
            "ownership": last_owner[0] if same_owner else "changed_during_capture",
            "server_latest_runner_generation": last_owner[3] if same_owner else None,
            "model_runner_binding": "unverified",
            "requested_runner_options": requested,
            "owned_launch_vulkan_requested": requested_vulkan,
            "backend_observation": backend, "backend_basis": basis,
            "runner_log_fields": {}, "server_discovery": discovery,
            "logical_cpus": _int(os.cpu_count(), 1, 65536),
            "os_visible_ram_bytes": _int(host.get("ram_bytes")),
            "available_ram_bytes": _int(host.get("available_ram_bytes")),
            "external_power": power if type(power) is bool else None,
            "battery_percent": _int(host.get("battery_percent"), 0, 100),
            "cpu_utilization_percent": None, "gpu_utilization_percent": None,
            "tuning_allowed": False,
            "limits": "Two snapshots are not continuous residency or per-turn backend proof. "
                      "Current logs do not bind a runner to the pinned model; discovery is server-level only. "
                      "GPU allocation is not utilization. "
                      "No inference or configuration changes; collect /timings and OS process/GPU samples separately."}


class RuntimeBaselineProbe:
    """Single flight, bounded UI wait. Late results never replace a newer report."""
    def __init__(self):
        self._gate = Lock()

    def capture(self, runtime, model, options, read, host_status, *, wait_seconds=2.5):
        options = dict(options)
        if not self._gate.acquire(blocking=False):
            return {"schema": SCHEMA, "status": "busy", "tuning_allowed": False}
        done = Event()
        result = {}
        def run():
            try:
                result.update(collect(runtime, model, options, read, host_status))
            except READ_ERRORS:
                result.update(schema=SCHEMA, status="unavailable", tuning_allowed=False)
            finally:
                self._gate.release()
                done.set()
        try:
            Thread(target=run, daemon=True, name="mia-readonly-runtime-baseline").start()
        except RuntimeError:
            self._gate.release()
            return {"schema": SCHEMA, "status": "unavailable", "tuning_allowed": False}
        if not done.wait(wait_seconds):
            return {"schema": SCHEMA, "status": "timeout", "tuning_allowed": False}
        return result or {"schema": SCHEMA, "status": "unavailable", "tuning_allowed": False}
