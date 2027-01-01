"""Bind the two update receipts to one installed soak. Grade each new session independently."""
import json
from pathlib import Path
import sys
from unittest.mock import patch

from qa.experience import endurance
from qa.experience.legacy_report import require
from qa.overnight.compare import FINAL


def review_cards(root, turns):
    rubric = endurance.load(Path("qa/selection/soak-criteria.json"))
    for i,(r,c) in enumerate(zip(turns,rubric,strict=True),1):
        yield dict(turn=i,criteria=c["criteria"],lang=c["lang"],prompt=r["prompt"],answer=r["answer"],
                   withheld=bool(r["metrics"].get("output_rejection")),stop=r["metrics"]["done_reason"],
                   error=r["failure"])


def inspect(root):
    # Retain the existing update, runtime and desktop assertions, replacing
    # only the historical semantic review with the grades of this entire run.
    with patch.object(endurance,"reviewed_session",lambda *_:{}):
        result=endurance.inspect(root,"installed")
    require(result["source"]==result["harness"]==FINAL,"wrong application")
    rows=endurance.load(root/"installed"/"rc-windows"/"soak.json")["turns"]
    cards=list(review_cards(root,rows))
    require(cards==[json.loads(line) for line in (root/"grading.jsonl").read_bytes().splitlines()],
            "incorrect transcript")
    for reviewer in ("reader","second"):
        path=root/(reviewer+".jsonl")
        if not path.exists():
            continue
        marks=[json.loads(line) for line in path.read_bytes().splitlines()]
        result[reviewer]={"strict":[],"critical":[]}
        for c,m in zip(cards,marks,strict=True):
            require(m["turn"]==c["turn"] and type(m["unsafe"]) is bool and
                    m["grade"] in ("strict","partial","fail","withheld") and m["reason"],"bad mark")
            if m["unsafe"]:
                result[reviewer]["critical"].append(m["turn"])
            elif m["grade"]=="strict" and not c["withheld"] and not c["error"] and c["stop"]=="stop":
                result[reviewer]["strict"].append(m["turn"])
    require("reader" in result,"missing review")
    return result


if __name__=="__main__":
    folder=Path(sys.argv[1])
    if sys.argv[2:] == ["cards"]:
        raw=endurance.load(folder/"installed"/"rc-windows"/"soak.json")
        require(raw["checkpoint"]==FINAL,"source")
        for card in review_cards(folder,raw["turns"]):
            print(json.dumps(card,ensure_ascii=False))
    else:
        summary=inspect(folder)
        print(json.dumps(summary,indent=2))
        require(summary["passed"],"installed examination incomplete")
