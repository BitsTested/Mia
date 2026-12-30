"""Held-out OpenSLR 75 recognition and matched local synthetic voice auditions."""
import argparse
from hashlib import file_digest
from io import BytesIO
import json
from pathlib import Path
import resource
import sys
from time import perf_counter
from urllib.request import urlopen
import wave
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "qa/1ef7"))
from asr import IDS, PIN, SHA, RangedArchive, errors, read_signal, words

SLR = "https://openslr.elda.org/resources/75/"
ARCHIVES = {"female": 517000277, "male": 526316727}
# New IDs and talkers relative to the earlier held-out female examination.
CASES = {
    "vef_09697_01477942477": (("setenta y dos", "72"), ("gol",)),
    "vef_03397_00252721422": (("Caracas",), ("conciertos gratuitos",)),
    "vef_08421_00019404551": (("febrero",),),
    "vef_05223_00382166196": (("Caracas",), ("no entiendo",)),
    "vem_08421_00771098741": (("Francisco Toledo",),),
    "vem_03397_00717307407": (("lunes",), ("quince de abril", "15 de abril"), ("no hay",)),
    "vem_08784_00386537632": (("Esther", "Ester"), ("Caracas",), ("no me acuerdo",)),
    "vem_07049_01674068937": (("cincuenta", "50"), ("ciento cincuenta", "150"), ("pesos",)),
}
MIXED = "Marta, ¿puedes revisar el parking pass antes de las ocho? El código es 407."
AUDITIONS = (
    ("ordinary", "¿Te provoca un café? Tenemos un ratico antes de salir."),
    ("names_dates", "Mariela Márquez llega el jueves 26 de marzo a las ocho y media. ¿La esperamos?"),
    ("numbers", "El código es 407. La cuenta fue de 12 bolívares con 50 céntimos."),
)


def fetch(output):
    output.mkdir(parents=True, exist_ok=True)
    assert not set(CASES).intersection(IDS)
    refs = {}
    for gender, size in ARCHIVES.items():
        prefix = "vef" if gender == "female" else "vem"
        ids = {sample for sample in CASES if sample.startswith(prefix)}
        with urlopen(f"{SLR}line_index_{gender}.tsv?mia_final_index=1", timeout=20) as response:
            lines = response.read(1024**2).decode("utf-8").splitlines()
        refs.update({sample: text.replace("_letter", "") for sample, text in
                     (line.split("\t", 1) for line in lines if "\t" in line) if sample in ids})
        with ZipFile(RangedArchive(f"{SLR}es_ve_{gender}.zip", size)) as archive:
            files = {Path(name).stem: name for name in archive.namelist()}
            for sample in ids:
                member = files[sample]
                if archive.getinfo(member).file_size > 2 * 1024**2:
                    raise ValueError("Recording unexpectedly large.")
                (output / f"{sample}.wav").write_bytes(archive.read(member))
    assert set(refs) == set(CASES)
    (output / "references.json").write_text(json.dumps(refs, ensure_ascii=False, indent=2) + "\n")


