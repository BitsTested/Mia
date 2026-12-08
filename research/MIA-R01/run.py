"""Independent R01 research runner. No application code changes."""
import argparse, hashlib, json, os, platform, subprocess, sys, tempfile, time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT))
from evaluate_model import BenchmarkModel,model_inventory_entry,local_runtime_json
from evaluate_context import restrict_network
from mia_cognition import CognitiveMind
from mia_mind import DEFAULT_MODEL,VERSION
PIN="0edcdef34593eac1aa2be9c7d06c432dcf81945adca5eca2f27662c18f168ba0"
BASE="14fe24cec741d90cbcc8287147a38636b91f7b3c"
BANK=Path(__file__).with_name("question_bank.json")
class Recorder(BenchmarkModel):
    def __init__(self):
        super().__init__(DEFAULT_MODEL,cpu_threads=4,gpu_layers=0,stream_timings=True)
        self.calls=[]
        self.current=None
    def answer(self,message,context):
        row={"message":message,"context":context,"raw_answer":None,"error":None}
        self.calls.append(row); self.current=row
        try:
            answer=super().answer(message,context)
            row["adapter_answer"]=answer
            return answer
        except Exception as e:
            row["error"]=repr(e); raise
        finally:
            row["metrics"]=dict(self.last_metrics); self.current=None
    def _read_chat(self,request,timeout,limit):
        raw=super()._read_chat(request,timeout,limit)
        if self.current is not None:
            self.current["request"]=json.loads(request.data)
            self.current["request"]["stream"]=True
            payload=json.loads(raw)
            self.current["raw_answer"]=payload.get("message",{}).get("content")
            self.current["ollama_response"]=payload
        return raw
def resources():
    try:
        mem={k:int(v.split()[0])*1024 for k,v in (l.split(":",1) for l in Path("/proc/meminfo").read_text().splitlines()) if k in ("MemTotal","MemAvailable")}
        cpu=[int(v) for v in Path("/proc/stat").read_text().splitlines()[0].split()[1:9]]
    except Exception: mem={};cpu=None
    try: ps=local_runtime_json("/api/ps").get("models")
    except Exception: ps=None
    return {"host_memory":mem,"cpu_ticks":cpu,"resident_models":ps,"gpu_utilization":None}
def write(f,row):
    f.write(json.dumps(row,ensure_ascii=False,default=str)+"\n");f.flush();os.fsync(f.fileno())
def run_turn(mind,model,prompt):
    model.calls=[];model.last_metrics={};mind.context_stats.clear()
    before=resources(); t=time.perf_counter(); err=None; answer=None
    try: answer=mind.respond(prompt)
    except Exception as e: err=repr(e)
    elapsed=time.perf_counter()-t; after=resources()
    decision=mind.state().get("last_decision",{})
    calls=list(model.calls)
    status="error" if err or any(c["error"] for c in calls) or (decision or {}).get("outcome")=="model_unavailable" else "completed" if answer else "empty"
    if any("timed out" in str(c.get("error","")).lower() or "timeout" in str(c.get("error","")).lower() for c in calls) or "timed out" in str(err).lower(): status="timeout"
    if status=="completed" and any(c.get("metrics",{}).get("done_reason")=="length" for c in calls):status="truncated"
    a,b=before["cpu_ticks"],after["cpu_ticks"];cpu=None
    if a and b:
        delta=[y-x for x,y in zip(a,b)];total=sum(delta)
        if total>0:cpu=100*(total-delta[3]-delta[4])/total
    return {"prompt":prompt,"answer":answer,"status":status,"error":err,"wall_seconds":elapsed,"neural_calls":len(calls),"calls":calls,"decision":decision,"context_stats":dict(mind.context_stats),"resources_before":before,"resources_after":after,"host_cpu_utilization_pct":cpu}
def main():
    p=argparse.ArgumentParser();p.add_argument("--shard",type=int,required=True);p.add_argument("--out",type=Path,required=True);a=p.parse_args()
    assert 0<=a.shard<20
    assert VERSION=="0.9.0", VERSION
    assert subprocess.check_output(["git","rev-parse","HEAD"],text=True).strip()==BASE
    inventory=model_inventory_entry(DEFAULT_MODEL)
    assert inventory["digest"]==PIN,inventory
    version=local_runtime_json("/api/version")
    assert version["version"]=="0.12.11",version
    sys.addaudithook(restrict_network)
    bank=json.loads(BANK.read_text())["questions"];assert len(bank)==200
    rows=bank[a.shard*10:(a.shard+1)*10]
    # Reverse odd-numbered pairs, keeping both arms together on one host.
    if a.shard>=16:
        rows=[r for i in range(0,len(rows),2) for r in (rows[i:i+2][::-1] if rows[i]["pair"]%2 else rows[i:i+2])]
    a.out.mkdir(parents=True,exist_ok=True)
    path=a.out/"rows.jsonl"
    completed=set()
    if path.exists():
        completed={json.loads(l)["id"] for l in path.read_text().splitlines()}
    with (a.out/"manifest.json").open("w") as f:
        json.dump({"base":BASE,"bank_sha256":hashlib.sha256(BANK.read_bytes()).hexdigest(),"model":inventory,"ollama":version,"platform":platform.platform(),"python":sys.version,"cpu_count":os.cpu_count(),"shard":a.shard,"profile":"synthetic","backend":"hosted CPU only; four requested threads","context":8192,"prompt":"compact/native","stream_diagnostic":True,"initial_resources":resources()},f,indent=2)
    model=Recorder()
    with path.open("a") as f:
        for q in rows:
            if q["id"] in completed:continue
            with tempfile.TemporaryDirectory(prefix="mia-r01-") as d:
                db=Path(d)/"profile-a.sqlite3"
                mind=CognitiveMind(db,model,profile_id="synthetic-a")
                setup=[]
                try:
                    for s in q["setup"]:
                        if s in ("/restart","/switch"):
                            mind.close()
                            if s=="/switch":db=Path(d)/"profile-b.sqlite3"
                            mind=CognitiveMind(db,model,profile_id="synthetic-b" if s=="/switch" else "synthetic-a")
                            setup.append({"prompt":s,"status":"performed","answer":None})
                        else: setup.append(run_turn(mind,model,s))
                    result=run_turn(mind,model,q["question"])
                    row={**q,"setup_results":setup,"result":result,"semantic_grade":None,"instruction_grade":None,"hallucination":None,"grade_explanation":None}
                    write(f,row)
                    print(json.dumps({"id":q["id"],"status":result["status"],"seconds":result["wall_seconds"],"answer":result["answer"]},ensure_ascii=False),flush=True)
                finally:mind.close()
if __name__=="__main__":main()
