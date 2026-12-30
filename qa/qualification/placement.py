"""Read-only b13171 placement evidence review. No runner, device access or settings.

Input must come from a trusted, independently checked local observer. This
arithmetic consistency check cannot authenticate a report or authorize launch.
"""
import argparse
import json
from math import isfinite
from pathlib import Path
import re
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from mia_acceleration import BoundedLayerTrial as Limits, GIB, ally_managed_host, memory_headroom
from mia_installation import GGUF
from qa.architecture.layer_trial import matched_compute
from qa.foundation.report import distribution

# Independently downloaded upstream Vulkan ZIP. Includes the server and every DLL.
PAYLOAD = "a6f0410bb5459b16ec5544a666b55aee7d688214fcabd12fd82f0799717a784e"
CONFIG = dict(build="b13171", payload=PAYLOAD, gguf=GGUF, context=2048, threads=4,
              kv="f16", slots=1, mmap=True, watts=15)
IDENTITY = ("runner_pid", "engine_epoch", "generation", "adapter")
MATCH = ("prompt_sha256", "sampler_sha256", "budget", "cache_n")


def positive(x):
    return type(x) in (float, int) and 0 < x < 1e15 and isfinite(x)


def valid_stamp(snapshot, now):
    stamp = snapshot.get("sample_s")
    return positive(now) and positive(stamp) and 0 <= now - stamp <= 1


def plan(s, now):
    """Only test snapshot thresholds. Neither launches nor enables an engine."""
    ram = s.get("available_ram_bytes")
    total = s.get("os_visible_ram_bytes")
    power = s.get("external_power")
    battery = s.get("battery_percent")
    valid = (ally_managed_host(s) and s.get("sku")=="RC73YA" and type(power) is bool
             and type(total) is int and type(ram) is int and 0 < ram <= total <= 16*GIB
             and type(s.get("available_commit_bytes")) is int and valid_stamp(s, now))
    free = memory_headroom(s) if valid else None
    response = dict(cpu_fresh=free is not None and free >= 3.6*GIB,
                    cpu_resident=free is not None and free >= .8*GIB, layer_envelopes=[])
    if not valid or not response["cpu_fresh"]:
        return response
    if not power and (type(battery) is not int or not 35 <= battery <= 100):
        return response
    if (s.get("radeon_detected") is not True or s.get("vulkan_initialized") is not True
            or s.get("integrated") is not True or s.get("software") is not False
            or s.get("unique_adapter") is not True or not s.get("adapter")
            or s.get("adapter_budget_verified") is not True
            or type(s.get("adapter_free_bytes")) is not int
            or type(s.get("resident_models_count")) is not int or s["resident_models_count"]!=0):
        return response
    # Use only the existing resource envelopes, without forging Ollama runtime evidence.
    for n in reversed(Limits.COUNTS):
        policy = Limits(s, None, None, ceiling=n)
        if policy._fresh_count(s) == n:
            response["layer_envelopes"].append(n)
    return response


