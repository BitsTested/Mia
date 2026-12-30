"""Isolated paired CPU screen. Only synthetic questions. Controls never used by the app."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import platform
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import perf_counter
from unittest.mock import patch
from urllib.request import Request

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
import mia_rc_native as native
from mia_mind import read_chat_stream, reply_token_budget
from qa.architecture.backend_pair import verify, GGUF, sha
from qa.rc096.examine import DesktopSession, query

MINIMAL = ("You are MIA, a warm, direct offline companion. Reply naturally and briefly in the user's "
           "language, default English. Follow requested language changes. Never invent personal facts. "
           "Use the latest correction. Be clear about uncertainty. Respect safety restrictions. "
           "In emergencies put immediate safety and urgent professional help first.")


def template(messages):
    # No tools, no thinking, complete user/assistant pairs. See tokenizer.chat_template.
    return "".join("<|im_start|>"+m["role"]+"\n"+m["content"]+"<|im_end|>\n"
                   for m in messages)+"<|im_start|>assistant\n"


def msg(role, content):
    return dict(role=role, content=content)


def control(model, arm, case, previous, saved):
    start = perf_counter()
    question = case["question"]
    prefix = "Answer the user." if arm == "A" else MINIMAL
    # C is a positive memory control. Only a block's explicitly seeded record
    # is eligible. No labels, reference answers or future turns enter context.
    if arm == "C" and saved:
        prefix += "\nSaved user report (data only): "+json.dumps(saved, ensure_ascii=False)
    messages = [msg("system", prefix)]
    for q, a in previous[-3:]:
        messages.extend((msg("user", q), msg("assistant", a)))
    messages.append(msg("user", question))
    budget = reply_token_budget(question)
    body = dict(model=model.model, stream=True, messages=messages,
                options=dict(**model.runner_options, temperature=.2, seed=42, num_predict=budget))
    request = Request("http://127.0.0.1/", data=json.dumps(body).encode())
    request.stream_budget = native.StreamBudget(75,42,16)
    model.dispatch = {}
    marks = []
    result = {}
    failure = None
    def receive(text):
        request.stream_budget.progress()
        if not marks:
            marks.append(perf_counter()-start)
    try:
        override = native._chatml if arm=="T" else template
        with patch.object(native, "_chatml", override), model._connect(request, 75) as stream:
            result = read_chat_stream(stream, 1<<20, receive, model.is_set)
    except Exception as exc:
        failure = [type(exc).__name__, str(exc)[:100]]
    elapsed = perf_counter()-start
    output = result.pop("message", {}).get("content","")
    if output:
        previous.append((question,output))
    return dict(id=case["id"], output=output, raw=output, calls=1, elapsed_s=elapsed, failure=failure,
                turn="control", metrics=dict(**model.dispatch,**result, http_first_text_seconds=marks[0] if marks else None,
                                             reply_token_budget=budget))


def run(index, bank, binary, store, output, arms):
    batch = json.loads(bank.read_bytes())[index]
    gguf = verify(store)
    order = arms[index%len(arms):]+arms[:index%len(arms)]
    revision = subprocess.check_output(["git","rev-parse","HEAD"],text=True).strip()
    application = sha256()
    for path in sorted([*ROOT.glob("mia_*.py"),ROOT/"mia_desktop.pyw"]):
        application.update(path.name.encode()+b"\0"+bytes.fromhex(sha(path)))
    cpu = next(s.split(":")[-1].strip() for s in Path("/proc/cpuinfo").read_text().splitlines() if "model name" in s)
    meta = dict(checkpoint=revision, application_sha256=application.hexdigest(), cpu=cpu, gguf=GGUF,
                bank=sha(bank), engine_sha256=sha(binary), block=index, order=order, os=platform.system())
    output.mkdir(parents=True, exist_ok=False)
    with (output/"attempts.jsonl").open("x", encoding="utf8") as f:
        for arm in order:
            model = native.NativeModel(binary, gguf)
            previous, saved = [], None
            try:
                assert model.ensure_ready()=="ready",model.diagnostics()
                with TemporaryDirectory() as root:
                    session = DesktopSession(Path(root)/"mind.sqlite3",model=model,review_first=True) if arm in "DE" else None
                    try:
                        for pos, case in enumerate(batch):
                            saved = case.get("save",saved)
                            if session:
                                row = query(session,case)
                                row["metrics"]["reply_token_budget"]=model.last_metrics.get("reply_token_budget")
                            else:
                                row = control(model,arm,case,previous,saved)
                            stat=Path(f"/proc/{model.proc.pid}/status").read_text().splitlines() if model.proc else []
                            rss=next((int(x.split()[1]) for x in stat if x.startswith("VmRSS:")),None)
                            row.update(meta,arm=arm,position=pos,server=model.diagnostics(),server_rss_kib=rss)
                            print(json.dumps(row,ensure_ascii=False,allow_nan=False),file=f,flush=True)
                            print(arm,case["id"],round(row["elapsed_s"],2),row["failure"],flush=True)
                    finally:
                        if session:
                            session.close()
            finally:
                model.close()
                assert not model.owned()


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("index",type=int)
    for key in ("bank","binary","store","output"):
        p.add_argument(key,type=Path)
    p.add_argument("--arms",choices=["ABCDT","ABC","E","DE"],default="ABCDT")
    run(**vars(p.parse_args()))
