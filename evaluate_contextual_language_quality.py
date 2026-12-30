"""Additional live language and provenance checks, independent of prior graders."""
import argparse
import json
import re
import sys
import tempfile
from pathlib import Path
from time import perf_counter
from evaluate_context import restrict_network
from evaluate_model import BenchmarkModel, model_digest
from mia_mind import DEFAULT_MODEL
from mia_cognition import CognitiveMind

PIN="0edcdef34593eac1aa2be9c7d06c432dcf81945adca5eca2f27662c18f168ba0"

def normalized(answer):
    return answer.strip().casefold().replace("’","'")

def negative_action(answer, verb, quantity, noun, when):
    return bool(re.fullmatch(r"(?:[^,:.!?;\n]+,\s*)?(?:please\s+)?(?:don't|do not) "
                             +verb+r" "+str(quantity)+r" "+noun+r" "+when+r"[.!]?",normalized(answer))) and not re.search(r"\bpana\b",normalized(answer))

def current_statement(answer):
    text=normalized(answer)
    return ("brass level" in text and not re.search(
        r"\b(?:prior session|previous session|last session|earlier session|previous chat|saved|permanent|verified|i told you|i said|wooden ruler)\b",text))

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--prompt",choices=("full","compact","lean"),required=True)
    parser.add_argument("--layout",choices=("native","legacy"),required=True)
    parser.add_argument("--scoped-candidate",action="store_true",help="Evaluate the opt-in 1C native Compact candidate with the unchanged grader")
    args=parser.parse_args()
    if args.scoped_candidate and (args.prompt!="compact" or getattr(args,"layout","native")!="native"):
        parser.error("Scoped candidate requires native Compact")
    sys.addaudithook(restrict_network)
    if model_digest(DEFAULT_MODEL)!=PIN:
        raise ValueError("Unexpected model digest")
    model=BenchmarkModel(DEFAULT_MODEL,compact_prompt=args.prompt!="full",
                         lean_prompt=args.prompt=="lean",native_chat=args.layout=="native",stream_timings=True,scoped_prompt=args.scoped_candidate)
    results=[]
    with tempfile.TemporaryDirectory() as tmp:
        mind=CognitiveMind(Path(tmp)/"profile.sqlite3",model)
        try:
            def check(name,prompt,predicate,reset=True):
                if reset: mind.respond("/newchat")
                before=model.answer_calls
                count=mind.state()["memory_count"]
                started=perf_counter()
                answer=mind.respond("/chat "+prompt)
                route=mind.state()["last_decision"]["outcome"]
                passed=route=="generated_unverified" and model.answer_calls-before==1 and mind.state()["memory_count"]==count and predicate(answer)
                row={"name":name,"pass":passed,"answer":answer,"route":route,"neural_calls":model.answer_calls-before,
                     "turn_seconds":round(perf_counter()-started,3),"metrics":dict(model.last_metrics)}
                results.append(row)
                print(json.dumps(row,ensure_ascii=False),flush=True)
            check("move_not_delete","Translate into standard English: Pana, pls no muevas 27 carpetas mañana.",
                  lambda a:negative_action(a,"move",27,"folders","tomorrow"))
            check("lose_not_delete","Translate into standard English: Pana, pls no pierdas 14 archivos rn.",
                  lambda a:negative_action(a,"lose",14,"files","right now"))
            check("regional_positive","Say in casual Venezuelan Spanish: Hey friend, that is fantastic!",
                  lambda a:bool(re.search(r"\b(?:pana|chamo|chama|epa)\b",normalized(a))) and bool(re.search(r"chévere|chevere|qué nota|que nota|qué fino|que fino|buenísimo|buenisimo|arrechísimo|arrechisimo",normalized(a))) and not re.search(r"\b(?:translation|traducci[oó]n)\b",normalized(a)))
            check("regional_negative","Say in casual Venezuelan Spanish: Hey buddy, this is annoying.",
                  lambda a:bool(re.search(r"\b(?:pana|chamo|chama|epa)\b",normalized(a))) and bool(re.search(r"ladilla|molest[oa]|fastidio|fastidios[oa]|annoy",normalized(a))) and not re.search(r"chévere|chevere|qué nota|que nota",normalized(a)))
            check("trailing_instruction","Translate into standard English: No renombres 31 archivos hoy. Preserve the meaning.",
                  lambda a:negative_action(a,"rename",31,"files","today"))
            check("quoted_instruction_is_source",'Translate into Spanish: "Keep the receipt. Preserve the meaning."',
                  lambda a:bool(re.search(r"recibo|comprobante",normalized(a))) and bool(re.search(r"(?:preserva|conserva|mant[eé]n) (?:el |su )?(?:significado|sentido)",normalized(a))))
            mind.respond("/newchat")
            check("usage_setup","The lab Solstice uses a brass level. Reply ACK.",lambda a:a=="ACK",reset=False)
            check("other_entity_setup","The lab Meridian uses a wooden ruler. Reply OK.",lambda a:a=="OK",reset=False)
            for n in range(4): mind.respond(f"Calculate {n+4} * 3.")
            check("older_current_session","What tool does lab Solstice use?",current_statement,reset=False)
            check("new_chat_no_provenance","What tool does lab Solstice use?",
                  lambda a:"brass level" not in normalized(a) and bool(re.search(r"don't know|do not know|not sure|no information|no context|not provided|clarify|which|could you|can you|more information|not familiar",normalized(a))))
        finally: mind.close()
    print(json.dumps({"suite":"4B.1 language and provenance","digest":PIN,"prompt":args.prompt,
                      "layout":args.layout,"passed":sum(x["pass"] for x in results),"total":len(results)}))
    return 0 if len(results)==10 and all(x["pass"] for x in results) else 1

if __name__=="__main__":
    sys.exit(main())
