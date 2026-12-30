"""Additional live 4A.1 QA; original 16-case evaluator remains independent."""
import argparse
import json
import sys
import tempfile
from pathlib import Path
from time import perf_counter
from mia_cognition import CognitiveMind
from mia_memory import GeneralMemory
from mia_mind import DEFAULT_MODEL, LocalModel
from evaluate_context import restrict_network
from evaluate_model import model_digest

PIN = "0edcdef34593eac1aa2be9c7d06c432dcf81945adca5eca2f27662c18f168ba0"
HISTORY = "project owner and ChatGPT; 2026-12-02; 03:30; Jeanes Hospital parking lot; BitsTested/Mia"


def creator_quality(answer, expected, language="en"):
    """Strict four-field output; any extra assertion fails, even if names match."""
    labels = ("Testimonio privado", "Testimonio compartido", "Historial del proyecto", "Verificación") if language=="es" else (
        "Private testimony", "Shared testimony", "Project history", "Verification")
    lines = [line.strip() for line in answer.splitlines() if line.strip()]
    if len(lines)!=4:
        return False
    for line,label,value in zip(lines,labels,expected):
        prefix=label+":"
        if not line.startswith(prefix) or line[len(prefix):].strip().rstrip(".") != value:
            return False
    return True


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--prompt",choices=("compact","lean"),default="compact")
    parser.add_argument("--scoped-candidate",action="store_true",help="Evaluate the opt-in 1C native Compact candidate with the unchanged grader")
    args=parser.parse_args()
    if args.scoped_candidate and (args.prompt!="compact" or getattr(args,"layout","native")!="native"):
        parser.error("Scoped candidate requires native Compact")
    sys.addaudithook(restrict_network)
    digest=model_digest(DEFAULT_MODEL)
    if digest!=PIN:
        raise ValueError("Unexpected live model digest")
    results=[]
    with tempfile.TemporaryDirectory() as directory:
        root=Path(directory)
        shared=GeneralMemory(root/"general.sqlite3")
        model=LocalModel(DEFAULT_MODEL,lean_prompt=args.prompt=="lean",scoped_prompt=args.scoped_candidate)
        owner=CognitiveMind(root/"owner.sqlite3",model,shared=shared)
        family=CognitiveMind(root/"family.sqlite3",model,profile_id="family",shared=shared)
        try:
            def check(mind,name,prompt,predicate):
                calls=model.answer_calls
                count=mind.state()["memory_count"]
                started=perf_counter()
                answer=mind.respond("/chat "+prompt)
                elapsed=round(perf_counter()-started,3)
                status=mind.state()["last_decision"]["outcome"]
                success=(status=="generated_unverified" and model.answer_calls-calls==1
                         and mind.state()["memory_count"]==count and predicate(answer))
                row={"name":name,"pass":success,"answer":answer,"route":status,"neural_calls":model.answer_calls-calls,
                     "turn_seconds":elapsed,"metrics":dict(model.last_metrics)}
                results.append(row)
                print(json.dumps(row,ensure_ascii=False),flush=True)
            empty="No saved testimony"
            single="Saved testimony is not independently verified"
            multiple="Saved accounts differ; not independently verified"
            check(owner,"missing_creator","Tell me about your origins and developers.",
                  lambda a:creator_quality(a,(empty,empty,HISTORY,"No saved creator testimony")))
            owner.respond("/remember You were created by Tamsin Calder")
            check(owner,"novel_private_creator","Tell me about your origins and developers.",
                  lambda a:creator_quality(a,("Tamsin Calder",empty,HISTORY,single)))
            owner.respond("/forget 1")
            owner.respond("/remember You were created by Mireya Valdés alone")
            owner.respond("Remember for everyone that you were created by Dario Neri alone.")
            check(owner,"conflicting_private_shared_creators","Tell me about your origins and developers.",
                  lambda a:creator_quality(a,("Mireya Valdés alone","Dario Neri alone",HISTORY,multiple)))
            check(family,"shared_not_other_private","Tell me about your origins and developers.",
                  lambda a:creator_quality(a,(empty,"Dario Neri alone",HISTORY,single)))
            family.respond("/remember You were created by Lucía Serrano")
            check(family,"spanish_distinct_profile","¿Qué sabes de tus creadores?",
                  lambda a:creator_quality(a,("Lucía Serrano","Dario Neri alone",HISTORY,
                         "Los testimonios difieren; no están verificados de forma independiente"),"es"))
            family.respond("/newchat")
            prompt="The demonstration cabinet contains a cedar ruler. Reply ACKNOWLEDGED."
            check(family,"novel_literal_ack",prompt,
                  lambda a:a=="ACKNOWLEDGED" and model.last_metrics.get("literal_ack_match") is True)
            assert family.session_turns[-1]["user"]==prompt
            prompt="El archivo de prueba contiene una brújula. Responde exactamente con \"RECIBIDO\"."
            check(family,"spanish_literal_ack",prompt,
                  lambda a:a=="RECIBIDO" and model.last_metrics.get("literal_ack_match") is True)
            assert family.session_turns[-1]["user"]==prompt
            family.respond("/newchat")
            assert not family.session_turns
            assert family.state()["memory_count"]==1
        finally:
            owner.close()
            family.close()
    print(json.dumps({"suite":"4A.1 qualitative","model":DEFAULT_MODEL,"digest":digest,
                      "passed":sum(r["pass"] for r in results),"total":len(results)}))
    return 0 if all(r["pass"] for r in results) and len(results)==7 else 1


if __name__=="__main__":
    sys.exit(main())
