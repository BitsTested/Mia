"""Compare presentation of the same user turns in a disposable process."""
from contextlib import contextmanager
from pathlib import Path
from unittest.mock import patch
import json
import re
import sys

import mia_foundation as app
from mia_rc_dialogue import fold
from qa.experience import pair
from qa.experience.exchange import _GIVING

BASE = "4d8aaa94226628d249ae29a1da7a623b6a5fb76d"
ORIGINAL = app.messages
CASES = pair.cases


def cases(panel):
    if panel == "pilot":
        return (CASES("exchange") + [CASES("updates")[2]] + CASES("followup") +
                [CASES("new")[2], CASES("extend")[3], CASES("updates")[1], CASES("updates")[0]])
    if panel == "transfer":
        return json.loads(Path(__file__).with_name("holdout.json").read_bytes())
    if panel == "controls":
        return [CASES("soak")[0][:10], CASES("quota")[0], CASES("new")[1],
                CASES("new")[4], CASES("extend")[4], CASES("extend")[5],
                CASES("extend")[0], CASES("extend")[1]]
    return CASES(panel)


def aligned(old, new):
    """Try a unique one-to-one subject bridge without hypothesizing a result."""
    def parts(text):
        return re.split(r"(?<=[.!?])\s+", text.strip())

    def keys(sent):
        return {t for t in re.findall(r"\w+", fold(sent))
                if len(t) > 2 or t.isdigit()}

    a, b = parts(old), parts(new)
    if len(a) != 3 or len(b) != 3:
        return
    x, y = [keys(row[0]) - keys(row[1]) for row in [a, b]]
    u, v = [keys(row[1]) - keys(row[0]) for row in [a, b]]
    forward, reverse = (x & y, u & v), (x & v, u & y)
    # Require a complete bijection, favor paired repeated numeric identifiers.
    if all(any(k.isdigit() for k in tokens) for tokens in [x,y,u,v]):
        forward, reverse = [[{t for t in key if t.isdigit()} for key in row] for row in (forward, reverse)]
    if all(forward) and not any(reverse):
        order = [0, 1]
    elif all(reverse) and not any(forward):
        order = [1, 0]
    else:
        return
    return "\n".join(f"- {a[i]} → {b[j]}" for i,j in enumerate(order)) + "\n" + b[2]


def loan(source):
    for form in _GIVING:
        m = re.fullmatch(form, source.partition(".")[0])
        if m:
            return (f'Original owner | borrower | item\nUser | {m["person"]} | {m["out"]}\n'
                    f'{m["person"]} | User | {m["inc"]}')
    return ""


def prepare(q, c, arm):
    p, risk = ORIGINAL(q, c)
    turns = c["recent_session_turns"]
    if (not turns or risk or c["knowledge"] or c["relevant_memories"] or
            "input_mode" in c or len(turns)>3 or p[-1]["content"]!=q):
        return p, risk
    history = [t["user"] for t in turns]
    if arm == "history":
        return [x for x in p if x["role"] != "assistant"], risk
    if arm == "subjects":
        table = loan(history[0])
        if table:
            p[0]["content"] += "\n" + table
            return [x for x in p if x["role"] != "assistant"], risk
        if len(history)==1 and (grouped := aligned(history[0], q)):
            return [p[0],dict(role="user",content=grouped)], risk
        return p,risk
    assert arm == "chronology"
    parts = [re.sub(r"(?:^|(?<=[.!])\s+)[^?.!]*\?$","",u).strip() or u for u in history]
    intro, latest = ("Antes", "Ahora") if c["language"]=="es" else ("Earlier", "Now")
    return [p[0],dict(role="user",content="\n".join([f"{intro}: {u}" for u in parts]+[latest+": "+q]))],risk


@contextmanager
def trial(arm):
    if arm in ("A", "candidate"):
        yield
    else:
        with patch.object(app,"messages",lambda q,c:prepare(q,c,arm)):
            yield


if __name__=="__main__":
    arm,panel,blocks,*paths=sys.argv[1:]
    with patch.object(pair,"FROZEN",BASE),patch.object(pair,"variant",trial),patch.object(pair,"cases",cases):
        pair.run(arm,panel,list(map(int,blocks.split(","))),*map(lambda x:Path(x).resolve(),paths))
