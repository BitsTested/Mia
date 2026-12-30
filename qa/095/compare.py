"""Matched, synthetic requests on an isolated test listener. No owner data."""
import argparse
import contextlib
import hashlib
import inspect
import json
import re
import platform
import os
import sys
import tempfile
import time
import urllib.request
from pathlib import Path
from threading import Event

TAG = "qwen3:4b-instruct-2507-q4_K_M"
PIN = "0edcdef34593eac1aa2be9c7d06c432dcf81945adca5eca2f27662c18f168ba0"
PAIR = [("en", "How are you?"), ("en", "Why does a towel dry faster in a breeze?"),
        ("es", "¿Por qué se empaña un espejo después de una ducha?")]
FOLLOW = [("en", "How are you?"), ("es", "¿Cómo estás?"),
          ("en", "I only have a small balcony. What herb could I grow for tea?"),
          ("en", "Actually it gets just two hours of morning sun. Would that change your choice?"),
          ("es", "¿Y si me voy por tres días, cómo la riego?"),
          ("es", "¿Qué hace que el pan quede duro al día siguiente?"),
          ("es", "¿Me conviene congelarlo o dejarlo en la nevera?"),
          ("en", "My friend sent a photo. Can you tell the exact location without seeing it?"),
          ("es", "¿Y cómo se llama mi vecino?")]

