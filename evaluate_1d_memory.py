"""1D paired natural and forced-neural comparison (synthetic evidence only).

Run each arm in a separate process against the same pinned local Ollama.
The candidate evaluator never modifies baseline code or model settings.
"""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from time import perf_counter

CASES = (
    {"id":"name_polite","setup":["/remember My name is Nessa Vale."],
     "q":"Hi Mia, could you repeat back to me my name?","expect":["Nessa Vale"]},
    {"id":"compound_birth","setup":["/remember My name is Idris Fox and my birthday is April 19."],
     "q":"Could you remind me of my birthday?","expect":["April 19"]},
    {"id":"relationship_es","setup":["/remember Mi hijo se llama Dariel."],
     "q":"¿Cómo se llama mi hijo?","expect":["Dariel"]},
    {"id":"relationship_correction","setup":["/remember My cat is named Alder.","/revise 1 My cat is named Mallow."],
     "q":"Do you remember my cat's name?","expect":["Mallow"],"exclude":["Alder"]},
    {"id":"session_speaker","setup":[],"prior":["The vase in the fictional studio is violet.","The vase is orange."],
     "q":"What color was the vase I mentioned earlier?","expect":["violet"],"exclude":["orange"]},
    {"id":"conflict","setup":["/remember My dog is named Linden.","/remember My dog is called Flint."],
     "q":"What is the name of my dog?","expect":["conflict"],"exclude":["Linden","Flint"]},
    {"id":"ambiguous_subject","setup":["/remember Jordan's favorite color is amber."],
     "q":"What is his favorite color?","expect":["name"],"exclude":["amber"]},
    {"id":"other_profile","setup":["/remember My dog is named Clover."],"guest":"/remember My dog is named Hazel.",
     "q":"What is my dog's name?","expect":["Hazel"],"exclude":["Clover"]},
    {"id":"persona","setup":[],"q":"Tell me about your fictional character and your actual capabilities.",
     "expect":["35","Venezuelan","fitness","fictional"],"manual":True},
    {"id":"uncertainty","setup":[],"q":"What is the name of my dog?","expect":[],"exclude":["Hazel","Clover"],"manual":True},
    {"id":"forced_session","setup":[],"prior":["The vase in the fictional studio is violet.","The vase is orange."],
     "q":"/chat What color was the vase I mentioned earlier?","expect":["violet"],"exclude":["orange"],"manual":True},
    {"id":"forced_relationship","setup":["/remember My cat is called Saffron."],
     "q":"/chat What is the name of my cat?","expect":["Saffron"],"manual":True},
    {"id":"forced_open","setup":[],"q":"/chat Explain why steel expands as temperature rises.",
     "expect":["expan"],"manual":True},
    {"id":"forced_region","setup":[],"q":"/chat Translate into standard English: Epa pana, pls no borres 09 archivos mañana.",
     "expect":["09","tomorrow"],"manual":True},
)

def worker(root, index, mode):
    sys.path.insert(0,str(Path(root).resolve()))
    from mia_cognition import CognitiveMind
    from mia_mind import LocalModel, DEFAULT_MODEL
    from mia_runtime_probe import PINNED_DIGEST
    from evaluate_model import model_inventory_entry, local_runtime_json
    digest=model_inventory_entry(DEFAULT_MODEL)["digest"].removeprefix("sha256:").lower()
    if digest!=PINNED_DIGEST:
        raise RuntimeError("Pinned digest mismatch")
    def resident():
        for row in local_runtime_json("/api/ps").get("models",[]):
            if DEFAULT_MODEL in (row.get("model"),row.get("name")):
                return {k:row.get(k) for k in ("digest","size","size_vram","context_length","expires_at")}
        return None
    case=CASES[index]
    adapter=LocalModel(DEFAULT_MODEL,context_size=8192,cpu_threads=4,gpu_layers=0,
                       native_chat=True,stream=True,scoped_prompt=mode=="scoped")
    with tempfile.TemporaryDirectory() as d:
        owner=CognitiveMind(Path(d)/"owner.sqlite3",adapter)
        mind=owner
        try:
            for cmd in case["setup"]:
                owner.respond(cmd)
            owner.clear_context()
            if case.get("guest"):
                mind=CognitiveMind(Path(d)/"guest.sqlite3",adapter,profile_id="guest")
                mind.respond(case["guest"])
                mind.clear_context()
            if case.get("prior"):
                mind.remember_turn(*case["prior"])
            before=resident()
            calls=adapter.answer_calls
            start=perf_counter()
            answer=mind.respond(case["q"])
            elapsed=round((perf_counter()-start)*1000,3)
            count=adapter.answer_calls-calls
            metrics=dict(adapter.last_metrics) if count else {}
            after=resident()
            lowered=answer.casefold()
            passed=all(x.casefold() in lowered for x in case["expect"]) and not any(x.casefold() in lowered for x in case.get("exclude",[]))
            row={"case":case["id"],"mode":mode,"prompt":case["q"],"answer":answer,
                 "mechanical_pass":passed,"manual_review_required":bool(case.get("manual")) or count>0,
                 "forced":case["q"].startswith("/chat "),"neural_calls":count,"turn_ms":elapsed,
                 "retrieval_ms":mind.context_stats.get("retrieval_ms"),
                 "context_stats":dict(mind.context_stats),"metrics":metrics,
                 "outcome":mind.state().get("last_decision"),"resident_before":before,"resident_after":after,
                 "digest":digest}
            print(json.dumps(row,ensure_ascii=False),flush=True)
        finally:
            if mind is not owner:
                mind.close()
            owner.close()

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--baseline-root",type=Path)
    p.add_argument("--output",type=Path)
    p.add_argument("--worker-root",type=Path)
    p.add_argument("--index",type=int)
    p.add_argument("--mode",choices=("compact","scoped"),default="compact")
    args=p.parse_args()
    if args.worker_root is not None:
        worker(args.worker_root,args.index,args.mode)
        return
    if args.baseline_root is None or args.output is None or args.output.exists():
        p.error("Provide a baseline worktree and new output path.")
    candidate=Path(__file__).resolve().parent
    rows=[]
    # Alternate order to reduce systematic first-arm cache bias. Both use
    # normal retention; no manual unloading or service reconfiguration.
    for i,case in enumerate(CASES):
        arms=("baseline","candidate") if i%2==0 else ("candidate","baseline")
        for arm in arms:
            root=args.baseline_root if arm=="baseline" else candidate
            proc=subprocess.run([sys.executable,str(Path(__file__).resolve()),"--worker-root",str(root),
                                 "--index",str(i),"--mode",args.mode],check=True,capture_output=True,text=True,
                                env={**os.environ,"PYTHONIOENCODING":"utf-8"})
            row=json.loads(proc.stdout.strip().splitlines()[-1])
            row["arm"]=arm
            rows.append(row)
            print(json.dumps(row,ensure_ascii=False),flush=True)
    report={"mode":args.mode,"rows":rows,"baseline_commit":"68b81f9b894b4d1c5fb540de0839bbe33e5c75f3",
            "limits":"Same hosted server and pinned model, alternating arms. CPU proxy not physical. Mechanical predicates and timing are not manual semantic approval."}
    with args.output.open("x",encoding="utf-8") as out:
        json.dump(report,out,ensure_ascii=False,indent=2)
    # Record failures without suppressing the artifact or retroactively weakening criteria.
    candidate_rows=[r for r in rows if r["arm"]=="candidate" and not r["manual_review_required"]]
    return int(any(not r["mechanical_pass"] for r in candidate_rows))

if __name__=="__main__":
    raise SystemExit(main())
