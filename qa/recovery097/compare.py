"""Descriptive matched desktop timing and presence checks for the Director's 14 questions.

These are intentionally transparent spot checks. Human review of the actual
answers is required to catch contradictions and hallucinations.
"""
from pathlib import Path
import json
from math import ceil
from statistics import median
import sys

from desktop import PAIRS


# First occurrences in desktop.py. Checks describe this dated, synthetic run.
expected = {
    8: ("Metacognitive Intelligent Architecture",),
    9: ("35",),
    10: ("Jeanes", "parking lot"),
    11: ("Christopher Heinberg", "ChatGPT", "Codex"),
    12: ("MIA",),
    13: ("venez",),
    18: ("Paloma",),
    24: ("Vera León", "azul"),
    25: ("Vera León", "azul"),
    32: ("Wednesday", "2026-12-30"),
    33: ("UTC",),
    34: ("New Year", "2026-12-31"),
    35: ("Maracaibo",),
    36: ("miércoles", "2026-12-30"),
}


def timing(values):
    if not values:
        return None
    return {"n":len(values), "median":round(median(values), 5),
            "nearest_rank_p95":sorted(values)[ceil(.95*len(values))-1], "max":max(values)}


def rows(path):
    items = [json.loads(line) for line in Path(path).read_text(encoding="utf8").splitlines()]
    assert [(r['group'],r['question']) for r in items] == [q for q in PAIRS if q[1]]
    assert all(len(r["prompt"]) == r["requests"] for r in items)
    return items


def digest(items):
    checks = []
    for i, words in expected.items():
        r = items[i-1]
        ok = not r["error"] and all(w.casefold() in r["answer"].casefold() for w in words)
        checks.append(dict(row=i, text_contains_all=ok, required=words, requests=r["requests"]))
    groups = {}
    for name, cond in {
        "ordinary_warm":lambda i,r:r["group"]=="ordinary",
        "14_director_questions":lambda i,r:i in expected,
        "all_excluding_reset":lambda i,r:r["group"]!="reset",
    }.items():
        subset = [r for i,r in enumerate(items,1) if cond(i,r)]
        groups[name] = dict(
            completion_s=timing([r["seconds"] for r in subset]),
            internal_first_text_s=timing([r["metrics"]["http_first_text_seconds"] for r in subset
                                          if r["metrics"].get("http_first_text_seconds") is not None]),
            requests=sum(r["requests"] for r in subset),
            additional_passes=sum(max(r["requests"]-1,0) for r in subset),
            fresh_tokens=timing([r["metrics"]["prompt_eval_count"] for r in subset
                                 if r["metrics"].get("prompt_eval_count") is not None]))
    return dict(version=items[0]["version"], rows=len(items), timing=groups,
                field_matches=sum(c["text_contains_all"] for c in checks), fields=checks,
                errors=[i for i,r in enumerate(items,1)
                        if r["error"] or r["metrics"].get("output_rejection")])


if __name__ == "__main__":
    a,b = map(rows,sys.argv[1:])
    print(json.dumps(dict(baseline=digest(a),development=digest(b),
        ordinary_identical_prompts=[i for i,(x,y) in enumerate(zip(a,b),1)
            if x["group"]=="ordinary" and x["prompt"] and x["prompt"]==y["prompt"]]),
        indent=2,ensure_ascii=False))
