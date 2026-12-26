"""Reconstruct the evidence seen by the model and reviewer, before scoring."""
import json
from pathlib import Path
import sys
from unittest.mock import patch

from qa.experience import review
from qa.general.experiment import ARMS, BASE, cases, changed
from qa.overnight.review import assess, cards
from qa.selection.study import dump


def joined(folder, panel):
    if not __debug__:
        raise RuntimeError("Use Python without -O")
    with patch.object(review, "FROZEN", BASE), patch.object(review, "cases", cases):
        rows = list(review.joined(folder, panel))
    assert {r["arm"] for r in rows} == set(ARMS[panel])
    assert not list(folder.glob("*/failures.txt"))
    history = {}
    source = {}
    for r in rows:
        prior = history.setdefault((r["arm"], r["block"]), [])
        assert r["position"] == len(prior)
        case = r["history"][-1]
        assert r["calls"] == 1
        if "fixed_history" in r:
            original = r["original_messages"]
            assert source.setdefault(r["id"], original) == original
            prompt = r["request"]["messages"]
            expected = original if r["arm"] == "A" else changed(original, r["arm"], r["language"] == "es")
            assert prompt == expected, (r["arm"], r["id"], prompt, expected)
            prior[:] = [dict(user=m["user"], reply=m["mia"]) for m in r["fixed_history"]]
        r["card"] = dict(prior=prior.copy(), question=case["user"], saved=case.get("save"),
                         language=r["lang"], criteria=r["criteria"], risk=r["risk"], answer=r["output"],
                         withheld=r["turn"] == "output_rejected", error=r["failure"],
                         stopped=r["metrics"].get("done_reason"),
                         rejected_text=r["raw"] if r["raw"].strip() != r["output"].strip() else "")
        prior.append(dict(user=case["user"], reply=r["output"]))
    return rows


if __name__ == "__main__":
    directory, panel, *names = sys.argv[1:]
    path = Path(directory)
    rows = joined(path, panel)
    if names:
        for name in names:
            assess(rows, path, name)
    else:
        items = list(cards(rows))
        assert len(set(c["code"] for c, _ in items)) == len(items)
        with (path / "blind.jsonl").open("w", encoding="utf8") as out:
            for c, _ in items:
                print(json.dumps(c, ensure_ascii=False), file=out)
        dump(path / "key.json", {c["code"]: v for c, v in items})
        print(len(items), "distinct cards", len(rows), "actual turns")
