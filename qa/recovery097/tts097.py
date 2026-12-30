"""Measure actual regional Dora synthesis with a silent WAV sink. No physical audio."""
from contextlib import closing
from hashlib import sha256
import json
from pathlib import Path
import os
import subprocess
import sys
from tempfile import TemporaryDirectory
from threading import Event
from types import SimpleNamespace

CASES = (('en', 'Hi! How are you doing today?'),
         ('es', 'Soy MIA, de raíces venezolanas.'),
         ('en', 'My character is thirty-five. I love strength training.'),
         ('es', 'Recuerdo que tu color favorito es el verde.'))


def run(app, home):
    if not sys.platform.startswith('linux') or not __debug__:
        raise RuntimeError('Use Linux Python with assertions for this timing probe.')
    if home == Path.home().resolve() or not (home/'.mia/neural-voice/Dora.ready').is_file():
        raise ValueError('Supply a separate scratch home with verified Dora setup.')
    os.environ['HOME'] = str(home)
    sys.path[:0] = [str(app), str(Path(__file__).resolve().parents[2])]
    import mia_neural_voice as voice
    import mia_desktop_session as desktop
    from qa.rc096.speech_compare import measure
    assert all(Path(m.__file__).parent == app for m in (voice, desktop))
    sys.addaudithook(voice.prohibit_network)
    versions = subprocess.check_output([voice.env_python(), '-c',
        'import importlib.metadata as m,json; print(json.dumps({p:m.version(p) for p in '
        '("kokoro-onnx","numpy","onnxruntime","phonemizer","espeakng-loader")}))'], text=True)
    with TemporaryDirectory(dir=home) as tmp, closing(desktop.DesktopSession(
            Path(tmp)/'mind.sqlite3', model=SimpleNamespace(native_rc=True),
            review_first=True)) as session:
        session.speech_stop = Event()
        assert session.preferences()['voice'] == 'Dora' and session.preferences()['regional_voice']
        print(json.dumps(dict(platform=sys.platform, versions=json.loads(versions),
              source={f:sha256((app/f).read_bytes()).hexdigest() for f in
                      ('mia_desktop_session.py', 'mia_neural_voice.py', 'mia_venezuelan_accent.py')},
              assets={k:voice.ASSET_INTEGRITY[k][1] for k,_ in voice.ASSETS['Dora']},
              playback='silent WAV hash sink', voice='ef_dora', regional=True)), flush=True)
        for index, (lang, text) in enumerate(CASES):
            row = measure(session, 'Dora', lang, text)
            assert row['cold'] == (index == 0) and row['first_audible_s'] is None
            assert session.voice_renderer.is_verified_warm('Dora')
            print(json.dumps(row, ensure_ascii=False), flush=True)


if __name__ == '__main__':
    run(*(Path(value).resolve() for value in sys.argv[1:]))
