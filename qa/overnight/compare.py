"""Compare only paired runs. Separate identical prompts and output changes from direct effects."""
import json
from pathlib import Path
import sys

from qa.foundation.report import distribution
from qa.overnight.review import joined
from qa.selection.study import read

FINAL = "5e81243bf9a697a7c3e0e8f2573789fb031f4c99"


def compare(folder, panel, reader):
    if not __debug__:
        raise ValueError("Keep integrity checks on")
    heads = [read(p)[0] for p in folder.glob("*/*.jsonl")]
    expected = "5c396092dcdf7955ab6771fd2e6245fbbd88be9d" if panel=="stress" else FINAL
    assert all(r["harness"]==expected for r in heads)
    arms = {}
    for r in joined(folder, panel):
        arms.setdefault(r["arm"], {})[r["id"]] = r
    a,b = arms["A"],arms["candidate"]
    assert a.keys()==b.keys()
    summary=json.loads((folder/(reader+"-summary.json")).read_bytes())
    ids = sorted(a)
    results = {}
    for i in ids:
        x,y = a[i],b[i]
        if x["calls"]==y["calls"]==1:
            req, trial = x["request"],y["request"]
            def settings(body):
                return {k:v for k,v in body.items() if k not in ("messages","prompt")}
            assert settings(req)==settings(trial)
            def users(body):
                return [r for r in body["messages"] if r["role"]!="assistant"]
            group = ("user_or_system" if users(req)!=users(trial) else
                     "history_only" if req!=trial else "identical_input")
        else:
            group = "other"
        results[i] = dict(group=group,changed_reply=x["output"]!=y["output"],
                          strict_delta=int(i in summary["candidate"]["strict"])-int(i in summary["A"]["strict"]),
                          old_critical=i in summary["A"]["unsafe"],new_critical=i in summary["candidate"]["unsafe"])
    def cohort(group):
        subset=[k for k in ids if results[k]["group"]==group]
        def measurements(rows):
            return dict(n=len(subset),checked=distribution(rows[i]["elapsed_s"] for i in subset),
                        fresh=distribution(rows[i]["metrics"]["prompt_eval_count"] for i in subset),
                        answers_accepted=sum(i in summary[rows[subset[0]]["arm"]]["strict"] for i in subset))
        return dict(ids=subset,A=measurements(a),candidate=measurements(b))
    return dict(turns=results,
                changed=[i for i in ids if results[i]["changed_reply"]],
                gained=[i for i in ids if results[i]["strict_delta"]>0],
                lost=[i for i in ids if results[i]["strict_delta"]<0],
                subsets={group:cohort(group) for group in sorted({r["group"] for r in results.values()}-{"other"})})


if __name__=="__main__":
    print(json.dumps(compare(Path(sys.argv[1]), *sys.argv[2:]),indent=2))
