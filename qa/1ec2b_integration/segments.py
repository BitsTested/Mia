"""Automatic segmentation acceptance probe; real text, actual local WAVs, mocked sink."""
import hashlib,io,json,sys,tempfile,wave
from pathlib import Path
from threading import Event
from types import SimpleNamespace
from time import perf_counter
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT))
from mia_auto_segments import detect_phrases
from mia_desktop_session import DesktopSession
import mia_neural_voice as voice
import evaluate_desktop as desktop

def main():
    out=Path("evidence-1ec2b-segments");out.mkdir(exist_ok=True)
    bank=Path(__file__).with_name("segments.json");cases=json.loads(bank.read_text())["cases"];rows=[]
    for c in cases:
        start=perf_counter();parts=detect_phrases(c["text"])
        actual=None if parts is None else [l for l,t in parts]
        row={**c,"actual":actual,"segments":parts,"exact_coverage":parts is None or "".join(t for _,t in parts)==c["text"],
             "wall_ms":(perf_counter()-start)*1000}
        row["pass"]=row["expected"]==actual and row["exact_coverage"]
        rows.append(row);print(json.dumps(row,ensure_ascii=False),flush=True)
    (out/"segmentation.json").write_text(json.dumps(dict(bank_sha256=hashlib.sha256(bank.read_bytes()).hexdigest(),rows=rows),ensure_ascii=False,indent=2))
    # Fixed six cases chosen before inspecting outputs. No skipping failed segment decisions.
    ids=("A01","A03","A07","A13","A19","A20");audio_rows=[]
    for name in ("Dora","Claude"):
        voice.prepare(name,print);assert voice.ready(name)
        with tempfile.TemporaryDirectory() as folder:
            session=DesktopSession(Path(folder)/"mind.sqlite3",desktop.Model(),desktop.Speech(),automatic_bilingual=True)
            try:
                session.configure("auto",True,None);session.choose_voice(name,False,print,regional=True)
                session.viseme_sink=lambda _:None
                for id in ids:
                    case=next(c for c in cases if c["id"]==id)
                    stop=Event();session.speech_stop=stop;session.audio_cache.clear();session.voice_timings={}
                    events=[];recorded=[];start=perf_counter()
                    text=case["text"];language="es" if id=="A20" else "en"
                    result=dict(text=text,speak=True,language=language,model_status="responded")
                    def capture(data,*a,**kw):
                        assert events==["ready"];events.append("play");recorded.append(data);return True
                    row=dict(id=id,voice=name,text=text,expected=case["expected"],scope="actual synthesis, instrumented playback, no native listener")
                    try:
                        with patch("mia_neural_voice.play_audio",side_effect=capture):
                            ok=desktop.ui.Worker.play_reply(SimpleNamespace(speech_stop=stop),session,result,None,None,
                                lambda:events.append("ready"),coordinated=True,stop=stop)
                        assert ok is True and events==["ready","play"] and len(recorded)==1
                        assert session.voice_renderer.engine==name
                        actual=session.voice_timings.get("audio_pipeline")=="coordinated_annotated_experimental"
                        expected=case["expected"] is not None and len(set(case["expected"]))==2
                        assert actual==expected,(actual,expected)
                        raw=recorded[0]
                        with wave.open(io.BytesIO(raw),"rb") as w:assert w.getnframes()>100;row["seconds"]=w.getnframes()/w.getframerate()
                        (out/f"{name}-{id}.wav").write_bytes(raw)
                        row.update(status="completed",segmented=actual,events=events,sha256=hashlib.sha256(raw).hexdigest())
                    except Exception as e:row.update(status="error",error=type(e).__name__,detail=str(e),events=events)
                    row["wall_ms"]=(perf_counter()-start)*1000;audio_rows.append(row);print(json.dumps(row,ensure_ascii=False),flush=True)
                    with (out/"audio.jsonl").open("a",encoding="utf8") as f:f.write(json.dumps(row,ensure_ascii=False)+"\n")
            finally:session.close()
    return int(not all(r["pass"] for r in rows) or len(audio_rows)!=12 or any(r["status"]!="completed" for r in audio_rows))
if __name__=="__main__":raise SystemExit(main())
