"""Replay recorded forced drafts at the post-decode boundary, without ASR.

From the repository root, run python -B qa/overnight/speech/replay.py <evidence>.
Only the two digest-checked voice modules are read from local Git history.
"""
from hashlib import sha256
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace

BASE = "4d8aaa94226628d249ae29a1da7a623b6a5fb76d"
FIX = "a775716b58ca963a2fb33b363f6467b73f61fe52"


def load(folder, arm, expected):
    header = json.loads((folder/f"retry-{arm}.jsonl").read_text(encoding="utf8").splitlines()[0])
    assert header["source"] == expected
    data = subprocess.check_output(["git", "show", expected+":mia_voice.py"])
    assert header["voice"] == sha256(data).hexdigest()
    with TemporaryDirectory() as tmp:
        path = Path(tmp)/"mia_voice.py"
        path.write_bytes(data)
        spec = spec_from_file_location("voice_"+arm, path)
        module = module_from_spec(spec)
        sys.modules[spec.name] = module
        spec.loader.exec_module(module)
        return module


def replay(module, row):
    speech = module.LocalSpeech()
    # Recorded draft text and buffer length only. No fabricated timing,
    # word probabilities, verbatim backend segment boundaries or live audio.
    speech.model = object()
    speech._segments = lambda *a,**kw: ([SimpleNamespace(text=row["draft"])],
                                        SimpleNamespace(language=row["language"], language_probability=1.0))
    try:
        result = speech.transcribe(SimpleNamespace(size=row["frames"]), row["language"], decoder=object())
    except ValueError as exc:
        if str(exc).startswith("Speech was too uncertain."):
            return "repeat requested"
        raise
    assert result.text == row["draft"]
    return "draft retained"


def main(folder):
    control = load(folder,"control",BASE)
    recovery = load(folder,"recovery",FIX)
    checks = []
    for path in ("pause.jsonl","retry-control.jsonl"):
        for row in list(map(json.loads, (folder/path).read_text(encoding="utf8").splitlines()))[1:]:
            if row.get("arm","original") != "original" or not row.get("retry") or not row.get("draft"):
                continue
            assert row["original"] == row["draft"]
            checks.append(dict(path=path, id=row["id"], languages=row["languages"], frames=row["frames"],
                               tokens=len(control.transcript_words(row["draft"])), control=replay(control,row),
                               recovery=replay(recovery,row)))
    print(json.dumps(dict(scope="Captured text after decode only", baseline=BASE, recovery=FIX, checks=checks),
                     ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main(Path(sys.argv[1]))
