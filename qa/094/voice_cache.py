"""Compare matched reviewed speech and typed turns on an isolated Ollama listener."""
import argparse
from contextlib import closing
from hashlib import file_digest
import json
from pathlib import Path
import re
import sys
from tempfile import TemporaryDirectory
from time import perf_counter

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.append(str(ROOT / "qa/1ef7"))

from faster_whisper import WhisperModel
from asr import SHA, read_signal
from mia_acceleration import installed_digest
from mia_desktop_session import DesktopSession
from mia_mind import LocalModel
from mia_runtime import _local_json
from mia_runtime_probe import PINNED_DIGEST, PINNED_TAG
from mia_voice import LocalSpeech, Transcript
import mia_neural_voice as voice


def read_cache(log, offset):
    with log.open("rb") as stream:
        stream.seek(offset)
        return [
            {"prompt": int(total), "retained": int(used), "remaining": int(left)}
            for total, used, left in re.findall(
                rb"loading cache slot.*?prompt=(\d+) used=(\d+) remaining=(\d+)", stream.read())
        ]


def run(args):
    assert _local_json("version", args.port)["version"] == "0.15.6"
    assert installed_digest(_local_json("tags", args.port)) == PINNED_DIGEST
    with (args.whisper / "model.bin").open("rb") as file:
        assert file_digest(file, "sha256").hexdigest() == SHA
    voice.BASE = args.voices
    assert all(voice.asset_matches(args.voices / name, name) for name, _ in voice.ASSETS["Claude"])
    decoded = LocalSpeech()
    started = perf_counter()
    decoded.model = WhisperModel(str(args.whisper), device="cpu", compute_type="int8",
                                 cpu_threads=4, local_files_only=True)
    asr_init = perf_counter() - started
    started = perf_counter()
    voices = {"Claude": voice.load_engine("Claude")}
    tts_init = perf_counter() - started
    audio = read_signal(args.input)
    decoded.record = lambda *_, **__: audio
    seed = decoded.transcribe(audio, "es")
    text = args.question
    uncertainty = tuple(args.uncertain)
    real_transcribe = decoded.transcribe

    def transcribe(wave, language):
        original = real_transcribe(wave, language)
        assert original.text == seed.text
        return Transcript(original.text, original.language, original.language_probability, uncertainty)

    report = {"runner": "Ollama 0.15.6 CPU", "model": PINNED_TAG, "model_digest": PINNED_DIGEST,
              "asr": "Pinned Whisper Base CPU int8, recorded audio fixture injected at the capture boundary",
              "voice": "Pinned Claude CPU, Spanish stock voice with regional pronunciation layer",
              "acoustic_physical_evidence": False, "recognizer_text": seed.text,
              "recognizer_uncertainty": list(seed.uncertain), "controlled_uncertainty": list(uncertainty),
              "confirmed_text": text, "asr_init_seconds": round(asr_init, 3),
              "tts_init_seconds": round(tts_init, 3), "source_audio_seconds": len(audio) / 16000, "rows": []}
    decoded.transcribe = transcribe
    model = LocalModel(PINNED_TAG, api_port=args.port, cpu_threads=2, gpu_layers=0,
                       ordinary_prompt=True, stream=True)
    model.preload()
    with TemporaryDirectory() as folder, closing(DesktopSession(
            Path(folder) / "synthetic.sqlite3", model=model, speech=decoded)) as session:
        session.configure("es", True, None)
        for mode in ("typed", "review_first", "selective", "legacy"):
            # Reset conversational state and warm the exact request's stable
            # prefix with an identical priming turn in every arm.
            session.mind.clear_context()
            primer = session.respond(text, lambda _: None)
            assert session.mind.turn_outcome == "generated_unverified", primer
            session.mind.clear_context()
            session.review_first = mode == "review_first"
            session.selective_repair = mode == "selective"
            offset = args.log.stat().st_size
            started = perf_counter()
            review = None
            if mode == "typed":
                result = session.respond(text, lambda _: None)
            else:
                review = session.listen(lambda _: None)
                result = session.confirm(text, lambda _: None)
            reply_at = perf_counter()
            assert session.mind.turn_outcome == "generated_unverified", result
            wav = voice.synthesize(result["text"], "Claude", "es", voices, regional=True)
            visemes = voice.wave_visemes(wav)
            ready_at = perf_counter()
            assert wav and visemes
            if mode == "selective" and args.sample is not None:
                args.sample.write_bytes(wav)
            report["rows"].append({
                "mode": mode, "review": review, "answer": result["text"],
                "reply_seconds": round(reply_at - started, 3),
                "synthesis_visemes_seconds": round(ready_at - reply_at, 3),
                "playback_ready_seconds": round(ready_at - started, 3),
                "first_audible_seconds": None, "viseme_events": len(visemes),
                "pipeline": dict(session.pipeline_timings), "inference": dict(model.last_metrics),
                "cache_slots_in_order": read_cache(args.log, offset),
            })
            args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            print(mode, report["rows"][-1]["reply_seconds"], report["rows"][-1]["cache_slots_in_order"], flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--whisper", type=Path, required=True)
    parser.add_argument("--voices", type=Path, required=True)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--log", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--sample", type=Path)
    parser.add_argument("--port", type=int, default=11597)
    parser.add_argument("--question", default="¿Por qué una toalla mojada se seca más rápido al aire libre?")
    parser.add_argument("--uncertain", nargs="+", default=["mojada", "libre"])
    run(parser.parse_args())