# Independent cross-language check after revising the compact route. No
# instruction or reference answer from here is sent as a system prompt.
HELD_OUT = [
    ("en","I have fifteen minutes before a call. What could I do to relax?"),
    ("en","Correction, the call starts in two minutes and I must stay at my desk. What fits now?"),
    ("es","¿Y si no quiero cerrar los ojos?"),
    ("es","¿Qué provoca las gotas en la parte de afuera de una botella fría?"),
    ("es","¿Y si el aire está muy seco?"),
    ("en","Did I tell you which station my cousin uses?"),
]


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("mode", choices=["raw", "chat", "app", "replay", "continuity"])
    p.add_argument("output", type=Path)
    p.add_argument("--source", type=Path, default=Path.cwd())
    p.add_argument("--checkpoint", required=True)
    p.add_argument("--isolated-port", type=int, required=True)
    p.add_argument("--log", type=Path, required=True)
    p.add_argument("--short", action="store_true", help="Two matched everyday topics only.")
    bank = p.add_mutually_exclusive_group()
    bank.add_argument("--held-out", action="store_true", help="Independent continuity questions")
    bank.add_argument("--refinement", action="store_true", help="Corrections and topic isolation")
    bank.add_argument("--unseen", action="store_true", help="Independent refinement holdout")
    bank.add_argument("--transfer", action="store_true", help="Fresh post-correction questions")
    bank.add_argument("--ownership", action="store_true", help="Personal items, advice and topic changes")
    bank.add_argument("--changed-conditions", action="store_true", help="Independent correction bank")
    p.add_argument("--threads", type=int, default=4)
    p.add_argument("--ctx", type=int, default=8192)
    p.add_argument("--batch", type=int, default=512)
    a = p.parse_args()
    if a.isolated_port == 11434:
        p.error("Requires a separate test listener, never the standard service")
    base = f"http://127.0.0.1:{a.isolated_port}/api/"
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    def api(method, payload=None):
        with opener.open(urllib.request.Request(base+method, json.dumps(payload).encode() if payload else None,
                                               {"Content-Type":"application/json"}),timeout=30) as r:
            return json.load(r)
    if (api("version")["version"] != "0.15.6" or
        [m["digest"] for m in api("tags")["models"] if m["name"] == TAG] != [PIN] or api("ps")["models"]):
        raise RuntimeError("Expected an idle, unloaded isolated Ollama 0.15.6 with pinned Qwen")
    opts = {"num_ctx":a.ctx,"num_batch":a.batch,"num_gpu":0}
    if a.threads:
        opts.update(num_thread=a.threads)
    report = dict(mode=a.mode, source=a.checkpoint, model=TAG, digest=PIN, runtime="0.15.6",
                  host=next((s.split(":",1)[1].strip() for s in Path('/proc/cpuinfo').read_text().splitlines()
                             if s.startswith('model name')),None) if sys.platform == "linux" else platform.processor(),
                  quota=Path('/sys/fs/cgroup/cpu.max').read_text().strip() if Path('/sys/fs/cgroup/cpu.max').is_file() else None,
                  cpus=os.cpu_count(), system=platform.system(), rows=[])
    sys.path.insert(0, str(a.source.resolve()))
    from mia_mind import LocalModel
    from mia_desktop_session import DesktopSession
    mode = {"ordinary_prompt":True} if "ordinary_prompt" in inspect.signature(LocalModel).parameters else {}
    model = LocalModel(TAG, stream=True, cpu_threads=a.threads or None, gpu_layers=0, context_size=a.ctx,
                       num_batch=a.batch,api_port=a.isolated_port,**mode)
    model.cancel_event=Event()
    capture=[]
    connect=model._connect
    def log_input(req, timeout):
        capture.append(json.loads(req.data))
        return connect(req, timeout)
    model._connect=log_input
    with tempfile.TemporaryDirectory() as d, contextlib.closing(DesktopSession(
          Path(d)/'test.sqlite3', model=model, speech=object())) as session:
        if a.mode=="continuity":
            for key in ("my favorite color is green","my favorite sport is tennis","my full name is Ivy Z. Vale"):
                session.respond("Remember that "+key+".",lambda _:None)
        questions = FOLLOW if a.mode=="continuity" else PAIR
        if a.short:
            questions = PAIR[1:]
        if a.held_out or a.refinement or a.unseen or a.transfer or a.ownership or a.changed_conditions:
            if a.mode != "continuity" or a.short:
                p.error("Held-out questions require the continuity mode")
            from refinement_bank import REFINEMENT, UNSEEN, TRANSFER, OWNERSHIP, CHANGED_CONDITIONS
            questions = (REFINEMENT if a.refinement else UNSEEN if a.unseen
                         else TRANSFER if a.transfer else OWNERSHIP if a.ownership
                         else CHANGED_CONDITIONS if a.changed_conditions else HELD_OUT)
        for i,(lang,q) in enumerate(questions):
            if a.mode!="continuity":
                session.mind.clear_context()
            voice=lang if (lang=="es" or (a.mode=="continuity" and i%2)) else None
            session.configure(lang,False,None)
            capture.clear()
            row=dict(language=lang,question=q,confirmed_transcript=bool(voice) and a.mode in ("app","continuity"),resident_before=bool(api("ps")["models"]))
            offset=a.log.stat().st_size
            t=time.perf_counter()
            if a.mode in ("app","continuity"):
                result=session.respond(q,lambda _:None,voice_language=voice)
                row.update(answer=result["text"],outcome=getattr(session.mind,"turn_outcome",None), calls=len(capture),
                           failure=getattr(model,"last_transport_failure",None) if capture else None)
                metrics=model.last_metrics if capture else {}
            else:
                method="chat"
                payload={"model":TAG,"options":dict(opts,temperature=.2,seed=42,num_predict=256),
                         "stream":True,"keep_alive":"5m","messages":[{"role":"user","content":q}]}
                if a.mode=="raw":
                    method="generate"
                    payload.pop("messages")
                    payload.update(raw=True,prompt=q)
                if a.mode=="replay":
                    # Capture the exact stock request, without running any generation here.
                    class Captured(BaseException): pass
                    def capture_only(req, timeout):
                        capture.append(json.loads(req.data))
                        raise Captured()
                    model._connect=capture_only
                    with contextlib.suppress(Captured):
                        session.respond(q,lambda _:None,voice_language=voice)
                    if not capture:
                        continue
                    payload=capture.pop()
                capture.append(payload)
                pieces=[]
                metrics={}
                t=time.perf_counter()
                try:
                    with opener.open(urllib.request.Request(base+method,json.dumps(payload).encode(),
                                         {"Content-Type":"application/json"}),timeout=180) as r:
                        for line in r:
                            frame=json.loads(line)
                            word=frame.get("response") or frame.get("message",{}).get("content")
                            if word:
                                metrics.setdefault("http_first_text_seconds",round(time.perf_counter()-t,3))
                                pieces.append(word)
                            if frame.get("done"):
                                metrics.update(frame)
                    row.update(answer="".join(pieces),outcome=metrics.get("done_reason","incomplete"),calls=1)
                except OSError as e:
                    row.update(outcome=type(e).__name__,calls=1)
            row['seconds']=round(time.perf_counter()-t,3)
            row["metrics"]={k:metrics[k] for k in ("http_first_text_seconds","prompt_eval_count","prompt_eval_duration",
                "eval_count","eval_duration","load_duration","total_duration","context_scope","route_reason") if k in metrics}
            if capture:
                pay=capture[-1]
                row.update(options=pay["options"],payload_bytes=len(json.dumps(pay).encode()),
                           content_sha256=hashlib.sha256(json.dumps(pay.get('messages',pay.get('prompt'))).encode()).hexdigest())
                if any(pay["options"].get(k)!=v for k,v in opts.items()):
                    raise ValueError("Unexpected runner configuration")
            with a.log.open('rb') as f:
                f.seek(offset)
                data=f.read()
                row["cache"]=[list(map(int,x)) for x in re.findall(rb'loading cache slot.*?prompt=(\d+) used=(\d+) remaining=(\d+)',data)]
                row["runner"]=sorted(set(x.decode() for x in re.findall(rb"Threads:\d+|offloaded \d+/\d+ layers to GPU|libggml-cpu-[a-z0-9_-]+\.so",data)))
            row["allocation"]=[{k:m.get(k) for k in ("size","size_vram","context_length")} for m in api("ps")["models"]]
            report["rows"].append(row)
            a.output.write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n', encoding="utf-8")
            print(a.mode,q,row["seconds"],row["outcome"],row.get("answer","")[:140],flush=True)
    api("generate",{"model":TAG,"keep_alive":0})
    for _ in range(150):
        if not api("ps")["models"]: return
        time.sleep(.1)
    raise RuntimeError("Unloading failed")
if __name__=="__main__":
    main()
