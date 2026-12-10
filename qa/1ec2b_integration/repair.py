"""Matched real repair calls and cognition with frozen replayed recognition results.
No ASR or capture timing measured here. Simulated explicit edits, no speech output.
"""
import argparse,hashlib,json,sys,tempfile,zipfile
from pathlib import Path
from time import perf_counter
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT))
from mia_desktop_session import DesktopSession
from mia_mind import LocalModel,DEFAULT_MODEL
from mia_voice import Transcript,normalize_phrase
from evaluate_context import restrict_network
from evaluate_model import model_digest
PIN="0edcdef34593eac1aa2be9c7d06c432dcf81945adca5eca2f27662c18f168ba0"
class Replay:
    model=object();device=None
    def record(self,*a,**k):return None
    def transcribe(self,*a,**k):return self.fixture
class Model(LocalModel):
    def repair_transcript(self,*a,**k):
        row={"text":a[0],"language":a[1],"uncertain":a[2]}
        self.repair_log.append(row);start=perf_counter()
        try:
            result=super().repair_transcript(*a,**k);row["candidate"]=result;return result
        except Exception as e:row["error"]=type(e).__name__;raise
        finally:row["wall_ms"]=(perf_counter()-start)*1000
def main():
    a=argparse.ArgumentParser();a.add_argument("--out",type=Path,required=True);x=a.parse_args()
    out=x.out;out.parent.mkdir(exist_ok=True,parents=True)
    source=ROOT/"docs/roadmaps/evidence/092-1ec/archives/mia-1ec-pipeline.zip"
    assert hashlib.sha256(source.read_bytes()).hexdigest()=="f8f0fad1e6208113e4bd0c23996082afe6c929cbbca93c19674e1d016692af78"
    with zipfile.ZipFile(source) as z:
        assert z.testzip() is None
        original=json.loads(z.read("pipeline-1ec.json"))
    # Fixed subset; no replay of actual ASR or prior cognition run as a standalone test.
    selected=[r for r in original["rows"] if r["arm"]=="confirmed_voice" and r["repeat"]==0 and r["case"] in ("ordinary_en","memory_en","memory_es")]
    assert len(selected)==3
    fixtures=[]
    for r in selected:
        q=r["recognition"]
        assert not q["model_suggested"] and not q["interface_suggested"]
        fixtures.append(dict(case=r["case"],reference=r["reference"],text=q["suggestion"],language=q["language"],prob=q["language_probability"],
            uncertain=q["uncertain"],source="archived selected ASR after retry if any",historical_asr_ms=r["asr_ms"]))
    fixtures.append(dict(case="positive_control",reference="Explain why the plants grow.",text="Explain why the plants gro.",language="en",prob=.95,uncertain=["gro."],
        source="constructed ordinary single-word uncertain control, not measured ASR",historical_asr_ms=None))
    sys.addaudithook(restrict_network);assert model_digest(DEFAULT_MODEL)==PIN
    model=Model(DEFAULT_MODEL,cpu_threads=4,gpu_layers=0,stream=True);model.repair_log=[]
    rows=[]
    for index,c in enumerate(fixtures):
        arms=("legacy","review_first","selective")
        for arm in arms[index%3:]+arms[:index%3]:
            with tempfile.TemporaryDirectory() as folder:
                speech=Replay();speech.fixture=Transcript(c["text"],c["language"],c["prob"],tuple(c["uncertain"]))
                session=DesktopSession(Path(folder)/"test.sqlite3",model,speech,review_first=arm=="review_first",selective_repair=arm=="selective")
                try:
                    session.configure("auto",False,None);session.respond("/remember My name is Taylor Reed.",lambda _:None)
                    session.respond("/newchat",lambda _:None)
                    model.repair_log.clear();before=model.answer_calls;start=perf_counter();row={**c,"arm":arm}
                    try:
                        review=session.listen(lambda _:None);review_ms=(perf_counter()-start)*1000
                        assert session.pending is not None
                        result=session.confirm(c["reference"],lambda _:None)
                        row.update(status="completed",review=review,review_ms=review_ms,reply=result["text"],
                            wall_ms=(perf_counter()-start)*1000,trace=dict(session.pipeline_timings),
                            actual_repair_calls=len(model.repair_log),repair_log=list(model.repair_log),
                            answer_calls=model.answer_calls-before,
                            explicit_edit=review["suggestion"]!=c["reference"],
                            suggestion_exact=normalize_phrase(review["suggestion"])==normalize_phrase(c["reference"]),
                            confirmation_required=True,scope="archived selected transcript replay; simulated explicit confirmation; no ASR or audio timing")
                    except Exception as e:row.update(status="error",error=type(e).__name__,detail=str(e),repair_log=list(model.repair_log))
                    rows.append(row);print(json.dumps(row,ensure_ascii=False),flush=True)
                    out.write_text(json.dumps(dict(model_digest=PIN,rows=rows),ensure_ascii=False,indent=2))
                finally:session.close()
    return int(len(rows)!=12 or any(r["status"]!="completed" for r in rows))
if __name__=="__main__":raise SystemExit(main())
