"""A human Venezuelan recording and a synthetic English control via native desktop sessions."""
from contextlib import closing
from hashlib import sha256
from io import BytesIO
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from threading import Event
from time import perf_counter
from unittest.mock import patch
import wave

from audio097 import ROOT, asr, digest


def run(app, binary, weights, home, recordings, cache):
    if not __debug__ or home == Path.home().resolve() or not (home/'.mia/neural-voice/Dora.ready').is_file():
        raise ValueError("Use normal Python and supply an isolated verified Dora home")
    os.environ.update(HOME=str(home), HF_HUB_OFFLINE='1')
    os.environ.pop('PYTHONPATH', None)  # Keep the separately installed voice environment isolated.
    sys.path[:0] = [str(app), str(ROOT)]
    import mia_desktop_session as desktop
    import mia_neural_voice as voice
    import mia_rc_native as native
    import mia_voice
    from qa.cognitive.pipeline import synth, local
    modules = (desktop, voice, native, mia_voice)
    assert all(Path(m.__file__).parent == app for m in modules)
    sys.addaudithook(local)  # Only loopback HTTP to the application's native server.
    base = next(cache.glob('models*/snapshots/'+asr.PIN))
    assert digest(base/'model.bin') == asr.SHA
    refs = [json.loads(x) for x in (Path(__file__).parent/'audio-results/candidate.jsonl').read_text().splitlines()]
    clips = {r['id']:r for r in refs[1:] if r['id'] in {'vef_09334_01040108687','g1'}}
    assert len(clips) == 2
    speech = mia_voice.LocalSpeech()
    speech.model_name = str(base)
    info = json.loads((app.parent/'package-report.json').read_text())
    assert app.name == 'Mia-'+info['projection_commit']
    print(json.dumps(dict(source=info['source'], projection=info['projection_commit'],
          module_hashes={m.__name__:digest(Path(m.__file__)) for m in modules},
          speech_model=asr.SHA, weights=weights.name, binary=digest(binary),
          capture='recorded PCM', review='simulated to reference', playback='silent WAV sink')), flush=True)
    with TemporaryDirectory(dir=home) as tmp, closing(native.NativeModel(binary, weights)) as model, \
            closing(desktop.DesktopSession(Path(tmp)/'qa.db',model=model,speech=speech,review_first=True)) as session:
        prefs = session.preferences()
        assert prefs['language']=='auto' and prefs['voice']=='Dora' and prefs['regional_voice'] and prefs['spoken']
        for clip,r in clips.items():
            target = r['reference']
            pcm = (synth(target,'en-us',160) if clip=='g1'
                   else asr.read_signal(recordings/(clip+'.wav')))
            assert sha256(pcm.tobytes()).hexdigest() == r['pcm_sha256']
            speech.record = lambda *args, **kw: pcm
            session.speech_stop = Event()
            start = perf_counter()
            review = session.listen(lambda *_:None)
            assert session.pending and not session.pipeline_timings['repair_attempts']
            edited = target != review['suggestion']
            submitted = perf_counter()
            reply = session.confirm(target,lambda *_:None)
            text_ready = perf_counter()
            assert session.pending is None
            attempted = session.voice_timings['neural_answer_calls']
            metrics = model.last_metrics if attempted else {}
            reply['replayable'] = not (metrics.get('output_rejection') or reply.get('inference_failure'))
            ready, audio, rendered = [], [], []
            render = session.voice_renderer.render

            def observe(text, engine, language, **options):
                result = render(text,engine,language,**options)
                rendered.append(dict(engine=engine,language=language,regional=options.get('regional',False),
                                     sha256=sha256(result.stdout).hexdigest() if result else None))
                return result

            def handoff(data, stop=None):
                with wave.open(BytesIO(data)) as wav:
                    audio.append(dict(seconds=wav.getnframes()/wav.getframerate(),
                                      sha256=sha256(data).hexdigest()))
                return True

            with patch.object(voice,'linux_player',return_value='silent'), \
                    patch.object(session.voice_renderer,'render',side_effect=observe), \
                    patch.object(voice,'play_audio',side_effect=handoff):
                played = session.say(reply,on_ready=lambda:ready.append(perf_counter()))
            done = perf_counter()
            row = dict(clip=clip,expected_language=r['expected_language'],review=review,
                       edited=edited,submitted=target,reply=reply,metrics=metrics,
                       runner=model.diagnostics(),pipeline=session.pipeline_timings,voice=session.voice_timings,
                       verified_dora=session.voice_renderer.is_verified_warm('Dora'),
                       handoff=bool(played and audio and [x['sha256'] for x in rendered]==
                                    [x['sha256'] for x in audio]),audio=audio,rendered=rendered,
                       text_s_from_confirmation=text_ready-submitted,
                       first_ready_s_from_confirmation=ready[0]-submitted if ready else None,
                       first_ready_s_from_capture_return=(ready[0]-start-session.pipeline_timings['record_return_ms']/1000)
                                                         if ready else None,
                       full_synthesis_s=done-text_ready,first_audible_s=None)
            print(json.dumps(row,ensure_ascii=False),flush=True)


if __name__=='__main__':
    run(*(Path(x).resolve() for x in sys.argv[1:]))
