"""Integrated DesktopSession matched CPU runner batch comparison with actual Ollama slot logs.
One runner per language; distinct cold/warm questions, fixed existing model.
No cached response substitution, shortened budgets, private profiles or GPU claims.
"""
import argparse,json,sys,tempfile,time,statistics,math,re,subprocess
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from mia_mind import LocalModel
from mia_desktop_session import DesktopSession
from mia_runtime_probe import PINNED_TAG
from evaluate_1eb_acceleration import cold,resident
from tools.acquire_pinned_model import verify_inventory
from evaluate_context import restrict_network

PORT=11435
CONTAINER="mia-1ef2-ollama"
CASES={
 "en":("Why does a metal spoon feel colder than a wooden spoon at the same room temperature?",
       "Explain what happens to ideal braking distance if speed doubles and the deceleration stays constant.",
       "Explain how the force required to lift a load changes in an ideal hydraulic press when the input piston area stays constant and the output piston area doubles."),
 "es":("¿Por qué una botella de plástico vacía se contrae al enfriarse si está cerrada y se puede deformar?",
       "Explica por qué una jeringa con aire sellado ofrece más resistencia al reducir el volumen.",
       "Explica por qué el agua puede hervir a menor temperatura a gran altitud y qué condición del entorno cambia."),
}
ARMS={"cpu4":None,"wide_batch":1024}
ORDERS={"en":("cpu4","wide_batch"),"es":("wide_batch","cpu4")}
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
    out=Path("evidence-1ef2-"+a.language);out.mkdir(exist_ok=True);rows=[]
    def emit(row):
        rows.append(row);print(json.dumps(row,ensure_ascii=False),flush=True)
        (out/"rows.json").write_text(json.dumps(rows,ensure_ascii=False,indent=2),encoding="utf8")
    for arm in ORDERS[a.language]:
        cold(PORT)
        batch=ARMS[arm]
        model=LocalModel(PINNED_TAG,api_port=PORT,context_size=8192,cpu_threads=4,gpu_layers=0,num_batch=batch,
                         scoped_prompt=True,native_chat=True,stream=True,reusable_prefix=True,reasoning_guard=False,prefix_clock_last=False)
        with tempfile.TemporaryDirectory(prefix="mia-1ef2-") as tmp:
            session=DesktopSession(Path(tmp)/"test.sqlite3",model=model,speech=object())
            mind=session.mind
            def respond(text):
                return session.respond(text,lambda _:None)["text"]
            try:
                session.configure(a.language,False,None)
                respond("/remember My name is Synthetic Linden.")
                respond("/es" if a.language=="es" else "/en")
                t=time.perf_counter();n=model.answer_calls
                answer=respond("¿Cómo me llamo?" if a.language=="es" else "What is my name?")
                emit(dict(arm=arm,language=a.language,phase="direct",answer=answer,
                          answer_calls=model.answer_calls-n,wall_ms=(time.perf_counter()-t)*1000,
                          passed="Synthetic Linden" in answer and model.answer_calls==n))
                mind.clear_context()
                for idx,prompt in enumerate(CASES[a.language]):
                    before=resident(PORT); prior=logs();model.last_metrics={}
                    n=model.answer_calls;t=time.perf_counter()
                    answer=respond(prompt);wall=(time.perf_counter()-t)*1000
                    cache=slot_evidence(prior,logs())
                    emit(dict(arm=arm,language=a.language,phase="cold" if idx==0 else "warm_distinct",
                              prompt=prompt,answer=answer,wall_ms=wall,answer_calls=model.answer_calls-n,case_index=idx,runner_options=dict(model.runner_options),
                              runner_load_lines=[s for s in logs()[len(prior):].splitlines() if any(k in s.lower() for k in ("batchsize","numthreads","flashattention","starting runner","--batch-size","--threads"))],
                              before_resident=bool(before),after_resident=bool(resident(PORT)),
                              metrics=dict(model.last_metrics),context=dict(mind.context_stats),
                              decision=mind.state()["last_decision"],cache=cache,pipeline=dict(session.pipeline_timings),manual_semantic_review_required=True))
            finally:session.close()
    (out/"runtime.log").write_text(logs(),encoding="utf8")
    direct=[r for r in rows if r["phase"]=="direct"];neural=[r for r in rows if r["phase"]!="direct"]
    assert len(direct)==2 and all(r["passed"] and r["wall_ms"]<1000 for r in direct)
    assert len(neural)==6 and all(r["answer_calls"]==1 and r["metrics"] and r["decision"].get("outcome")=="generated_unverified"
        and r["before_resident"]==(r["phase"]=="warm_distinct") and r["metrics"].get("output_rejection") is None for r in neural)
    assert all(r["cache"]["verified"] for r in neural),"Actual runtime cache-slot evidence unavailable; do not infer reuse from timings."
    assert all(r["cache"]["records"][0]["used"]==0 for r in neural if r["phase"]=="cold")
    print(json.dumps({"summary":[{"arm":r["arm"],"phase":r["phase"],"wall_ms":r["wall_ms"],
        "prefill_ms":r["metrics"].get("prompt_eval_duration",0)/1e6,
        "generation_ms":r["metrics"].get("eval_duration",0)/1e6,
        "runtime_cache":r["cache"]["records"][0]} for r in neural]},ensure_ascii=False),flush=True)
if __name__=="__main__":main()
