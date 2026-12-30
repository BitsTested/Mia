"""From the repository root, run this script with PYTHONPATH=. to summarize hosted experiments."""
from pathlib import Path
import json
from qa.foundation.report import distribution as dist, lines
root=Path(__file__).resolve().parent
out={}
for rev in ("E1","E2","E4"):
    f=root.parent/"speech"/(rev+".jsonl")
    if not f.exists():
        continue
    header,*rows=lines(f)
    assert len(rows)==6 and all(r["calls"]==1 for r in rows)
    stats=out[rev]=dict(application=header["application_sha256"],revision=header["checkpoint"],
        errors=[r["id"] for r in rows if r["failure"]],words=sum(r["words"] for r in rows),
        asr_errors=sum(r["word_errors"] for r in rows),exact=sum(r["word_errors"]==0 for r in rows),
        server_starts=max(r["server_starts"] for r in rows))
    for key in ("review_ready_s","confirmation_s","dispatch_s","first_generated_s","first_sentence_s",
                "complete_text_s","confirmation_to_text_s","model_first_text_s","synthesis_ms",
                "text_to_first_ready_s","first_ready_s","confirmation_to_first_ready_s","waveform_ready_s",
                "first_audible_s","playback_complete_s","server_peak_rss_kib","worker_peak_rss_kib",
                "driver_maxrss_kib","prompt_tokens","decode_tokens"):
        stats[key]=dist(r.get(key) for r in rows)
cpu=lines(root/"cpu.jsonl")
for key in sorted({(r["threads"],r["context"],r["batch"]) for r in cpu}):
    rows=[r for r in cpu if (r["threads"],r["context"],r["batch"])==key]
    out[str(key)]=dict(ready_s=rows[0]["startup_s"],first_request_s=rows[0]["elapsed_s"],
        warm_s=dist(r["elapsed_s"] for r in rows[1:]),
        warm_first_token_s=dist(r["metrics"]["http_first_text_seconds"] for r in rows[1:]),
        peak_mib=max(r["memory_kib"]["VmHWM"] for r in rows)/1024)
(root/"stages.json").write_text(json.dumps(out,indent=2)+"\n")
from collections import defaultdict
asr={}
fixtures={}
for tag in ("base","small"):
    rows=lines(root.parent/"speech"/f"pair-{tag}.jsonl")
    assert len(rows)==24
    samples=defaultdict(list)
    for r in rows:
        assert fixtures.setdefault(r["id"],r["pcm_sha256"])==r["pcm_sha256"]
        k=r["group"]
        if k in ["noise_only","silence"]:
            k="silence_or_noise_only"
        elif k not in ["mixed","noise","clipped"]:
            k="clean_"+r["source"]
        samples[k].append(r)
    samples["first_six"]=rows[:6]
    samples["all_speech"]=rows[:-2]
    groups={}
    for k,items in samples.items():
        errors=sum(x["errors"] for x in items)
        words=sum(x["words"] for x in items)
        groups[k]=dict(n=len(items),errors=errors,words=words,wer=round(errors/words,5) if words else None,
                       exact=sum(x["errors"]==0 for x in items),no_draft=sum(not x["suggestion"] for x in items),
                       seconds=dist(r["seconds"] for r in items))
    asr[tag]=dict(peak_kib=max(r["peak_kib"] for r in rows),load_s=rows[0]["load_s"],groups=groups)
(root/"recognition.json").write_text(json.dumps(asr,indent=2)+"\n")
