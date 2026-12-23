"""Isolated post-freeze probe for losing one count when another changes.

This deliberately accepts only two simple affirmative named counts, a direct
revision of one, and optionally subtracting from their combined stock. No
profile edits, use inside MIA, second inference or reference answer injection.
"""
import argparse
from contextlib import closing
import json
from pathlib import Path
import re
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from qa.architecture.native_desktop import DIGEST, NATIVE, sha, verify
from qa.rc096.examine import query, NativeModel, DesktopSession
from mia_rc_dialogue import fold

_LABEL = r"([a-z]+(?: [a-z]+){0,3})"
_N = r"(0|[1-9][0-9]{0,3})"
_PAIR = re.compile(r"(?:i have|we have|i packed|tengo|tenemos|llevo) " + _N + " " + _LABEL +
                   " (?:and|y) " + _N + " " + _LABEL + r"[.]")
_CORRECT = re.compile(r"(?:correction|actually|sorry|corrijo|en realidad|correccion)[,:]? "
                      r"(?:(?:i have|we have|tengo|tenemos|son) )?" + _N + " " + _LABEL + r"[.]")
_USED = re.compile(r"(?:if (?:we|i) (?:use|eat|sell)|si (?:usamos|comemos|vendemos)) " +
                   _N + r"(?: (?:in all|in total|en total|entre todos))?,? (?:how many (?:remain|are left)|¿?cuant[oa]s quedan)\?")
_TOTAL = re.compile(r"(?:how many (?:altogether|in total)|¿?cuant[oa]s (?:en total|hay en total))\?")


def revision(statement,question):
    text=fold(statement.strip())
    if any(word in text.split() for word in ("not","no","or","o","except","menos","without","sin","per","each","cada","por")):
        return
    text=re.sub(r"^(?:para|for) (?:[a-z]+ ){1,3}(?=llevo |tengo |i packed |we have )","",text)
    prev=_PAIR.match(text)
    amended=_CORRECT.match(fold(question.strip()))
    if not prev or not amended or prev[2]==prev[4]:
        return
    tail=text[prev.end():].strip()
    if tail and not (tail.endswith("?") and not re.search(r"\d",tail)):
        return
    counts={prev[2]:int(prev[1]),prev[4]:int(prev[3])}
    targets=[key for key in counts if key==amended[2] or key.endswith(" "+amended[2])]
    if len(targets)!=1:
        return
    counts[targets[0]]=int(amended[1])
    request=fold(question.strip())[amended.end():].strip()
    used=_USED.fullmatch(request)
    if not used and not _TOTAL.fullmatch(request):
        return
    removed=int(used[1]) if used else 0
    total=sum(counts.values())
    if removed>total:
        return
    return {"corrected_counts":counts,"total":total,"removed":removed,"remaining":total-removed}


def run(binary,store,output):
    assert sha(binary)==DIGEST[NATIVE]
    rows=json.loads((Path(__file__).parent/"b.json").read_bytes())
    cases=[(rows[3][-2]["question"],rows[3][-1]["question"]),
           ("I packed 5 paper cups and 9 glass cups.","Correction: 7 glass cups. If we use 2 in total, how many remain?"),
           ("Tenemos 16 fichas azules y 4 fichas rojas.","Corrijo: 13 fichas azules. ¿Cuántas hay en total?"),
           ("We have 18 pears and 6 bananas.","Actually, 2 bananas. If we sell 9, how many are left?")]
    for old,new in (("I have 6 red balls and 7 blue balls.","Correction: 9 balls. How many in total?"),
                    ("I have 6 pens and 7 bags.","Correction: 9 glass cups. How many in total?"),
                    ("I have 6 pens and 7 bags.","Correction: 9 bags. If we use 18, how many remain?")):
        assert revision(old,new) is None
    with closing(NativeModel(binary,verify(store))) as model, output.open("x",encoding="utf8") as out:
        assert model.ensure_ready()=="ready"
        for index,(first,question) in enumerate(cases):
            calc=revision(first,question)
            assert calc
            for arm in (("control","ledger") if index%2 else ("ledger","control")):
                with TemporaryDirectory() as root, closing(DesktopSession(Path(root)/"db",model=model,review_first=True)) as session:
                    session.mind.remember_turn(first,"OK.")
                    from mia_rc_dialogue import select
                    def optional(q,context,previous,incident,*,native):
                        if arm=="control" or incident or not previous:
                            return select(q,context,previous,incident,native=native)
                        data=revision(previous[-1],q)
                        assert data==calc
                        return ("Answer briefly from the user's updated counts. "+("En español." if context['language']=="es" else "In English."),
                                json.dumps(data)+"\n"+q)
                    with patch("mia_rc_dialogue.select",optional):
                        result=query(session,dict(id=index,question=question))
                    print(json.dumps(dict(arm=arm,prior=first,question=question,calculation=calc,**result),
                                     ensure_ascii=False),file=out,flush=True)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    for key in ("binary","store","output"):
        parser.add_argument(key,type=Path)
    run(**vars(parser.parse_args()))
