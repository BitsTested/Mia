"""Recalculate timing, quality and critical differences without access to audio."""
from collections import defaultdict
from hashlib import sha256
import json
import math
from pathlib import Path
from statistics import median


folder=Path(__file__).resolve().parent


def rows(name):
    meta,*raw=map(json.loads,(folder/(name+".jsonl")).read_text().splitlines())
    return meta,raw


def stats(xs):
    xs=sorted(xs)
    return dict(n=len(xs), median=round(median(xs),4), p95=round(xs[math.ceil(.95*len(xs))-1],4), maximum=round(xs[-1],4))


def asr_stats(samples):
    words=sum(r["words"] for r in samples)
    errors=sum(r["errors"] for r in samples)
    return dict(words=words,errors=errors,wer=round(errors/words,5) if words else None,
                exact=sum(r["errors"]==0 and r["words"]>0 for r in samples),
                seconds=stats(r["seconds"] for r in samples),
                no_draft=sum(not r["suggestion"] for r in samples),
                retries=sum(bool(r.get("retry")) for r in samples),
                modified=sum(r["suggestion"]!=r.get("original","") for r in samples))


header,raw=rows("recognition")
thread_meta,threads=rows("threads")
assert len(raw)==60 and len(threads)==30 and thread_meta["model"]==header["model"]
assert thread_meta["control_sha256"]==sha256((folder/"recognition.jsonl").read_bytes()).hexdigest()
assert header["code"]["recognition_probe.py"]==sha256((folder/"recognition_probe.py").read_bytes()).hexdigest()
assert thread_meta["script_sha256"]==sha256((folder/"thread_probe.py").read_bytes()).hexdigest()
lookup={(r["id"],r["mode"]):r for r in raw}
groups=defaultdict(list)
base=[]
changed=[]
assert len(lookup)==60
for r in raw:
    assert lookup[(r["id"],"auto")]["pcm_sha256"]==r["pcm_sha256"]
    groups[r["group"]+"_"+r["mode"]].append(r)
for r in threads:
    ref=lookup[(r["id"],r["mode"])]
    assert ref["pcm_sha256"]==r["pcm_sha256"]
    r.update(words=ref["words"])
    if ref["suggestion"]!=r["suggestion"]:
        changed.append(r["id"])
    if r["words"]:
        base.append(ref)
assert len(base)==28
ab={"one":asr_stats(base),"automatic":asr_stats([r for r in threads if r["words"]]),
    "changed_ids":changed,"one_peak_kib":max(r["driver_peak_kib"] for r in raw),
    "automatic_peak_kib":max(r["driver_peak_kib"] for r in threads),
    "one_init_s":header["load_s"],"automatic_init_s":thread_meta["load_s"],
    "automatic_threads":thread_meta["cpu_threads"]}
tts_meta,tts=rows("voice")
assert tts_meta["source"]["voice_probe.py"]==sha256((folder/"voice_probe.py").read_bytes()).hexdigest()
assert tts_meta["input_sha256"]==sha256((folder.parents[1]/"096-foundation/speech/E4.jsonl").read_bytes()).hexdigest()
assert len(tts)==14
by_width={}
for width in (2,1):
    arm=[r for r in tts if r["threads"]==width]
    assert [r["id"] for r in arm]==[1,2,3,4,5,1,6]
    assert [r["voice_cold"] for r in arm]==[True,False,False,False,False,False,True]
    distinct=arm[:5]+arm[-1:]
    warm=arm[1:5]
    by_width[width]=dict(first_ready_s=stats(r["first_ready_s"] for r in distinct),
        waveform_ready_s=stats(r["waveform_ready_s"] for r in distinct),
        warm_dora_first_s=stats(r["first_ready_s"] for r in warm),
        warm_dora_full_s=stats(r["waveform_ready_s"] for r in warm),
        cold_greeting_s=arm[0]["first_ready_s"],resident_greeting_s=arm[5]["first_ready_s"],
        claude_s=arm[6]["first_ready_s"],peak_worker_kib=max(r["worker_peak_rss_kib"] for r in arm),
        split_tail_slack=[dict(id=r["id"],speed=speed,
                            seconds=round(r["delivered"][0]["duration_s"]/speed-
                                (r["delivered"][1]["ready_s"]-r["delivered"][0]["ready_s"]),4))
                     for r in arm if len(r["delivered"])>1 for speed in (1,1.5,2)])
result=dict(groups={k:asr_stats(v) for k,v in groups.items()},asr_cpu=ab,voice_cpu=by_width)
(folder/"summary.json").write_text(json.dumps(result,indent=2)+"\n")
