"""Validate all pairs and recalculate summary without ASR assets or external packages."""
from hashlib import sha256
import json
from math import ceil
from pathlib import Path
from statistics import median
import sys

HERE = Path(__file__).resolve().parent
PRIOR = HERE.parents[1] / "096-qualification" / "speech"
sys.path.insert(0, str(HERE.parents[4] / "qa" / "1ef7"))
from asr import PIN, SHA, errors, words

# Each population is a set of audio IDs. Greeting and all_speech overlap other groups.
GROUPS = {
    "all_speech": [*range(1, 29), *range(31, 37)],
    "two_greetings": [1, 11, *range(31, 37)],
    "english": range(1, 16),
    "english_10db": range(16, 19),
    "mixed": [19, 20],
    "spanish": [21, 22],
    "venezuela_10db": range(23, 29),
    "english_tempo": [31, 32, 34, 35],
    "english_6db": [33, 36],
    "nonspeech": [29, 30],
}


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def stats(items):
    seconds = sorted(r["seconds"] for r in items)
    n = len(seconds)
    total = sum(r["words"] for r in items)
    mistakes = sum(r["errors"] for r in items)
    return dict(n=n, words=total, errors=mistakes, wer=round(mistakes / total, 5) if total else None,
                exact=sum(bool(r["words"]) and not r["errors"] for r in items),
                rejected=[r["id"] for r in items if r["unavailable"]],
                retries=[r["id"] for r in items if r.get("retry")],
                median_s=round(median(seconds), 4), p95_s=round(seconds[ceil(.95*n)-1], 4),
                max_s=round(seconds[-1], 4))


def summarize(path):
    meta, *rows = map(json.loads, path.read_text(encoding="utf8").splitlines())
    prior = PRIOR / "recognition.jsonl"
    assert meta["model"] == SHA and meta["pin"] == PIN
    assert meta["prior_sha256"] == digest(prior)
    for p in (HERE/"paired.py", PRIOR/"recognition_probe.py", HERE.parents[4]/"qa/1ef7/asr.py"):
        assert meta["code"][p.name] == digest(p)
    _, *previous = map(json.loads, prior.read_text(encoding="utf8").splitlines())
    history = {(r["id"], r["mode"]): r for r in previous}
    pairs = {}
    changed_baseline = []
    assert len(rows) == 144, f"Expected 144 trials, got {len(rows)}"
    for i in range(1, 37):
        batch = rows[(i-1)*4:i*4]
        for key in ("reference", "group", "source", "pcm_sha256", "pcm_s"):
            assert len({r[key] for r in batch}) == 1
        explicit = "es" if 21 <= i <= 28 else "en"
        for position, r in enumerate(batch):
            assert r["id"] == i and r["position"] == position
            mode, width = r["mode"], r["width"]
            assert mode in (explicit, "auto") and width in (5, 8)
            tag = "explicit" if mode == explicit else "auto"
            assert (i, tag, width) not in pairs
            pairs[i, tag, width] = r
            assert r["suggestion"] == r.get("original", "")
            assert r["timings"]["repair_attempts"] == 0
            assert bool(r["unavailable"]) != bool(r["suggestion"])
            if r["suggestion"]:
                assert r["timings"]["repair_policy"] == "review_first"
            ref = words(r["reference"])
            assert r["words"] == len(ref)
            assert r["errors"] == errors(ref, words(r["suggestion"]))
            if i <= 30:
                historic = history[i, mode]
                assert all(historic[k] == r[k] for k in ("pcm_sha256", "reference", "group", "source"))
                if width == 5 and r["suggestion"] != historic["suggestion"]:
                    changed_baseline.append([i, mode])
    summary = {}
    for label, ids in GROUPS.items():
        group = summary[label] = {}
        for tag in ("explicit", "auto"):
            a, b = ([pairs[i, tag, w] for i in ids] for w in (5, 8))
            deltas = [y["seconds"] - x["seconds"] for x, y in zip(a, b)]
            group[tag] = dict(beam5=stats(a), beam8=stats(b), median_paired_delta_s=round(median(deltas),4),
                              changed_ids=[x["id"] for x, y in zip(a, b) if x["suggestion"] != y["suggestion"]],
                              improved_ids=[x["id"] for x, y in zip(a, b) if x["errors"] > y["errors"]],
                              worsened_ids=[x["id"] for x, y in zip(a, b) if x["errors"] < y["errors"]])
    return dict(sha256=digest(path), reviewed=sum(bool(r["suggestion"]) for r in rows),
                rejected=sum(bool(r["unavailable"]) for r in rows), prior_control_differences=changed_baseline,
                process_peak_kib=max(r["driver_peak_kib"] for r in rows), groups=summary)


def verify_repeats():
    """Check the separate follow-up trials and join them to the primary recordings."""
    trial = HERE/"paired.jsonl"
    _, *rows = map(json.loads, trial.read_text(encoding="utf8").splitlines())
    lookup = {(r["id"], r["mode"], r["width"]): r for r in rows}
    for script in ("repeat", "noisy"):
        meta, *extra = map(json.loads, (HERE/f"{script}.jsonl").read_text(encoding="utf8").splitlines())
        assert len(extra) == 8 and meta["trial_sha256"] == digest(trial)
        assert meta["script_sha256"] == digest(HERE/f"{script}.py") and meta["model"] == SHA
        if script == "noisy":
            assert meta["observer_sha256"] == digest(HERE/"repeat.py")
        seen = set()
        for item in extra:
            ref = item if script == "noisy" else meta
            i = ref["id"]
            assert i in ((33, 36) if script == "noisy" else (13,))
            rep = item.get("repeat", 1)
            assert rep in ((1,) if script == "noisy" else (1, 2))
            key = (i, item["mode"], item["width"])
            assert key[1] in ("en", "auto") and (key, rep) not in seen
            seen.add((key, rep))
            control = lookup[key]
            assert ref["pcm_sha256"] == control["pcm_sha256"]
            assert ref["reference"] == control["reference"]
            assert item["same_as_trial"] == (item["original"] == control["original"])
            assert item["original"] == "".join(seg["text"] for seg in item["segments"]).strip()


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Run without -O for integrity checks")
    if len(sys.argv) == 1:
        verify_repeats()
    print(json.dumps(summarize(Path(sys.argv[1]) if len(sys.argv) > 1 else HERE/"paired.jsonl"), indent=2))