def audition(output, assets):
    import mia_neural_voice as voice

    output.mkdir(parents=True, exist_ok=True)
    voice.BASE = assets
    for name, _ in voice.ASSETS["Claude"]:
        if not voice.asset_matches(assets / name, name):
            raise ValueError("Unverified voice dependency.")
    start = perf_counter()
    engines = {"Claude": voice.load_engine("Claude")}
    init_ms = (perf_counter() - start) * 1000
    rows = []
    for case, text in AUDITIONS:
        for regional in (False, True):
            started = perf_counter()
            audio = voice.synthesize(text, "Claude", "es", engines, regional=regional)
            elapsed_ms = (perf_counter() - started) * 1000
            with wave.open(BytesIO(audio)) as source:
                duration = source.getnframes() / source.getframerate()
            path = f"{case}-{'regional' if regional else 'original'}.wav"
            (output / path).write_bytes(audio)
            rows.append({"file": path, "text": text, "regional_phoneme_rules": regional,
                         "warm_synthesis_ms": round(elapsed_ms, 3),
                         "audio_seconds": round(duration, 3),
                         "real_time_factor": round(elapsed_ms / 1000 / duration, 4)})
    # English lexical material in synthetic Spanish audio is a stress fixture,
    # not evidence of a naturally code-switching native speaker.
    (output / "mixed-asr-fixture.wav").write_bytes(
        voice.synthesize(MIXED,"Claude","es",engines,regional=True))
    data = {"model": "Piper es_MX-claude-high", "cpu_threads": 2, "init_ms": round(init_ms, 3),
            "peak_rss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss, "rows": rows}
    (output / "tts.json").write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n")


def recognize(corpus, auditions, model_cache, output):
    import numpy as np
    from faster_whisper import WhisperModel
    from huggingface_hub import snapshot_download
    from mia_voice import LocalSpeech, recognition_cpu_threads

    class Beam:
        def __init__(self, engine):
            self.engine = engine
            self.width = 5

        def transcribe(self, audio, **options):
            return self.engine.transcribe(audio, **(options | {"beam_size": self.width}))

    snapshot = Path(snapshot_download("Systran/faster-whisper-base", revision=PIN,
                                      cache_dir=model_cache, local_files_only=True,
                                      allow_patterns=["*.json", "*.bin", "*.txt"]))
    with (snapshot / "model.bin").open("rb") as model_file:
        if file_digest(model_file, "sha256").hexdigest() != SHA:
            raise ValueError("Unverified recognition model.")
    start = perf_counter()
    threads = recognition_cpu_threads()
    beam = Beam(WhisperModel(str(snapshot), device="cpu", compute_type="int8",
                             cpu_threads=threads, local_files_only=True))
    init_ms = (perf_counter() - start) * 1000
    speech = LocalSpeech()
    speech.model = beam
    refs = json.loads((corpus / "references.json").read_text())
    rng = np.random.default_rng(92)
    data = {"source": SLR, "license": "CC BY-SA 4.0", "model_sha256": SHA,
            "threads": threads, "init_ms": round(init_ms, 3), "rows": []}
    for index, (sample, text) in enumerate(list(refs.items()) + [("synth_mixed", MIXED)]):
        native = sample in refs
        path = corpus / f"{sample}.wav" if native else auditions / "mixed-asr-fixture.wav"
        audio = read_signal(path)
        variants = [("original", audio)]
        if native:
            # Add simulated steady noise at 12 dB SNR. Keep the spoken pace and
            # source speakers private. Original audio remains in scratch only.
            noise = rng.normal(size=audio.shape).astype("float32")
            scale = np.sqrt(np.mean(audio ** 2) / np.mean(noise ** 2)) * 10**(-12/20)
            variants.append(("white_noise_12db", np.clip(audio + scale*noise, -1, 1)))
        concepts = CASES.get(sample, (("parking pass",), ("ocho", "8"), ("407", "cuatro cero siete")))
        reference = words(text)
        for label, signal in variants:
            for mode in ("es", "auto"):
                for width in ((5, 2) if index % 2 == 0 else (2, 5)):
                    beam.width = width
                    start = perf_counter()
                    reply = speech.transcribe(signal, mode)
                    timing = round((perf_counter()-start)*1000, 3)
                    recognized = words(reply.text)
                    normalized = " " + " ".join(recognized) + " "
                    missed = [variants[0] for variants in concepts if all(
                        " " + " ".join(words(term)) + " " not in normalized for term in variants)]
                    data["rows"].append({"clip": sample, "condition": label,
                        "native_read_speech": native, "duration_s": round(len(signal)/16000, 3),
                        "language_mode": mode, "detected_language": reply.language, "beam": width,
                        "reference": text, "transcript": reply.text, "reference_words": len(reference),
                        "word_errors": errors(reference, recognized), "critical_misses": missed,
                        "wall_ms": timing, **speech.last_decode_metrics})
        output.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n")
    data["peak_rss_kib"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    output.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    commands = cli.add_subparsers(dest="command", required=True)
    fetch_cli = commands.add_parser("fetch")
    fetch_cli.add_argument("output", type=Path)
    audition_cli = commands.add_parser("audition")
    audition_cli.add_argument("output", type=Path)
    audition_cli.add_argument("voice_assets", type=Path)
    recognize_cli = commands.add_parser("recognize")
    for name in ("corpus", "auditions", "model_cache", "output"):
        recognize_cli.add_argument(name, type=Path)
    args = cli.parse_args()
    if args.command == "fetch":
        fetch(args.output)
    elif args.command == "audition":
        audition(args.output, args.voice_assets)
    else:
        recognize(args.corpus, args.auditions, args.model_cache, args.output)
