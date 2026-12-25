"""Rebuild speech statistics with python -m qa.overnight.speech.report <evidence>."""
from collections import defaultdict
import json
from pathlib import Path
import sys

from qa.foundation.report import distribution, lines
from qa.overnight.speech.study import ACOUSTICS, FROZEN, SESSIONS

BASE = "original"
DECODER = "no_segment_tokens"
VOICE = "earlier"


def paired(records, key, treatment, expected):
    """Require two observations of each fixture. Do not silently drop errors."""
    table = defaultdict(dict)
    for row in records:
        case, arm = key(row), row["arm"]
        assert arm not in table[case]
        table[case][arm] = row
    assert len(table) == expected
    for observations in table.values():
        assert set(observations) == {BASE, treatment}
        yield observations[BASE], observations[treatment]


def timings(rows, names):
    return {name: distribution(r.get(name) for r in rows) for name in names.split()}


def recognition(folder):
    header, *rows = lines(folder/"acoustic.jsonl")
    assert header["source"] == FROZEN
    groups = defaultdict(list)
    n = 2*len(ACOUSTICS) + 4 + 6 + (20 if header["slr75"] else 0)
    for a,b in paired(rows, lambda r: (r["id"], r["mode"]), DECODER, n):
        assert all(a[k] == b[k] for k in ["pcm_sha256", "words", "reference", "locale", "noise_db"])
        for r in (a,b):
            assert r["pending_review"] != r["recognition_failed"]
            lang = r["locale"]
            setting = "auto" if r["mode"]=="auto" else "explicit"
            if lang in ("en","es"):
                groups[("synthetic",setting,r["arm"])].append(r)
                groups[("noisy" if r["noise_db"] else "clean",setting,r["arm"])].append(r)
            groups[(lang,setting if lang!="none" else "all",r["arm"])].append(r)
    out = {}
    for key,batch in sorted(groups.items()):
        words = sum(r["words"] for r in batch)
        errors = sum(r["errors"] for r in batch)
        out["/".join(key)] = dict(n=len(batch), words=words, edits=errors,
            wer=round(errors/words,4) if words else None,
            exact=sum(r["errors"] == 0 for r in batch) if words else None,
            pending=sum(r["pending_review"] for r in batch),
            retries=sum(bool(r["retry"]) for r in batch),
            **timings(batch,"listen_ms cpu_s"))
    return out


def rendering(folder):
    header, *rows = lines(folder/"render.jsonl")
    rows = [r for r in rows if r["arm"]!="control_voice"]
    for a,b in paired(rows, lambda r:r["id"], VOICE, 6):
        assert len(a["clips"])==1 and len(b["clips"])==2
        assert "".join(c["text"] for c in b["clips"]) == a["clips"][0]["text"]
        assert all(not r["cold"] and all(r["cues"]) for r in (a,b))
        b["estimated_margin_s"] = b["first_ready_s"] + b["clips"][0]["duration_s"] - b["all_ready_s"]
    return {arm: timings([r for r in rows if r["arm"]==arm],
        "first_ready_s all_ready_s worker_cpu_s worker_peak_rss_kib estimated_margin_s")
        for arm in (BASE,VOICE)}


def pipeline(folder):
    rows = []
    control = set()
    for block,session in enumerate(SESSIONS):
        for arm in (BASE,VOICE):
            h,*turns = lines(folder/f"{block}-{arm}.jsonl")
            assert h["source"]==FROZEN and h["block"]==block and h["arm"]==arm
            control.add(tuple(h[k] for k in ("application_sha256","gguf_sha256","asr_sha256",
                                             "server_sha256","cpu","recognition_threads")))
            assert [t["reference"] for t in turns]==[text for _,text,_ in session]
            rows.extend(dict(t,arm=arm,block=block) for t in turns)
    assert len(control)==1
    changes = dict(answers=[], groups=[])
    for a,b in paired(rows,lambda r:(r["block"],r["id"]), VOICE,sum(map(len,SESSIONS))):
        assert all(a[k]==b[k] for k in ("pcm_sha256","submitted","recognition_mode","engine"))
        for k in changes:
            item = "answer" if k=="answers" else "rendered"
            def value(r):
                if item=="answer":
                    return r.get(item)
                return [part["text"] for part in r.get(item,[])]
            if value(a)!=value(b):
                changes[k].append([a["block"],a["id"]])
    out = dict(changes=changes)
    for arm in (BASE,VOICE):
        batch = [r for r in rows if r["arm"]==arm]
        out[arm] = dict(n=len(batch), failures=sum(bool(r.get("failure")) for r in batch),
            one_request=sum(r.get("calls")==1 for r in batch),
            one_runner=sum(r["server_owned"] and r["server_starts"]==1 for r in batch),
            split=sum(len(r.get("delivered",[]))==2 for r in batch),
            exact=sum(r.get("word_errors")==0 for r in batch),
            **timings(batch, "review_ready_s confirmation_s dispatch_s first_generated_s first_sentence_s "
                "complete_text_s confirmation_to_text_s first_ready_s confirmation_to_first_ready_s "
                "waveform_ready_s text_to_first_ready_s text_to_full_ready_s estimated_margin_s "
                "server_peak_rss_kib worker_peak_rss_kib driver_maxrss_kib first_visible_s first_audible_s"))
    return out


if __name__=="__main__":
    folder=Path(sys.argv[1])
    print(json.dumps(dict(recognition=recognition(folder),rendering=rendering(folder),pipeline=pipeline(folder)),
                     allow_nan=False,sort_keys=True))
