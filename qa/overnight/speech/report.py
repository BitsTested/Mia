"""Rebuild speech statistics with python -m qa.overnight.speech.report <evidence>."""
from collections import defaultdict
import json
from pathlib import Path
import sys

from qa.foundation.report import distribution, lines
from qa.overnight.speech.study import ACOUSTICS, FROZEN, SESSIONS
from qa.overnight.speech.pause import PHRASES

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


def pauses(folder):
    header, *rows = lines(folder/"pause.jsonl")
    assert header["source"] == FROZEN
    groups = defaultdict(list)
    # The initial job failed in the optional file reader after every synthetic
    # pair. Require all of those plus the separate complete read-only job.
    baseline = [r for r in rows if r["arm"] == BASE]
    assert len(baseline) == len(PHRASES)*4 and all(r["languages"] != "es-VE" for r in rows)
    natural, *clips = lines(folder/"read.jsonl")
    assert natural["source"] == FROZEN and natural["slr75"]
    assert all(natural[k]==header[k] for k in ("model","variant","voice","threads"))
    assert all(r["languages"]=="es-VE" for r in clips)
    read_pairs = [r for r in clips if r["arm"] != "all_pauses"]
    for a,b in paired(read_pairs, lambda r:r["id"], "explicit_es", 10):
        assert a["pcm_sha256"] == b["pcm_sha256"] and a["reference"] == b["reference"]
        groups["read/all_auto"].append(a)
        groups["read/all_explicit_es"].append(b)
    rows += [r for r in clips if r["arm"] != "explicit_es"]
    for r in rows:
        if not r["split"]:
            assert r["arm"] == BASE
            category = "read" if r["languages"]=="es-VE" else "synthetic"
            groups[category+"/ineligible"].append(r)
    eligible = [r for r in rows if r["split"]]
    pairs = paired(eligible,lambda r:(r["id"],r["languages"]),"all_pauses",len(eligible)//2)
    for a,b in pairs:
        assert a["pcm_sha256"] == b["pcm_sha256"] and a["reference"] == b["reference"]
        lang = a["languages"]
        group = "read" if lang=="es-VE" else "same" if lang[:2]==lang[-2:] else "switch"
        for r in (a,b):
            groups[group+"/"+r["arm"]].append(r)
    out = {}
    for key, batch in sorted(groups.items()):
        words = sum(r["words"] for r in batch)
        edits = sum(r["errors"] for r in batch)
        out[key] = dict(n=len(batch), words=words, edits=edits, wer=round(edits/words,4),
            exact=sum(r["errors"] == 0 for r in batch),
            pending=sum(r["pending_review"] for r in batch),
            multi_detector=sum(sum(d[0]=="auto" for d in r["detector"])>1 for r in batch),
            **timings(batch,"listen_ms cpu_s"))
    return out


def retries(folder):
    left,*old = lines(folder/"retry-control.jsonl")
    right,*new = lines(folder/"retry-recovery.jsonl")
    assert left["source"] == FROZEN and left["voice"] != right["voice"]
    assert left["model"] == right["model"] and left["threads"] == right["threads"] == 4
    assert len(old)==len(new)==9
    out = dict(changed=[])
    for a,b in zip(old,new):
        assert all(a[k] == b[k] for k in ("id","languages","reference","pcm_sha256"))
        if a["draft"] != b["draft"] or a["pending_review"] != b["pending_review"]:
            out["changed"].append([a["id"],a["languages"]])
    for rows,arm in ((old,"control"),(new,"recovery")):
        assert all(r["pending_review"] != r["recognition_failed"] for r in rows)
        out[arm] = dict(n=len(rows),exact=sum(r["errors"]==0 for r in rows),
                        pending=sum(r["pending_review"] for r in rows),
                        unavailable=sum(r["recognition_failed"] for r in rows),
                        **timings(rows,"listen_ms"))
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
            values = [r.get(item) if item=="answer" else [part["text"] for part in r.get(item,[])]
                      for r in (a,b)]
            if values[0] != values[1]:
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
    print(json.dumps(dict(recognition=recognition(folder),pauses=pauses(folder),retries=retries(folder),
                          rendering=rendering(folder),pipeline=pipeline(folder)),
                     allow_nan=False,sort_keys=True))
