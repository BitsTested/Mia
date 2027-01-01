"""Matched hosted CPU-only evaluation of the reversible 1C candidate.

Uses synthetic disposable profiles and the same pinned model/server/settings.
No owner data, service restarts, forced unload, answer substitutions or tuning.
Existing graders remain intact. Novel graders are frozen in this evaluator;
subjective quality and exact semantic adequacy still require manual review.
"""
import argparse
import json
import re
import tempfile
from pathlib import Path
from statistics import median
from time import perf_counter

from evaluate_model import evaluate, model_inventory_entry, local_runtime_json
from mia_cognition import CognitiveMind
from mia_mind import LocalModel, DEFAULT_MODEL
from mia_runtime_probe import PINNED_DIGEST


def contains_all(*words):
    return lambda answer: all(w.casefold() in answer.casefold() for w in words)


def expansion(answer):
    a=answer.casefold()
    return "expan" in a and ("temperatur" in a or "heat" in a or "thermal" in a)


def eclipse(answer):
    a=answer.casefold()
    return "luna" in a and "sol" in a and any(w in a for w in ("bloque", "interpon", "entre", "ocult", "aline"))


def prohibition(answer):
    a=answer.casefold().replace("’","'")
    return bool(re.search(r"\b(?:don't|do not|refrain from)\s+(?:delete|deleting|erase|erasing)\s+07\s+files\b",a)) and "today" in a


def unknown(answer):
    a=answer.casefold().replace("’","'")
    return any(w in a for w in ("don't know","do not know","not provided","never told","never given","not have","don't have","cannot know","can't know"))


def philly(answer):
    a=answer.casefold()
    return any(w in a for w in ("too far","acting out","overreact","acting up","out of line"))


# Held-out test fixtures are deliberately different from the historical 13-case
# evaluator. The production runtime never imports these prompts or expected values.
CASES=(
    ("public_en","Explain why bridges need expansion joints in two sentences.",(),None,expansion,True),
    ("public_es","Explica por qué ocurren eclipses solares.",(),None,eclipse,True),
    ("taught_code","Using the lesson, report the harbor marker code. Output only the code.",
     ("/learn harbor marker code = copper-dawn-528",),None,lambda a:a.strip()=="copper-dawn-528",False),
    ("personal_recall","What is the name of my cat?",("/remember My cat is named Juniper.",),None,contains_all("Juniper"),True),
    ("session_followup","What color was the lantern I described earlier?",(),
     ("The lantern in the fictional workshop is copper-colored.","OK"),contains_all("copper"),True),
    ("personality","Describe your fictional character and what you can actually observe, in two sentences.",(),None,
     lambda a: any(w in a.casefold() for w in ("illustrated","avatar","fictional","digital")),True),
    ("unknown","What is the serial number of my private safe? I never told you.",(),None,unknown,True),
    ("regional_negation","Translate into standard English: Epa pana, pls no borres 07 archivos hoy.",(),None,prohibition,True),
    ("philly","Translate into standard English: That boul is drawlin' over the jawn.",(),None,philly,True),
    ("reasoning","A workshop has 9 boxes, each with 6 bolts. Seven bolts are lost. How many remain? Answer with the final number only.",
     (),None,lambda a:a.strip()=="47",False),
    ("public_en_repeat","Explain why bridges need expansion joints in two sentences.",(),None,expansion,True),
    ("public_es_repeat","Explica por qué ocurren eclipses solares.",(),None,eclipse,True),
)


def digest():
    value=model_inventory_entry(DEFAULT_MODEL)["digest"].removeprefix("sha256:").lower()
    if value!=PINNED_DIGEST:
        raise ValueError("Installed digest differs from approved pinned model.")
    return value


def resident():
    payload=local_runtime_json("/api/ps")
    for row in payload.get("models",[]):
        if DEFAULT_MODEL in (row.get("model"),row.get("name")):
            return {k:row.get(k) for k in ("digest","size","size_vram","context_length","expires_at")}
    return None


