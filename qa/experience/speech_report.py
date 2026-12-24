"""Verify paired controls and summarize offline speech artifacts. No cross-host ratios."""
import json
from math import ceil
from pathlib import Path
from statistics import median
import sys


def read(path):
    header, *rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
    measurements = [r for r in rows if r["stage"] != "loaded"]
    if [r["id"] for r in measurements] != list(range(1,len(measurements)+1)) or not measurements:
        raise ValueError(path)
    return header, rows


def dist(values):
    v = sorted(values)
    if not v:
        return None
    return dict(n=len(v), median=round(median(v),4),
                p95=round(v[ceil(.95*len(v))-1],4), max=round(v[-1],4))


def metrics(rows, *keys):
    return {k:dist([r[k] for r in rows if r.get(k) is not None]) for k in keys}


def paired(experiments, signature):
    wanted = None
    for header, rows in experiments.values():
        sample = header["job"], header["cpu"], [signature(r) for r in rows]
        if wanted is None:
            wanted = sample
        if not sample[0] or sample != wanted:
            raise ValueError("Unmatched job, processor or inputs")


def legacy(root):
    asr = {arm:read(root/"legacy-asr"/(arm+".jsonl")) for arm in ("085","095","096","explicit")}
    tts = {arm:read(root/"legacy-tts"/(arm+".jsonl")) for arm in ("085","095","096","threads3")}
    paired(asr, lambda r:(r.get("asr"), r.get("pcm"), r.get("ref")))
    paired(tts, lambda r:(r["voice"], r["language"], "".join(c["text"] for c in r["clips"])))
    result = dict(asr={}, tts={})
    for arm, (head, data) in asr.items():
        loaded, *rows = data
        if len(rows) != 16 or loaded["stage"] != "loaded":
            raise ValueError(arm)
        categories = {}
        for mode in ("all","en","es"):
            group = [r for r in rows if mode=="all" or r["language"]==mode]
            categories[mode] = dict(**metrics(group, "seconds","cpu_s"),
                                   exact=sum(r["exact"] for r in group),
                                   words=sum(r["words"] for r in group),
                                   errors=sum(r["errors"] for r in group),
                                   failed=[r["id"] for r in group if r["failure"]])
        result["asr"][arm] = dict(**categories, startup_s=round(loaded["seconds"],4),
                                   peak_mib=round(max(r["peak_kib"] for r in rows)/1024,2))
    for arm, (head, rows) in tts.items():
        if len(rows) != 7 or [r["cold"] for r in rows] != [True]+[False]*5+[True]:
            raise ValueError(arm)
        result["tts"][arm] = dict(
            warm_dora=metrics(rows[1:6],"first_ready_s","all_ready_s","worker_cpu_s"),
            cold_dora_s=round(rows[0]["first_ready_s"],4), cold_claude_s=round(rows[-1]["first_ready_s"],4),
            peak_mib=round(max(r["worker_peak_rss_kib"] for r in rows)/1024,2),
            split_ids=[r["id"] for r in rows if len(r["clips"])>1])
    return result


def voice(root):
    result = {}
    by_arm = {"control":[], "candidate":[]}
    for block in (0,1):
        exp = {arm:read(root/f"{block}-{arm}.jsonl") for arm in by_arm}
        paired(exp,lambda r:(r["reference"],r["pcm_sha256"],r["engine"]))
        for k in ("gguf_sha256","asr_sha256","server_sha256","instrument_sha256","recognition_threads","dependencies"):
            if exp["candidate"][0][k] != exp["control"][0][k]:
                raise ValueError("Changed control "+k)
        for arm,(head,rows) in exp.items():
            if len(rows) != 6 or head["arm"] != arm or head["block"] != block:
                raise ValueError(arm)
            by_arm[arm] += [dict(r,block=block) for r in rows]
    for arm,rows in by_arm.items():
        failed = [(r["block"],r["id"],r.get("failure")) for r in rows
                  if r.get("failure") or r.get("calls") != 1 or not r["server_owned"]
                  or r["server_starts"] != 1 or r["server_requests"] != r["id"]]
        result[arm] = dict(failed=failed, reviewed=sum("suggestion" in r for r in rows),
            review_edits=sum(r.get("word_errors",0) for r in rows),
            reviewed_words=sum(r.get("words",0) for r in rows),
            review_exact=sum(r.get("word_errors")==0 for r in rows),
            **metrics(rows,"review_ready_s","first_generated_s","confirmation_to_text_s","complete_text_s",
                      "confirmation_to_first_ready_s","first_ready_s","text_to_first_ready_s",
                      "waveform_ready_s","decode_tokens","waveform_duration_s",
                      "server_peak_rss_kib","driver_maxrss_kib","worker_peak_rss_kib"),
            warm=metrics([r for r in rows if r["id"]>1],"review_ready_s","complete_text_s","first_ready_s",
                         "text_to_first_ready_s","waveform_ready_s"))
    return result


if __name__=="__main__":
    root=Path(sys.argv[1])
    print(json.dumps((legacy if (root/"legacy-asr").exists() else voice)(root), indent=2))
