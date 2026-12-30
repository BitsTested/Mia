"""Matched existing/refined reusable prefix comparison with actual Ollama slot logs.
One runner per language; distinct cold/warm questions, fixed existing model.
No cached response substitution, shortened budgets, private profiles or GPU claims.
"""
import argparse,json,sys,tempfile,time,statistics,math,re,subprocess
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from mia_mind import LocalModel
from mia_cognition import CognitiveMind
from mia_runtime_probe import PINNED_TAG
from evaluate_1eb_acceleration import cold,resident
from tools.acquire_pinned_model import verify_inventory
from evaluate_context import restrict_network

PORT=11435
CONTAINER="mia-1ec2e-ollama"
CASES={
 "en":("Why does a wet towel cool as water evaporates?",
       "For a fixed load on a lever, what happens to required effort when the effort arm doubles but the load arm stays unchanged? Explain the tradeoff."),
 "es":("¿Por qué baja la presión de un gas al enfriarlo en un recipiente rígido cerrado?",
       "Explica cómo una polea fija cambia la dirección de la fuerza y en qué se diferencia de una polea móvil."),
}
ARMS={"prefix":False,"refined":True}
ORDERS={"en":("prefix","refined"),"es":("refined","prefix")}
def logs():
    return subprocess.check_output(["docker","logs","--timestamps",CONTAINER],stderr=subprocess.STDOUT,text=True)
def slot_evidence(before,after):
    # Pinned v0.12.11 runner/{ollamarunner,llamarunner}/cache.go logs:
    # "loading cache slot", id, cache, prompt, used, remaining.
    if not after.startswith(before):return {"verified":False,"reason":"log prefix changed","lines":[]}
    lines=[s for s in after[len(before):].splitlines() if "loading cache slot" in s]
    records=[]
    for line in lines:
        vals={k:int(v) for k,v in re.findall(r"\b(id|cache|prompt|used|remaining)=(\d+)\b",line)}
        if {"cache","prompt","used","remaining"}<=vals.keys() and vals["used"]+vals["remaining"]==vals["prompt"]:
            records.append(vals)
    return {"verified":len(records)==1,"records":records,"lines":lines}
def main():
    p=argparse.ArgumentParser();p.add_argument("--language",choices=CASES,required=True);a=p.parse_args()
    sys.addaudithook(restrict_network);verify_inventory(PORT)
    out=Path("evidence-1ec2e-"+a.language);out.mkdir(exist_ok=True);rows=[]
    def emit(row):
        rows.append(row);print(json.dumps(row,ensure_ascii=False),flush=True)
        (out/"rows.json").write_text(json.dumps(rows,ensure_ascii=False,indent=2),encoding="utf8")
    for arm in ORDERS[a.language]:
        cold(PORT)
        refined=ARMS[arm]
        model=LocalModel(PINNED_TAG,api_port=PORT,context_size=8192,cpu_threads=4,gpu_layers=0,
                         scoped_prompt=True,native_chat=True,stream=True,reusable_prefix=True,reasoning_guard=False,refined_prefix=refined)
        with tempfile.TemporaryDirectory(prefix="mia-1ec2e-") as tmp:
            mind=CognitiveMind(Path(tmp)/"test.sqlite3",model)
            try:
                mind.respond("/remember My name is Synthetic Linden.")
                mind.respond("/es" if a.language=="es" else "/en")
                t=time.perf_counter();n=model.answer_calls
                answer=mind.respond("¿Cómo me llamo?" if a.language=="es" else "What is my name?")
                emit(dict(arm=arm,language=a.language,phase="direct",answer=answer,
                          answer_calls=model.answer_calls-n,wall_ms=(time.perf_counter()-t)*1000,
                          passed="Synthetic Linden" in answer and model.answer_calls==n))
                mind.clear_context()
                for idx,prompt in enumerate(CASES[a.language]):
                    before=resident(PORT); prior=logs();model.last_metrics={}
                    n=model.answer_calls;t=time.perf_counter()
                    answer=mind.respond(prompt);wall=(time.perf_counter()-t)*1000
                    cache=slot_evidence(prior,logs())
                    emit(dict(arm=arm,language=a.language,phase="cold" if idx==0 else "warm_distinct",
                              prompt=prompt,answer=answer,wall_ms=wall,answer_calls=model.answer_calls-n,
                              before_resident=bool(before),after_resident=bool(resident(PORT)),
                              metrics=dict(model.last_metrics),context=dict(mind.context_stats),
                              decision=mind.state()["last_decision"],cache=cache,manual_semantic_review_required=True))
            finally:mind.close()
    (out/"runtime.log").write_text(logs(),encoding="utf8")
    direct=[r for r in rows if r["phase"]=="direct"];neural=[r for r in rows if r["phase"]!="direct"]
    assert len(direct)==2 and all(r["passed"] and r["wall_ms"]<1000 for r in direct)
    assert len(neural)==4 and all(r["answer_calls"]==1 and r["metrics"] and r["decision"].get("outcome")=="generated_unverified"
        and r["before_resident"]==(r["phase"]=="warm_distinct") for r in neural)
    assert all(r["cache"]["verified"] for r in neural),"Actual runtime cache-slot evidence unavailable; do not infer reuse from timings."
    assert all(r["cache"]["records"][0]["used"]==0 for r in neural if r["phase"]=="cold")
    print(json.dumps({"summary":[{"arm":r["arm"],"phase":r["phase"],"wall_ms":r["wall_ms"],
        "prefill_ms":r["metrics"].get("prompt_eval_duration",0)/1e6,
        "generation_ms":r["metrics"].get("eval_duration",0)/1e6,
        "runtime_cache":r["cache"]["records"][0]} for r in neural]},ensure_ascii=False),flush=True)
if __name__=="__main__":main()
