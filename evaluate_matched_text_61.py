"""6.1 matched verified text vs historical actual recognized text.
No new ASR model experiment; no injected correction into an ASR trial.
Same model, runner, synthetic profile and fresh session per trial.
"""
import json,re,sys,tempfile
from pathlib import Path
from time import perf_counter
from evaluate_context import restrict_network
from evaluate_model import BenchmarkModel,model_digest
from mia_mind import DEFAULT_MODEL
from mia_cognition import CognitiveMind
from mia_runtime import performance_snapshot

PIN="0edcdef34593eac1aa2be9c7d06c432dcf81945adca5eca2f27662c18f168ba0"
EVIDENCE=Path(__file__).parent/"docs/roadmaps/evidence/6/sequential-146302850476.jsonl"
def main():
    sys.addaudithook(restrict_network)
    assert model_digest(DEFAULT_MODEL)==PIN
    trials=[x["sequential_trial"] for x in map(json.loads,EVIDENCE.read_text().splitlines()) if "sequential_trial" in x and not x["sequential_trial"]["cancel"]]
    assert len(trials)==2 and all(not x["pass"] and x["accepted"] for x in trials)
    output=[]
    model=BenchmarkModel(DEFAULT_MODEL,cpu_threads=4,gpu_layers=0,stream_timings=True)
    with tempfile.TemporaryDirectory() as d:
        mind=CognitiveMind(Path(d)/"test.sqlite3",model)
        try:
            # A predeclared counterbalanced order controls for first-turn load;
            # no model unload or extra tuning between matched arms.
            for index,arm in [(0,"verified"),(1,"recognized"),(0,"recognized"),(1,"verified"),
                              (1,"verified"),(0,"recognized"),(1,"recognized"),(0,"verified")]:
                t=trials[index]
                mind.respond("/newchat")
                mind.awareness.observe_input("confirmed_voice")
                mind._language("en" if index==0 else "es")
                prompt=t["reference"] if arm=="verified" else t["accepted"]
                before=model.answer_calls;resources_before=performance_snapshot(DEFAULT_MODEL);start=perf_counter()
                answer=mind.respond(prompt);elapsed=perf_counter()-start
                metrics=dict(model.last_metrics)
                expected=(r"\bhola\b" if index==0 else r"\bgood morning\b")
                # Intended meaning is scored identically across both arms.
                # Clarification is separately reported, never a semantic pass.
                correct=bool(re.search(expected,answer,re.I)) and model.answer_calls-before==1 and mind.state()["last_decision"]["outcome"]=="generated_unverified"
                row={"pair":index,"arm":arm,"source":prompt,"answer":answer,"intended_pass":correct,
                     "clarification":bool(re.search(r"clarif|rephras|reformul|no entiendo|don't understand|do not understand",answer,re.I)),
                     "seconds":elapsed,"metrics":metrics,"neural_calls":model.answer_calls-before,
                     "route":mind.state()["last_decision"]["outcome"],"before":resources_before,
                     "after":performance_snapshot(DEFAULT_MODEL)}
                output.append(row);print(json.dumps(row,ensure_ascii=False),flush=True)
                assert mind.state()["memory_count"]==0
        finally:mind.close()
    verified=[x for x in output if x["arm"]=="verified"]
    recognized=[x for x in output if x["arm"]=="recognized"]
    print(json.dumps({"suite":"6.1 matched text diagnostic","verified_pass":sum(x["intended_pass"] for x in verified),
        "verified_total":len(verified),"recognized_pass":sum(x["intended_pass"] for x in recognized),
        "recognized_total":len(recognized),"recognized_clarifications":sum(x["clarification"] for x in recognized),
        "historical_asr_unchanged":True}),flush=True)
    # Not a substitute for original speech gate; intended response must pass
    # even with recognized input for an end-to-end pass.
    return int(not all(x["intended_pass"] for x in output))
if __name__=="__main__":raise SystemExit(main())
