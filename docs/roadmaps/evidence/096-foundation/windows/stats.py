"""Read only hosted Windows results for the E4 worker."""
from pathlib import Path
import json
from qa.foundation.report import distribution

folder=Path(__file__).resolve().parent/"E4/win"
source=json.loads((folder/"soak.json").read_text())
assert source["checkpoint"]=="493f9f6f3632d937153cecd8cf798eb996f3766b"
rows=source["turns"]
assert len(rows)==30
summary={k:distribution(x.get(k,x["metrics"].get(k)) for x in rows) for k in
         ("seconds","starts","requests","rss_bytes","peak_bytes","cache_n",
          "http_first_text_seconds","prompt_eval_count","eval_count")}
for label,group in (("first_10",rows[:10]),("last_10",rows[-10:])):
    summary[label]=distribution(r["seconds"] for r in group)
summary["failures"]=[i for i,r in enumerate(rows,1) if r["failure"] or r["metrics"]["output_rejection"]
                     or r["seconds"]>=60 or r["starts"]!=1 or r["requests"]!=1]
(folder/"distribution.json").write_text(json.dumps(summary,indent=2)+"\n")
