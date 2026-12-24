"""Paired Venezuelan read speech on DesktopSession.listen with review required.

Use --fetch with an empty private audio directory to acquire selected WAV ranges
and their references, then run offline with --whisper and --output. Never copy
the WAV files into public evidence. Source and license accompany the report.
"""
import argparse
from contextlib import closing
from hashlib import sha256
from importlib.metadata import version
import json
import os
from pathlib import Path
from statistics import median
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import perf_counter
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT/"qa"/"1ef7")]
import asr

# Selected by reference before decoding. One clip per speaker prefix, focusing
# on negation, locations, dates, amounts and times. No recognition hints.
IDS = (
    "vef_02484_00223804236", "vef_03397_00121193563", "vef_04310_00541612363",
    "vef_05223_00059374776", "vef_07049_00750773295", "vef_07508_01662797617",
    "vef_08421_00853144941", "vef_08784_02107280034", "vef_09334_01745919406",
    "vef_09697_00466269344",
)
SOURCE = dict(
    corpus="OpenSLR SLR75 Venezuelan Spanish female read speech",
    url="https://www.openslr.org/75/", archive=asr.URL,
    attribution="Copyright Google Inc., 2018–2019. Guevara-Rukoz et al. (2020), "
                "Crowdsourcing Latin American Spanish for Low-Resource Text-to-Speech, "
                "LREC 2020, pp. 6504–6513. https://aclanthology.org/2020.lrec-1.801/",
    license="Excerpts and derived dataset portions remain CC BY-SA 4.0. "
            "https://creativecommons.org/licenses/by-sa/4.0/",
    changes="Selected indexed sentences, removed _letter tags, resampled WAV to mono "
            "16 kHz float PCM in memory, generated recognition drafts. Scoring ignores "
            "case, accents and punctuation. Digits and words differ. No audio distributed.",
)


def offline(event, args):
    if event == "socket.connect":
        raise RuntimeError("Offline recognition only")


def digest(path):
    with path.open("rb") as source:
        result = sha256()
        for block in iter(lambda: source.read(1024**2), b""):
            result.update(block)
    return result.hexdigest()


def review(session, audio, reference, mode):
    session.configure(mode, False, None)
    session.speech.record = lambda *args, **kwargs: audio
    started = perf_counter()
    try:
        result = session.listen(lambda *_: None)
    except ValueError as exc:
        if not str(exc).startswith("No supported speech recognized"):
            raise
        result = None
    elapsed = round((perf_counter()-started)*1000, 3)
    if (session.pipeline_timings["repair_attempts"] or session.model.answer_calls
            or (session.pending is None) != (result is None)):
        raise AssertionError("Unexpected confirmation or repair state")
    review_text = result["suggestion"] if result else ""
    row = dict(mode=mode, listen_ms=elapsed, recognition_failed=result is None,
               pending_review=session.pending is not None,
               draft=review_text, original=result["original"] if result else "",
               language=result["language"] if result else None,
               retry=result["recognition_retry"] if result else None,
               errors=asr.errors(asr.words(reference), asr.words(review_text)))
    session.discard()
    return row


def summarize(rows, mode):
    results = [row[mode] for row in rows]
    words = sum(row["words"] for row in rows)
    errors = sum(r["errors"] for r in results)
    timings = [r["listen_ms"] for r in results]
    return dict(clips=len(rows), words=words, errors=errors, wer=errors/words,
                exact=sum(r["errors"] == 0 for r in results),
                failures=sum(r["recognition_failed"] for r in results),
                pending=sum(r["pending_review"] for r in results),
                spanish=sum(r["language"] == "es" for r in results),
                median_ms=median(timings), maximum_ms=max(timings))


def run(audio, whisper, output):
    os.environ["HF_HUB_OFFLINE"] = "1"
    sys.addaudithook(offline)
    commit = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    from mia_desktop_session import DesktopSession
    from mia_mind import DEFAULT_MODEL, LocalModel
    from mia_voice import LocalSpeech, recognition_cpu_threads
    refs = json.loads((audio/"texts.json").read_text(encoding="utf8"))
    if set(refs) != set(IDS):
        raise ValueError("Expected the preselected OpenSLR references")
    base = next(whisper.glob("models*/snapshots/" + asr.PIN))
    if digest(base/"model.bin") != asr.SHA:
        raise ValueError("Unexpected Whisper model")
    speech = LocalSpeech()
    speech.model_name = str(base)
    start = perf_counter()
    speech.load(download=False)
    model_init_ms = round((perf_counter()-start)*1000, 3)
    rows = []
    with TemporaryDirectory(dir=output.parent) as tmp, closing(DesktopSession(
            Path(tmp)/"mind.sqlite3", model=LocalModel(DEFAULT_MODEL), speech=speech,
            review_first=True)) as session:
        prior = session.mind.language
        for n, clip in enumerate(IDS):
            wav = audio/f"{clip}.wav"
            pcm = asr.read_signal(wav)
            pcm.setflags(write=False)
            row = dict(id=clip, reference=refs[clip], words=len(asr.words(refs[clip])),
                       wav_sha256=digest(wav), pcm_sha256=sha256(pcm).hexdigest(),
                       seconds=len(pcm)/16000, order=["auto", "es"] if n%2 == 0 else ["es", "auto"])
            for mode in row["order"]:
                row[mode] = review(session, pcm, refs[clip], mode)
            rows.append(row)
            print(clip, row["auto"]["errors"], row["es"]["errors"], flush=True)
    report = dict(source=SOURCE, commit=commit,
        hashes={p.name: digest(p) for p in [ROOT/"mia_voice.py", ROOT/"mia_desktop_session.py",
                Path(asr.__file__), Path(__file__)]},
        versions={p: version(p) for p in ("numpy", "faster-whisper", "ctranslate2")},
        asr_revision=asr.PIN, asr_sha256=asr.SHA, threads=recognition_cpu_threads(),
        limits={p.name: p.read_text().strip() for p in
                (Path("/sys/fs/cgroup/cpu.max"), Path("/sys/fs/cgroup/memory.max")) if p.is_file()},
        previous_language=prior, model_init_ms=model_init_ms, review_first=True,
        confirmation="Draft held for review, discarded without submission",
        timing="Injected PCM to pending review or recognition failure, excluding model load",
        summary={m: summarize(rows, m) for m in ("auto", "es")},
        pairs=dict(es_fewer_errors=sum(r["es"]["errors"] < r["auto"]["errors"] for r in rows),
                   es_more_errors=sum(r["es"]["errors"] > r["auto"]["errors"] for r in rows),
                   es_faster=sum(r["es"]["listen_ms"] < r["auto"]["listen_ms"] for r in rows),
                   median_es_minus_auto_ms=round(median(
                       r["es"]["listen_ms"]-r["auto"]["listen_ms"] for r in rows), 3)),
        rows=rows)
    print(report["summary"])
    with output.open("x", encoding="utf8") as stream:
        json.dump(report, stream, ensure_ascii=False, indent=2)
        stream.write("\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("audio", type=Path)
    parser.add_argument("--fetch", action="store_true")
    parser.add_argument("--whisper", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    if args.fetch:
        if args.audio.exists() and any(args.audio.iterdir()):
            parser.error("Choose an empty scratch directory")
        with patch.object(asr, "IDS", IDS):
            asr.fetch(args.audio)
    elif args.whisper and args.output:
        run(args.audio, args.whisper, args.output)
    else:
        parser.error("Supply --fetch or both --whisper and --output")
