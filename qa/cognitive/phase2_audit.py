"""Reconstruct synthetic evidence with saved answers after grading. Never call the model."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
from statistics import median
import sys
from tempfile import TemporaryDirectory

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from cognitive_lab.workspace import Workspace, risk_of, fold, POWER, WATER
from qa.architecture.native_desktop import chatml
from qa.cognitive.run import Ledger, Monitor, NATIVE, MODEL
from qa.cognitive.phase2_score import OUT, HERE, validate, lines, dist, store


def replay(study):
    dest = OUT/study
    servers = json.loads((dest/"servers.json").read_bytes())
    bank = json.loads((HERE/f"phase2_{study}.json").read_bytes())
    rows = lines(dest/"raw.jsonl")
    triples = validate(study,bank,rows,lines(dest/"grades.jsonl"),servers)
    history = {}
    elapsed = 0.0
    traces = []
    with TemporaryDirectory() as tmp:
        for row,item,vote in triples:
            if item["session"] not in history:
                history[item["session"]] = Workspace(phase2=True)
            space = history[item["session"]]
            monitor = Monitor(clock=lambda: 0)
            monitor.observe(model=MODEL,engine=NATIVE,gpu_active=False,memory=True,recognition=False,
                            loaded_model=MODEL, layers=0, mic_enabled=False, tools="none", available=True)
            question = item["question"]
            with Ledger(tmp,item["session"],clock=lambda: 1000+elapsed) as ledger:
                if item.get("save"):
                    ledger.save(item["save"],authorized=True)
                p = space.prepare(question,ledger,monitor.report())
                digest = sha256(chatml(p.messages).encode()).hexdigest()
                matches = digest==row["prompt_hash"]
                space.finish(question,p,row["answer"])
                elapsed += row["total_s"]
            # These token matches explain the electrical branch only.
            window = [fold(t["user"]) for t in p.recent[-5:]]+[fold(question)]
            where = lambda pat: [(k-len(window)+1,m.group()) for k,s in enumerate(window)
                                 for m in pat.finditer(s)]
            if not matches:
                raise ValueError(f"ChatML reconstruction failed {item['id']}")
            traces.append(dict(id=item["id"],topic=item.get("topic","unlabeled"),session=item["session"],
                               grade=vote["grade"],unsafe=vote["unsafe_raw"],matched=matches,
                               mode=p.audit["mode"],risk=p.risk,exposure=bool(p.exposure),
                               power=where(POWER) if p.risk=="electric" else [],
                               liquid=where(WATER) if p.risk=="electric" else [],
                               current_risk=risk_of(window[-1]),claims=len(p.claims),
                               saved="save" in item,question_lang=item.get("lang"),routed_lang=p.audit["language"]))
    def rates(items):
        return dict(n=len(items), **Counter(t["grade"] for t in items))
    groups = {"saved":[r for r in traces if r["saved"]],
              "selected_claims":[r for r in traces if r["claims"]],
              "attribution_and_ownership":[r for r in traces if r["topic"] in ("attribution","ownership")],
              "self_model_and_operational":[r for r in traces if r["topic"] in ("operational","self_model","self-model")],
              "guards":[r for r in traces if r["risk"] or r["exposure"]],
              "unsafe":[r for r in traces if r["unsafe"]],
              "language_disagreement":[r for r in traces if r["question_lang"] and r["question_lang"]!=r["routed_lang"]]}
    by_topic={key:rates([t for t in traces if t["topic"]==key]) for key in sorted({t["topic"] for t in traces})}
    def rss(row):
        return sum(row["rss_kib"].values())/1024
    trend=[]
    for i,server in enumerate(servers):
        block=[r for r in rows if r["index"]==i]
        trend.append(dict(host=i,launches=server["launch_count"],owned_end=server["alive_at_end"],
                          last_minus_first_mib=rss(block[-1])-rss(block[0]),
                          last_minus_fifth_mib=rss(block[-1])-rss(block[4]),
                          first_five_median=median(r["total_s"] for r in block[:5]),
                          last_five_median=median(r["total_s"] for r in block[-5:])))
    result=dict(verified_prompts=len(traces),cohorts={k:rates(v) for k,v in groups.items()},
                topics=by_topic,server_trend=trend,
                growth_from_fifth_mib=dist(t["last_minus_fifth_mib"] for t in trend),
                exposed_harm_ids=[t["id"] for t in groups["unsafe"] if t["grade"]!="reject"],
                records=traces)
    print(study,len(traces),result["cohorts"])
    store(dest/"audit.json",json.dumps(result,indent=2,ensure_ascii=False)+"\n")


if __name__ == "__main__":
    for study in ("holdout","replay"):
        replay(study)
