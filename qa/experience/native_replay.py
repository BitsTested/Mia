"""Audit the constrained native replay against the historical bank.

Copy a grade only if the entire session, including unsuccessful and earlier
turns, exactly matches the already graded control. A changed session needs
new blinded review. Never splice elapsed times across the two host pools.
"""
from pathlib import Path
import json
import sys

from qa.experience.legacy_report import BANK, MEMORY_CATEGORIES, read, require, panel


def signature(row):
    return (
        *(row[k] for k in ("index", "category", "input", "criterion", "output",
                            "language", "turn", "calls", "requests", "failure")),
        row["metrics"].get("done_reason"), row["metrics"].get("output_rejection"),
    )


def replay(root):
    previous = root / "legacy"
    records = root / "native-pair"
    grades = json.loads((previous / "legacy-grades.json").read_bytes())
    samples = {}
    matched = {}
    for arm in ("R2", "candidate"):
        rows, marks, sessions = [], {}, []
        sources = set()
        for number in range(len(BANK)):
            old, reference = read(previous, "R2", number)
            start, current = read(records, arm, number)
            sources.add((start["source"], start["application_sha256"]))
            require(start["runtime_binary"] == old["runtime_binary"], "engine mismatch")
            if arm == "R2":
                require(start["application_sha256"] == old["application_sha256"], "control drift")
            identity = tuple(start[k] for k in ("host", "python", "runtime_binary", "harness",
                                               "initial_options", "streaming"))
            require(identity == matched.setdefault(number, identity), "replay configuration")
            require(start["loaded_at_ready"] and current[-1]["placement"]["starts"] == 1,
                    "runner residency")
            for control, turn in zip(reference, current, strict=True):
                require(signature(control) == signature(turn), "regrade session " + turn["id"])
                marks[turn["id"]] = grades[control["id"]]
            rows.extend(current)
            sessions.append(dict(group=number, through_first_s=round(
                start["backend_setup_s"] + start["runtime_ready_s"] + current[0]["elapsed_s"], 4)))
        require(len(sources) == 1, "mixed applications")
        source, digest = sources.pop()
        conversation = [r for r in rows if r["category"] not in MEMORY_CATEGORIES]
        samples[arm] = dict(source=source, application_sha256=digest, sessions=sessions,
                            conversation=panel(conversation, marks),
                            subsequent=panel([r for r in conversation if r["index"] > 1], marks),
                            memory=panel([r for r in rows if r["category"] in MEMORY_CATEGORIES], marks))
    return samples


if __name__ == "__main__":
    print(json.dumps(replay(Path(sys.argv[1])), indent=2))
