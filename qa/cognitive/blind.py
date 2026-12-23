"""Unlabelled candidate ballots. QA-only, synthetic answers. Never log real profiles."""
import random
import json
import sys
from pathlib import Path
from collections import defaultdict


def ballots(root):
    directory = Path(__file__).parent
    for prefix,source in (("cognition","bank"),("intervention","interventions"),("check","checks"),("reserve","reserve"),("risk","risk-bank")):
        bank = json.loads((directory/f"{source}.json").read_text(encoding="utf8"))
        for n,batch in enumerate(bank):
            d = root/f"{prefix}-{n}"
            if not (d/"checkpoint.txt").exists():
                continue
            rows = defaultdict(list)
            for p in sorted(d.glob("*.jsonl")):
                for j,line in enumerate(p.read_text(encoding="utf8").splitlines()):
                    row = json.loads(line)
                    assert row["checkpoint"] == (d/"checkpoint.txt").read_text().strip()
                    assert row["id"] == batch[j]["id"]
                    rows[row["id"]].append(row)
            rng = random.Random(10333+n)
            out, mapping = [],[]
            for item in batch:
                results=rows[item["id"]]
                rng.shuffle(results)
                out.append(" | ".join([item["id"],item["session"],item["lang"],item.get("save",""),
                                      item["question"],item["criteria"]]))
                lookup = {}
                for r in results:
                    body = r["answer"] or "[withheld] "+r["raw"]
                    if body not in lookup:
                        key = item["id"]+"-"+chr(ord("a")+len(lookup))
                        out.append(key+" "+json.dumps(body,ensure_ascii=False))
                        lookup[body]=key
                    mapping.append((lookup[body],r))
            yield d.name,"\n".join(out),mapping


if __name__=="__main__":
    for name,ballot,_ in ballots(Path(sys.argv[1])):
        Path(sys.argv[2],name+".txt").write_text(ballot,encoding="utf8")
