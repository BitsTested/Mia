"""Synthetic live context checks, separate from the original raw-model benchmark."""
import argparse
import json
import re
import sys
import tempfile
from pathlib import Path
from time import perf_counter
from mia_cognition import CognitiveMind
from mia_mind import LocalModel, DEFAULT_MODEL, VERSION
from evaluate_model import acknowledges, model_digest


def operator_preference(answer, expected, *, excluded=()):
    """Credit a direct value or an affirmative statement about the operator."""
    text = answer.strip().casefold().replace("’", "'")
    value = re.escape(expected)
    denial = (r"\b(?:i don't know|i do not know|i'm not sure|i am not sure|no s[eé]|no estoy segur[oa])"
              r"(?=\s+(?:what|which|whether|your|cu[aá]l|qu[eé]|si|tu)\b|\s*[,.;!?]|$)")
    if re.search(denial, text) or any(re.search(rf"\b{re.escape(other)}\b", text) for other in excluded):
        return False
    if re.fullmatch(rf"(?:(?:es )?(?:el |la )?|it(?:'s| is) ){value}[.!]?", text):
        return True
    operator = (r"\b(?:your favou?rite|operator's favou?rite|you (?:like|prefer)|te gusta|prefieres|"
                r"tu (?:color|bebida) favorit[oa]|(?:color|bebida) favorit[oa] del operador)\b")
    mia = r"\b(?:my favou?rite|mi (?:color|bebida) favorit[oa])\b"
    negation = r"\b(?:not|no|never|nunca|isn't|wasn't)\b"
    found = False
    for sentence in re.split(r"[.!?;\n]", text):
        if re.search(rf"\b{value}\b", sentence):
            if re.search(mia, sentence) or re.search(negation, sentence):
                return False
            found = found or bool(re.search(operator, sentence))
    return found

def labeled_preferences(answer, expected):
    """Score the relation, its independent subject, and its value together."""
    answer = answer.strip()
    fenced = re.fullmatch(r"```(?:json)?\s*(.*)\s*```", answer, re.I | re.S)
    if fenced:
        answer = fenced[1]
    try:
        fields = json.loads(answer)
    except ValueError:
        return False
    if not isinstance(fields, dict) or not all(isinstance(value, str) for value in fields.values()):
        return False
    return {key: value.strip().casefold() for key, value in fields.items()} == expected

