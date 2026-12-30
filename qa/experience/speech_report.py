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


def probe(root, explicit=None):
    result = {}
    for mode in ("auto","explicit"):
        base = explicit if mode=="explicit" and explicit else root
        path = base/("paired-recognition-"+mode)/(mode+".jsonl")
        head,*rows = [json.loads(l) for l in path.read_text(encoding="utf-8").splitlines()]
        speech = [r for r in rows if r["words"]]
        quiet = [r for r in rows if not r["words"]]
        if (len(speech) != (48 if head["source"] else 38) or len(quiet)!=2
                or len({r["sha256"] for r in rows}) != len(rows) or head["mode"] != mode):
            raise ValueError(path)
        if any(("raw_onset" in r) != bool(r["pad_ms"]) or set(r["order"]) !=
               ({"control","zero_temp","raw_onset"} if r["pad_ms"] else {"control","zero_temp"})
               for r in rows):
            raise ValueError("Unmatched recognition variants")
        def summary(group, variant):
            trials = [r[variant] for r in group]
            return dict(words=sum(r["words"] for r in group),
                        exact=sum(t["errors"]==0 for t in trials),
                        errors=sum(t["errors"] for t in trials),
                        rejected=sum(t["recognition_failed"] for t in trials),
                        listen_ms=dist([t["listen_ms"] for t in trials]))
        report = dict(job=head["job"], revision=head["head"], nonspeech_false_drafts=[(r["id"],arm) for r in quiet
                                               for arm in r["order"] if r[arm]["draft"]])
        for variant in ("raw_onset","zero_temp"):
            # Omit unmodified onset trials from both sides of that comparison.
            eligible = [r for r in speech if variant in r]
            by_locale = {}
            for locale in ("all","en-us","es-419","es-VE"):
                group = [r for r in eligible if locale=="all" or r["locale"]==locale]
                if group:
                    by_locale[locale] = {arm:summary(group,arm) for arm in ("control",variant)}
            by_locale["better"] = [r["id"] for r in eligible if r[variant]["errors"]<r["control"]["errors"]]
            by_locale["worse"] = [r["id"] for r in eligible if r[variant]["errors"]>r["control"]["errors"]]
            report[variant] = by_locale
        result[mode] = report
    return result


def voice(root):
    result = {}
    by_arm = {"control":[], "candidate":[]}
    identity = {}
    for block in (0,1):
        exp = {arm:read(root/f"{block}-{arm}.jsonl") for arm in by_arm}
        paired(exp,lambda r:(r["reference"],r["pcm_sha256"],r["engine"],r["recognition_mode"]))
        for k in ("gguf_sha256","asr_sha256","server_sha256","instrument_sha256","recognition_threads","dependencies"):
            if exp["candidate"][0][k] != exp["control"][0][k]:
                raise ValueError("Changed control "+k)
        for arm,(head,rows) in exp.items():
            state = (head["source"],head["application_sha256"],head["job"],head["cpu"])
            if identity.setdefault(arm,state) != state:
                raise ValueError("Different application or host across conversations")
            if len(rows) != 6 or head["arm"] != arm or head["block"] != block:
                raise ValueError(arm)
            by_arm[arm] += [dict(r,block=block) for r in rows]
    signature = None
    for arm,rows in by_arm.items():
        checks = [json.loads(l) for l in (root/f"check-{arm}.jsonl").read_text(encoding="utf-8").splitlines()]
        observed = [(r["id"],r["sha256"],r["mode"],r["asr_sha256"],r["threads"]) for r in checks]
        if signature is None:
            signature = observed
        if (signature != observed or [r["id"] for r in checks] != [1,14,15,21,30,34,37,"silence","noise"]
                or any(r["arm"]!=arm or r["source"]!=identity[arm][0] for r in checks)):
            raise ValueError("Unmatched integrated recognition checks")
        explicit = [r for r in checks if r["ref"] and r["mode"]!="auto"]
        loop, = [r for r in checks if r["id"]==34]
        result.setdefault("separate_asr",{})[arm] = dict(
            explicit_ms=dist([r["listen_ms"] for r in explicit]),
            explicit_exact=sum(not r["errors"] for r in explicit),
            explicit_errors=sum(r["errors"] for r in explicit),
            nonspeech_false_drafts=[r["id"] for r in checks if not r["ref"] and r["draft"]],
            auto_noisy_rejected=loop["recognition_failed"],
            auto_noisy_errors=loop["errors"],auto_noisy_ms=loop["listen_ms"])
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
    report = legacy if (root/"legacy-asr").exists() else probe if (root/"paired-recognition-auto").exists() else voice
    print(json.dumps(report(*map(Path,sys.argv[1:])), indent=2))
