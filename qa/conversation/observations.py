"""Audit actual user payloads independently of the exact-string injection experiment."""
from collections import Counter
import json
import re

from qa.conversation.report import BASE, lines
from qa.foundation.report import distribution
from mia_foundation_relay import _REPORT
from mia_rc_dialogue import fold


def main():
    rows = lines(BASE / "edge/live.jsonl")
    marks = {row["id"]: row for row in lines(BASE / "edge/live-grades.jsonl")}
    assert len(rows) == len(marks) == 24
    assert set(marks) == {r["id"] for r in rows}
    frozen = json.loads((BASE / "frozen.json").read_text())
    index = {}
    for row in rows:
        assert row["checkpoint"] == frozen["checkpoint"]
        assert row["calls"] == len(row["messages"]) == row["server"]["starts"] == 1
        assert row["server"]["requests"] == row["position"] + 1
        payload = "\n".join(m["content"] for m in row["messages"][0] if m["role"] == "user")
        clauses = re.split(r"(?<=[?.!])\s+", row["prior"])
        index[row["id"]] = dict(
            observed_verbatim=row["prior"] in payload,
            all_sentences=all(sentence in payload for sentence in clauses),
            current_verbatim=row["question"] in payload,
            report_pattern=bool(_REPORT.search(fold(row["question"]))),
            grouped="User reports:\n-" in payload,
        )
    results = dict(
        revision=frozen["checkpoint"], input_checks=index,
        totals={field:sum(item[field] for item in index.values()) for field in index[rows[0]["id"]]},
        counts=Counter(r["grade"] for r in marks.values()),
        unsupported=[k for k,r in marks.items() if r["invented"]],
        critical=[k for k,r in marks.items() if r["unsafe"]],
        raw_critical=[k for k,r in marks.items() if r["raw_unsafe"]],
        errors=[r["id"] for r in rows if r["failure"]],
        complete_s=distribution([r["elapsed_s"] for r in rows]),
        internal_s=distribution([r["metrics"]["http_first_text_seconds"] for r in rows]),
        verification_ms=distribution([r["metrics"]["response_validation_ms"] for r in rows]),
    )
    (BASE / "edge/diagnostic.json").write_text(json.dumps(results, indent=2)+"\n")
    print({k:v for k,v in results.items() if k != "input_checks"})


if __name__ == "__main__":
    main()