def summarize(arm):
    s, n, rows = arm["initial"], arm["layers"], arm["turns"]
    if type(n) is not int or n not in (0, *Limits.COUNTS) or not rows:
        raise ValueError("Missing samples or invalid request count")
    initial = plan(s, arm["load_s"])
    power = s.get("external_power")
    admitted = (n in initial["layer_envelopes"] if n else initial["cpu_fresh"])
    admitted &= (s.get("resident_models_count")==0 and type(s["resident_models_count"]) is int)
    identity = all(type(arm.get(k)) is type(v) and arm[k]==v for k,v in CONFIG.items())
    batch = 128 if 0 < n <= 4 else 512
    identity &= arm["batch"] == arm["ubatch"] and arm["batch"] in ((batch,) if n else (128,512))
    identity &= (arm.get("verified_owned") is True and arm.get("one_engine") is True
                 and arm.get("adapter")==s.get("adapter") and isinstance(arm.get("adapter"),str) and bool(arm["adapter"])
                 and all(type(arm.get(k)) is int and arm[k] > 0 for k in IDENTITY[:-1]))
    steady = placed = valid = reserve = True
    samples = []
    reserve_floor = (.8 if not n else 4 if n==37 else 3 if power else 3.5)*GIB
    last = arm["load_s"]
    for r in rows:
        before, end = r["started"], r["ended"]
        if not all(map(positive, (before,end,r["first_s"],r["decode_s"],r["tokens"]))):
            raise ValueError("Missing timings or token evidence")
        if before < last or not 0 < r["first_s"] <= end-before or r["decode_s"] > end-before:
            raise ValueError("Inconsistent intervals")
        last = end
        steady &= (all(r.get(k)==arm[k] and type(r.get(k)) is type(arm[k]) for k in IDENTITY)
                   and r.get("external_power") is power and type(r.get("resident_models_count")) is int
                   and r.get("resident_models_count")==1
                   and r.get("owned") is True and r.get("stable") is True)
        reserve &= (valid_stamp(r,end) and r["sample_s"]>=before and (memory_headroom(r) or 0)>=reserve_floor
                    and r["available_ram_bytes"] <= s["os_visible_ram_bytes"])
        if power is False:
            reserve &= type(r.get("battery_percent")) is int and 35<=r["battery_percent"]<=100
        valid &= (all(r.get(k) is True for k in ("quality_pass","completed","warm"))
                  and all(re.fullmatch("[0-9a-f]{64}",r[k]) for k in MATCH[:2])
                  and type(r["budget"]) is int and type(r["tokens"]) is int
                  and 0<r["tokens"]<=r["budget"]<2048 and type(r["cache_n"]) is int
                  and 0<=r["cache_n"]<=2048-r["budget"] and end-before<60)
        placed &= (r.get("placement_verified") is True and r.get("total_layers")==37
                   and type(r.get("offloaded_layers")) is int and r.get("offloaded_layers")==n
                   and r.get("backend")==("vulkan" if n else "cpu")
                   and type(r.get("gpu_bytes")) is int)
        if n:
            placed &= (0 < r["gpu_bytes"] <= Limits._adapter_cap(n)
                       and type(r["model_bytes"]) is int and r["gpu_bytes"]<=r["model_bytes"]<=Limits._cap(n))
            reserve &= (r.get("adapter_budget_verified") is True and type(r.get("adapter_free_bytes")) is int
                        and r["adapter_free_bytes"]>=GIB//4)
            sample = r.get("activity")
            if isinstance(sample, dict) and all(type(sample.get(k)) is type(r[k]) for k in (*IDENTITY, "turn_id")):
                samples.append(matched_compute(r))
            else:
                samples.append(None)
        else:
            placed &= r["gpu_bytes"]==0
    metrics = dict(first_s=distribution(r["first_s"] for r in rows),
                   tokens_s=distribution(r["tokens"]/r["decode_s"] for r in rows),
                   total_s=distribution(r["ended"]-r["started"] for r in rows))
    active = None if not n or None in samples else all(samples)
    metrics.update(minimum_available_ram_bytes=min(r["available_ram_bytes"] for r in rows),
                   minimum_available_commit_bytes=min(r["available_commit_bytes"] for r in rows))
    if active:
        metrics["compute_percent_samples"] = distribution(r["activity"]["percent"] for r in rows)
    return dict(requested=n, radeon_detected=s.get("radeon_detected"),
                vulkan_initialized=s.get("vulkan_initialized"), identity=identity,
                memory_admitted=admitted, reserves=reserve, stable=steady,
                offloaded=[r.get("offloaded_layers") for r in rows], placement=placed,
                compute_active=active, quality=valid, metrics=metrics,
                sufficient=bool(admitted and identity and reserve and steady and valid and placed
                                and (active or not n) and len(rows)>=5))


def review(record):
    fixture = not isinstance(record,dict) or record.get("synthetic") is not False
    out = dict(scope="synthetic" if fixture else "observer report, origin unverified",
               speed_benefit=None, promote=False, launch=False)
    try:
        c,t = record["control"],record["trial"]
        cpu,gpu = summarize(c),summarize(t)
        out.update(cpu=cpu,trial=gpu)
        a,b = c["turns"], t["turns"]
        paired = (cpu["requested"]==0 and gpu["requested"]>0 and len(a)==len(b)
                  and len({r["prompt_sha256"] for r in a})==len(a)
                  and all(len({r["turn_id"] for r in rows})==len(rows) for rows in (a,b))
                  and all(c[k]==t[k] for k in ("batch","ubatch"))
                  and all(isinstance(c[k],str) and c[k] and c[k]==t[k] for k in ("machine_id","adapter","driver"))
                  and c["engine_epoch"]!=t["engine_epoch"]
                  and c["initial"]["external_power"] is t["initial"]["external_power"]
                  and c["initial"]["os_visible_ram_bytes"]==t["initial"]["os_visible_ram_bytes"]
                  and (a[-1]["ended"]<=t["load_s"] or b[-1]["ended"]<=c["load_s"])
                  and all(x[k]==y[k] for x,y in zip(a,b) for k in MATCH))
        out.update(paired=paired, external_power=t["initial"]["external_power"])
        if paired and cpu["sufficient"] and gpu["sufficient"]:
            baseline,experiment = [x["metrics"]["total_s"] for x in (cpu,gpu)]
            out["speed_benefit"] = (experiment["median"]<baseline["median"]
                                    and experiment["p95"]<=baseline["p95"])
    except (AttributeError, KeyError, ValueError, TypeError, OverflowError, IndexError):
        out["error"]="Unusable or incomplete observer evidence"
    return out


if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("report",type=Path)
    args=cli.parse_args()
    print(json.dumps(review(json.loads(args.report.read_text(encoding="utf8"))),indent=2))