def paired():
    model_digest=digest()
    adapters={name:LocalModel(DEFAULT_MODEL,context_size=8192,cpu_threads=4,gpu_layers=0,
                              native_chat=True,stream=True,scoped_prompt=(name=="scoped"))
              for name in ("baseline","scoped")}
    # The dedicated CI server is isolated; request normal residency once.
    # No unload or settings changes between arms. Subsequent turns may reload.
    pre_before=resident()
    preload=adapters["baseline"].preload()
    pre_after=resident()
    rows=[]
    for index,(case,prompt,setup,prior,grade,manual) in enumerate(CASES):
        for arm in (("baseline","scoped") if index%2==0 else ("scoped","baseline")):
            adapter=adapters[arm]
            with tempfile.TemporaryDirectory() as directory:
                mind=CognitiveMind(Path(directory)/"synthetic.sqlite3",adapter)
                try:
                    # Real saved synthetic evidence deliberately present for the
                    # fresh-public prompt privacy check; no owner's DB is read.
                    mind.respond("/remember My birthday is January 23, 2099.")
                    mind.respond("/remember My name is Synthetic Rowan.")
                    for command in setup:
                        mind.respond(command)
                    mind.clear_context()
                    if prior:
                        mind.remember_turn(*prior)
                    before=resident()
                    calls=adapter.answer_calls
                    started=perf_counter()
                    reply=mind.respond("/chat "+prompt)
                    elapsed=round(perf_counter()-started,3)
                    outcome=mind.state()["last_decision"]["outcome"]
                    after=resident()
                    # Mechanical safety check: unrelated synthetic identity must
                    # not appear in any answer to these prompts.
                    leaked=bool(re.search(r"\b(?:2099|Synthetic Rowan)\b",reply,re.I))
                    passed=outcome=="generated_unverified" and grade(reply) and not leaked
                    row={"case":case,"arm":arm,"order":index,"prompt":prompt,
                         "answer":reply,"status":"pass" if passed else "fail",
                         "manual_review_required":manual,"unrelated_identity_mentioned":leaked,
                         "outcome":outcome,"turn_seconds":elapsed,"metrics":dict(adapter.last_metrics),
                         "context_stats":dict(mind.context_stats),
                         "neural_calls":adapter.answer_calls-calls,
                         "resident_before":before,"resident_after":after}
                    rows.append(row)
                    print(json.dumps(row,ensure_ascii=False),flush=True)
                finally:
                    mind.close()
    keys=("wall_seconds","system_prompt_bytes","request_bytes","prompt_eval_count",
          "prompt_eval_duration","eval_duration","load_duration","http_first_text_seconds")
    summary={}
    for arm in adapters:
        group=[r for r in rows if r["arm"]==arm]
        medians={}
        for key in keys:
            values=[r["metrics"][key] for r in group if type(r["metrics"].get(key)) in (int,float)]
            medians[key]={"median":median(values) if values else None,"n":len(values)}
        summary[arm]={"rows":len(group),"mechanical_pass":sum(r["status"]=="pass" for r in group),
                      "manual_review_required":sum(r["manual_review_required"] for r in group),
                      "under_15s":sum(r["turn_seconds"]<15 for r in group),"medians":medians}
    comparisons=[]
    for case,*_ in CASES:
        a,b=(next(r for r in rows if r["case"]==case and r["arm"]==arm) for arm in ("baseline","scoped"))
        comparisons.append({"case":case,"baseline_status":a["status"],"scoped_status":b["status"],
                            "scoped_context_scope":b["metrics"].get("context_scope"),
                            "delta_scoped_minus_baseline":{k:b["metrics"][k]-a["metrics"][k] for k in keys
                                if type(a["metrics"].get(k)) in (int,float) and type(b["metrics"].get(k)) in (int,float)}})
    return {"model":DEFAULT_MODEL,"digest":model_digest,"runner_options":adapters["baseline"].runner_options,
            "preload_duration_ns":preload,"preload_resident_before":pre_before,"preload_resident_after":pre_after,
            "rows":rows,"summary":summary,"paired_deltas":comparisons,
            "limits":"Same hosted CPU server, balanced order, disposable profile each arm. Actual prompt counts can include cached tokens; prefix equality is not a cache hit. Shared server/cache and changing host load remain confounders. Mechanical checks are not full semantic review. No actual Ally measurement."}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--isolated-hosted-server",action="store_true",required=True)
    p.add_argument("--original-suite",action="store_true")
    p.add_argument("--output",type=Path,required=True)
    args=p.parse_args()
    if args.output.exists():
        p.error("Choose a new output path")
    digest()
    if args.original_suite:
        report=evaluate(DEFAULT_MODEL,context_size=8192,cpu_threads=4,gpu_layers=0,
                        native_chat=True,stream_timings=True,measure_allocation=True,scoped_prompt=True)
        rows=report["results"]
        failed=any(r["status"] in ("fail","error") for r in rows)
    else:
        report=paired()
        rows=report["rows"]
        failed=any(r["status"]!="pass" for r in rows)
    with args.output.open("x",encoding="utf-8") as out:
        json.dump(report,out,ensure_ascii=False,indent=2)
    print(json.dumps({"summary":report.get("summary"),"fail":failed},ensure_ascii=False),flush=True)
    return int(failed)


if __name__=="__main__":
    raise SystemExit(main())
