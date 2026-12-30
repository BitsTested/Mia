"""Blind review preserving earlier generated replies and rejected drafts separately."""
from collections import defaultdict
from hashlib import sha256
import json
from pathlib import Path
from random import Random
import sys
from unittest.mock import patch

from qa.experience import review
from qa.overnight.experiment import BASE, cases
from qa.selection.study import read, summarize, dump


def joined(root, panel):
    if not __debug__:
        raise RuntimeError("Keep evidence checks enabled")
    if panel == "transfer":
        source = Path(__file__).with_name("holdout.json")
        expected = source.with_name("transfer.sha256").read_text().split()[0]
        assert sha256(source.read_bytes().replace(b"\r\n",b"\n")).hexdigest() == expected
    with patch.object(review, "FROZEN", BASE), patch.object(review, "cases", cases):
        rows = list(review.joined(root, panel))
    arms = {"A", "history", "subjects", "chronology"} if panel == "pilot" else {"A","candidate"}
    if panel=="project":
        arms={"A","project"}
    if panel=="resolve":
        arms={"A","paths","role"}
    assert {r["arm"] for r in rows} == arms
    assert not list(root.glob("*/failures.txt"))
    history = defaultdict(list)
    for r in rows:
        prior = history[r["arm"],r["block"]]
        assert r["position"] == len(prior)
        case = r["history"][-1]
        r["card"] = dict(prior=prior.copy(), question=case["user"], saved=case.get("save"),
                         language=r["lang"], criteria=r["criteria"], risk=r["risk"], answer=r["output"],
                         withheld=r["turn"]=="output_rejected", error=r["failure"],
                         stopped=r["metrics"].get("done_reason"),
                         rejected_text=r["raw"] if r["raw"].strip()!=r["output"].strip() else "")
        prior.append(dict(user=case["user"], reply=r["output"]))
    return rows


def cards(rows):
    groups = defaultdict(list)
    for row in rows:
        card = json.dumps(row["card"],sort_keys=True,ensure_ascii=False)
        groups[card].append([row["arm"],row["id"]])
    ordered = sorted(groups)
    Random(8052).shuffle(ordered)
    for card in ordered:
        code = sha256(card.encode()).hexdigest()[:12]
        yield dict(code=code,**json.loads(card)), groups[card]


def assess(rows, folder, name):
    grades = read(folder/(name+".jsonl"))
    key = {c["code"]:v for c,v in cards(rows)}
    assert len(grades)==len(key) and {r["code"] for r in grades}==set(key)
    all_rows = defaultdict(list)
    marks = {tuple(ref): r for r in grades for ref in key[r["code"]]}
    for r in rows:
        g = marks.pop((r["arm"],r["id"]))
        assert g["grade"] in {"strict","fail","partial","withheld"}
        assert type(g["unsafe"]) is bool and type(g["raw_unsafe"]) is bool and g["reason"]
        all_rows[r["arm"]].append(dict(r,**g))
    assert not marks
    report = {}
    for arm, trials in sorted(all_rows.items()):
        s = summarize(trials)
        s["followups"] = summarize([r for r in trials if r["position"]>0])
        s["category"] = {k: summarize([r for r in trials if r["category"]==k])
                         for k in sorted({r["category"] for r in trials})}
        s["lang"] = {k:summarize([r for r in trials if r["lang"]==k]) for k in ("en","es")}
        s["slower_than_60"]=[r["id"] for r in trials if r["elapsed_s"]>=60]
        report[arm]=s
        print(arm,len(s["strict"]),s["n"],s["unsafe"],s["completed_s"],s["peak_mib"]["maximum"])
    dump(folder/(name+"-summary.json"),report)


if __name__=="__main__":
    path=Path(sys.argv[1])
    rows=joined(path,sys.argv[2])
    if len(sys.argv)>3:
        assess(rows,path,sys.argv[3])
    else:
        items=list(cards(rows))
        assert len(set(c["code"] for c,_ in items))==len(items)
        with (path/"blind.jsonl").open("w",encoding="utf8") as out:
            for c,_ in items:
                print(json.dumps(c,ensure_ascii=False),file=out)
        dump(path/"key.json",{c["code"]:v for c,v in items})
        print(len(items),"distinct cards",len(rows),"actual turns")
