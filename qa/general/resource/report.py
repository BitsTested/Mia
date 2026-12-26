"""Recompute transport, paired latency and resource statistics. No automatic semantic grade."""
import json
from pathlib import Path
import sys

from qa.foundation.report import distribution, lines
from qa.general.resource.study import SESSIONS

MIB = 1 << 20


def phase_deltas(phase):
    first, last = phase["start"], phase["end"]
    elapsed = last["t"] - first["t"]
    cpu = (last["cpu_us"] - first["cpu_us"]) / 1e6
    assert elapsed > 0 and cpu >= 0
    return dict(wall_s=elapsed, cpu_s=cpu, mean_busy_cpus=cpu / elapsed,
                throttle_s=(last["throttled_us"] - first["throttled_us"]) / 1e6)


def session(path, arm, block, pin):
    data = lines(path)
    headers = {r["stage"]: r for r in data if r["stage"] != "turn"}
    h, limits, meter = (headers[k] for k in ("setup", "limits", "meter"))
    assert (h["source"], h["arm"], h["block"]) == (pin, arm, block)
    assert h["config"]["owned"] and h["config"]["starts"] == 1
    assert h["config"]["options"] == dict(num_ctx=2048, num_thread=4, num_gpu=0, num_batch=512)
    assert limits["memory_max"] == 8 << 30 and not limits["swap_max"]
    assert not any(meter["events"][k] for k in ("max", "oom", "oom_kill"))
    checks = headers["admission"]["checks"]
    assert checks and not checks[0]["resident"] and all(c["accepted"] for c in checks)
    for c in checks:
        assert min(c["host_free"], c["group_free"]) >= (1.8 if c["resident"] else 4.6) * (1 << 30)
    rows = [r for r in data if r["stage"] == "turn"]
    for i, (r, fixture) in enumerate(zip(rows, SESSIONS[block], strict=True), 1):
        assert r["id"] == r["server_requests"] == i and r["server_starts"] == r["calls"] == 1
        assert r["server_owned"] and not r["failure"] and not r["rejected"]
        assert r["reference"] == r["submitted"] == fixture[1]
        assert r["done_reason"] == "stop" and r["answer"].strip() and r["mouth_cues"] > 0
        assert r["first_audible_s"] is r["first_visible_s"] is None
        assert [b["wav_sha256"] for b in r["rendered"]] == [b["wav_sha256"] for b in r["delivered"]]
        assert (r["review_ready_s"] <= r["confirmation_s"] <= r["first_generated_s"]
                <= r["complete_text_s"] <= r["first_ready_s"] <= r["waveform_ready_s"])
        p = r["phases"]
        assert p["asr"]["end"]["t"] <= p["inference"]["start"]["t"]
        assert p["inference"]["end"]["t"] <= p["speech"]["start"]["t"]
        for name, phase in p.items():
            r.update({name + "_" + k: v for k, v in phase_deltas(phase).items()})
    samples = meter["samples"]
    result = dict(host=h["cpu"], allowed_cpus=limits["cpus"], cpu_max=limits["cpu_max"],
                  asr_init_s=h["asr_init_s"], startup_s=h["config"]["startup_s"],
                  group_peak_mib=meter["end"]["peak"] / MIB, sample_count=len(samples),
                  sampled_pss_peak_mib=max(r["pss"] for r in samples) / MIB,
                  min_host_free_mib=min(r["host_free"] for r in samples) / MIB,
                  min_group_free_mib=min(r["group_free"] for r in samples) / MIB,
                  first_text_s=rows[0]["complete_text_s"], first_buffer_s=rows[0]["first_ready_s"])
    if arm == "walk":
        animation = headers["animation"]
        assert animation["frames"] > 0 and animation["trailing"]["walking_style"] == "approved"
        result.update(animation=animation)
    else:
        assert "animation" not in headers
    return h, rows, result


def inspect(root, pin):
    shared = None
    summaries, paired = {}, {}
    metrics = ("review_ready_s confirmation_to_text_s first_generated_s complete_text_s first_ready_s "
               "waveform_ready_s text_to_first_ready_s prompt_tokens decode_tokens").split()
    metrics.extend(f"{stage}_{metric}" for stage in ("asr", "inference", "speech")
                   for metric in ("wall_s", "cpu_s", "mean_busy_cpus", "throttle_s"))
    for arm in ("quiet", "walk"):
        sessions, rows = [], []
        for block in range(len(SESSIONS)):
            h, batch, stats = session(root / f"{block}-{arm}.jsonl", arm, block, pin)
            common = {field: h[field] for field in ("source", "application_sha256", "gguf_sha256",
                      "asr_sha256", "server_sha256", "cpu", "head", "job", "instrument_sha256",
                      "recognition_threads", "template", "dependencies")}
            if shared is None:
                shared = common
            assert common == shared
            sessions.append(stats)
            rows.extend(batch)
        paired[arm] = rows
        summaries[arm] = dict(sessions=sessions, turns=len(rows),
                              exact_drafts=sum(r["word_errors"] == 0 for r in rows),
                              errors=sum(r["word_errors"] for r in rows), words=sum(r["words"] for r in rows),
                              warm_text_s=distribution(r["complete_text_s"] for r in rows if r["id"] > 1),
                              warm_buffer_s=distribution(r["first_ready_s"] for r in rows if r["id"] > 1),
                              **{k: distribution(r[k] for r in rows) for k in metrics})
    pairs = list(zip(paired["quiet"], paired["walk"], strict=True))
    assert all(a[k] == b[k] for a, b in pairs
               for k in ("reference", "submitted", "recognition_mode", "pcm_sha256", "engine"))
    return dict(common=shared, **summaries,
                changed={k: [i for i, (a, b) in enumerate(pairs, 1) if a[k] != b[k]]
                         for k in ("suggestion", "answer", "language", "decode_tokens")},
                walk_minus_quiet={k: distribution(b[k] - a[k] for a, b in pairs) for k in metrics})


if __name__ == "__main__":
    print(json.dumps(inspect(Path(sys.argv[1]), sys.argv[2]), ensure_ascii=False, indent=2))
