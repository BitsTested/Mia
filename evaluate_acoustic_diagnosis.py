"""4C.1 controlled diagnostic only; existing acceptance evaluators are unchanged.

Run each model in a separate process on the same host. Same generated PCM,
same original strict predicates, fixed beam=5, CPU int8, four threads.
No reference, expected language, or correction is passed to the decoder.
Explicit en/es are diagnostic arms, not automatic language predictions.
"""
import argparse
import hashlib
import importlib.metadata
import json
import platform
import re
import sys
import tempfile
from pathlib import Path
from time import perf_counter

import numpy as np
from scipy.signal import resample_poly
from evaluate_voice import sample, reject_network
from evaluate_bilingual_speech import words, wer
from mia_voice import LocalSpeech, MODEL_CACHE, MIN_RMS, QA_MODEL_NAMES

ARMS = (
    ("auto_raw", "auto", True, "raw"),
    ("en_raw", "en", True, "raw"),
    ("es_raw", "es", True, "raw"),
    ("auto_no_vad", "auto", False, "raw"),
    ("auto_gain", "auto", True, "gain"),
    ("auto_roundtrip_48k", "auto", True, "roundtrip"),
)

def digest(signal):
    return hashlib.sha256(np.asarray(signal, dtype="<f4").tobytes()).hexdigest()

def waveform(signal):
    return {"sha256": digest(signal), "samples": len(signal),
            "rate": 16000, "seconds": len(signal)/16000,
            "rms": float(np.sqrt(np.mean(signal**2))),
            "peak": float(np.max(np.abs(signal))),
            "clipped_fraction": float(np.mean(np.abs(signal)>=1)),
            "near_silence_fraction": float(np.mean(np.abs(signal)<MIN_RMS))}

def preprocess(signal, mode):
    if mode == "raw":
        return signal.copy()
    if mode == "gain":
        rms = float(np.sqrt(np.mean(signal**2)))
        peak = float(np.max(np.abs(signal)))
        if rms < MIN_RMS:
            return signal.copy()
        # Same peak-limited gain rule as record(); no guessed denoising.
        return (signal*min(4.0, max(1.0, 0.035/max(rms,1e-9)),
                           0.95/max(peak,1e-9))).astype(np.float32)
    if mode == "roundtrip":
        # Controlled 48 kHz resampling proxy, not real microphone evidence.
        return resample_poly(resample_poly(signal,3,1),1,3).astype(np.float32)
    raise ValueError(mode)

def peak_rss_mib():
    try:
        import resource
        value = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        return value/(1024*1024 if sys.platform=="darwin" else 1024)
    except ImportError:
        return None

def model_inventory(model_name):
    from faster_whisper.utils import download_model
    root = Path(download_model(model_name, local_files_only=True,
                               cache_dir=str(MODEL_CACHE)))
    files = {}
    for p in sorted(root.iterdir()):
        if p.is_file():
            h = hashlib.sha256()
            with p.open("rb") as stream:
                for block in iter(lambda: stream.read(1024*1024), b""):
                    h.update(block)
            files[p.name] = h.hexdigest()
    return {"snapshot": root.name, "sha256": files}

