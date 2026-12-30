"""Opt-in, offline handheld quality/latency comparison; no personal data or tuning writes."""
import argparse
import json
import os
import platform
from pathlib import Path
from statistics import median
from evaluate_model import evaluate, local_runtime_json
from mia_mind import DEFAULT_MODEL

PROFILES={
    "baseline":(8192,None),
    "compact-auto":(4096,None),
    "compact-2":(4096,2),
    "compact-4":(4096,4),
    "compact-8":(4096,8),
    "full-2":(8192,2),
    "full-4":(8192,4),
    "full-8":(8192,8),
}

def summarize(report):
    rows=report["results"]
    counts={s:sum(r["status"]==s for r in rows) for s in ("pass","fail","error","review")}
    def med(key, subsequent=False):
        # First turn may include a model load. Report it separately.
        values=[r["metrics"][key] for r in (rows[1:] if subsequent else rows)
                if type(r["metrics"].get(key)) in (int,float)]
        return round(median(values),3) if values else None
    def median_ms(key, subsequent=False):
        nanoseconds = med(key, subsequent)
        return round(nanoseconds / 1e6, 3) if nanoseconds is not None else None
    def prefix_prompt_ms(repeated):
        values=[r["metrics"]["prompt_eval_duration"]/1e6 for r in rows
                if r["metrics"].get("same_static_prefix_as_previous_answer") is repeated
                and type(r["metrics"].get("prompt_eval_duration")) in (int,float)]
        return round(median(values),3) if values else None
    first=rows[0]["metrics"] if rows else {}
    placements=[r.get("hardware_after",{}).get("allocation",{}).get("placement","unknown") for r in rows]
    ram=[r.get("hardware_after",{}).get("available_ram_bytes") for r in rows]
    return {"counts":counts,
            "observed_placements":{p:placements.count(p) for p in sorted(set(placements))},
            "minimum_sampled_available_ram_bytes":min((v for v in ram if type(v) is int),default=None),
            "first_turn_seconds":first.get("wall_seconds"),
            "first_turn_http_first_text_seconds":first.get("http_first_text_seconds"),
            "subsequent_turn_median_seconds":med("wall_seconds",True),
            "subsequent_turn_median_engine_gate_wait_seconds":med("engine_gate_wait_seconds",True),
            "subsequent_turn_median_http_first_text_seconds":med("http_first_text_seconds",True),
            "subsequent_turn_median_prompt_ms":median_ms("prompt_eval_duration",True),
            "subsequent_turn_median_decode_ms":median_ms("eval_duration",True),
            "prompt_tokens_per_second_median":med("prompt_eval_tokens_per_second",True),
            "decode_tokens_per_second_median":med("eval_tokens_per_second",True),
            "length_limited":sum(r["metrics"].get("done_reason")=="length" for r in rows),
            "request_bytes_median":med("request_bytes"),
            "prompt_token_count_median":med("prompt_eval_count"),
            "same_static_prefix_opportunities":sum(r["metrics"].get("same_static_prefix_as_previous_answer") is True for r in rows),
            "same_prefix_median_prompt_ms":prefix_prompt_ms(True),
            "changed_prefix_median_prompt_ms":prefix_prompt_ms(False),
            "first_turn_model_load_ms":round(first["load_duration"] / 1e6, 3) if "load_duration" in first else None,
            "model_load_ms_median":median_ms("load_duration")}


def observed_runtime(model):
    """Get allocation from Ollama, independent of the requested GPU options."""
    try:
        version = local_runtime_json("/api/version").get("version")
        resident = local_runtime_json("/api/ps").get("models", [])
    except (OSError, ValueError):
        return {"ollama_version": None, "resident_model": None}
    active = next((item for item in resident if model in (item.get("name"), item.get("model"))), None)
    allocation = None if active is None else {
        field: active.get(field) for field in ("size", "size_vram", "context_length")
    }
    return {"ollama_version": version, "resident_model": allocation}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--profile",choices=PROFILES,default="baseline")
    p.add_argument("--target",choices=("ally-z2a","steam-deck","other"),default="other",help="Declared hardware target, not hardware detection")
    p.add_argument("--prompt",choices=("full","compact","lean"),default="compact")
    p.add_argument("--layout",choices=("native","legacy"),help="Message layout; omit to use the runtime default")
    p.add_argument("--stream-timings",action="store_true",help="Measure HTTP time to first non-blank response text")
    p.add_argument("--cold-turns",action="store_true",help="Unload the model after every turn; use an isolated benchmark server")
    p.add_argument("--gpu-layers",type=int,default=None,help="0 for CPU only; positive count requests GPU layer offload; omit for automatic")
    p.add_argument("--model",default=DEFAULT_MODEL,help="Already installed local model; never downloaded")
    p.add_argument("--power-mode",default="not recorded",help="User-observed power mode, e.g. 15W")
    p.add_argument("--output",type=Path,required=True,help="New local JSON report")
    args=p.parse_args()
    if args.output.exists():
        p.error("Choose a new output filename; preserve previous measurements.")
    if args.gpu_layers is not None and not 0<=args.gpu_layers<=256:
        p.error("GPU layers must be between 0 and 256.")
    ctx,threads=PROFILES[args.profile]
    report=evaluate(args.model,context_size=ctx,cpu_threads=threads,compact_prompt=args.prompt!="full",
                    gpu_layers=args.gpu_layers,native_chat=None if args.layout is None else args.layout=="native",
                    stream_timings=args.stream_timings,cold_turns=args.cold_turns, measure_allocation=True, lean_prompt=args.prompt=="lean")
    report.update(profile=args.profile,target=args.target,power_mode=args.power_mode,requested_gpu_layers=args.gpu_layers,
                  platform=platform.system(),machine=platform.machine(),logical_cpus=os.cpu_count(),
                  observed_runtime=observed_runtime(args.model),
                  summary=summarize(report),
                  caveat="First turn is not guaranteed cold; use consistent server and power state. "
                         "Subsequent turns may include reloads. Ollama counts can include cached prompt tokens; same-prefix opportunities are not verified cache hits, and groups may differ in prompt size. "
                         "HTTP first text is measured with streaming and excludes application display and speech. Synthetic prompts only. "
                         "Allocation does not measure GPU utilization or verify Vulkan. No configuration selected automatically; manual quality review required.")
    with args.output.open("x",encoding="utf-8") as out:
        json.dump(report,out,ensure_ascii=False,indent=2)
    print(json.dumps(report["summary"],indent=2))
    return int(bool(report["summary"]["counts"]["fail"] or report["summary"]["counts"]["error"]))

if __name__=="__main__":
    raise SystemExit(main())
