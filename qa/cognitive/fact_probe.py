"""Deterministic paired evidence tests on synthetic statements, without model calls."""
from pathlib import Path
import json
from random import Random
from statistics import median
import sys
from time import perf_counter_ns

sys.path.insert(0,str(Path(__file__).resolve().parents[2]))

from cognitive_lab.facts import report, ownership_issue
from cognitive_lab.workspace import Workspace


def main():
    roles = [
        ("I packed my spare jacket.", "You packed your spare jacket."),
        ("I walked along my usual route.", "You walked along your usual route."),
        ("My sketchbook is in the attic.", "Your sketchbook is in the attic."),
        ("I work in a museum.", "You work in a museum."),
        ("I was wearing my navy scarf.", "You were wearing your navy scarf."),
        ("I always leave my satchel at home.", "You always leave your satchel at home."),
        ("Compré mi chaqueta ayer.", "Compraste tu chaqueta ayer."),
        ("Los viernes toco el violín.", "Los viernes tocas el violín."),
        ("Mi mochila es verde.", "Tu mochila es verde."),
        ("Guardé mis documentos en casa.", "Guardaste tus documentos en casa."),
        ("Encontré un libro en mi terraza.", "Encontraste un libro en tu terraza."),
        ("Los lunes nado en el lago.", "Los lunes nadas en el lago."),
    ]
    rows = []
    for raw,expected in roles:
        c = report(raw)
        rows.append(dict(report=raw,expected=expected,rendered=c.text,matched=expected==c.text,
                         false_claim_detected=bool(ownership_issue(raw,[c])),
                         correct_claim_rejected=bool(ownership_issue(expected,[c]))))
    counts = []
    rng = Random(9602)
    for i in range(48):
        a,b,c = rng.sample(range(2,18),3)
        if i%2:
            initial = f"I have {a} blue tickets and {b} red tickets."
        else:
            initial = f"Tengo {a} boletos azules y {b} boletos rojos."
        correction = (f"Corrección, {c} boletos rojos. ¿Cuántos en total?" if i%4 in (1,2)
                      else f"Correction: {c} red tickets. How many altogether?")
        modes = ["revision",None]
        rng.shuffle(modes)
        for ablate in modes:
            w = Workspace(phase2=True,ablate=ablate)
            w.finish(initial,w.prepare(initial,None,{}),"")
            t = perf_counter_ns()
            p = w.prepare(correction,None,{})
            elapsed = (perf_counter_ns()-t)/1000
            contents = p.messages[-1]["content"]
            counts.append(dict(case=i,ablate=ablate,initial=initial,correction=correction,
                               expected=a+c,prompt=contents,evidence_bytes=p.audit["bytes"],
                               intact=str(a) in contents and str(c) in contents,
                               old_omitted=initial not in contents,checked=f"Sum={a+c}" in contents,
                               prep_us=round(elapsed,1)))
    summary={}
    for mode in ("revision",None):
        cases=[r for r in counts if r["ablate"]==mode]
        summary[mode or "complete"]=dict(n=len(cases),
                 **{k:sum(r[k] for r in cases) for k in ("intact","old_omitted","checked")},
                 **{f"median_{k}":median(r[k] for r in cases) for k in ("prep_us","evidence_bytes")})
    result=dict(seed=9602,neural_calls=0,role_checks=rows,summary=summary,quantity_checks=counts)
    print(json.dumps(result,ensure_ascii=False,indent=2))


if __name__=="__main__":
    main()
