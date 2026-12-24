"""Validate single-runner paired trials before blind review and retain adverse results."""
from pathlib import Path
import sys
from qa.selection import study
from qa.experience.pair import cases, fingerprint, FROZEN, PINS


def joined(folder, panel):
    bank = cases(panel)
    seen = {}
    pairs = {}
    jobs = set()
    for fn in sorted(folder.glob("*/*.jsonl")):
        head, template, *rows, last = study.read(fn)
        assert head["phase"] == "startup" and head["status"] == "ready"
        assert head["gguf"] == PINS["q3"]["sha256"] and head["bank"] == fingerprint(bank)
        assert head["panel"] == panel and template["phase"] == "template"
        assert last["phase"] == "shutdown" and last["retired"]
        arm = head["arm"]
        assert fn.stem == arm
        assert head["application"] == (head["harness"] if arm == "candidate" else FROZEN)
        jobs.add((head["job"], head["harness"], head["binary"]))
        for r in rows:
            assert r["phase"] == "turn" and r["arm"] == arm and r["panel"] == panel
            block = bank[r["block"]]
            case = block[r["position"]]
            assert case["id"] == r["id"] and r["id"] not in seen.setdefault(arm, set())
            seen[arm].add(r["id"])
            worker = (fn.parent.name, head["cpu"])
            assert pairs.setdefault(r["id"], worker) == worker
            assert r["server"]["options"] == dict(num_ctx=2048, num_thread=4, num_gpu=0, num_batch=512)
            assert r["server"]["starts"] == 1 and r["calls"] in (0, 1)
            if r["calls"]:
                assert r["request"]["seed"] == 42 and r["request"]["temperature"] == .2
            r.update(source=str(fn.relative_to(folder)), criteria=case["criteria"], lang=case["lang"],
                     category=case["category"], risk=case["risk"], mode=arm, tag="q3",
                     history=[dict(user=t["question"], save=t.get("save")) for t in block[:r["position"]+1]])
            yield r
    assert len(jobs) == 1 and len(seen) >= 2 and "A" in seen
    assert all(ids == {q["id"] for b in bank for q in b} for ids in seen.values())


if __name__ == "__main__":
    directory, panel, *review = sys.argv[1:]
    if review:
        study.grade(Path(directory), panel, *review, source=joined)
    else:
        study.blind(Path(directory), panel, source=joined)
