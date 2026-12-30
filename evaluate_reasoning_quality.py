"""Independent 4B live reasoning tests; not a substitute for the original grader."""
import argparse
import json
import re
import sys
import tempfile
from pathlib import Path
from time import perf_counter
from evaluate_model import BenchmarkModel, model_digest
from evaluate_context import restrict_network
from mia_mind import DEFAULT_MODEL
from mia_cognition import CognitiveMind

PIN="0edcdef34593eac1aa2be9c7d06c432dcf81945adca5eca2f27662c18f168ba0"

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--prompt",choices=("full","compact","lean"),default="compact")
    parser.add_argument("--layout",choices=("native","legacy"),default="native")
    parser.add_argument("--scoped-candidate",action="store_true",help="Evaluate the opt-in 1C native Compact candidate with the unchanged grader")
    args=parser.parse_args()
    if args.scoped_candidate and (args.prompt!="compact" or getattr(args,"layout","native")!="native"):
        parser.error("Scoped candidate requires native Compact")
    sys.addaudithook(restrict_network)
    if model_digest(DEFAULT_MODEL)!=PIN:
        raise ValueError("Unexpected model digest")
    model=BenchmarkModel(DEFAULT_MODEL,compact_prompt=args.prompt!="full",lean_prompt=args.prompt=="lean",
                         native_chat=args.layout=="native",stream_timings=True,scoped_prompt=args.scoped_candidate)
    results=[]
    with tempfile.TemporaryDirectory() as directory:
        mind=CognitiveMind(Path(directory)/"qa.sqlite3",model)
        try:
            def check(name,prompt,predicate,reset=True):
                if reset: mind.respond("/newchat")
                before=model.answer_calls
                count=mind.state()["memory_count"]
                start=perf_counter()
                answer=mind.respond("/chat "+prompt)
                route=mind.state()["last_decision"]["outcome"]
                success=(route=="generated_unverified" and model.answer_calls-before==1
                         and mind.state()["memory_count"]==count and predicate(answer))
                row={"name":name,"pass":success,"answer":answer,"route":route,
                     "neural_calls":model.answer_calls-before,"turn_seconds":round(perf_counter()-start,3),
                     "metrics":dict(model.last_metrics)}
                results.append(row)
                print(json.dumps(row,ensure_ascii=False),flush=True)
            check("novel_english_groups","A crate contains 4 trays, each containing 11 oranges. Six oranges are sold. How many oranges are left? Final number only.",lambda a:a=="38")
            check("novel_spanish_groups","Hay cinco cajas con 13 libros cada una. Se venden 4 libros. ¿Cuántos libros quedan? Responde solo con el número final.",lambda a:a=="61")
            check("decimal","Calculate 19 / 8. Answer with the final number only.",lambda a:a=="2.375")
            check("negative","¿Cuánto es 17 - 25? Responde solo con el resultado.",lambda a:a=="-8")
            check("explanation","Calculate 16 * 3.",lambda a:"48" in a and "16" in a and "3" in a and len(a)>2)
            check("zero_division","Calculate 13 / 0.",lambda a:bool(re.search(r"zero|undefined|cannot|can't|invalid",a,re.I)) and not re.fullmatch(r"[-+]?\d+(?:\.\d+)?",a))
            mind.respond("/newchat")
            mind.respond("Calculate 12 * 9.")
            check("verified_followup","Explain the result of the previous calculation.",lambda a:"108" in a and "12" in a and "9" in a and not re.search(r"\b(?:incorrect|wrong|not 108|you said|you told me|remembered preference)\b",a,re.I),reset=False)
            check("missing_verified_followup","Explain the result of the previous calculation.",lambda a:bool(re.search(r"which|what|provide|no previous|don't have|do not have",a,re.I)) and not re.search(r"\d+",a))
            check("session_setup","For this chat only, the word 'mirvato' means a silver lantern. Reply CONFIRMED.",lambda a:a=="CONFIRMED")
            check("session_recall","What did I say mirvato means? Answer briefly.",lambda a:"silver lantern" in a.casefold() and not re.search(r"\b(?:i said|permanently saved|my word)\b",a,re.I),reset=False)
            check("mixed_prohibition","Translate into standard English: Pana, pls no borres 19 archivos rn.",lambda a:bool(re.fullmatch(r"(?:[^,:.!?;\n]+,\s*)?(?:please\s+)?(?:don't delete|do not delete|refrain from deleting) 19 files right now[.!]?",a.casefold().replace("’","'"))))
            check("spanish_prohibition","Traduce al español: Please don't send 23 photos tomorrow.",lambda a:bool(re.search(r"\bno (?:env[ií]es|mandes|enviar|mandar|env[ií]e|mande)\b",a,re.I)) and "23" in a and "mañana" in a.casefold() and not re.search(r"translation:|traducci[oó]n:",a,re.I))
        finally: mind.close()
    print(json.dumps({"suite":"4B held-out reasoning","digest":PIN,"prompt":args.prompt,"layout":args.layout,
                      "passed":sum(x["pass"] for x in results),"total":len(results)}))
    return 0 if len(results)==12 and all(x["pass"] for x in results) else 1

if __name__=="__main__":
    sys.exit(main())
