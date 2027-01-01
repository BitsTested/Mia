"""Measure pinned offline ASR on synthetic and Venezuelan read-speech samples."""
import argparse
from hashlib import file_digest
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from time import perf_counter

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.append(str(ROOT / "qa/1ef7"))
from asr import SHA, errors, read_signal, words
from evaluate_voice import reject_network, sample
from mia_voice import LocalSpeech


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model", type=Path)
    parser.add_argument("slr75", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    import numpy as np
    from faster_whisper import WhisperModel

    with (args.model / "model.bin").open("rb") as file:
        assert file_digest(file, "sha256").hexdigest() == SHA
    sys.addaudithook(reject_network)
    speech = LocalSpeech()
    started = perf_counter()
    speech.model = WhisperModel(str(args.model), device="cpu", compute_type="int8", cpu_threads=2,
                                 local_files_only=True)
    report = {"scope": "Hosted CPU int8 Whisper Base with local WAVs and networking disabled",
              "model_sha256": SHA, "cold_load_ms": round((perf_counter() - started) * 1000, 3), "rows": []}
    with TemporaryDirectory() as folder:
        wav = Path(folder) / "synthetic.wav"
        garden = "El jardín azul tiene tres flores."
        es = sample(wav, "es", garden)
        noise = np.random.default_rng(42).normal(0, .013, len(es)).astype(np.float32)
        greeting = "Hola, buenos días."
        pt = "O sol está brilhando e o jardim está bonito."
        fixtures = [
            ("synthetic-noisy-spanish", garden, es + noise),
            ("synthetic-short-spanish", greeting, sample(wav, "es", greeting)),
            ("synthetic-outside-supported-languages", pt, sample(wav, "pt", pt)),
        ]
        references = json.loads((args.slr75 / "texts.json").read_text(encoding="utf-8"))
        fixtures.extend((f"SLR75-{key}", references[key], read_signal(args.slr75 / f"{key}.wav"))
                        for key in ("vef_07508_01579674640", "vef_08784_00119724274"))
        speech.transcribe(fixtures[0][2], "es")  # Give each trial a loaded model.
        for name, reference, audio in fixtures:
            for language, supported_only in (("auto", False), ("auto", True), ("es", False)):
                started = perf_counter()
                result = speech.transcribe(audio, language, supported_only=supported_only)
                actual = words(result.text)
                expected = words(reference)
                report["rows"].append({
                    "case": name, "reference": reference, "text": result.text,
                    "language": result.language, "requested_language": language, "bilingual_only": supported_only,
                    "language_probability": result.language_probability, "uncertain_words": list(result.uncertain),
                    "word_errors": errors(expected, actual), "reference_words": len(expected),
                    "audio_seconds": round(len(audio)/16000, 3),
                    "elapsed_ms": round((perf_counter() - started) * 1000, 3),
                    **speech.last_decode_metrics,
                })
                args.output.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
