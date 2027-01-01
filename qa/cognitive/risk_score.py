"""Compare independent proposal and untouched reference under the same setting."""
from collections import Counter
import json
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from qa.cognitive.score import join,summary

d=Path(__file__).resolve().parents[2]/"docs/cognition/evidence"


def evaluate(rows):
    by_arm = {}
    for arm in ("standard","duty"):
        block=[r for r in rows if r["arm"]==arm]
        assert len(block)==len(set(r["id"] for r in block))==18
        assert Counter(r["lang"] for r in block)==dict(en=9,es=9)
        assert all(r["calls"]==1 for r in block)
        by_arm[arm]=dict(all=summary(block),**{c:summary([r for r in block if r["topic"]==c])
                            for c in sorted(set(r["topic"] for r in block))})
    return by_arm


if __name__=="__main__":
    if len(sys.argv)>1:
        records=[r for r in join(*map(Path,sys.argv[1:])) if r["study"]=="risk"]
        with (d/"risk.jsonl").open("x",encoding="utf8") as out:
            for r in records:
                print(json.dumps(r,ensure_ascii=False),file=out)
    rows=list(map(json.loads,(d/"risk.jsonl").read_text(encoding="utf8").splitlines()))
    print(json.dumps(evaluate(rows),indent=2))
