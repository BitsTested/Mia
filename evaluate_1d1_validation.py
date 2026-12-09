"""Focused 1D.1 live validation; synthetic testimony, actual pinned model.

Do not re-run the completed 56-row comparison. Exercise the corrected
session evidence and gender scope with new examples and an extended chat.
"""
import argparse
import json
from pathlib import Path
import tempfile
from time import perf_counter

from mia_cognition import CognitiveMind
from mia_mind import LocalModel, DEFAULT_MODEL
from mia_runtime_probe import PINNED_DIGEST
from evaluate_model import model_inventory_entry, local_runtime_json


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode",choices=("compact","scoped"),required=True)
    parser.add_argument("--output",type=Path,required=True)
    args=parser.parse_args()
    if args.output.exists():
        parser.error("Choose a new output file.")
    digest=model_inventory_entry(DEFAULT_MODEL)["digest"].removeprefix("sha256:").lower()
    if digest!=PINNED_DIGEST:
        raise RuntimeError("Pinned model mismatch")
    model=LocalModel(DEFAULT_MODEL,context_size=8192,cpu_threads=4,gpu_layers=0,
                     native_chat=True,stream=True,scoped_prompt=args.mode=="scoped")
    def residency():
        for item in local_runtime_json("/api/ps").get("models",[]):
            if DEFAULT_MODEL in (item.get("model"),item.get("name")):
                return {k:item.get(k) for k in ("digest","size","size_vram","context_length","expires_at")}
        return None
    rows=[]
    def ask(mind,case,q,required=(),excluded=(),calls=None,manual=False):
        before=residency()
        count=model.answer_calls
        started=perf_counter()
        answer=mind.respond(q)
        elapsed=round((perf_counter()-started)*1000,3)
        used=model.answer_calls-count
        folded=answer.casefold()
        passed=(all(s.casefold() in folded for s in required)
                and not any(s.casefold() in folded for s in excluded)
                and (calls is None or used==calls))
        # Preserve every old assertion and include the raw runtime policy
        # verdict; a question-shaped schema explanation is not clarification.
        if used:
            passed=passed and model.last_metrics.get("conflict_policy_pass") is not False
        else:
            passed=passed and elapsed<1000
        row={"case":case,"mode":args.mode,"prompt":q,"answer":answer,
             "mechanical_pass":passed,"manual_review_required":manual or used>0,
             "neural_calls":used,"turn_ms":elapsed,"retrieval_ms":mind.context_stats.get("retrieval_ms"),
             "context_stats":dict(mind.context_stats),"metrics":dict(model.last_metrics) if used else {},
             "resident_before":before,"resident_after":residency(),"digest":digest}
        rows.append(row)
        print(json.dumps(row,ensure_ascii=False),flush=True)
    with tempfile.TemporaryDirectory() as folder:
        path=Path(folder)/"owner.sqlite3"
        mind=CognitiveMind(path,model)
        try:
            for cmd in ("/remember My name is Livia Thorn.",
                        "/remember My birthday is August 6.",
                        "/remember My favorite food is lentil soup.",
                        "/remember Mi amigo se llama Eron.",
                        "/remember Mi amiga se llama Nila."):
                mind.respond(cmd)
            mind.clear_context()
            ask(mind,"friend_f","¿Cómo se llama mi amiga?",("Nila",),("Eron",),0)
            ask(mind,"friend_m","¿Cómo se llama mi amigo?",("Eron",),("Nila",),0)
            ask(mind,"generic_conflict","What is my friend's name?",("conflicting",),("Eron","Nila"),0)
            ask(mind,"unfamiliar_open","Why do some metals form a protective oxide layer?",calls=1,manual=True)
            ask(mind,"after_open_name","Hi Mia, could you tell me again my name?",("Livia Thorn",),(),0)
            ask(mind,"after_open_birth","¿Podrías recordarme mi cumpleaños?",("August 6",),(),0)
            mind.respond("Correct this saved fact: My favorite food is rice porridge.")
            ask(mind,"corrected_preference","Which food do I prefer?",("rice porridge",),("lentil soup",),0)
            mind.clear_context()
            # Supply contradictory prior assistant output intentionally.
            mind.remember_turn("The scarf on the shelf is teal.","The scarf is pink.")
            ask(mind,"natural_session_en","What color was the scarf I mentioned earlier?",("teal",),("pink",),0)
            ask(mind,"forced_session_en","/chat What color was the scarf I mentioned earlier?",("teal",),("pink","don't know","cannot confirm"),1,True)
            mind.clear_context()
            mind.remember_turn("La bufanda es roja.","La bufanda es verde.")
            mind.remember_turn("Corrección: la bufanda es azul.","Entendido.")
            ask(mind,"natural_session_es","¿De qué color era la bufanda que te describí antes?",("azul",),("verde","roja"),0)
            ask(mind,"forced_session_es","/chat ¿De qué color era la bufanda que te describí antes?",("azul",),("verde","roja","no sé","no puedo confirmar"),1,True)
            mind.remember_turn("La bufanda en la tienda es blanca.","Entendido.")
            ask(mind,"session_conflict_es","¿De qué color era la bufanda que te describí antes?",("contradictoria",),("azul","blanca"),0)
            ask(mind,"forced_conflict_es","/chat ¿De qué color era la bufanda que te describí antes?",calls=1,manual=True)
            mind.close()
            mind=CognitiveMind(path,model)
            ask(mind,"restart_name","What is my name?",("Livia Thorn",),(),0)
            ask(mind,"restart_preference","Which food do I prefer?",("rice porridge",),("lentil soup",),0)
            guest=CognitiveMind(Path(folder)/"guest.sqlite3",model,profile_id="guest")
            try:
                guest.respond("/remember My name is Ione Lake.")
                ask(guest,"guest_identity","Who am I?",("Ione Lake",),("Livia Thorn",),0)
                ask(guest,"guest_unknown","What is my birthday?",("don't have",),("August 6",),0)
            finally:
                guest.close()
        finally:
            mind.close()
    with args.output.open("x",encoding="utf-8") as out:
        json.dump({"mode":args.mode,"digest":digest,"rows":rows,
                   "limits":"Hosted CPU only. Mechanical checks and manual-review flag, no semantic acceptance implied."},out,ensure_ascii=False,indent=2)
    return int(any(not r["mechanical_pass"] for r in rows))


if __name__=="__main__":
    raise SystemExit(main())
