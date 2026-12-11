"""Targeted real ordinary-turn residency and scoped-context comparison.
Synthetic profiles, fixed existing model, no altered token budget or evaluation shortcuts.
Separate cold/nonresident and warm/distinct questions. Keep all actual outputs.
"""
import json,sys,tempfile,time,statistics,math
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from mia_mind import LocalModel
from mia_cognition import CognitiveMind
from mia_runtime_probe import PINNED_TAG
from evaluate_1eb_acceleration import cold,resident
from tools.acquire_pinned_model import verify_inventory
from evaluate_context import restrict_network

PORT=11435
CASES={
    "en":("Why do car tires lose pressure when the weather gets colder?",
          "How does a bicycle's gearing change the force needed to climb a hill?"),
    "es":("Explica por qué el agua hierve a una temperatura menor en una montaña.",
          "¿Por qué la ropa se seca más rápido cuando hay viento?"),
}
def dist(xs):
    xs=sorted(xs)
    return {"n":len(xs),"median":statistics.median(xs),"p95":xs[math.ceil(.95*len(xs))-1],"max":xs[-1]} if xs else None
def main():
    sys.addaudithook(restrict_network)
    verify_inventory(PORT)
    out=Path("evidence-1ec2c-performance");out.mkdir(exist_ok=True)
    rows=[]
    def emit(row):
        rows.append(row)
        print(json.dumps(row,ensure_ascii=False),flush=True)
        (out/"rows.json").write_text(json.dumps(rows,ensure_ascii=False,indent=2),encoding="utf8")
    for lang,order in (("en",("compact","scoped")),("es",("scoped","compact"))):
        for arm in order:
            cold(PORT)
            model=LocalModel(PINNED_TAG,api_port=PORT,context_size=8192,cpu_threads=4,gpu_layers=0,
                             scoped_prompt=arm=="scoped",native_chat=True,stream=True)
            with tempfile.TemporaryDirectory(prefix="mia-1ec2c-") as tmp:
                mind=CognitiveMind(Path(tmp)/"test.sqlite3",model)
                try:
                    mind.respond("/remember My name is Synthetic Linden.")
                    mind.respond("/es" if lang=="es" else "/en")
                    t=time.perf_counter();n=model.answer_calls
                    answer=mind.respond("¿Cómo me llamo?" if lang=="es" else "What is my name?")
                    emit(dict(arm=arm,language=lang,phase="direct",answer=answer,answer_calls=model.answer_calls-n,
                              wall_ms=(time.perf_counter()-t)*1000,passed="Synthetic Linden" in answer and model.answer_calls==n))
                    mind.clear_context()
                    for idx,prompt in enumerate(CASES[lang]):
                        before=resident(PORT)
                        model.last_metrics={}
                        n=model.answer_calls;t=time.perf_counter()
                        answer=mind.respond(prompt)
                        wall=(time.perf_counter()-t)*1000
                        emit(dict(arm=arm,language=lang,phase="cold" if idx==0 else "warm_distinct",
                                  prompt=prompt,answer=answer,wall_ms=wall,answer_calls=model.answer_calls-n,
                                  before_resident=bool(before),after_resident=bool(resident(PORT)),
                                  metrics=dict(model.last_metrics),context=dict(mind.context_stats),
                                  decision=mind.state()["last_decision"],manual_semantic_review_required=True))
                finally:mind.close()
    summary={}
    for arm in ("compact","scoped"):
        for phase in ("direct","cold","warm_distinct"):
            rs=[r for r in rows if r["arm"]==arm and r["phase"]==phase]
            summary[arm+"/"+phase]={"wall_ms":dist([r["wall_ms"] for r in rs]),
                "context_ms":dist([r["context"]["context_ms"] for r in rs if "context_ms" in r.get("context",{})]),
                "request_build_ms":dist([r["metrics"]["request_build_ms"] for r in rs if "request_build_ms" in r.get("metrics",{})]),
                "prefill_ms":dist([r["metrics"]["prompt_eval_duration"]/1e6 for r in rs if "prompt_eval_duration" in r.get("metrics",{})]),
                "first_visible_ms":dist([r["metrics"]["http_first_text_seconds"]*1000 for r in rs if "http_first_text_seconds" in r.get("metrics",{})]),
                "generation_ms":dist([r["metrics"]["eval_duration"]/1e6 for r in rs if "eval_duration" in r.get("metrics",{})]),
                "validation_ms":dist([r["metrics"]["response_validation_ms"] for r in rs if "response_validation_ms" in r.get("metrics",{})])}
    print(json.dumps({"summary":summary},ensure_ascii=False),flush=True)
    (out/"summary.json").write_text(json.dumps(summary,indent=2),encoding="utf8")
    direct=[r for r in rows if r["phase"]=="direct"]
    neural=[r for r in rows if r["phase"]!="direct"]
    assert len(direct)==4 and all(r["passed"] for r in direct)
    assert len(neural)==8 and all(r["answer_calls"]==1 and r["metrics"] and r["decision"].get("outcome")=="generated_unverified" and r["before_resident"]==(r["phase"]=="warm_distinct") for r in neural)
if __name__=="__main__":main()
