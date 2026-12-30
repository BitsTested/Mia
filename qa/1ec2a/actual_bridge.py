"""Actual local voice rendering via the real Worker.play_reply and DesktopSession.
Playback sink instrumented (not physical sound). No model inference or private memory.
"""
import hashlib,io,json,sys,tempfile,wave
from pathlib import Path
from threading import Event
from types import SimpleNamespace
from time import perf_counter
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT))
import evaluate_desktop as desktop
from mia_desktop_session import DesktopSession
from mia_bilingual_barrier import compose_trusted_plan
import mia_bilingual_voice as bilingual
import mia_neural_voice as voice

def main():
    out=Path("evidence-1ec2a-bridge");out.mkdir(exist_ok=True)
    rows=[]
    for name in ("Dora","Claude"):
        voice.prepare(name,print)
        assert voice.ready(name)
        with tempfile.TemporaryDirectory() as folder:
            session=DesktopSession(Path(folder)/"mind.sqlite3",desktop.Model(),desktop.Speech())
            try:
                session.configure("auto",True,None)
                session.choose_voice(name,False,print,regional=True)
                session.viseme_sink=lambda _:None
                for case,parts in (
                  ("english",[("en","Please keep the blue notebook.")]),
                  ("spanish",[("es","Por favor, deja la puerta abierta.")]),
                  ("mixed",[("es","Epa, pana. "),("en","Please keep the blue notebook.")]),
                  ("failed_segment",[("en","Do not move the box. "),("es","No borres veintisiete fotos.")]),
                  ("cancelled",[("es","Buenos días. "),("en","How are you?")]),
                  ("stale_turn",[("es","Buenas tardes. "),("en","See you tomorrow.")])):
                    stop=Event();session.speech_stop=stop;session.audio_cache.clear()
                    text="".join(t for _,t in parts);result=dict(text=text,speak=True,language=parts[0][0],model_status="responded")
                    plan=compose_trusted_plan(session.active_profile,parts,turn_token=stop) if len(parts)>1 else None
                    if case=="stale_turn":session.speech_stop=stop=Event()
                    events=[];recorded=[];calls=[];start=perf_counter()
                    real=bilingual.prepare_neural
                    def prepare_part(*a,**kw):
                        calls.append((a[0],a[1],a[2]))
                        if case=="failed_segment" and len(calls)==2:return None
                        r=real(*a,**kw)
                        if case=="cancelled":stop.set()
                        return r
                    def capture(data,*a,**kw):
                        assert events==["ready"],events
                        events.append("play");recorded.append(data)
                        return True
                    row=dict(case=case,voice=name,text=text,scope="actual waveform synthesis, mocked playback sink, no audible/hardware claim")
                    try:
                        with patch("mia_neural_voice.play_audio",side_effect=capture),patch("mia_bilingual_voice.prepare_neural",side_effect=prepare_part):
                            ok=desktop.ui.Worker.play_reply(SimpleNamespace(speech_stop=stop),session,result,None,None,
                                lambda:events.append("ready"),coordinated=True,stop=stop,trusted_plan=plan)
                        assert ok is True
                        if case in ("cancelled","stale_turn"):assert not events and not recorded
                        else:
                            assert events==["ready","play"] and len(recorded)==1
                            assert session.voice_renderer.engine==name
                            raw=recorded[0]
                            with wave.open(io.BytesIO(raw),"rb") as w:
                                assert w.getnframes()>100
                                row["seconds"]=w.getnframes()/w.getframerate()
                            row["sha256"]=hashlib.sha256(raw).hexdigest()
                            (out/f"{name}-{case}.wav").write_bytes(raw)
                        if case=="mixed":assert calls==[(p,name,l) for l,p in parts]
                        if case=="failed_segment":assert len(calls)==2
                        if case=="cancelled":assert len(calls)==1
                        if case=="stale_turn":assert not calls
                        row.update(status="completed",engine=session.voice_renderer.engine,events=events,segment_calls=calls)
                    except Exception as e:
                        row.update(status="error",error=type(e).__name__,detail=str(e),events=events,segment_calls=calls)
                    row["wall_ms"]=(perf_counter()-start)*1000
                    rows.append(row)
                    with (out/"rows.jsonl").open("a",encoding="utf8") as f:f.write(json.dumps(row,ensure_ascii=False)+"\n")
                    print(json.dumps(row,ensure_ascii=False),flush=True)
            finally:session.close()
    return int(len(rows)!=12 or any(r["status"]!="completed" for r in rows))
if __name__=="__main__":raise SystemExit(main())
