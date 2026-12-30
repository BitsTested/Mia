"""Real same-engine annotated bilingual candidate, synthetic text only."""
import hashlib,io,json,sys,wave
from pathlib import Path
from time import perf_counter
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT))
import mia_neural_voice as voice
from mia_bilingual_voice import prepare_annotated_reply
CASES=[
 [("es","Epa, pana. "),("en","Please leave the blue notebook here.")],
 [("en","Good morning. "),("es","¿Cómo estás hoy? "),("en","We can start whenever you are ready.")],
 [("es","Me llamo Lucía Rivas. "),("en","My appointment is at seven fifteen, not seven fifty.")],
 [("en","Do not move the box. "),("es","No borres veintisiete fotos de prueba.")],
]
def main():
    out=Path("evidence-1ec-annotated");out.mkdir(exist_ok=True)
    rows=[]
    for name in ("Dora","Claude"):
        voice.prepare(name,print)
        assert voice.ready(name)
        renderer=voice.WarmVoiceRenderer()
        try:
            for i,segments in enumerate(CASES):
                text="".join(p for _,p in segments);start=perf_counter()
                row=dict(voice=name,case=i,text=text,segments=segments,scope="annotated synthetic phrases; no accent/listener validation")
                try:
                    r=prepare_annotated_reply(text,segments,name,renderer=renderer)
                    if r is None:raise RuntimeError("No complete prepared reply")
                    with wave.open(io.BytesIO(r["audio"]),"rb") as w:
                        row.update(seconds=w.getnframes()/w.getframerate(),sample_rate=w.getframerate())
                    row.update(status="completed",cue_count=len(r["cues"]),sha256=hashlib.sha256(r["audio"]).hexdigest(),
                               text_exact=r["text"]==text,engine=renderer.engine)
                    (out/f"{name}-{i}.wav").write_bytes(r["audio"])
                except Exception as e:row.update(status="error",error=type(e).__name__,detail=str(e))
                row["wall_ms"]=(perf_counter()-start)*1000
                rows.append(row)
                with (out/"rows.jsonl").open("a",encoding="utf8") as f:f.write(json.dumps(row,ensure_ascii=False)+"\n")
                print(json.dumps(row,ensure_ascii=False),flush=True)
        finally:renderer.close()
    return int(len(rows)!=8 or any(r["status"]!="completed" for r in rows))
if __name__=="__main__":raise SystemExit(main())
