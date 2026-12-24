"""Secondary breakdown of separately graded, reused versus new questions."""
import json
from pathlib import Path
import sys
from qa.experience.review import joined
from qa.selection.study import read,summarize


def sections(directory, reader):
    codes = json.loads((directory/"key.json").read_text(encoding="utf8"))
    grades = read(directory/(reader+".jsonl"))
    if len(grades)!=len(codes) or {g["code"] for g in grades}!=codes.keys():
        raise ValueError("Incomplete review")
    marks = {tuple(ref):g for g in grades for ref in codes[g["code"]]}
    panels = {}
    for r in joined(directory,"narrow"):
        key = "historical" if r["id"].startswith("de") else "fresh"
        arm = panels.setdefault(key,{}).setdefault(r["arm"],[])
        arm.append(dict(r,**marks.pop((r["source"],r["id"]))))
    assert not marks
    result = {}
    for panel,arms in panels.items():
        result[panel]={}
        for label,rows in arms.items():
            assert len(rows)==(24 if panel=="historical" else 12)
            s=summarize(rows)
            s["lang"]={lang:summarize([r for r in rows if r["lang"]==lang]) for lang in {"en","es"}}
            result[panel][label]=s
    return result


if __name__=="__main__":
    print(json.dumps(sections(Path(sys.argv[1]),sys.argv[2]),sort_keys=True))
