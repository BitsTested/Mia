"""From the repository root, run this script with PYTHONPATH=. to summarize hosted experiments."""
from pathlib import Path
import json
from qa.foundation.report import distribution as dist, lines
root=Path(__file__).resolve().parent
out={}
for rev in ("first","local","exact"):
    f=root.parent/rev/"integrated.jsonl"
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
(root/"stages.json").write_text(json.dumps(out,indent=2)+"\n")
