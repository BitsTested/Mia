"""Replay identical confirmed and malformed speech requests in two real frozen applications."""
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

CONTROL = "4d8aaa94226628d249ae29a1da7a623b6a5fb76d"
CANDIDATE = "5e81243bf9a697a7c3e0e8f2573789fb031f4c99"
PINS = {
    "control": (CONTROL, "8da4e81e5edfd25758ad620236cc1891ece1e79f5d4b462651c588ed30e5b82f"),
    "candidate": (CANDIDATE, "86b77b54562c95f80077d34a88414ebb3cbf767845b8b9b10bbf775270a34caa"),
}


def run(root, arm, block):
    sys.path.insert(0,str(Path(__file__).resolve().parent))
    from study import pipeline
    source = root/arm
    expected, digest = PINS[arm]
    assert subprocess.check_output(["git","rev-parse","HEAD"], cwd=source, text=True).strip()==expected
    application = sha256()
    for path in sorted([*source.glob("mia_*.py"), source/"mia_desktop.pyw"]):
        application.update(path.name.encode()+b"\0"+sha256(path.read_bytes()).digest())
    assert application.hexdigest()==digest
    with TemporaryDirectory(dir=root) as tmp:
        os.environ.update(HOME=tmp, APP_CHECKPOINT=expected)
        os.chdir(source)
        sys.path[:0] = [str(source),str(source/"qa/1ef7")]
        # Only the scheduling experiment's "earlier" arm enables its patch.
        pipeline(root,source,block,arm)


def report(folder):
    sys.path.insert(0,str(Path(__file__).resolve().parents[3]))
    from qa.overnight.speech.study import SESSIONS
    from qa.foundation.report import distribution, lines
    checks = {}
    headers = []
    turns = {}
    for arm, pin in PINS.items():
        batch = []
        for block,session in enumerate(SESSIONS):
            h,*rows = lines(folder/f"{block}-{arm}.jsonl")
            assert (h["source"],h["application_sha256"]) == pin and (h["arm"],h["block"]) == (arm,block)
            assert [r["reference"] for r in rows] == [text for _,text,_ in session]
            headers.append(h)
            for index,r in enumerate(rows,1):
                assert r["id"]==index and r["server_requests"]==index
                assert r["server_owned"] and r["server_starts"]==1 and r["calls"]==1
                assert not r["failure"] and not r["rejected"] and r["answer"].strip() and r["mouth_cues"]
                assert [x["wav_sha256"] for x in r["rendered"]] == [x["wav_sha256"] for x in r["delivered"]]
                assert r["first_audible_s"] is None and r["first_visible_s"] is None
                assert 0 <= r["review_ready_s"] <= r["confirmation_s"] <= r["first_generated_s"] <= r["complete_text_s"]
                assert r["complete_text_s"] <= r["first_ready_s"] <= r["waveform_ready_s"]
            batch.extend(rows)
        turns[arm] = batch
        metrics = ("review_ready_s confirmation_s dispatch_s first_generated_s first_sentence_s "
                   "complete_text_s confirmation_to_text_s first_ready_s confirmation_to_first_ready_s "
                   "waveform_ready_s text_to_first_ready_s text_to_full_ready_s worker_peak_rss_kib "
                   "server_peak_rss_kib driver_maxrss_kib prompt_tokens decode_tokens")
        checks[arm] = dict(exact_asr=sum(r["word_errors"]==0 for r in batch),
                           over_60=sum(r["complete_text_s"]>=60 for r in batch),
                           **{k:distribution(r.get(k) for r in batch) for k in metrics.split()})
    for field in ("cpu","gguf_sha256","asr_sha256","server_sha256","instrument_sha256","dependencies",
                  "recognition_threads","job"):
        assert all(h[field]==headers[0][field] for h in headers)
    for field in ("options","engine","model","kv","slots","repack","mmap","gpu_layers_requested"):
        assert all(h["config"][field]==headers[0]["config"][field] for h in headers)
    pairs = list(zip(turns["control"],turns["candidate"]))
    for a,b in pairs:
        assert all(a[k]==b[k] for k in ("reference","submitted","pcm_sha256","engine","recognition_mode"))
    checks["different_turns"] = {k:[i for i,(a,b) in enumerate(pairs,1) if a[k]!=b[k]]
                                 for k in ("suggestion","answer","language","prompt_tokens")}
    print(json.dumps(checks,sort_keys=True,allow_nan=False))


if __name__=="__main__":
    mode,path,*args = sys.argv[1:]
    if mode=="report":
        report(Path(path))
    elif mode=="run":
        run(Path(path).resolve(),args[0],int(args[1]))
    else:
        raise ValueError(mode)
