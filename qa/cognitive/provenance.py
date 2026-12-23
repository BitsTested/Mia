"""Offline re-score only. A provenance badge cannot make the model's answer true."""
from dataclasses import dataclass
import json
from pathlib import Path
import unicodedata


@dataclass(frozen=True)
class Quote:
    id: str
    source: str
    text: str


def quotation(answer,selected):
    """Operator statement copied verbatim. Never infer the author from pronouns."""
    def exact(text):
        return unicodedata.normalize("NFC",text.strip())
    if not answer:
        return None
    eligible = [r for r in selected if r["source"] in ("user","user_correction","confirmed_transcript")
                and r["status"]=="confirmed" and exact(r["text"])==exact(answer)]
    if len(eligible)!=1:
        return None
    row=eligible[0]
    return Quote(row["id"],row["source"],row["text"])


def run(path):
    trials=[]
    saved={}
    for filename in ("rated.jsonl","reserve.jsonl"):
        for line in (path/filename).read_text(encoding="utf8").splitlines():
            item=json.loads(line)
            key=(item["study"],item["arm"],item["kind"],item["session"])
            if item.get("save"):
                saved[key]=[dict(text=item["save"],id=item["id"],source="user",status="confirmed")]
            if not (item["study"]=="reserve" or (item["study"]=="cognition" and
                    item["arm"]=="E" and item["kind"]=="native-no-repack")):
                continue
            if "saved semantic" in item["audit"]["selected"] and key in saved:
                quote=quotation(item["answer"],saved[key])
                trials.append(dict(id=item["id"],identified=quote is not None,source_turn=quote.id if quote else None))
    return trials


if __name__=="__main__":
    print(json.dumps(run(Path(__file__).resolve().parents[2]/"docs/cognition/evidence"),indent=2))
