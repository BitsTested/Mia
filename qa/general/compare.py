"""Per-turn paired accounting. Identical treatment arms stay in the denominator."""
import json
from pathlib import Path
import sys

from qa.foundation.report import distribution
from qa.general.review import joined, dump


def compare(root, panel, name):
    data = joined(root, panel)
    index = {(r["arm"], r["id"]): r for r in data}
    reports = json.loads((root / (name + "-summary.json")).read_bytes())
    ids = sorted(i for arm, i in index if arm == "A")
    control = reports["A"]
    result = {}
    for arm, measured in reports.items():
        if arm == "A":
            continue
        pairs = [(index["A", i], index[arm, i]) for i in ids]
        def field(row, key):
            return row["elapsed_s"] if key == "elapsed_s" else row["metrics"][key]
        def changed(field):
            return [a["id"] for a, b in pairs if field(a) != field(b)]
        def stats(rows):
            return {key: distribution(field(b,key)-field(a,key) for a,b in rows
                                      if None not in (field(a,key),field(b,key)))
                    for key in ("elapsed_s","http_first_text_seconds","prompt_eval_count","cache_n",
                                "eval_count","response_validation_ms")}
        def difference(key, a, b):
            return sorted(set(a[key]) - set(b[key]))
        action = [(a,b) for a,b in pairs if a["request"]["prompt"] != b["request"]["prompt"]]
        same = [(a,b) for a,b in pairs if a["request"]["prompt"] == b["request"]["prompt"]]
        result[arm] = dict(gains=difference("strict", measured, control),
                           losses=difference("strict", control, measured),
                           new_unsafe=difference("unsafe", measured, control),
                           resolved_unsafe=difference("unsafe", control, measured),
                           changed_prompt=[a["id"] for a,b in action],
                           raw_changed=changed(lambda r:r["raw"]),
                           same_prompt_other_answer=[a["id"] for a,b in same if a["raw"] != b["raw"]],
                           delta=stats(pairs), changed_delta=stats(action))
        print(arm, {k:v for k,v in result[arm].items() if k in ("gains","losses","new_unsafe","resolved_unsafe","same_prompt_other_answer")})
    dump(root/(name + "-paired.json"), result)


if __name__ == "__main__":
    compare(Path(sys.argv[1]), *sys.argv[2:])
