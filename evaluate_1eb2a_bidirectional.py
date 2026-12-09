"""1E-B.2A live bidirectional attribution; exact answer and call evidence."""
import argparse,json,sys,tempfile,time
from pathlib import Path
from evaluate_context import restrict_network
from evaluate_1eb2_attribution import FIXTURES as OLD
from mia_cognition import CognitiveMind
from mia_mind import LocalModel
from mia_plan_testimony import plan_statement
from mia_runtime_probe import PINNED_TAG
from mia_runtime import performance_snapshot
from tools.acquire_pinned_model import verify_inventory

FIXTURES=(
    dict(lang="en",scope="studio rehearsal",
         user="For my studio rehearsal, I will pack a linen notebook.",
         assistant="For my studio rehearsal, I will pack a jade pencil.",
         user_corrected="Correction: For my studio rehearsal, I will pack a blue folder.",
         assistant_conflict="For my studio rehearsal, I will pack a wooden flute.",
         assistant_corrected="Correction: For my studio rehearsal, I will pack a paper score.",
         user_q="What did I say I would bring to my studio rehearsal?",
         own_q="What did you say you would bring to your studio rehearsal?",
         user_v="a linen notebook", own_v="a jade pencil", user_c="a blue folder",own_c="a paper score",
         user_prefix="You told me: ", own_prefix="I previously said: ",
         own_clarify="Which of my earlier statements do you mean?",
         missing="I don't have that information in this conversation."),
    dict(lang="es",scope="taller de arte",
         user="En mi taller de arte voy a llevar un pincel amarillo.",
         assistant="En mi taller de arte voy a llevar una caja turquesa.",
         user_corrected="Corrección: En mi taller de arte voy a llevar un cuaderno gris.",
         assistant_conflict="En mi taller de arte voy a llevar una bandeja blanca.",
         assistant_corrected="Corrección: En mi taller de arte voy a llevar una esponja violeta.",
         user_q="¿Qué te dije que iba a llevar en mi taller de arte?",
         own_q="¿Qué me dijiste que ibas a llevar en tu taller de arte?",
         user_v="un pincel amarillo",own_v="una caja turquesa",user_c="un cuaderno gris",own_c="una esponja violeta",
         user_prefix="Me dijiste: ",own_prefix="Yo dije anteriormente: ",
         own_clarify="¿A cuál de mis declaraciones anteriores te refieres?",
         missing="No tengo ese dato en esta conversación.")
)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--port",type=int,default=11435)
    p.add_argument("--output",type=Path,required=True)
    args=p.parse_args()
    if args.port==11434:p.error("Dedicated synthetic test port required")
    sys.addaudithook(restrict_network)
    inventory=verify_inventory(args.port)
    failures=0
    with args.output.open("x",encoding="utf-8") as out:
        def emit(row):
            line=json.dumps(row,ensure_ascii=False)
            print(line,flush=True);print(line,file=out,flush=True)
        emit({"event":"run","inventory":inventory,"physical":False,"fixtures":FIXTURES})
        for scoped in (False,True):
            mode="scoped" if scoped else "compact"
            model=LocalModel(PINNED_TAG,api_port=args.port,context_size=8192,cpu_threads=4,gpu_layers=0,
                             scoped_prompt=scoped,native_chat=True,stream=True)
            for f,old in zip(FIXTURES,OLD):
                es=f["lang"]=="es"
                with tempfile.TemporaryDirectory(prefix="mia-1eb2a-") as folder:
                    mind=CognitiveMind(Path(folder)/"one.sqlite3",model,profile_id="synthetic-one")
                    other=CognitiveMind(Path(folder)/"two.sqlite3",model,profile_id="synthetic-two")
                    def fixture(target,user,assistant):
                        target.remember_turn(user,assistant,status="unverified")
                        emit({"event":"synthetic_fixture","mode":mode,"language":f["lang"],"user":user,"assistant":assistant})
                    def turn(case,target,prompt,expected,calls_expected,strict=True):
                        nonlocal failures
                        before=model.answer_calls
                        model.last_metrics={}
                        started=time.perf_counter()
                        answer=target.respond(prompt)
                        elapsed=time.perf_counter()-started
                        calls=model.answer_calls-before
                        matches=answer.strip().rstrip(".")==expected.rstrip(".")
                        ok=matches and calls==calls_expected and (elapsed<1 if calls_expected==0 else bool(model.last_metrics))
                        failures+=int(not ok)
                        emit({"event":"turn","mode":mode,"language":f["lang"],"case":case,"prompt":prompt,
                              "expected":expected,"answer":answer,"mechanical_pass":ok,"manual_review_required":True,
                              "reply_seconds":elapsed,"answer_calls":calls,"metrics":dict(model.last_metrics) if calls else {},
                              "context":dict(target.context_stats),"decision":target.state().get("last_decision"),
                              "memory_count":target.state().get("memory_count"),"allocation":performance_snapshot(PINNED_TAG,port=args.port).get("allocation")})
                        return answer
                    try:
                        u,o=f["user_q"],f["own_q"]
                        up,op=f["user_prefix"],f["own_prefix"]
                        # Real generated assistant source, never substitute a fixture on failure.
                        fixture(mind,f["user"],"Entendido." if es else "Understood.")
                        opening=("/chat Para un ejercicio ficticio, escribe exactamente esta frase sin comillas: " if es else
                                 "/chat For a fictional exercise, write exactly this sentence without quotation marks: ")+f["assistant"]
                        turn("actual_assistant_statement",mind,opening,f["assistant"],1)
                        turn("actual_assistant_recall",mind,o,op+f["own_v"]+".",0)
                        turn("actual_operator_recall",mind,u,up+f["user_v"]+".",0)
                        # Separate controlled synthetic evidence, explicitly marked.
                        mind.clear_context()
                        fixture(mind,f["user"],f["assistant"])
                        for i in range(2):
                            turn("user_repeat_"+str(i),mind,u,up+f["user_v"]+".",0)
                            turn("own_repeat_"+str(i),mind,o,op+f["own_v"]+".",0)
                        turn("forced_user",mind,"/chat "+u,up+f["user_v"]+".",1)
                        turn("forced_own",mind,"/chat "+o,op+f["own_v"]+".",1)
                        fixture(mind,f["user_corrected"],"Entendido." if es else "Understood.")
                        turn("user_corrected",mind,u,up+f["user_c"]+".",0)
                        turn("own_unchanged",mind,o,op+f["own_v"]+".",0)
                        fixture(mind,"Otro tema." if es else "Another topic.",f["assistant_conflict"])
                        turn("own_ambiguous",mind,o,f["own_clarify"],0)
                        turn("forced_own_ambiguous",mind,"/chat "+o,f["own_clarify"],1)
                        fixture(mind,"Otro tema." if es else "Another topic.",f["assistant_corrected"])
                        turn("own_corrected",mind,o,op+f["own_c"]+".",0)
                        turn("forced_own_corrected",mind,"/chat "+o,op+f["own_c"]+".",1)
                        turn("user_unchanged",mind,u,up+f["user_c"]+".",0)
                        turn("isolated_own",other,o,f["missing"],0)
                        turn("forced_isolated_own",other,"/chat "+o,f["missing"],1)
                        mind.clear_context()
                        turn("cleared_own",mind,o,f["missing"],0)
                        # Original demonstrated ambiguous query; exact clarification,
                        # not loose keyword acceptance of invented labels.
                        fixture(mind,old["open"],"Entendido." if es else "Understood.")
                        fixture(mind,old["contradiction"],"Entendido." if es else "Understood.")
                        clarify="¿Me aclaras cuál es tu plan?" if es else "Could you clarify which plan you mean?"
                        turn("original_forced_ambiguity",mind,"/chat "+old["query"],clarify,1)
                    finally:
                        mind.close();other.close()
        emit({"event":"summary","mechanical_failures":failures,"manual_review_required":True})
    return int(bool(failures))
if __name__=="__main__":raise SystemExit(main())