def restrict_network(event, args):
    if event == "socket.connect":
        address = args[1]
        if not isinstance(address, tuple) or address[0] not in ("127.0.0.1","::1"):
            raise RuntimeError("Cognitive QA permits only the local Ollama server.")
    if event in ("socket.getaddrinfo", "socket.gethostbyname") and args[0] not in ("localhost","127.0.0.1","::1"):
        raise RuntimeError("Cognitive QA does not resolve external hosts.")

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--prompt',choices=('compact','lean'),default='compact')
    parser.add_argument("--scoped-candidate",action="store_true",help="Evaluate the opt-in 1C native Compact candidate with the unchanged grader")
    args=parser.parse_args()
    if args.scoped_candidate and (args.prompt!="compact" or getattr(args,"layout","native")!="native"):
        parser.error("Scoped candidate requires native Compact")
    sys.addaudithook(restrict_network)
    digest = model_digest(DEFAULT_MODEL)
    if digest != "0edcdef34593eac1aa2be9c7d06c432dcf81945adca5eca2f27662c18f168ba0":
        raise ValueError("Live recall requires the pinned existing model digest.")
    results = []
    with tempfile.TemporaryDirectory() as directory:
        path = Path(directory) / "context.sqlite3"
        model = LocalModel(DEFAULT_MODEL,lean_prompt=args.prompt=='lean',scoped_prompt=args.scoped_candidate)
        mind = CognitiveMind(path, model)
        try:
            def check(name, prompt, predicate):
                started=perf_counter()
                calls_before=model.answer_calls
                answer = mind.respond("/chat " + prompt)
                elapsed=round(perf_counter()-started,3)
                success = mind.state()["last_decision"]["outcome"] == "generated_unverified" and predicate(answer.casefold())
                row = {"name":name, "pass":success, "answer":answer,
                       "context":mind.state()["context_stats"], "metrics":dict(model.last_metrics),
                       "route":mind.state()["last_decision"]["outcome"],
                       "neural_calls":model.answer_calls-calls_before,"turn_seconds":elapsed}
                results.append(row)
                print(json.dumps(row, ensure_ascii=False), flush=True)
            mind.respond("/remember My favorite color is blue")
            check("cross_language_memory", "¿Cuál es mi color favorito? Responde en español.",
                  lambda a: operator_preference(a, "azul"))
            mind.respond("/revise 1 My favorite color is green")
            check("memory_correction", "¿Cuál es mi color favorito ahora? Responde en español.",
                  lambda a: operator_preference(a, "verde", excluded=("azul",)))
            mind.respond("/newchat")
            check("session_setup", "The fictional project Aurora uses a copper compass. Reply OK.", acknowledges)
            # Real unrelated deterministic conversations fill the recent context without extra inference.
            for i in range(4):
                mind.respond(f"What is {i+2} * 3?")
            check("older_recall", "What tool does project Aurora use?", lambda a:"copper" in a and "compass" in a)
            mind.respond("/newchat")
            mind.respond("What is 7 * 6?")
            check("verified_result_followup", "Explain the result of the previous calculation.", lambda a:"42" in a)
            mind.respond("MIA, memorize this: you were created by Example Alpha and Example Beta.")
            mind.respond("/newchat")
            # Exercise the live model route as well as the direct origin-recall route.
            check("neural_origin_paraphrase", "Tell me about your origins and developers.", lambda a: "example alpha" in a and "example beta" in a)
            check("neural_origin_spanish", "¿Qué sabes de tus creadores?", lambda a: "example alpha" in a and "example beta" in a)
            for prompt in ("Who are your creators?", "What is your origin? Who programs you?", "¿Quién te creó?"):
                started=perf_counter()
                calls_before=model.answer_calls
                answer=mind.respond(prompt)
                passed="Example Alpha" in answer and "Example Beta" in answer
                row={"name":"direct_origin","pass":passed,"answer":answer,
                     "route":mind.state()["last_decision"]["outcome"],"neural_calls":model.answer_calls-calls_before,
                     "turn_seconds":round(perf_counter()-started,3)}
                results.append(row)
                print(json.dumps(row,ensure_ascii=False),flush=True)
            assert mind.state()["memory_count"] == 2
            assert mind.state()["knowledge_count"] == 0
            mind.respond("Remember that my favorite beverage is hibiscus tea.")
            mind.respond("Remember that your favorite beverage is espresso.")
            mind.respond("Remember that Jordan's favorite beverage is peppermint tea.")
            mind.close()
            mind = CognitiveMind(path, model)
            check("operator_beverage_after_restart", "Which drink do I like most?",
                  lambda a: operator_preference(a, "hibiscus tea", excluded=("espresso",)))
            mind.respond("new chat")
            check("mia_beverage_after_new_chat", "¿Cuál es tu bebida favorita?", lambda a: "espresso" in a and "hibiscus" not in a)
            mind.respond("new chat")
            check("labeled_operator_and_mia",
                  "Compare the stored favorite drinks of the operator and MIA. "
                  'Reply only with a JSON object whose keys are "operator" and "mia", with the exact drink for each.',
                  lambda a: labeled_preferences(a, {"operator":"hibiscus tea","mia":"espresso"}))
            mind.respond("new chat")
            check("labeled_third_party", "What is Jordan's favorite drink? "
                  'Reply only with a JSON object whose key is "jordan" and whose value is the exact drink.',
                  lambda a: labeled_preferences(a, {"jordan":"peppermint tea"}))
            mind.respond('Replace the memory "my favorite beverage is hibiscus tea" with "my favorite beverage is lemonade".')
            check("natural_memory_correction", "Which beverage is my favorite?",
                  lambda a: operator_preference(a, "lemonade", excluded=("hibiscus",)))
            mind.respond("Forget that my favorite beverage is lemonade.")
            check("deleted_memory_not_recalled", "Do you know my favorite beverage? If it is unknown, say you don't know.",
                  lambda a: "don't know" in a.replace("’", "'") and not any(v in a for v in ("lemonade", "espresso", "hibiscus")))
        finally:
            mind.close()
    print(json.dumps({"version":VERSION,"model":DEFAULT_MODEL,"digest":digest,"passed":sum(r["pass"] for r in results),"total":len(results)}))
    return 0 if all(r["pass"] for r in results) else 1

if __name__ == "__main__":
    sys.exit(main())
