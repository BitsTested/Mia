"""MIA-R01 isolated actual 0.9.0 research; never uses personal files."""
import argparse, hashlib, json, os, platform, sys, tempfile, time, traceback
from pathlib import Path
import mia_mind
from mia_mind import LocalModel, DEFAULT_MODEL, VERSION
from mia_cognition import CognitiveMind
from evaluate_model import model_digest, model_inventory_entry
from evaluate_context import restrict_network
from mia_runtime import performance_snapshot
PIN="0edcdef34593eac1aa2be9c7d06c432dcf81945adca5eca2f27662c18f168ba0"
BASE="14fe24cec741d90cbcc8287147a38636b91f7b3c"
ROOT=Path(__file__).resolve().parents[2]
BANK=Path(__file__).with_name("question_bank.json")
# Observe the original stream parser without replacing model answers or routing.
# Keep server content before application stripping/truncation, plus partial content on errors.
original_stream=mia_mind.read_chat_stream
stream_records=[]
def observed_stream(stream,limit,on_text):
    record={"raw_content":"","complete":False}
    stream_records.append(record)
    class Tap:
        def readline(self,n):
            line=stream.readline(n)
            if line:
                try:
                    event=json.loads(line)
                    content=event.get("message",{}).get("content","")
                    if isinstance(content,str):record["raw_content"]+=content
                except (ValueError,AttributeError):pass
            return line
    try:
        result=original_stream(Tap(),limit,on_text)
        record["raw_content"]=result["message"]["content"]
        record["complete"]=True
        record["done_reason"]=result.get("done_reason")
        return result
    except Exception as exc:
        record["error"]=type(exc).__name__
        raise
mia_mind.read_chat_stream=observed_stream
def write(path,obj):
    with path.open("a",encoding="utf-8") as f:
        f.write(json.dumps(obj,ensure_ascii=False)+"\n"); f.flush(); os.fsync(f.fileno())
def snap():
    try:return performance_snapshot(DEFAULT_MODEL)
    except Exception as e:return {"snapshot_error":type(e).__name__}
def main():
    p=argparse.ArgumentParser();p.add_argument("--shard",type=int,required=True);p.add_argument("--out",type=Path,required=True);a=p.parse_args()
    assert 0<=a.shard<10
    a.out.parent.mkdir(parents=True,exist_ok=True)
    bank=json.loads(BANK.read_text(encoding="utf-8"))["questions"]
    assert len(bank)==200 and len({q["id"] for q in bank})==200
    sys.addaudithook(restrict_network)
    assert VERSION=="0.9.0",VERSION
    assert model_digest(DEFAULT_MODEL)==PIN,"Wrong model digest"
    model=LocalModel(DEFAULT_MODEL,context_size=8192,cpu_threads=4,gpu_layers=0,compact_prompt=True,native_chat=True,stream=True,keep_alive="5m")
    rows=bank[a.shard*20:(a.shard+1)*20]
    if a.shard>=8:
        for i in range(0,len(rows),2):
            if rows[i]["pair"]%2==0: rows[i:i+2]=rows[i:i+2][::-1]
    done=set()
    if a.out.exists():
        for line in a.out.read_text(encoding="utf-8").splitlines():
            obj=json.loads(line)
            if "id" in obj:done.add(obj["id"])
    write(a.out,{"record":"metadata","base":BASE,"version":VERSION,"model":model_inventory_entry(DEFAULT_MODEL),"runner_options":model.runner_options,"prompt_mode":"compact native","stream":True,"keep_alive":"5m","bank_sha256":hashlib.sha256(BANK.read_bytes()).hexdigest(),"shard":a.shard,"platform":platform.platform(),"hosted":True,"physical":False,"started":time.time()})
    for q in rows:
        if q["id"] in done:continue
        with tempfile.TemporaryDirectory(prefix="mia-r01-synthetic-") as directory:
            mind=None
            row={**q,"grade":None,"grade_reason":None,"hallucination":None,"instruction_following":None,"before":snap()}
            try:
                mind=CognitiveMind(Path(directory)/"synthetic.sqlite3",model)
                # Each question receives an independent synthetic database.
                setup=[]
                for command in q["setup"]:
                    if command.startswith("T:"):
                        user,sep,reply=command[2:].partition("|")
                        mind.remember_turn(user,reply if sep else "Acknowledged.",status="operator_statement")
                        setup.append({"synthetic_prior_turn":user,"synthetic_assistant":reply if sep else "Acknowledged."})
                    else:
                        calls=model.answer_calls;answer=mind.respond(command)
                        setup.append({"setup_input":command,"actual_setup_reply":answer,"neural_calls":model.answer_calls-calls})
                row["setup_observed"]=setup
                # Language supplied explicitly for A/B/C by question phrasing; no hidden answer key.
                if q["battery"]=="A":mind.respond("/es" if q["language"]=="es" else "/en")
                stream_records.clear()
                model.last_metrics={}
                calls=model.answer_calls
                submitted=("/chat " if q["route"]=="forced_neural" else "")+q["question"]
                row["submitted"]=submitted
                started=time.perf_counter()
                try:
                    row["answer"]=mind.respond(submitted)
                    row["status"]="answered"
                except Exception as exc:
                    row["status"]="error";row["error"]=type(exc).__name__;row["error_message"]=str(exc)
                row["wall_seconds"]=time.perf_counter()-started
                row["neural_calls"]=model.answer_calls-calls
                row["metrics"]=dict(model.last_metrics) if row["neural_calls"] else {}
                row["raw_model_streams"]=list(stream_records)
                if any(not x["complete"] for x in stream_records):row["incomplete"]=True
                state=mind.state()
                row["decision"]=state.get("last_decision")
                row["context"]=state.get("context_stats")
                if not row.get("answer","").strip() or (row["neural_calls"] and not row["metrics"]):
                    row["status"]="error";row.setdefault("error","No successful neural result")
                if row["metrics"].get("done_reason")=="length":row["incomplete"]=True
                row["response_words"]=len(row.get("answer","").split())
                row["response_chars"]=len(row.get("answer",""))
            except Exception as exc:
                row["status"]="error";row["error"]=type(exc).__name__;row["error_message"]=str(exc)
            finally:
                if mind is not None:mind.close()
            row["after"]=snap()
            # No measured GPU utilization / peak RSS in this harness: snapshots retain available fields.
            write(a.out,row);print(json.dumps(row,ensure_ascii=False),flush=True)
    print(json.dumps({"shard":a.shard,"scheduled":len(rows),"output":str(a.out)}),flush=True)
if __name__=="__main__":main()
