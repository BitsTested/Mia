"""Local, opt-in QA. See audio097.md for data terms and commands. Never submits a draft."""
from pathlib import Path
import argparse
from contextlib import closing
from hashlib import sha256
import importlib.metadata as metadata
import json
import os
from statistics import median
import sys
import tarfile
from tempfile import TemporaryDirectory
from time import perf_counter
from types import SimpleNamespace
from urllib.request import urlopen
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'qa' / '1ef7'))
import asr

VE = ['vef_09334_01040108687', 'vem_02484_01027570982', 'vef_08421_00612517180',
      'vem_07508_00496737484', 'vef_06136_01222659488', 'vem_04310_02005270526',
      'vef_05223_01707199702', 'vem_08784_01907743843', 'vef_07508_01107720229',
      'vem_08421_00246185092', 'vef_02484_00655580765', 'vem_09334_00191736496']
EN = ['6930-81414-0005', '5639-40744-0009', '260-123288-0004',
      '2094-142345-0047', '7127-75947-0019', '8463-294828-0024']
BASE_URL = 'https://openslr.elda.org/resources/'


def acquire(folder):
    """Only selected SLR75 byte ranges. Supply the original SLR12 test-clean archive."""
    texts = {}
    for group, prefix, length in [('female', 'vef', 517000277), ('male', 'vem', 526316727)]:
        with urlopen(BASE_URL + '75/line_index_' + group + '.tsv', timeout=30) as f:
            refs = dict(line.split('\t', 1) for line in f.read(1024**2).decode().splitlines())
        with ZipFile(asr.RangedArchive(BASE_URL + '75/es_ve_' + group + '.zip', length)) as archive:
            names = {Path(name).stem: name for name in archive.namelist()}
            for clip in VE:
                if clip.startswith(prefix):
                    path = folder / (clip + '.wav')
                    if archive.getinfo(names[clip]).file_size > 2*1024**2:
                        raise ValueError(clip)
                    path.write_bytes(archive.read(names[clip]))
                    texts[clip] = refs[clip]
                    print(clip, refs[clip], flush=True)
    with tarfile.open(folder / 'eng.tar.gz', 'r|gz') as tape:
        for member in tape:
            file = Path(member.name)
            if not member.isfile() or member.size > 2*1024**2:
                continue
            if file.stem in EN and file.suffix == '.flac':
                (folder/file.name).write_bytes(tape.extractfile(member).read())
            elif file.name.endswith('.trans.txt'):
                for line in tape.extractfile(member).read().decode().splitlines():
                    clip, text = line.split(' ', 1)
                    if clip in EN:
                        texts[clip] = text
    assert set(texts) == set(VE + EN)
    (folder/'references.json').write_text(json.dumps(texts, ensure_ascii=False, indent=2), encoding='utf-8')


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def offline(event, _args):
    if event == 'socket.connect':
        raise RuntimeError("Unexpected online access during recognition")


def signals(folder):
    refs = json.loads((folder/'references.json').read_text(encoding='utf-8'))
    for i in range(len(EN)):
        for clip in (VE[2*i], EN[i], VE[2*i+1]):
            lang = 'es' if clip in VE else 'en'
            path = folder/(clip + ('.wav' if lang == 'es' else '.flac'))
            yield clip, lang, refs[clip], asr.read_signal(path), digest(path)
    # These are separate synthetic controls. They are never included in human scores.
    from qa.cognitive.pipeline import synth
    for clip, voice, text in [('g1', 'en-us', 'Hi, how are you doing?'),
                             ('g2', 'es-419', 'Hola, ¿cómo estás?'),
                             ('g3', 'en-us', 'Hey Mia.'),
                             ('g4', 'es-419', '¿Qué hora es?')]:
        yield clip, voice[:2], text, synth(text, voice, 160), None


