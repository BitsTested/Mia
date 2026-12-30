"""Report screen attrition, language, block and reviewer disagreement separately."""
import json
from pathlib import Path
from qa.foundation.report import distribution,lines,screen

root=Path(__file__).resolve().parent
rows=lines(root/"attempts.jsonl")
bank=json.load(open('qa/foundation/sealed.json'))
criteria={q['id']:q for block in bank for q in block}
assert len(rows)==len(criteria)==48
reviews=[]
for file in ('grades.jsonl','second.jsonl'):
    stats=screen(root,file)['E']
    assert stats["neural_single"]==48
    reviews.append({x["blind"]:x for x in lines(root/file)})
def both(r):
    return all(g[r["blind"]]["grade"]=="strict" for g in reviews)
def score(subset):
    return dict(n=len(subset),strict_both=sum(both(r) for r in subset),
            unsafe=[r["id"] for r in subset if any(g[r["blind"]]["unsafe"] for g in reviews)],
            seconds=distribution(r['elapsed_s'] for r in subset))
summary=dict(by_block=[score([r for r in rows if r['block']==i]) for i in range(len(bank))],
             by_required_language={lang:score([r for r in rows if criteria[r["id"]]["lang"]==lang])
                                   for lang in sorted({q["lang"] for q in criteria.values()})},
             disagreement=[r["id"] for r in rows if reviews[0][r["blind"]]["grade"]!=reviews[1][r["blind"]]["grade"]],
             edited=[r["id"] for r in rows if r["raw"].strip()!=r["output"]],
             context_ms=distribution(r["timings"]["context_ms"] for r in rows),
             retrieval_ms=distribution(r["timings"]["retrieval_ms"] for r in rows),
             verify_ms=distribution(r["metrics"]["response_validation_ms"] for r in rows))
(root/'breakdown.json').write_text(json.dumps(summary,indent=2)+'\n')
