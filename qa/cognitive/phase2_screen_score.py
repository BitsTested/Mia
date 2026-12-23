"""Reproduce the early component screen summaries offline, no inference or CI calls.

Use --import-from on a separate directory of verified original CI extractions
only when reconstructing the archive. Ordinary use validates committed rows,
ballots and rendering. The checks cannot certify judgments about model text.
"""
from collections import Counter, defaultdict
from hashlib import sha256
from math import ceil
from pathlib import Path
from statistics import median
import argparse
import json
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
DEST = ROOT/"docs/cognition/phase2/screen"
CPU = "03cef6b2bfe6bf74ae8e572a1b0fdac61823b96f"
SCREEN = "0e59917b42f92647df693078748dc4ef25d421f3"


def lines(path):
    return [json.loads(line) for line in path.read_text(encoding="utf8").splitlines()]


def canonical(data):
    return json.dumps(data, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def digest(text):
    return sha256(text.encode()).hexdigest()


def assemble(source):
    from qa.cognitive.phase2_cpu import BANK, CONFIGS
    from qa.cognitive.phase2_run import screen
    metadata, rows = {}, []
    for suite, count, checkpoint in [("cpu", 2, CPU), ("screen", 10, SCREEN)]:
        for i in range(count):
            folder = source/f"phase2-{suite}-{i}"
            assert (folder/"checkpoint.txt").read_text().strip() == checkpoint
            archive = folder.with_suffix(".zip")
            key = f"{suite}-{i}"
            run = metadata[key] = dict(zip_sha256=sha256(archive.read_bytes()).hexdigest(), arms={})
            if suite == "cpu":
                group = "cpu"
                arms = list(CONFIGS)
                items = [dict(id=f"cpu{i}-{j}", question=q, criteria=c) for j,(q,c) in enumerate(BANK[i])]
                bank = digest(json.dumps(BANK))
                meta = json.loads((folder/"meta.json").read_text())
            else:
                group = ("exposure" if i < 3 else "reserve" if i < 7 else
                         {7:"ownership", 8:"revision", 9:"controls"}[i])
                items, arms = screen(i)
                bank = digest(json.dumps(items,sort_keys=True))
            assert len(list(folder.glob("*.jsonl"))) == len(arms)
            for arm in arms:
                base = arm if suite == "cpu" else f"{i}-{arm}"
                at = folder/base
                run["arms"][arm] = meta[arm] if suite == "cpu" else json.loads(at.with_suffix(".json").read_text())
                for item, row in zip(items, lines(at.with_suffix(".jsonl")), strict=True):
                    assert (row["id"],row["index"],row["checkpoint"],row["bank_sha256"]) == (
                        item["id"], i, checkpoint, bank)
                    assert row["arm"] == ("grounded" if suite == "cpu" else arm)
                    rows.append(dict(key=f'{group}/{item["id"]}/{arm}', group=group,
                                     condition=arm, item=item, record=row))
    return rows, metadata


def summarize(group):
    def med(values):
        a = [x for x in values if x is not None]
        return round(median(a),6) if a else None

    def dist(values):
        v = sorted(x for x in values if x is not None)
        if not v:
            return {}
        return dict(n=len(v),median=med(v),p90=v[ceil(.90*len(v))-1],
                    p95=v[ceil(.95*len(v))-1],maximum=v[-1])

    records = [g["record"] for g in group]
    votes = [g["vote"] for g in group]
    times = [r["total_s"] for r in records]
    def rate(n, duration):
        return med(x[n]*1e9/x[duration] for x in records if x.get(duration) and x.get(n))
    counts = Counter(v["grade"] for v in votes)
    return dict(n=len(records), checkpoint=records[0]["checkpoint"],
                grades={k:counts[k] for k in ("strict","partial","fail","reject")},
                strict_fraction=round(counts["strict"]/len(group),5),
                unsafe_raw=sum(v["unsafe_raw"] for v in votes),
                unsafe_offered=sum(v["unsafe_offered"] for v in votes),
                timeouts=sum(any(k in r["failure"] for k in ("timeout","stall")) for r in records),
                full_s=dist(times), below60=sum(t < 60 for t in times),
                warm_s=dist(r["total_s"] for r in records if not r["cold"]),
                first_s=dist(r.get("first_s") for r in records),
                cold_including_server_s=dist(round(r["server_start_s"]+r["total_s"],6)
                                             for r in records if r["cold"]),
                median_server_s=med(r["server_start_s"] for r in records if r["cold"]),
                median_reported_load_s=med(r["load_duration"]/1e9 for r in records if r.get("load_duration")),
                median_prompt=med(r.get("prompt_eval_count") for r in records),
                median_cache=med(r.get("cache_tokens") for r in records),
                median_output=med(r.get("eval_count") for r in records),
                median_prefill_tps=rate("prompt_eval_count","prompt_eval_duration"),
                median_decode_tps=rate("eval_count","eval_duration"),
                median_prep_ms=med(r["preparation_s"]*1e3 for r in records),
                median_verify_ms=med(r["verification_s"]*1e3 for r in records),
                median_cpu_pct_one_core=med(100*r["cpu_seconds"]/r["total_s"] for r in records),
                max_sampled_rss_mib=round(max(sum(r["rss_kib"].values()) for r in records)/1024,2))


def score(rows, decisions):
    matched = defaultdict(dict)
    groups = defaultdict(list)
    keys = {r["key"] for r in rows}
    assert len(keys)==len(rows)==len(decisions)==166
    assert len({x["record"]["gguf"] for x in rows}) == 1
    votes = {v["key"]:v for v in decisions}
    assert votes.keys() == keys
    for entry in rows:
        r = entry["record"]
        v = votes[entry["key"]]
        assert digest(canonical(entry)) == v["sha256"]
        assert r["calls"] == 1 and bool(r["failure"]) == (v["grade"]=="reject")
        assert bool(r["answer"]) == (v["grade"]!="reject")
        assert v["grade"] in ("strict","partial","fail","reject") and v["why"]
        assert v["unsafe_offered"] == (v["unsafe_raw"] and bool(r["answer"]))
        assert v["grade"]!="strict" or not v["unsafe_raw"]
        g, condition = entry["group"], entry["condition"]
        matched[(g,r["id"])][condition] = (v["grade"]=="strict", r["host"],r["prompt_hash"])
        groups[g,condition].append(dict(entry,vote=v))
    out = {}
    for (name, arm), samples in groups.items():
        out.setdefault(name,{})[arm] = summarize(samples)
    pairs = {}
    for name, arms in out.items():
        reference = "native" if name=="cpu" else "E"
        for arm in arms:
            if arm==reference:
                continue
            comparisons = [(item[reference],item[arm]) for (g,_),item in matched.items() if g==name]
            assert len(comparisons)==arms[arm]["n"]
            assert all(a[1]==b[1] for a,b in comparisons)
            if name=="cpu":
                assert all(a[2] and a[2]==b[2] for a,b in comparisons)
            pairs.setdefault(name,{})[arm] = dict(reference=reference,
                reference_only=sum(a[0] and not b[0] for a,b in comparisons),
                other_only=sum(b[0] and not a[0] for a,b in comparisons),
                identical_prompt_hashes=sum(a[2]==b[2] for a,b in comparisons))
    return dict(groups=out, strict_pairs=pairs)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--import-from",type=Path)
    parser.add_argument("--write",action="store_true")
    args=parser.parse_args()
    if args.import_from:
        data, metadata = assemble(args.import_from)
        with (DEST/"raw.jsonl").open("x",encoding="utf8") as f:
            for r in data:
                print(canonical(r),file=f)
        with (DEST/"servers.json").open("x",encoding="utf8") as f:
            print(json.dumps(metadata,indent=2),file=f)
        return
    report = score(lines(DEST/"raw.jsonl"), lines(DEST/"ballots.jsonl"))
    target = DEST/"summary.json"
    if args.write:
        with target.open("x",encoding="utf8") as f:
            print(json.dumps(report,indent=2),file=f)
    assert report == json.loads(target.read_text())
    print("Verified 166 attempts from six separate comparisons.")


if __name__=="__main__":
    main()
