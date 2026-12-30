"""Small crossover. Each identical prefix includes a reviewed synthetic reply.
Check if a terse inventory can help Qwen perform the subsequent operation.
No derived arithmetic and no changes to the answer verifier.
"""
from pathlib import Path
import re
import sys
from unittest.mock import patch
from qa.overnight import topic
from mia_rc_dialogue import fold


def bank():
    for start,reply,update,second,questions in [
        ("We're sewing patches on jackets. I have 17 round patches and 8 square ones. How many patches in all?",
         "17 round patches plus 8 square patches equals 25 patches in all.",
         "Sorry, I counted one pile twice. There are really 12 round ones. What's the new total?",
         "12 round patches plus 8 square ones equals 20 patches in all.",
         ["Si uso tres de las cuadradas, ¿cuántas me quedan de cada forma?",
          "Each remaining jacket needs one of each shape. How many more jackets can I finish with what's left?"]),
        ("I have 9 mugs and 14 bowls. How many pieces?", "There are 23 pieces.",
         "Correction, there are 11 bowls. What is the total?", "20 pieces.",
         ["If four mugs go to Jo, how many of each are left?", "How many sets of one of each can I pack?"]),
        ("Tengo 16 manzanas y 18 peras. ¿Cuántas frutas?", "Hay 34 frutas.",
         "Perdón, son 10 manzanas. ¿Y ahora?", "Hay 28 frutas.",
         ["After giving away six pears how many of each are left?", "¿Cuántas parejas de una de cada fruta puedo formar?"]),
        ("There are 6 green pins and 15 gold pins. What's the total?", "21 pins.",
         "Sorry, there are 12 gold pins. How many total?", "18 pins.",
         ["I put away 4 gold pins. How many pins of each color remain?", "If each dancer gets one green and one gold, how many dancers can I outfit?"])]:
        yield [dict(user=start,mia=reply),dict(user=update,mia=second)],questions


def note(history):
    if len(history)<2:
        return ""
    def extract(text):
        return re.findall(r"\b(\d{1,3}) ([a-z]{3,24})\b", fold(text))
    old, new = (extract(item["user"]) for item in history[:2])
    if len(old)!=2 or len(new)!=1 or old[0][1]==old[1][1]:
        return ""
    counts={k:n for n,k in old}
    num, label=new[0]
    if label not in counts:
        return ""
    counts[label]=num
    return "Corrected starting counts: "+", ".join(f"{k}={v}" for k,v in counts.items())+"."


def variant(q,ctx,mode):
    msgs,risk=topic.ORIGINAL(q,ctx)
    if mode=="A":
        return msgs,risk
    cue=note(ctx["recent_session_turns"])
    assert cue and not risk
    if mode=="anchor":
        msgs[-1]["content"]=q+"\n"+cue
    else:
        msgs.insert(-1,dict(role="user",content=cue))
    return msgs,risk


if __name__=="__main__":
    with patch.object(topic,"topics",bank),patch.object(topic,"variant",variant):
        topic.run(*map(Path,sys.argv[1:]))
