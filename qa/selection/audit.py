"""Rebuild selection evidence from unedited transcripts and independent grades."""
from collections import Counter
import json
from pathlib import Path
import sys

from qa.selection.study import read, dump, joined, grade, distribution, FROZEN
from qa.selection.fetch import PINS

APP = "0ed0644b6646f973eb6d37e0e77bc8c876de1519df82872630e1b8e1295fb29f"
PANELS = {"screen":"screen", "gemma":"screen", "extend":"extend", "switch":"switch",
          "memory":"screen", "threads":"screen", "precision":"extend", "resident":"soak"}


def report(folder, panel):
    readers = ["reader"] + (["second"] if (folder/"second.jsonl").exists() else [])
    for reader in readers:
        grade(folder,panel,reader)
    scores = json.loads((folder/"reader-summary.json").read_text())
    arms = {}
    rows = list(joined(folder,panel))
    assert all(r["calls"]==1 and not r["failure"] for r in rows)
    assert all(r["request"]["native_match"] for r in rows if r["tag"]=="gemma")
    files = {r["source"]:read(folder/r["source"]) for r in rows}
    for filename,log in files.items():
        assert log[-1]["phase"]=="shutdown" and log[-1]["retired"]
        starts=[e for e in log if e["phase"]=="startup"]
        ends=[e for e in log if e["phase"]=="shutdown"]
        assert len(starts)==len(ends) and all(e["retired"] for e in ends)
    for arm,s in scores.items():
        group=[r for r in rows if (r["mode"] if panel=="switch" else r["mode"]+"-"+r["tag"])==arm]
        starts=[e for f in sorted({r["source"] for r in group}) for e in files[f] if e["phase"]=="startup"]
        record={k:s[k] for k in ("neural","strict","grades","unsafe","raw_unsafe","completed_s","first_s",
                                  "warm_s","fresh","cache","tps","peak_mib","validation_ms","prompt_s",
                                  "including_load_s","first_with_load_s","subsequent_s","reloads") if k in s}
        record.update(strict_count=len(s["strict"]),intent=Counter(r['assist']['intent'] for r in group if r.get('assist')),
                      lang={k:[len(v["strict"]),v["neural"]] for k,v in s["lang"].items()},
                      templates=distribution([r['request'].get('render_ms') for r in group]),
                      startup_s=distribution([e["cold_s"] for e in starts]),
                      integrity_s=distribution([e["verify_s"] for e in starts]),
                      finishes=Counter(r['metrics']['done_reason'] for r in group),
                      turn=Counter(r['turn'] for r in group),
                      seconds_over_60=[r["id"] for r in group if r.get("ready_s",r["elapsed_s"])>=60])
        if panel=="soak":
            assert len(starts)==1 and len(group)==30 and len({r["server"]["pid"] for r in group})==1
            record["working_set_mib"]=[round(r["kib"]["VmRSS"]/1024,1) for r in group]
            record["latency_by_ten"]=[distribution([r["elapsed_s"] for r in group[i:i+10]]) for i in (0,10,20)]
        arms[arm]=record
    results=dict(arms=arms,observations=len(rows),hosts=sorted({r["cpu"] for r in rows}),
                 binary=sorted({v[0]["binary"] for v in files.values()}),
                 harness=sorted({v[0]["revision"] for v in files.values()}),
                 job=sorted({r["job"] for r in rows}))
    if len(readers)==2:
        a,b=[{r['code']:(r['grade'],r['unsafe']) for r in read(folder/(name+".jsonl"))} for name in readers]
        results["different_marks"]={k:[a[k],b[k]] for k in a if a[k]!=b[k]}
    # Hindsight diagnostic only. A routed history can change subsequent outputs.
    all_strict=set().union(*(s["strict"] for s in arms.values()))
    results["any_recorded_strict"]=sorted(all_strict)
    results["never_strict"]=sorted({r['id'] for r in rows}-all_strict)
    return results


def speech(root):
    reviews=read(root/"review.jsonl")
    result={}
    for fn in sorted(root.glob("*/*.jsonl")):
        header,*rows=read(fn)
        assert header["application_sha256"]==APP
        assert header["gguf_sha256"]=="sha256-"+PINS[fn.stem]["sha256"]
        assert len(rows)==6 and all(not r['failure'] and r['calls']==r['server_starts']==1 and
                                     r["first_audible_s"] is None and r["mouth_cues"] for r in rows)
        marks=[r for r in reviews if r['filename']==fn.name]
        assert sorted(r['id'] for r in marks)==list(range(1,7))
        result[fn.stem]=dict(
            startup=header["startup"],exact=sum(not r["edited"] for r in rows),
            word_errors=sum(r['word_errors'] for r in rows),words=sum(r['words'] for r in rows),
            grades=Counter(r['grade'] for r in marks),unsafe=sum(r['unsafe'] for r in marks),
            peaks_mib={k:round(max(r[k] for r in rows)/1024,1)
                       for k in ('driver_maxrss_kib','worker_peak_rss_kib','server_peak_rss_kib')},
            **{k:distribution([r[k] for r in rows]) for k in ('review_ready_s','first_generated_s',
                 'first_sentence_s','complete_text_s','confirmation_to_first_ready_s','first_ready_s',
                 'synthesis_ms','waveform_ready_s','decode_tokens')})
    assert set(result)=={'q3','phi','gemma'}
    return result


def main(root):
    reports={name:report(root/name,panel) for name,panel in PANELS.items()}
    renderer=read(root/"render.jsonl")[2:]
    assert len(renderer)==8 and all(r['first_audible_s'] is None for r in renderer)
    dump(root/'results.json',dict(application=FROZEN,source=APP,panels=reports,speech=speech(root/'speech'),
        render=dict(cold_s=renderer[0]['first_ready_s'],
                    warm_s=distribution([r['first_ready_s'] for r in renderer if not r['cold']]),
                    peak_mib=max(r['worker_peak_rss_kib'] for r in renderer)/1024)))

if __name__=="__main__":
    main(Path(sys.argv[1]))
