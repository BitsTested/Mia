"""Pair recorded and synthetic PCM through two local recognition paths."""
from hashlib import file_digest, sha256
import json
import os
from pathlib import Path
import resource
import sys
from time import perf_counter

import numpy as np
from faster_whisper import WhisperModel

from cognitive_lab.speech import PauseSpeech, SpeechGate, greeting_intent
from mia_desktop_session import DesktopSession
from mia_voice import LocalSpeech, _clause_break
from evaluate_voice import reject_network
from qa.cognitive.pipeline import synth
from asr import words, errors, PIN, SHA  # qa/1ef7 on path from pipeline


def stimuli(root):
    evidence = Path("docs/roadmaps/evidence/096-architecture/speech")
    for filename in ("base.jsonl", "male-base.jsonl"):
        for row in map(json.loads, (evidence / filename).read_text().splitlines()):
            signal = np.load(root / f"{row['id']}.npy", allow_pickle=False)
            assert row["pcm_sha256"] == sha256(signal.tobytes()).hexdigest()
            yield {k: row[k] for k in ("id", "group","lang","reference","source") if k in row}, signal

    for i, (first, second, left, right) in enumerate((
        ("en-us","en-us","Hi,","how are you doing?"),
        ("es-419","es-419","Buenas tardes.","¿Cómo te fue hoy?"),
        ("en-us","en-us","Wait a minute.","Do not open the box."),
        ("es","es","Hoy no.","Mañana vamos al parque."),
        ("en-us","es-419","I need help.","No quiero ir sola."),
        ("es","en-us","Tengo dos libros.","Please bring one more."),
        ("en-us","es","Take the train.","Nunca uses el ascensor."),
        ("es-419","en-us","Está lloviendo.","Bring your coat."),
        ("en-us","en-us","Hi, how are you doing?",""),
        ("en-us","en-us","Um, I, I need six tickets, not sixteen.",""),
        ("es-419","es-419","Quiero ver a José, no a Fernando.",""),
        ("en-us","en-us","Do not move it until I return.",""),
    ), 200):
        wave = synth(left, first, 155)
        if right:
            wave = np.concatenate((wave, np.zeros(8800, dtype="f"), synth(right, second, 170)))
        if i == 211:
            wave += np.random.default_rng(2612).normal(0,.014,len(wave)).astype("f")
        group = "new-mixed" if first!=second else ("new-paused" if right else "new-short")
        yield dict(id=i,group=group,lang=second[:2],reference=(left+" "+right).strip()), wave


def main(root):
    sys.addaudithook(reject_network)
    where = next(Path(os.environ["WHISPER_CACHE"]).glob("models*/snapshots/"+PIN))
    with (where/"model.bin").open("rb") as f:
        assert file_digest(f,"sha256").hexdigest() == SHA
    start = perf_counter()
    model = WhisperModel(str(where),device="cpu",compute_type="int8",cpu_threads=1,local_files_only=True)
    load = round(1000*(perf_counter()-start),2)
    sessions = []
    for cls in (LocalSpeech,PauseSpeech):
        speech = cls()
        speech.model = model
        source = DesktopSession(Path(os.environ["TMPDIR"])/(cls.__name__+".db"),
                                object(),speech,selective_repair=True)
        assert source.preferences()["language"] == "auto"
        speech.transcribe(np.zeros(16000,dtype="f"),"en")
        sessions.append(source)
    gate = SpeechGate()
    gate.enable(True)
    for i,(row, signal) in enumerate(stimuli(root)):
        for source in (sessions if i%2 else sessions[::-1]):
            source.speech.record = lambda *args, **kw: signal
            source.mind.language = "en" if row["lang"]=="es" else "es"
            result = {}
            reason = None
            ticket = gate.begin()
            start = perf_counter()
            try:
                result = source.listen(lambda _:None)
                gate.review_result(ticket,result)
            except ValueError as err:
                reason = str(err)
            elapsed = round(1000*(perf_counter()-start),2)
            gate.cancel(ticket)
            text = result.get("original","")
            ref = words(row["reference"])
            item = dict(**row,arm=type(source.speech).__name__,heard=text,
                        detected=result.get("language"),retry=result.get("recognition_retry"),
                        mixed=bool(source.pending and source.pending[0].mixed),
                        gap=_clause_break(signal) is not None,
                        errors=errors(ref,words(text)),words=len(ref),ms=elapsed,load_ms=load,
                        greeting=greeting_intent(text),failed=reason,
                        peak_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                        sha256=sha256(signal.tobytes()).hexdigest())
            assert not source.mind.session_turns
            print(json.dumps(item,ensure_ascii=False),flush=True)
            source.discard()
    for source in sessions:
        source.close()


if __name__ == "__main__":
    main(Path(sys.argv[1]))
