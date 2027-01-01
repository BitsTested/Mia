"""Compare full ordinary opening and follow-up replies on one isolated Ollama listener."""
import argparse
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import perf_counter

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("source")
parser.add_argument("mode", choices=("baseline","candidate"))
parser.add_argument("report", type=Path)
parser.add_argument("source_sha")
parser.add_argument("case_limit", type=int, nargs="?", default=4)
parser.add_argument("--cases", type=Path)
args = parser.parse_args()
sys.path.insert(0, args.source)
from mia_acceleration import installed_digest
from mia_desktop_session import DesktopSession
from mia_mind import LocalModel
from mia_runtime import _local_json, model_allocation
from mia_runtime_probe import PINNED_DIGEST, PINNED_TAG

PORT = 11597
CASES = (
    ("en", "Why do metal spoons feel colder than wooden spoons in the same room?",
     "Would a thicker handle change how it feels if I hold it for a minute?"),
    ("es", "¿Por qué el cielo se ve rojizo al atardecer?",
     "¿Y por qué no se ve igual cuando hay muchas nubes?"),
    ("en", "What is a simple way to keep a small apartment tidy during a busy week?",
     "Which part should I do first if I only have five minutes before guests arrive?"),
    ("es", "¿Qué puedo llevar de merienda a un viaje corto en autobús?",
     "Si hace mucho calor y no tengo una nevera, ¿cuál de esas opciones aguanta mejor?"),
)

def save(data):
    temporary = args.report.with_suffix(".tmp")
    temporary.write_text(json.dumps(data, ensure_ascii=False, indent=2)+"\n", encoding="utf-8")
    temporary.replace(args.report)

assert installed_digest(_local_json("tags", PORT)) == PINNED_DIGEST
version = _local_json("version", PORT)["version"]
assert version == "0.15.6"
options = dict(api_port=PORT, cpu_threads=2, gpu_layers=0, stream=True)
model = LocalModel(PINNED_TAG, **options)
if args.mode == "candidate":
    model.standalone_prompt = True
data = {"source": args.source_sha, "mode": args.mode, "runtime": version, "model": PINNED_TAG,
        "digest": PINNED_DIGEST, "host": next(line.split(":", 1)[1].strip() for line in Path("/proc/cpuinfo").read_text().splitlines() if line.startswith("model name")),
        "cpu_quota": Path("/sys/fs/cgroup/cpu.max").read_text().strip(), "threads": 2, "context": 8192,
        "trial_setup": "Preload using the same launch API with no prompt; ordinary typed turns have speech off.",
        "rows": []}
req = json.dumps({"model":PINNED_TAG,"messages":[],"keep_alive":"5m","stream":False,"options":model.runner_options})
subprocess.run(["curl","-fsS","--max-time","30","-H","Content-Type: application/json","-d",req,f"http://127.0.0.1:{PORT}/api/chat"],check=True,capture_output=True)
cases = json.loads(args.cases.read_text(encoding="utf-8")) if args.cases else CASES
with TemporaryDirectory() as td:
    session = DesktopSession(Path(td) / "synthetic.sqlite3", model=model, speech=object())
    try:
        for number, (lang, *turns) in enumerate(cases[:args.case_limit], 1):
            session.configure(lang, False, None)
            session.mind.clear_context()
            for step, message in enumerate(turns, 1):
                before = model_allocation(PINNED_TAG, _local_json("ps", PORT))
                calls = model.answer_calls
                start = perf_counter()
                result = session.respond(message, lambda _:None)
                elapsed = round(perf_counter()-start,3)
                row = {"conversation":number,"turn":step,"language":lang,"prompt":message,"answer":result["text"],
                       "reply_language":result["language"],"outcome":session.mind.turn_outcome,
                       "full_reply_seconds":elapsed,"calls":model.answer_calls-calls,"resident_before":before,
                       "metrics":model.last_metrics}
                data["rows"].append(row)
                save(data)
                print(number,step,elapsed,row["outcome"],row["metrics"].get("context_scope"),flush=True)
    finally:
        session.close()
