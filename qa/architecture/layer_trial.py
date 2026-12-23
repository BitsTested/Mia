"""Research only. Review matched warm turns, never select a production default.

A controlled observer must identify an owned runner, join its engine epoch,
runner generation, time window and adapter to the activity sample, and exclude
idle, display and copy engine activity. Absent or ambiguous evidence stays
unknown. This file creates a separate synthetic boundary report when run.
"""
import argparse
import json
from math import ceil, isfinite
from pathlib import Path
from statistics import median
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from mia_acceleration import BoundedLayerTrial, CPU_FALLBACK, GIB, Z2_A
from mia_runtime_probe import PINNED_TAG, PINNED_DIGEST


def positive(x):
    return type(x) in (int, float) and isfinite(x) and x > 0


def matched_compute(row):
    sample = row.get("activity")
    if not isinstance(sample, dict) or sample.get("engine") != "compute":
        return None
    fields = ("adapter", "runner_pid", "engine_epoch", "generation", "turn_id")
    if any(not row.get(k) or sample.get(k) != row[k] for k in fields):
        return None
    at, start, end = sample.get("time"), row.get("started"), row.get("ended")
    percent = sample.get("percent")
    if (not all(positive(t) for t in (at, start, end)) or not start < at < end
            or type(percent) not in (float, int) or not 0 <= percent <= 100):
        return None
    return percent > 0


def compare(control, trial, *, synthetic=False):
    """Assessment only. Never mutate a profile or switch a live engine."""
    match = ("hardware", "model", "runtime", "external_power", "raw_sha256",
             "temperature", "seed", "budget", "context", "threads", "batch")
    paired = (bool(control) and len(control) == len(trial)
              and len({r.get("raw_sha256") for r in control}) == len(control)
              and all(
                  c.get(k) is not None and c[k] == t.get(k)
                  for c, t in zip(control, trial) for k in match))
    placed = bool(trial) and all(
        r.get("placement_verified") is True and r.get("backend") == "vulkan"
        and type(r.get("layers")) is int and r["layers"] in BoundedLayerTrial.COUNTS
        and r.get("offloaded_layers") == r["layers"] and positive(r.get("gpu_bytes"))
        and r.get("owned") is True and r.get("integrated_radeon") is True
        and r.get("software") is False and r.get("model") == PINNED_DIGEST
        and r.get("hardware") == "RC73YA" and r.get("runtime") == "0.15.6"
        and r.get("total_layers") == 37 and r.get("threads") == 4 and r.get("context") == 2048
        and r.get("batch") == (128 if r["layers"] <= 4 else 512)
        and (r.get("external_power") is True or (r["layers"] < 37 and r.get("external_power") is False))
        for r in trial)
    compute = [matched_compute(r) for r in trial]
    active = None if not placed or None in compute else all(compute)
    steady = paired and all(
        len({r.get(key) for r in arm}) == 1 and arm[0].get(key) is not None
        for arm in (trial, control) for key in (
            "generation", "engine_epoch", "runner_pid", "layers", "external_power", "batch", "context", "threads"))
    steady = (steady and len({r.get("adapter") for r in trial}) == 1
              and all(type(r.get(k)) is int and r[k] > 0 for k in ("runner_pid", "generation", "engine_epoch")
                      for r in trial + control))
    quality = bool(control and trial) and all(r.get("quality_pass") is True and r.get("completed") is True and r.get("warm") is True
                  and positive(r.get("seconds")) and r.get("reserve_ok") is True for r in trial + control)
    eligible = (placed and active and steady and quality and len(control) >= 5
                and all(r.get("backend") == "cpu" and r.get("layers") == 0 and r.get("gpu_bytes") == 0
                        and r.get("owned") is True and r.get("offloaded_layers") == 0 for r in control))
    speed = None
    if eligible:
        cpu, gpu = [sorted(r["seconds"] for r in arm) for arm in (control, trial)]
        i = ceil(.95*len(cpu))-1
        speed = dict(cpu_median=median(cpu), trial_median=median(gpu), cpu_p95=cpu[i], trial_p95=gpu[i],
                     lower_median_without_worse_tail=median(gpu)<median(cpu) and gpu[i]<=cpu[i])
    return dict(scope="synthetic" if synthetic else "reported samples", paired=paired, placement=placed,
                compute_during_window=active, stable=steady, complete_quality=quality,
                paired_timing=speed, promotion=False)


def fixture():
    return dict(ollama_version="0.15.6", runtime_trial=True, runtime_verified_owned=True,
                requested_vulkan=True, owned_launch_vulkan_setting="1", engine_epoch=1,
                external_power=True, battery_percent=66, available_ram_bytes=8*GIB,
                os_visible_ram_bytes=10413916160, available_commit_bytes=9*GIB,
                devices_before_filtering=1, radeon_vulkan_discovered=True,
                integrated_radeon_vulkan=True, resident_models_count=0, engine_cpu_slots=8,
                allocation={"placement": "not_loaded"}, adapter_sample_monotonic=10,
                adapter_budget_verified=True, adapter_free_bytes=5*GIB)


HOST = dict(device=Z2_A, operating_system="Windows", logical_cpus=8)
INVENTORY = {"models": [dict(name=PINNED_TAG, digest=PINNED_DIGEST)]}
SHORT = {"messages": [{"role":"user", "content":"This is a test."}], "options":{"num_predict":256}}


def synthetic_grid():
    for ac in (False, True):
        for ram in (4047654912, 45*GIB//8, 23*GIB//4, 53*GIB//8, 27*GIB//4, 8*GIB):
            for adapter in (None, 512, 768, 1024, 1536, 1792, 2048, 4608):
                report = fixture() | dict(external_power=ac, available_ram_bytes=ram,
                                          adapter_free_bytes=None if adapter is None else adapter*1024**2)
                policy = BoundedLayerTrial(HOST, lambda:(report, INVENTORY), lambda _:None,
                                           ceiling=37, clock=lambda:10)
                options = policy.before_payload(CPU_FALLBACK, SHORT)
                yield dict(ac=ac, free_ram=ram, free_adapter_mib=adapter,
                           requested=options, reason=policy.last["fallback_reason"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--review", type=Path, help="Previously validated paired warm evidence JSON")
    args = parser.parse_args()
    if args.review:
        report = json.loads(args.review.read_text(encoding="utf8"))
        result = compare(report["control"], report["trial"], synthetic=report.get("synthetic") is not False)
    else:
        result = dict(scope="Synthetic planning only. No inference, placement, activity or timing.",
                      rows=list(synthetic_grid()))
    print(json.dumps(result, indent=2))
