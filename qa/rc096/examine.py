"""Synthetic bilingual sessions through the actual desktop backend. One attempt, no retries."""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import perf_counter
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT))
from mia_desktop_session import DesktopSession
from mia_rc_native import NativeModel, _Frames
from qa.architecture.backend_pair import verify, GGUF


def query(session,case):
    model = session.model
    if case.get("save"):
        session.respond("/remember "+case["save"],lambda *_: None)
        assert case["save"] in session.respond("/memory",lambda *_: None)["text"]
    pieces=[]
    read = _Frames.readline
    def tap(reader,size):
        frame = read(reader,size)
        if frame:
            pieces.append(json.loads(frame)["message"]["content"])
        return frame
    before=model.answer_calls
    started=perf_counter()
    with patch.object(_Frames,"readline",tap):
        reply=session.respond(case["question"],lambda *_: None)
    duration=perf_counter()-started
    calls=model.answer_calls-before
    metrics=model.last_metrics if calls else {}
    return dict(id=case["id"],calls=calls,turn=session.mind.turn_outcome,
                output=reply["text"],raw="".join(pieces),language=reply["language"],
                failure=reply["inference_failure"],elapsed_s=round(duration,6),
                timings=session.pipeline_timings.copy(),
                metrics={k:metrics.get(k) for k in ("eval_count","eval_duration","prompt_eval_count",
                    "prompt_eval_duration","http_first_text_seconds","cache_n","prompt_content_bytes",
                    "route_reason","response_validation_ms","context_scope","output_rejection","done_reason")})


def run(index,bank,binary,store,output):
    batch=json.loads(bank.read_bytes())[index]
    checkpoint=subprocess.check_output(["git","rev-parse","HEAD"],cwd=ROOT,text=True).strip()
    model = NativeModel(binary,verify(store))
    app = sha256()
    for path in sorted([*ROOT.glob("mia_*.py"),ROOT/"mia_desktop.pyw"]):
        app.update(path.name.encode() + b"\0" + sha256(path.read_bytes()).digest())
    metadata=dict(application_sha256=app.hexdigest(),checkpoint=checkpoint,gguf=GGUF,bank=sha256(bank.read_bytes()).hexdigest(),block=index,
                  engine_sha256=sha256(binary.read_bytes()).hexdigest())
    output.mkdir(parents=True,exist_ok=False)
    try:
        assert model.ensure_ready()=="ready",model.diagnostics()
        with TemporaryDirectory() as root, (output/"attempts.jsonl").open("x",encoding="utf8") as f:
            session=DesktopSession(Path(root)/"mind.sqlite3",model=model,review_first=True)
            try:
                for pos,case in enumerate(batch):
                    if case.get("reset"):
                        session.respond("/newchat",lambda *_:None)
                    row=query(session,case)
                    stat=Path(f"/proc/{model.proc.pid}/status").read_text().splitlines() if model.proc else []
                    rss=next((int(x.split()[1]) for x in stat if x.startswith("VmRSS:")),None)
                    row.update(metadata,position=pos,server=model.diagnostics(),server_rss_kib=rss)
                    print(json.dumps(row,ensure_ascii=False,allow_nan=False),file=f,flush=True)
                    print(row["id"],row["elapsed_s"],row["turn"],flush=True)
            finally:
                session.close()
    finally:
        model.close()
        assert not model.owned()


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("index",type=int)
    for key in ("bank","binary","store","output"):
        p.add_argument(key,type=Path)
    run(**vars(p.parse_args()))
