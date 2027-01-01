"""Verify matched pairs and score declared terms separately from WER."""
from collections import defaultdict
import json
from math import ceil
from pathlib import Path
from statistics import median
import sys

sys.path.insert(0, "qa/1ef7")
from asr import words, errors


def rows(path):
    return list(map(json.loads, path.read_text().splitlines()))


def critical_words():
    d = Path("docs/roadmaps/evidence/096-architecture/speech")
    terms = {r["id"]:r["terms"] for fn in ("common-critical","native-critical")
             for r in rows(d/(fn+".jsonl")) if r["arm"] in ("base","male-base")}
    terms.update({200+i:s.split() for i,s in enumerate((
        "hi doing", "tardes hoy", "not open box", "no manana parque",
        "help no sola", "dos|2 libros one|1", "train nunca ascensor", "lloviendo coat",
        "hi doing", "six|6 not sixteen|16", "jose no fernando", "not move return"))})
    return terms


def ms(data):
    x = sorted(data)
    return [round(median(x),3), x[ceil(.95*len(x))-1], x[-1]]


def transcript_summary(source):
    terms = critical_words()
    pairs = defaultdict(dict)
    groups = defaultdict(lambda:defaultdict(list))
    for r in rows(source):
        i = r["id"]
        assert i not in pairs[r["arm"]]
        pairs[r["arm"]][i] = (r["sha256"],r["reference"],r["group"])
        tokens = words(r["heard"])
        ref = words(r["reference"])
        assert len(ref) == r["words"] and errors(ref,tokens) == r["errors"]
        content = " "+" ".join(tokens)+" "
        r["terms"] = len(terms.get(i,()))
        r["hits"] = sum(any(" "+w.replace("_"," ")+" " in content for w in term.split("|"))
                        for term in terms.get(i,()))
        groups[r["group"]][r["arm"]].append(r)
        if r["reference"]:
            groups["all-speech"][r["arm"]].append(r)
    assert pairs["LocalSpeech"]==pairs["PauseSpeech"] and len(pairs["LocalSpeech"])==51
    out={}
    for category,arms in groups.items():
        out[category] = {}
        for arm, data in arms.items():
            out[category][arm]=dict(n=len(data),exact=sum(row["errors"]==0 for row in data),
                edits=sum(row["errors"] for row in data), words=sum(row["words"] for row in data),
                hits=sum(row["hits"] for row in data),terms=sum(row["terms"] for row in data),
                rejected=sum(bool(row["failed"]) for row in data),
                mixed_detected=sum(row["mixed"] for row in data),
                below_two_s=sum(row["ms"]<2000 for row in data),
                median_p95_max_ms=ms(row["ms"] for row in data))
    return out


def synthesis_summary(source):
    pairs=defaultdict(dict)
    grouped=defaultdict(list)
    for row in rows(source):
        key=row["voice"],row["language"],row["text"]
        assert row["split"] not in pairs[key]
        pairs[key][row["split"]]=row
        assert len(row["parts"]) == (2 if row["split"] else 1)
        for part in row["parts"]:
            assert [r["rate"] for r in part["speeds"]] == [1,1.5,2]
        grouped[key[:2]].append(row)
    assert len(pairs)==6 and all(len(d)==2 for d in pairs.values())
    out={}
    for key,data in grouped.items():
        for split in (False,True):
            group = [r for r in data if r["split"] is split]
            out["-".join((*key,"parts" if split else "whole"))]=dict(
                n=len(group),first_median_ms=round(median(r["first_ms"] for r in group),2),
                full_median_ms=round(median(r["all_ms"] for r in group),2),
                cues=sum(v["cues"] for r in group for p in r["parts"] for v in p["speeds"]),
                peak_kib=max(r["peak_kib"] for r in group))
    return out


if __name__=="__main__":
    path=Path(sys.argv[1])
    print(json.dumps(dict(asr=transcript_summary(path/"speech-asr.jsonl"),
                          tts=synthesis_summary(path/"speech-tts.jsonl")),indent=2))