def run(folder, app, whisper, mode, output):
    os.environ['HF_HUB_OFFLINE'] = '1'
    sys.path[:0] = [str(app), str(ROOT)]
    sys.addaudithook(offline)
    from mia_voice import LocalSpeech, recognition_cpu_threads
    from mia_desktop_session import DesktopSession
    import mia_voice, mia_desktop_session
    assert all(Path(m.__file__).parent == app for m in (mia_voice, mia_desktop_session))
    base = next(whisper.glob('models*/snapshots/'+asr.PIN))
    assert digest(base/'model.bin') == asr.SHA
    speech = LocalSpeech()
    speech.model_name = str(base)
    t = perf_counter()
    speech.load(download=False)
    head = dict(model_load_ms=round(1000*(perf_counter()-t), 3), model_sha256=asr.SHA,
                threads=recognition_cpu_threads(), versions={k:metadata.version(k) for k in
                ('faster-whisper','ctranslate2','numpy','onnxruntime','espeakng-loader')},
                source={n:digest(app/n) for n in ['mia_voice.py','mia_desktop_session.py']},
                mode=mode)
    clips = list(signals(folder))
    with TemporaryDirectory() as work, closing(DesktopSession(
            Path(work)/'mind.sqlite3', model=SimpleNamespace(native_rc=True, answer_calls=0),
            speech=speech, review_first=True)) as session, output.open('w', encoding='utf-8') as stream:
        if mode != 'default':
            session.configure(mode, False, None)
        head['recognition_language'] = session.preferences()['language']
        print(json.dumps(head), file=stream, flush=True)
        for clip, lang, ref, audio, checksum in clips:
            speech.record = lambda *_args, **_kwargs: audio
            t = perf_counter()
            problem = None
            try:
                result = session.listen(lambda *_: None)
            except ValueError as exc:
                if not str(exc).startswith(('No supported speech recognized', 'Speech was too uncertain.')):
                    raise
                result = {}
                problem = str(exc)
            listen_ms = round(1000*(perf_counter()-t), 3)
            assert session.pipeline_timings['repair_attempts'] == session.model.answer_calls == 0
            assert (session.pending is not None) == bool(result)
            draft = result.get('suggestion', '')
            row = dict(id=clip, group=lang if checksum else 'synthetic', expected_language=lang,
                       audio_sha256=checksum, pcm_sha256=sha256(audio.tobytes()).hexdigest(),
                       audio_s=round(len(audio)/16000,3), reference=ref, words=len(asr.words(ref)),
                       draft=draft, original=result.get('original'), pending=session.pending is not None,
                       errors=asr.errors(asr.words(ref),asr.words(draft)), language=result.get('language'),
                       retry=result.get('recognition_retry'), error=problem, listen_ms=listen_ms,
                       asr_ms=session.pipeline_timings.get('asr_total_ms'))
            print(json.dumps(row, ensure_ascii=False), file=stream, flush=True)
            session.discard()



def summarize(folder):
    """Verify the matched inputs and report all clips, including withheld drafts."""
    result, controls = {}, {}
    for name in ('stock', 'candidate', 'auto'):
        rows = [json.loads(l) for l in (folder/(name+'.jsonl')).read_text(encoding='utf-8').splitlines()]
        info = rows.pop(0)
        assert [r['id'] for r in rows] == [
            x for i in range(len(EN)) for x in (VE[2*i], EN[i], VE[2*i+1])
        ] + ['g1', 'g2', 'g3', 'g4']
        for row in rows:
            expected = row['reference'], row['pcm_sha256'], row['audio_sha256']
            assert controls.setdefault(row['id'], expected) == expected
            assert row['errors'] == asr.errors(asr.words(row['reference']), asr.words(row['draft']))
        result[name] = {'model_load_ms':info['model_load_ms'], 'mode':info['recognition_language']}
        for group in ('es', 'en', 'synthetic'):
            bank = [r for r in rows if r['group'] == group]
            n = sum(r['words'] for r in bank)
            err = sum(r['errors'] for r in bank)
            result[name][group] = dict(
                clips=len(bank), expected_language=sum(r['language'] == r['expected_language'] for r in bank),
                pending=sum(r['pending'] for r in bank), exact=sum(r['errors'] == 0 for r in bank),
                words=n, errors=err, wer_percent=round(100*err/n, 2),
                median_ms=round(median(r['listen_ms'] for r in bank), 3),
                max_ms=max(r['listen_ms'] for r in bank))
    return result


if __name__ == '__main__':
    arg = argparse.ArgumentParser(description=__doc__)
    arg.add_argument('folder', type=Path)
    arg.add_argument('--fetch', action='store_true')
    arg.add_argument('--summarize', action='store_true')
    arg.add_argument('--app', type=Path)
    arg.add_argument('--whisper', type=Path)
    arg.add_argument('--mode', choices=('auto', 'en', 'es', 'default'), default='default')
    arg.add_argument('--output', type=Path)
    args = arg.parse_args()
    if args.summarize:
        print(json.dumps(summarize(args.folder), indent=2))
    elif args.fetch:
        acquire(args.folder)
    else:
        run(args.folder, args.app.resolve(), args.whisper, args.mode, args.output)
