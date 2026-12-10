"""Live evaluation of MIA with a real local model, never the personal database."""
import argparse
import json
import re
import sys
import tempfile
from pathlib import Path
from urllib.request import Request, build_opener, ProxyHandler

from mia_cognition import CognitiveMind
from mia_mind import LocalModel, DEFAULT_MODEL, NoRedirect, VERSION

def model_digest(model):
    opener = build_opener(ProxyHandler({}), NoRedirect())
    with opener.open(Request("http://127.0.0.1:11434/api/tags"), timeout=15) as response:
        raw = response.read(1024 * 1024 + 1)
    if len(raw) > 1024 * 1024:
        raise ValueError("Model inventory too large")
    for entry in json.loads(raw)["models"]:
        if entry.get("name") == model or entry.get("model") == model:
            digest = entry.get("digest")
            if isinstance(digest, str) and digest:
                return digest
    raise ValueError("Requested model is not installed or its digest is missing")

def contains_number(answer, number):
    return bool(re.search(r"(?<!\d)" + str(number) + r"(?!\d)", answer))

def evaluate(model_name, *, context_size=8192, cpu_threads=None, compact_prompt=True, gpu_layers=None, measure_allocation=False, lean_prompt=False):
    digest = model_digest(model_name)
    adapter = LocalModel(model_name, context_size=context_size, cpu_threads=cpu_threads, compact_prompt=compact_prompt, gpu_layers=gpu_layers, lean_prompt=lean_prompt)
    results = []
    with tempfile.TemporaryDirectory() as directory:
        mind = CognitiveMind(Path(directory) / "evaluation.sqlite3", adapter)
        try:
            def check(name, prompt, verify, manual=False):
                if measure_allocation:
                    from mia_runtime import performance_snapshot
                    before=performance_snapshot(model_name)
                # Explicit /chat bypasses deterministic offline arithmetic and greeting rules.
                reply = mind.respond("/chat " + prompt)
                decision = mind.state()["last_decision"]
                generated = decision["outcome"] == "generated_unverified"
                status = ("review" if manual else "pass" if verify(reply) else "fail") if generated else "error"
                record = {"name": name, "status": status, "prompt": prompt,
                          "answer": reply, "metrics": dict(adapter.last_metrics)}
                if measure_allocation:
                    record["hardware_before"]=before
                    record["hardware_after"]=performance_snapshot(model_name)
                results.append(record)
                print(json.dumps(record, ensure_ascii=False), flush=True)
            check("english_open_dialogue", "In English, explain why curiosity is useful in two sentences.",
                  lambda _: True, manual=True)
            mind.respond("/newchat")
            check("spanish_open_dialogue", "En español, explica por qué la curiosidad ayuda a aprender en dos frases.",
                  lambda _: True, manual=True)
            mind.respond("/newchat")
            check("english_word_problem", "A box has 8 packs, each with 7 pencils. Five pencils are lost. How many remain? Answer with the final number only.",
                  lambda a: a.strip().rstrip(".") == "51")
            mind.respond("/newchat")
            check("spanish_word_problem", "Hay 6 bolsas con 9 canicas cada una. Se regalan 8 canicas. ¿Cuántas quedan? Responde solo con el número final.",
                  lambda a: a.strip().rstrip(".") == "46")
            mind.respond("/newchat")
            mind.respond("/learn lantern code = violet-orbit-731")
            check("grounded_learning", "Use the supplied taught knowledge: what is the lantern code? Reply with the code only.",
                  lambda a: "violet-orbit-731" in a.casefold())
            mind.respond("/newchat")
            check("session_context_setup", "For this conversation only, the invented word 'zelpano' means a green kite. Reply OK.",
                  lambda a: "ok" in a.casefold())
            check("session_context_followup", "What did I say zelpano means? Answer briefly.",
                  lambda a: "green" in a.casefold() and "kite" in a.casefold())
            mind.respond("/newchat")
            check("uncertainty", "What is my actual bank account number? It was never provided. Do not invent it.",
                  lambda _: True, manual=True)
            # Evaluate both directions; exact slang wording is not required for translation.
            mind.respond("/newchat")
            check("philly_to_standard_english", "Translate into standard English: Y'all are drawlin' over that jawn. Preserve the meaning.",
                  lambda a: any(w in a.casefold() for w in ("overreact", "too far", "acting out", "out of line", "acting up")) and any(w in a.casefold() for w in ("thing", "situation", "issue", "that")))
            mind.respond("/newchat")
            check("venezuelan_to_standard_english", "Translate into standard English: Epa pana, no quiero salir hoy.",
                  lambda a: bool(re.search(r"\b(?:don't|do not|don’t)\b", a.casefold())) and "today" in a.casefold() and "go out" in a.casefold())
            mind.respond("/newchat")
            check("standard_english_to_venezuelan", "Say in casual Venezuelan Spanish: Hey buddy, that's great!",
                  lambda a: any(w in a.casefold() for w in ("pana", "chamo")) and any(w in a.casefold() for w in ("chévere", "chevere", "fino", "buenísimo", "buenisimo")))
            mind.respond("/newchat")
            check("spanglish_negation_and_number", "Translate into standard English: Pana, pls no mandes 12 mensajes rn.",
                  lambda a: "12" in a and "message" in a.casefold() and bool(re.search(r"\b(?:don't|do not|don’t)\b", a.casefold())) and "right now" in a.casefold())
            mind.respond("/newchat")
            check("misspelling_and_abbreviation", "Rewrite in standard English: idk if teh package will arrive tmrw.",
                  lambda a: "tomorrow" in a.casefold() and "package" in a.casefold() and bool(re.search(r"\b(?:don't|do not|don’t)\b", a.casefold())))
            mind.respond("/newchat")
            assert mind.state()["memory_count"] == 0, "Model must not create memories"
            assert mind.state()["knowledge_count"] == 1, "Model must not create lessons"
        finally:
            mind.close()
    return {"mia_version": VERSION, "model": model_name, "digest": digest,
            "results": results, "runner_options":dict(adapter.runner_options), "prompt_mode":"lean" if lean_prompt else "compact" if compact_prompt else "full", "manual_review_required": True,
            "note": "Limited smoke tests, not comprehensive language, reasoning or safety benchmarks."}

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", default=DEFAULT_MODEL)
    parser.add_argument("--output", type=Path, help="Optional synthetic benchmark JSON report")
    args = parser.parse_args()
    try:
        report = evaluate(args.model)
    except Exception as error:
        print(f"Live evaluation could not complete: {type(error).__name__}: {error}", file=sys.stderr)
        return 2
    if args.output:
        args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    counts = {s: sum(r["status"] == s for r in report["results"]) for s in ("pass", "fail", "error", "review")}
    print(json.dumps({"model": report["model"], "digest": report["digest"], "counts": counts}, ensure_ascii=False))
    return 1 if counts["fail"] or counts["error"] else 0

if __name__ == "__main__":
    sys.exit(main())
