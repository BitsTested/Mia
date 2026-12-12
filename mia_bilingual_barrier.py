"""1E-C.2 isolated single-wait bridge for explicitly constructed bilingual replies.

No automatic annotation of model/user text, no change to response content,
no new inference or memory access. Only an application-owned producer can
supply a plan as a separate Python object; no live producer is enabled.
"""
from dataclasses import dataclass
from time import perf_counter
from mia_bilingual_voice import prepare_annotated_reply, MAX_SEGMENTS, MAX_TEXT
from mia_neural_voice import ASSETS

@dataclass(frozen=True)
class TrustedSpeechPlan:
    profile: str
    text: str
    segments: tuple
    turn_token: object

def compose_trusted_plan(profile, parts, *, turn_token):
    """Build text and annotations together from trusted, already localized phrases.
    Never pass model-suggested tags or arbitrary detected language here.
    Each phrase owns its own whitespace. No inferred word/name language.
    """
    if turn_token is None or not callable(getattr(turn_token,"is_set",None)):
        raise ValueError("Per-turn cancellation token required.")
    if not isinstance(profile,str) or not profile:
        raise ValueError("Active profile required.")
    if not isinstance(parts,(list,tuple)) or not 2<=len(parts)<=MAX_SEGMENTS:
        raise ValueError("Bounded phrase sequence required.")
    if any(not isinstance(s,(tuple,list)) or len(s)!=2 or s[0] not in ("en","es")
           or not isinstance(s[1],str) or not s[1].strip() for s in parts):
        raise ValueError("Only explicit English/Spanish phrases.")
    segments=tuple((l,t) for l,t in parts)
    if {l for l,_ in segments}!={"en","es"}:
        raise ValueError("Bilingual plan requires both languages.")
    text="".join(t for _,t in segments)
    if not 1<=len(text)<=MAX_TEXT:
        raise ValueError("Text length exceeds bounded speech.")
    return TrustedSpeechPlan(profile,text,segments,turn_token)

def play_coordinated_annotated(session,result,plan,prefix,playback_ready,stop):
    """Worker-owned sequential preparation after final text, before playback.
    Return True for cancellation, False for post-readiness playback failure.
    Whole-response fallback only before any audio is played.
    """
    if prefix is not None:
        # Join/discard provisional preparation before using the resident renderer.
        prefix.finish(discard=True)
    if stop.is_set(): return True
    def fallback():
        return True if stop.is_set() else session.say(result,on_ready=playback_ready)
    if not isinstance(plan,TrustedSpeechPlan):
        return fallback()
    # A stale plan is never spoken, prepared or replayed in a new profile.
    if plan.profile!=session.active_profile:
        return True
    if getattr(session,"speech_stop",None) is not stop or plan.turn_token is not stop:
        return True
    if getattr(session,"_annotated_consumed_turn",None) is stop:
        return True
    if not result.get("speak") or result.get("audition"):
        return fallback()
    try:
        canonical=compose_trusted_plan(plan.profile,plan.segments,turn_token=stop)
    except ValueError:
        return fallback()
    if canonical!=plan or plan.text!=result.get("text"):
        return fallback()
    prefs=session.preferences()
    voice=prefs.get("voice")
    if not prefs.get("spoken") or not prefs.get("regional_voice") or voice not in ASSETS:
        return fallback()
    session._annotated_consumed_turn=stop  # One attempt per trusted plan/turn; no content cached.
    def cancelled():
        return (stop.is_set() or session.active_profile!=plan.profile
                or getattr(session,"speech_stop",None) is not stop)
    if cancelled():return True
    started=perf_counter()
    try:
        prepared=prepare_annotated_reply(plan.text,plan.segments,voice,
            renderer=session.voice_renderer,cancelled=cancelled)
    except Exception:
        prepared=None  # No playback has occurred; retain original fallback.
    finally:
        session.voice_timings["annotated_prepare_ms"]=round((perf_counter()-started)*1000,3)
    if cancelled():return True
    if not prepared or prepared.get("text")!=plan.text or prepared.get("voice")!=voice:
        return fallback()
    # Match existing play_prepared contract without storing mixed audio in replay cache.
    audio={"key":(plan.text,voice,"mixed","annotated"),
        "audio":prepared["audio"],"cues":prepared["cues"]}
    session.voice_timings["audio_pipeline"]="coordinated_annotated_experimental"
    session.voice_timings["annotated_segments"]=len(plan.segments)
    # Existing playback bridge publishes final text at complete audio readiness.
    # Never retry/fallback after playback begins, even on partial playback failure.
    return session.play_stream_audio(audio,playback_ready)
