"""Isolated testing only. Retain the frozen desktop preparation, checks and native transport."""
from contextlib import contextmanager, closing, nullcontext
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import monotonic
from unittest.mock import patch

import mia_rc_native as native
from qa.foundation.models import resident
from qa.rc096.examine import DesktopSession, query
from qa.architecture.backend_pair import sha
from qa.selection import gemma, assist, pressure
from qa.selection.fetch import HERE, PINS, verify

FROZEN = "91da30d25cb5154ecca812e7076a7873b1e11529"
STOPS = {"phi":["<|end|>", "<|endoftext|>", "<|user|>"],
         "gemma":["<turn|>", "<|turn>", "<eos>"],
         "q35":["<|im_end|>", "<|im_start|>"]}


class Comparison(native.NativeModel):
    """The research tag is separate from the installed model and the desktop config."""
    def __init__(self, binary, gguf, tag):
        super().__init__(binary, gguf)
        self.experiment = "A"
        self.tag = tag
        self.trace = {}

    def _launch(self):
        if self.experiment in ("U","K",*pressure.THREADS):
            with pressure.launch_mode(self.experiment):
                return super()._launch()
        return super()._launch()

    def diagnostics(self):
        info = super().diagnostics()
        info["model"] = PINS[self.tag]["model"]
        if self.experiment in pressure.THREADS:
            info["options"]=dict(info["options"],num_thread=pressure.THREADS[self.experiment])
        info.update(kv="q8_0" if self.experiment=="K" else "f16",
                    microbatch=128 if self.experiment=="U" else 512)
        return info

    def _memory_ok(self, resident):
        if not super()._memory_ok(resident):
            return False
        # This hosted-only experiment reserves extra space for unknown memory peaks.
        return resident or self._stats["headroom_bytes"] >= (5 << 30)

    def render(self, messages, *, embedded):
        if not embedded:
            raise ValueError("Unsupported path")
        start = monotonic()
        request = dict(messages=messages, chat_template_kwargs=dict(enable_thinking=False))
        with self._http("/apply-template", start + 5, json.dumps(request).encode()) as result:
            if result.status != 200:
                raise ValueError("Template rendering failed")
            text = json.loads(result.read(1 << 20))["prompt"]
        if self.tag == "gemma":
            text = gemma.checked(self, messages, text)
        if not text or messages[-1]["content"].strip() not in text:
            raise ValueError("Missing question")
        if self.tag == "q35" and ("<|im_start|>assistant" not in text or
                                  text.rfind("<think>") > text.rfind("</think>")):
            raise ValueError("Unexpected Qwen3.5 generation prefix")
        if self.tag == "gemma" and ("<|turn>model" not in text or "<|think|>" in text):
            raise ValueError("Unexpected Gemma generation prefix")
        if self.tag == "phi" and "<|assistant|>" not in text:
            raise ValueError("Unexpected Phi generation prefix")
        self.trace["render_ms"] = round((monotonic()-start)*1000, 3)
        return text

    @contextmanager
    def _http(self, path, deadline, body=None, *, authenticated=True):
        if path == "/completion":
            payload = json.loads(body)
            if self.tag != "q3":
                payload["stop"] = STOPS[self.tag]
                body = json.dumps(payload,ensure_ascii=False).encode()
            self.trace.update(payload)
        with super()._http(path, deadline, body, authenticated=authenticated) as response:
            yield response

    @contextmanager
    def _connect(self, request, timeout):
        # Single-threaded QA only. No change to the native application or its defaults.
        self.trace = dict(messages=json.loads(request.data)["messages"])
        with (patch.object(native, "_chatml", self.render) if self.tag != "q3" else nullcontext()):
            with super()._connect(request, timeout) as frames:
                yield frames


def sample(model):
    if not model.owned():
        return {}
    if sys.platform=="win32":
        return pressure.sample_windows(model.proc)
    stat = Path(f"/proc/{model.proc.pid}/status")
    if not stat.exists():
        return {}
    return {line.split(":")[0]:int(line.split()[1]) for line in stat.read_text().splitlines()
            if line.startswith(("VmRSS:", "VmHWM:", "VmSwap:", "RssAnon:"))}


def write(f, **data):
    print(json.dumps(data,ensure_ascii=False),file=f,flush=True)


def run(tag, binary, path, panel, blocks, output, mode="A"):
    subprocess.run(["git","diff","--quiet",FROZEN,"--","mia_*.py","mia_desktop.pyw"],check=True)
    if mode not in ("A","B","K","U",*pressure.THREADS):
        raise ValueError(mode)
    verified = monotonic()
    verify(tag,path)
    verify_s = monotonic()-verified
    if panel=="soak":
        bank=HERE.parent/"foundation"/"soak.json"
        cases=[[dict(id=f"t{i:02}",question=q) for i,q in enumerate(json.loads(bank.read_bytes()),1)]]
        assert len(cases[0])==30
    else:
        bank = HERE/(panel+".json")
        cases = json.loads(bank.read_bytes())
    meta = dict(tag=tag, model=PINS[tag]["model"], gguf=PINS[tag]["sha256"], mode=mode,
                revision=subprocess.check_output(["git","rev-parse","HEAD"],text=True).strip(),
                application=FROZEN, binary=sha(binary), bank=sha(bank), system=platform.platform(),
                job=os.getenv("GITHUB_RUN_ID"), cpu=platform.processor() if sys.platform=="win32" else next((l.split(":",1)[1].strip() for l in
                Path("/proc/cpuinfo").read_text().splitlines() if l.startswith("model name")),"unknown"))
    with output.open("x") as f, TemporaryDirectory() as tmp:
        with closing(Comparison(binary,path,tag)) as server:
            server.experiment=mode
            start=monotonic()
            status=server.ensure_ready()
            cold=monotonic()-start
            write(f, phase="startup", status=status, cold_s=cold, verify_s=verify_s, **meta,
                  diagnostics=server.diagnostics(), kib=sample(server))
            if status != "ready":
                raise RuntimeError(status)
            template=gemma.verify(server) if tag=="gemma" else resident(server)
            write(f,phase="template", **template)
            for block in blocks:
                with closing(DesktopSession(Path(tmp)/f"session-{block}.sqlite", model=server,
                                            review_first=True)) as session:
                    for n,case in enumerate(cases[block]):
                        server.trace={}
                        logic={}
                        with (assist.pathway(logic) if mode=="B" else nullcontext()):
                            result=query(session,case)
                        result["assist"]=logic
                        write(f,phase="turn",block=block,position=n,tag=tag,mode=mode,
                              kib=sample(server),request=server.trace,server=server.diagnostics(),**result)
                        if result["failure"] or not server.owned():
                            raise RuntimeError("Incomplete inference")
            proc=server.proc
            pid=proc.pid
        write(f,phase="shutdown",pid=pid,retired=proc.poll() is not None)
        if proc.poll() is None:
            raise RuntimeError("Previous runner not retired")


if __name__=="__main__":
    tag, binary, path, panel, indices, output, *mode=sys.argv[1:]
    run(tag,Path(binary),Path(path),panel,[int(x) for x in indices.split(",")],Path(output),*mode)
