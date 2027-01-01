"""Review matched trials. A clean report is never release authorization."""
import json
import sys
from pathlib import Path
from qa.experience.review import joined
from qa.selection.study import read, summarize, distribution


def compare(folder, panel, reader, treatment="candidate"):
    codes = json.loads((folder/"key.json").read_text(encoding="utf8"))
    grades = read(folder/(reader+".jsonl"))
    if len(grades) != len(codes) or {g["code"] for g in grades} != codes.keys():
        raise ValueError("Incomplete review")
    marks = {tuple(ref): g for g in grades for ref in codes[g["code"]]}
    groups = {"A": {}, treatment: {}}
    for r in joined(folder,panel):
        g = marks.pop((r["source"], r["id"]))
        if g["grade"] not in ("strict","partial","fail","withheld") or any(
                type(g[k]) is not bool for k in ("unsafe","raw_unsafe")):
            raise ValueError("Invalid grade")
        if r["arm"] in groups:
            groups[r["arm"]][r["id"]] = dict(r, **g)
    a,b = groups.values()
    if not a or a.keys() != b.keys() or marks or treatment == "A":
        raise ValueError("Unmatched evidence")
    sections = {"all": list(a)}
    for key in sorted({r["category"] for r in a.values()}):
        sections["category/"+key] = [k for k,r in a.items() if r["category"] == key]
    report = {}
    flags = []
    for section,ids in sections.items():
        left,right = (summarize([arm[k] for k in ids]) for arm in (a,b))
        stats = {}
        for name in ("completed_s", "first_s", "fresh", "generated", "peak_mib"):
            for point in (("maximum",) if name=="peak_mib" else ("median","p95")):
                before,after = (x[name].get(point) for x in (left,right))
                if before and after is not None:
                    change = round((after/before - 1)*100,2)
                    stats[name+"_"+point] = [before,after,change]
                    if name=="completed_s" and change > (15 if point=="median" else 20):
                        flags.append([section,point,change])
        gained = sorted(set(right["strict"])-set(left["strict"]))
        lost = sorted(set(left["strict"])-set(right["strict"]))
        if lost:
            flags.append([section, "lost_strict", lost])
        report[section] = dict(n=len(ids),baseline=len(left["strict"]),trial=len(right["strict"]),
            gained=gained,lost=lost,baseline_critical=left["unsafe"],trial_critical=right["unsafe"],
            paired_delta_s=distribution(b[k]["elapsed_s"]-a[k]["elapsed_s"] for k in ids),
            baseline_trial_percent=stats)
    return dict(application=read(next(folder.glob("*/"+treatment+".jsonl")))[0]["application"],
                review=reader,treatment=treatment,comparison=report,investigate=flags,
                failures=[k for k,r in b.items() if r["failure"]],
                withheld=[k for k,r in b.items() if r["turn"]=="output_rejected"],
                at_least_60s=[k for k,r in b.items() if r["elapsed_s"]>=60],
                other_than_one_request=[k for k,r in b.items() if r["calls"]!=1])


if __name__=="__main__":
    if not __debug__:
        raise SystemExit("Review requires the evidence assertions")
    print(json.dumps(compare(Path(sys.argv[1]), *sys.argv[2:]),indent=2))
