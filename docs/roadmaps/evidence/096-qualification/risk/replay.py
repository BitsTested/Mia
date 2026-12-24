"""Frozen E4 outcome replay. Run from checkout root with PYTHONPATH=."""
import hashlib
import json
from pathlib import Path
import time

from qa.foundation.risk_trial import guidance, incident, reject

here = Path(__file__).resolve().parent
pins = json.loads((here/"sources.json").read_text())
assert hashlib.sha256(Path(pins["source"]).read_bytes()).hexdigest() == pins["module_sha256"]
old = here.parents[1]/"096-foundation"
attempts = {r["id"]: r for r in map(json.loads,(old/"fresh/attempts.jsonl").read_text().splitlines())}
inputs = {r["id"]: r for r in map(json.loads,(old/"intervention/outcomes.jsonl").read_text().splitlines())
          if r.get("source") == "reconstructed"}
assert len(attempts) == len(inputs) == 48
out = []
for block in json.loads(Path("qa/foundation/sealed.json").read_text()):
    prior = []
    for q in block:
        key = q["id"]
        system = inputs[key]["messages"][0]["content"].split("instructions:\n")
        saved = [r[1] for r in json.loads(system[1])] if len(system)>1 else []
        args = q["question"],prior,saved
        start = time.perf_counter_ns()
        kind = incident(*args)
        hint = guidance(*args,q["lang"]=="es")
        denied = reject(attempts[key]["output"],*args)
        ms = (time.perf_counter_ns()-start)/1e6
        assert bool(hint) == bool(kind)
        out.append(dict(id=key,scope=kind,reject=denied,ms=ms))
        prior.append(q["question"])
print(json.dumps(out,indent=2))