def main(model_name, output):
    sys.addaudithook(reject_network)
    inventory = model_inventory(model_name)
    speech = LocalSpeech(model_name, experimental_adaptive=False)
    started = perf_counter()
    speech.load(download=False)
    load_ms = (perf_counter()-started)*1000
    header = {"model":model_name, "model_inventory":inventory,
              "engine":importlib.metadata.version("faster-whisper"),
              "ctranslate2":importlib.metadata.version("ctranslate2"),
              "numpy":np.__version__, "host":platform.platform(),
              "cpu_int8_threads":4, "beam":5, "load_ms":load_ms,
              "load_peak_rss_mib":peak_rss_mib(),
              "provenance":"existing eSpeak synthetic fixtures only; no human audio"}
    print(json.dumps(header), flush=True)
    results = []
    with tempfile.TemporaryDirectory() as tmp:
        p = Path(tmp)/"sample.wav"
        def audio(voice,text):
            return sample(p,voice,text)
        def check(name,signal,reference,lang,required,forbidden=(),exploratory=False):
            # References stay in scoring; every arm gets only PCM and options.
            # No arm is selected from its score or used in production.
            raw = waveform(signal)
            for arm, selected, vad, mode in ARMS:
                prepared = preprocess(signal, mode)
                started = perf_counter()
                t, info, _ = speech._decode(prepared, selected, vad=vad,
                                             multilingual=(selected=="auto"), beam=5)
                elapsed = (perf_counter()-started)*1000
                normalized = " ".join(words(t.text))
                semantic = (all(re.search(pattern,normalized) for pattern in required)
                            and not any(re.search(pattern,normalized) for pattern in forbidden))
                language_ok = lang is None or t.language == lang
                row = {"case":name,"arm":arm,"reference":reference,
                       "expected_language":lang,"selected_language":selected,
                       "reported_language":t.language,
                       "automatic_language_error":(not language_ok if selected=="auto" and lang is not None else None),
                       "language_probability":t.language_probability,
                       "ranked_language_probs":getattr(info,"all_language_probs",None) if selected=="auto" else None,
                       "transcript":t.text,"semantic_pass":bool(semantic),
                       "pass":bool(semantic and language_ok),
                       "wer":wer(reference,t.text),"uncertain":list(t.uncertain),
                       "uncertainty_flag":bool(t.uncertain or t.language_probability<.75),
                       "decode_ms":elapsed,"first_decode":not results,
                       "peak_rss_mib":peak_rss_mib(),
                       "duration_after_vad":getattr(info,"duration_after_vad",None),
                       "raw_pcm":raw,"decoded_pcm":waveform(prepared),
                       "exploratory":exploratory}
                results.append(row)
                print(json.dumps(row,ensure_ascii=False),flush=True)
        check("english_short",audio("en-us","Close the door."),"Close the door.","en",
              [r"\bclose\b",r"\bdoor\b"],[r"\bopen\b"])
        check("spanish_short",audio("es","Abre la ventana."),"Abre la ventana.","es",
              [r"\babre\b",r"\bventana\b"],[r"\bcierra\b"])
        ref="Do not delete forty seven files."
        check("english_negative_quantity",audio("en-gb",ref),ref,"en",
              [r"\b(?:not|don't)\b",r"\bdelete\b",r"\b(?:47|forty seven|forty-seven)\b",r"\bfiles\b"])
        ref="No cierres treinta ventanas."
        signal=audio("es",ref)
        noise=np.random.default_rng(812).normal(0,.009,len(signal)).astype(np.float32)
        check("spanish_noisy_negative_quantity",signal+noise,ref,"es",
              [r"\bno\b",r"\bcierres\b",r"\b(?:30|treinta)\b",r"\bventanas\b"])
        ref="Please keep nine folders."
        check("quiet_quantity",audio("en-us",ref)*.22,ref,"en",
              [r"\bkeep\b",r"\b(?:9|nine)\b",r"\bfolders\b"],[r"\bnot\b"])
        ref="Guarda veintitrés fotos."
        check("spanish_quantity",audio("es",ref),ref,"es",
              [r"\bguarda\b",r"\b(?:23|veintitres)\b",r"\bfotos\b"],[r"\bno\b"])
        left="Keep the lights on."
        right="No cierres la puerta."
        mixed=np.concatenate((audio("en-us",left),np.zeros(4800,dtype=np.float32),audio("es",right)))
        check("mixed_pause",mixed,left+" "+right,None,
              [r"\blights\b",r"\bon\b",r"\bno\b",r"\bcierres\b",r"\bpuerta\b"],exploratory=True)
        ref="Pana, esa vaina está chévere."
        check("venezuelan_vocabulary",audio("es",ref),ref,"es",
              [r"\bpana\b",r"\bvaina\b",r"\bchevere\b"],exploratory=True)
        ref="Youse are drawlin with that jawn."
        check("philly_vocabulary",audio("en-us",ref),ref,"en",
              [r"\b(?:youse|yous)\b",r"\b(?:drawlin|drawling)\b",r"\bjawn\b"],exploratory=True)
        # No-speech negative control must not hallucinate words or inject hints.
        check("silence",np.zeros(32000,dtype=np.float32),"",None,[],[r"\w"])

    from statistics import median
    summary = []
    for arm, _, _, _ in ARMS:
        rows = [r for r in results if r["arm"]==arm]
        graded = [r for r in rows if not r["exploratory"]]
        failed = [r for r in graded if not r["pass"]]
        lang_errors = [r["automatic_language_error"] for r in rows
                       if r["automatic_language_error"] is not None]
        warm = [r["decode_ms"] for r in rows if not r["first_decode"]]
        summary.append({"arm":arm,"graded_passed":sum(r["pass"] for r in graded),
                        "graded_total":len(graded),
                        "semantic_passed":sum(r["semantic_pass"] for r in graded),
                        "exploratory_passed":sum(r["pass"] for r in rows if r["exploratory"]),
                        "exploratory_total":sum(r["exploratory"] for r in rows),
                        "mean_case_wer":sum(r["wer"] for r in rows)/len(rows),
                        "automatic_language_errors":sum(lang_errors) if lang_errors else None,
                        "automatic_language_total":len(lang_errors),
                        "failed_cases_flagged":sum(r["uncertainty_flag"] for r in failed),
                        "failed_cases":len(failed),
                        "warm_median_decode_ms":median(warm) if warm else None})
    report = {"header":header,"rows":results,"summary":summary,
              "acceptance":"NOT ASSESSED: diagnostic completion is not a pass"}
    Path(output).write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
    print(json.dumps(summary),flush=True)

def compare(base, small):
    reports = [json.loads(Path(p).read_text(encoding="utf-8")) for p in (base,small)]
    def manifest(r):
        return {(x["case"],x["arm"]): x["decoded_pcm"]["sha256"] for x in r["rows"]}
    assert reports[0]["header"]["model"]=="base" and reports[1]["header"]["model"]=="small"
    assert len(reports[0]["rows"]) == len(reports[1]["rows"]) == 10*len(ARMS)
    assert manifest(reports[0]) == manifest(reports[1]), "Unmatched PCM: do not compare"
    assert reports[0]["header"]["engine"] == reports[1]["header"]["engine"]
    assert reports[0]["header"]["ctranslate2"] == reports[1]["header"]["ctranslate2"]
    print("Matched PCM hashes; diagnostic complete, not an acceptance result.")
    for r in reports:
        print(json.dumps({"model":r["header"]["model"],"summary":r["summary"]}))

if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", choices=QA_MODEL_NAMES)
    parser.add_argument("--output")
    parser.add_argument("--compare",nargs=2)
    args=parser.parse_args()
    if args.compare:
        compare(*args.compare)
    elif args.model and args.output:
        main(args.model,args.output)
    else:
        parser.error("provide --model and --output or --compare")
