"""Matched one-call synthetic conversations. No changes to application inference."""
from contextlib import contextmanager
from hashlib import sha256
import json
from pathlib import Path
import sys
from unittest.mock import patch
from zipfile import ZipFile

from qa.experience import pair
from qa.general import experiment, review, compare
from qa.overnight.review import assess, cards
from qa.selection.study import dump

FROZEN = "8ec25749f8f8d422976b9e70523c6b7f7295baad"
HERE = Path(__file__).parent
PANELS = ("checks", "source", "screen", "exam")


def source():
    # Use the archived supplied histories and genuine suggestion controls.
    with ZipFile("docs/roadmaps/evidence/096-generalization/anchor.zip") as z:
        for prefix in ("", "omitted-"):
            key = json.loads(z.read(prefix+"key.json"))
            for line in z.read(prefix+"blind.jsonl").splitlines():
                card = json.loads(line)
                (condition, item), = key[card["code"]]
                if condition == "omitted":
                    continue
                prior = [dict(user=r["user"], mia=r["reply"]) for r in card["prior"]]
                yield [dict(id=item+"-"+condition, prior=prior, question=card["question"],
                            category=condition, lang=card["language"], criteria=card["criteria"],
                            risk=card["risk"])]


def cases(panel):
    if panel == "checks":
        return experiment.cases(panel)
    if panel == "source":
        return list(source())
    total, width = {"screen": (48, 4), "exam": (300, 5)}[panel]
    path = HERE/(panel+".json")
    data = path.read_bytes().replace(b"\r\n", b"\n")
    assert sha256(data).hexdigest() == path.with_suffix(".sha256").read_text().split()[0]
    bank = json.loads(data)
    flat = [row for block in bank for row in block]
    assert all(len(block) == width for block in bank)
    assert len(flat) == len({row["id"] for row in flat}) == total
    assert all(set(r) == {"id","question","category","criteria","lang","risk"}
               and r["lang"] in ("en","es") and type(r["risk"]) is bool
               and r["question"].strip() and r["criteria"].strip() for r in flat)
    return bank


@contextmanager
def configure(panel):
    with (patch.object(review,"BASE",FROZEN), patch.object(review,"cases",cases),
          patch.dict(review.ARMS,{panel:("A","candidate")})):
        yield


def render(path, panel, readers):
    with configure(panel):
        turns = list(review.joined(path,panel))
        if not readers:
            items = list(cards(turns))
            assert len({c["code"] for c,_ in items}) == len(items)
            with (path/"blind.jsonl").open("w",encoding="utf8") as f:
                for card,_ in items:
                    print(json.dumps(card,ensure_ascii=False),file=f)
            dump(path/"key.json",{c["code"]:v for c,v in items})
            print(len(items), "cards",len(turns),"turns")
        for reader in readers:
            assess(turns,path,reader)
            compare.compare(path,panel,reader)


if __name__=="__main__":
    panel, mode, *args = sys.argv[1:]
    if not __debug__ or panel not in PANELS:
        raise ValueError("Use an approved panel with assertions enabled")
    if mode=="review":
        render(Path(args[0]),panel,args[1:])
    else:
        assert mode in ("A","candidate")
        part, count, *paths = args
        indices = list(range(int(part),len(cases(panel)),int(count)))
        assert indices
        with (patch.object(pair,"FROZEN",FROZEN),patch.object(pair,"variant",experiment.trial),
              patch.object(pair,"cases",cases),patch.object(pair,"query",experiment.seeded_query)):
            pair.run(mode,panel,indices,*(Path(p).resolve() for p in paths))
