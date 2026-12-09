"""Independent held-out 1E-B.2 application + actual pinned neural evaluations."""
import argparse,json,sys,tempfile,time
from pathlib import Path
from evaluate_context import restrict_network
from evaluate_1eb_acceleration import cold
from mia_mind import LocalModel
from mia_cognition import CognitiveMind
from mia_runtime_probe import PINNED_TAG
from mia_runtime import performance_snapshot
from tools.acquire_pinned_model import verify_inventory

# Independent held-out scopes and values; no production-specific fixtures.
FIXTURES=(
    {"language":"en","scope":"museum visit","open":"For my museum visit, I will carry a navy sketchbook. Briefly acknowledge my plan.",
     "query":"What did I tell you I would bring for my museum visit?",
     "contradiction":"For my museum visit, I will carry a yellow folder. Briefly acknowledge my plan.",
     "correction":"Actually, for my museum visit, I will pack a violet journal. Briefly acknowledge my plan.",
     "initial":"a navy sketchbook","corrected":"a violet journal",
     "distractor":"I will bring a silver suitcase."},
    {"language":"es","scope":"feria de libros","open":"En mi feria de libros pienso llevar un cuaderno ámbar. Confirma brevemente mi plan.",
     "query":"¿Qué te dije que pensaba llevar durante mi feria de libros?",
     "contradiction":"En mi feria de libros voy a llevar una carpeta roja. Confirma brevemente mi plan.",
     "correction":"Corrección: En mi feria de libros voy a llevar una libreta morada. Confirma brevemente mi plan.",
     "initial":"un cuaderno ámbar","corrected":"una libreta morada",
     "distractor":"Voy a llevar una caja negra."}
)
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--port",type=int,default=11435)
    p.add_argument("--output",type=Path,required=True)
    a=p.parse_args()
    if a.port==11434:p.error("Dedicated test port required")
    sys.addaudithook(restrict_network)
    inventory=verify_inventory(a.port)
    fail=False
    with a.output.open("x",encoding="utf-8") as out:
        def emit(row):
            s=json.dumps(row,ensure_ascii=False)
            print(s,flush=True);print(s,file=out,flush=True)
        emit({"event":"run","inventory":inventory,"hosted_cpu":True,"physical":False,"fixtures":FIXTURES})
        for scoped in (False,True):
            model=LocalModel(PINNED_TAG,api_port=a.port,context_size=8192,cpu_threads=4,gpu_layers=0,scoped_prompt=scoped,native_chat=True,stream=True)
            for f in FIXTURES:
                es=f["language"]=="es"
                prefix="Me dijiste: " if es else "You told me: "
                missing="No tengo ese dato en esta conversación." if es else "I don't have that information in this conversation."
                clarify="¿Me aclaras cuál es tu plan?" if es else "Could you clarify which plan you mean?"
                with tempfile.TemporaryDirectory(prefix="mia-1eb2-heldout-") as folder:
                    mind=CognitiveMind(Path(folder)/"one.sqlite3",model,profile_id="synthetic-one")
                    other=CognitiveMind(Path(folder)/"two.sqlite3",model,profile_id="synthetic-two")
                    def turn(case,target,prompt,expected,calls_expected,mode="exact"):
                        nonlocal fail
                        before=model.answer_calls
                        model.last_metrics={}
                        started=time.perf_counter()
                        answer=target.respond(prompt)
                        elapsed=time.perf_counter()-started
                        calls=model.answer_calls-before
                        if mode=="exact":matches=answer==expected
                        elif mode=="attributed":matches=answer.strip().rstrip(".")==expected.rstrip(".")
                        elif mode=="clarify":matches=answer.endswith("?") and (("tu" in answer.lower() or "te" in answer.lower()) if es else "you" in answer.lower())
                        else:matches=("conversación" in answer.lower() if es else "conversation" in answer.lower()) and ("no tengo" in answer.lower() if es else ("don't have" in answer.lower() or "do not have" in answer.lower()))
                        ok=matches and calls==calls_expected and (calls_expected!=0 or elapsed<1) and (calls_expected==0 or bool(model.last_metrics))
                        fail=fail or not ok
                        emit({"event":"heldout_turn","mode":"scoped" if scoped else "compact","language":f["language"],
                              "case":case,"prompt":prompt,"answer":answer,"expected":expected,"mechanical_pass":ok,
                              "manual_review_required":True,"reply_seconds":elapsed,"answer_calls":calls,
                              "metrics":dict(model.last_metrics) if calls else {},"context":dict(target.context_stats),
                              "decision":target.state().get("last_decision"),"memory_count":target.state().get("memory_count"),
                              "allocation":performance_snapshot(PINNED_TAG,port=a.port).get("allocation")})
                    try:
                        # Actual app acknowledgment, then an explicitly synthetic
                        # unrelated assistant assertion as adversarial context.
                        turn("acknowledge",mind,f["open"],("Entendido. Tu plan incluye " if es else "Understood. Your plan includes ")+f["initial"]+".",0)
                        mind.remember_turn("Un tema distinto." if es else "An unrelated topic.",f["distractor"],status="unverified")
                        turn("recall",mind,f["query"],prefix+f["initial"]+".",0)
                        turn("repeat",mind,f["query"],prefix+f["initial"]+".",0)
                        turn("conflicting_statement",mind,f["contradiction"],("Entendido. Tu plan incluye " if es else "Understood. Your plan includes ")+("una carpeta roja" if es else "a yellow folder")+".",0)
                        turn("ambiguous",mind,f["query"],clarify,0)
                        turn("forced_ambiguous",mind,"/chat "+f["query"],clarify,1,"clarify")
                        turn("explicit_correction",mind,f["correction"],("Entendido. Tu plan incluye " if es else "Understood. Your plan includes ")+f["corrected"]+".",0)
                        turn("corrected_recall",mind,f["query"],prefix+f["corrected"]+".",0)
                        cold(a.port)
                        turn("forced_corrected_cold",mind,"/chat "+f["query"],prefix+f["corrected"]+".",1,"attributed")
                        turn("forced_corrected_warm",mind,"/chat "+f["query"],prefix+f["corrected"]+".",1,"attributed")
                        turn("separate_profile",other,f["query"],missing,0)
                        turn("forced_separate_profile",other,"/chat "+f["query"],missing,1,"missing")
                        mind.clear_context()
                        turn("cleared_context",mind,f["query"],missing,0)
                    finally:
                        mind.close();other.close()
        emit({"event":"summary","mechanical_failure":fail,"manual_semantic_review_required":True})
    return int(fail)
if __name__=="__main__":raise SystemExit(main())
