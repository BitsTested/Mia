"""Isolated 1E-C candidate: explicitly annotated bilingual voice preparation.

No automatic language segmentation, playback, storage, profile writes, or UI
integration. The caller must supply trusted phrase boundaries and complete
validated response text. Existing regional voices are not verified Venezuelan.
"""
import io
import wave
from mia_neural_voice import prepare_neural, wave_visemes, ASSETS, MAX_WAVE_BYTES

MAX_SEGMENTS = 8
MAX_TEXT = 8000

def prepare_annotated_reply(text, segments, voice, *, renderer, cancelled=None):
    if not isinstance(text,str) or not 1<=len(text)<=MAX_TEXT or voice not in ASSETS:
        raise ValueError("Invalid bilingual reply or voice.")
    if not isinstance(segments,(tuple,list)) or not 1<=len(segments)<=MAX_SEGMENTS:
        raise ValueError("Invalid annotated segment count.")
    if renderer is None:
        raise ValueError("A bounded resident renderer is required.")
    if any(not isinstance(s,(tuple,list)) or len(s)!=2 or s[0] not in ("en","es")
           or not isinstance(s[1],str) or not s[1].strip() for s in segments):
        raise ValueError("Trusted English/Spanish phrases required.")
    # Exact character coverage including interphrase spaces; no unspoken text
    # omitted by a guessed tokenizer. No substitutions from language detection.
    if "".join(phrase for _,phrase in segments)!=text:
        raise ValueError("Annotated text does not equal complete reply.")
    if cancelled is not None and cancelled(): return None
    frames=[]; fmt=None; size=0
    for lang,phrase in segments:
        if cancelled is not None and cancelled(): return None
        part=prepare_neural(phrase,voice,lang,renderer=renderer,regional=True,cancelled=cancelled)
        if part is None or (cancelled is not None and cancelled()): return None
        try:
            with wave.open(io.BytesIO(part["audio"]),"rb") as w:
                f=(w.getnchannels(),w.getsampwidth(),w.getframerate())
                if f[0]!=1 or f[1]!=2 or not 8000<=f[2]<=48000 or w.getcomptype()!="NONE":
                    return None
                if fmt is not None and f!=fmt: return None
                fmt=f
                expected=w.getnframes()*f[0]*f[1]
                if expected<=0 or size+expected+44>MAX_WAVE_BYTES: return None
                data=w.readframes(w.getnframes())
                if len(data)!=expected: return None
                size+=len(data);frames.append(data)
        except (wave.Error,EOFError,KeyError,TypeError):
            return None
    if cancelled is not None and cancelled(): return None
    output=io.BytesIO()
    with wave.open(output,"wb") as w:
        w.setnchannels(fmt[0]);w.setsampwidth(fmt[1]);w.setframerate(fmt[2])
        for data in frames: w.writeframesraw(data)
    audio=output.getvalue()
    cues=wave_visemes(audio,cancelled=cancelled)
    if not cues or (cancelled is not None and cancelled()): return None
    return {"text":text,"voice":voice,"audio":audio,"cues":cues,
            "segments":len(segments)}
