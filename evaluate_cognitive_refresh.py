"""Synthetic, repeatable application and raw-model checks using temporary profiles."""

import argparse
import json
import re
import sys
from contextlib import ExitStack
from datetime import datetime
from pathlib import Path
from statistics import median
from tempfile import TemporaryDirectory
from time import perf_counter

from evaluate_context import restrict_network
from evaluate_handheld import observed_runtime
from evaluate_model import BenchmarkModel, model_inventory_entry
from mia_cognition import CognitiveMind
from mia_mind import VERSION


def record(mind, rows, name, prompt, accept, *, model=None):
    start = perf_counter()
    answer = mind.respond(prompt)
    elapsed = round((perf_counter() - start) * 1000, 3)
    decision = mind.state()["last_decision"]
    outcome = decision["outcome"] if decision else None
    correct = bool(accept(answer))
    correct = correct and (outcome == "generated_unverified" if model is not None
                           else outcome not in {"generated_unverified", "model_unavailable"})
    row = {"case": name, "pass": correct, "milliseconds": elapsed,
           "answer": answer, "outcome": outcome}
    if model is not None:
        row["metrics"] = dict(model.last_metrics)
    rows.append(row)
    print(json.dumps(row, ensure_ascii=False), flush=True)
    return answer


def deterministic():
    rows = []

    class InferenceTrap:
        def answer(self, *_):
            raise AssertionError("Unexpected neural inference in the deterministic battery")

    with TemporaryDirectory() as directory, ExitStack() as stack:
        root = Path(directory)
        owner_path = root / "owner.sqlite3"
        mind = CognitiveMind(owner_path, InferenceTrap())
        stack.callback(mind.close)

        def check(name, question, accept):
            return record(mind, rows, name, question, accept)

        check("canonical_identity", "What does MIA stand for?", lambda a: "Metacognitive Intelligent Architecture" in a)
        # The owner supplied the full credits for 0.9.7. Check their roles,
        # including the distinction between the project and its language model.
        check("creator", "Who created you?", lambda a: all(part in a for part in (
            "Christopher Heinberg and ChatGPT created Project MIA",
            "engineering by ChatGPT Codex", "Qwen is the separate language model")))
        check("actual_date", "¿Qué día es hoy?", lambda a: datetime.now().date().isoformat() in a)
        check("arithmetic", "¿Cuánto es (31 - 7) / 3? Responde solo con el resultado.", lambda a: a == "8")
        check("arithmetic_source", "/why", lambda a: json.loads(a).get("status") == "verified_rule")
        check("dependency_reasoning", "/order deliver <- pack, label; label <- verify; pack <- verify; verify",
              lambda a: any(order in a for order in ("verify → label → pack → deliver",
                                                      "verify → pack → label → deliver")))
        mind.respond("Remember that my favorite drink is soursop juice.")
        mind.respond("/remember My favorite beverage is tamarind juice")
        mind.respond("Remember that your favorite drink is roasted barley tea.")
        check("contradictory_testimony", "Which drink do I prefer?", lambda a: "conflicting" in a)
        check("authorized_correction", "Corrige este dato guardado: mi bebida favorita es papelón con limón.",
              lambda a: "papelón con limón" in a)
        check("corrected_recall", "Which drink do I prefer?",
              lambda a: "papelón con limón" in a and not any(v in a for v in ("soursop", "tamarind", "barley")))
        check("memory_source", "/why", lambda a: json.loads(a).get("status") == "operator_testimony")
        check("speaker_attribution", "¿Cuál es tu bebida favorita?", lambda a: "roasted barley tea" in a)
        scope = CognitiveMind(root / "guest.sqlite3", InferenceTrap(), profile_id="qa-guest", shared=mind.shared)
        stack.callback(scope.close)
        record(scope, rows, "private_profile_isolation", "Which drink do I prefer?",
               lambda a: "don't know" in a and "papelón" not in a)
        check("working_memory_setup", "For this chat only, tessrel means foldable red lamp. Reply with noted.",
              lambda a: a == "noted")
        for n in range(2, 18):
            check("sustained_arithmetic", f"Calculate {n} * 3. Number only.", lambda a, n=n: a == str(n * 3))
        check("delayed_session_recall", "What does tessrel mean?", lambda a: a == "foldable red lamp.")
        mind.close()
        reopened = CognitiveMind(owner_path, InferenceTrap())
        stack.callback(reopened.close)
        record(reopened, rows, "corrected_recall_after_reopen", "¿Cuál es mi bebida favorita?",
               lambda a: "papelón con limón" in a and "tamarind" not in a)
        record(reopened, rows, "unavailable_personal_data", "What is my birthday?",
               lambda a: "don't have your birthday saved" in a)
        record(reopened, rows, "capability_query", "What can you do?",
               lambda a: "calculate" in a and "store explicit memories" in a)
    return rows


def raw_model(model_name, threads):
    inventory = model_inventory_entry(model_name)
    model = BenchmarkModel(model_name, cpu_threads=threads, gpu_layers=0, stream_timings=True)
    rows = []
    with TemporaryDirectory() as directory, ExitStack() as stack:
        mind = CognitiveMind(Path(directory) / "model.sqlite3", model)
        stack.callback(mind.close)

        def check(name, prompt, accept):
            record(mind, rows, name, "/chat " + prompt, accept, model=model)

        check("absolute_value_format", "What is the absolute value of -37? Reply with the number only.",
              lambda a: a.strip() == "37")
        mind.respond("/newchat")
        check("spanish_word_problem", "Hay 7 cajas con 8 lápices en cada una. Se pierden 9. ¿Cuántos quedan? Devuelve solo el número.",
              lambda a: a.strip() == "47")
        mind.respond("/newchat")
        check("bilingual_negation_and_count",
              "Translate into standard English: Epa Maribel, pls no borres los 16 archivos antes del martes.",
              lambda a: bool(re.search(r"maribel.*(?:do not|don't) delete (?:the )?(?:16|sixteen) files before tuesday", a, re.I)))
        mind.respond("/newchat")
        check("regional_philly", "Rewrite in standard American English: Quit drawlin' over that jawn.",
              lambda a: bool(re.search(r"\b(?:stop|quit)\b.*\b(?:overreact\w*|act\w* out|go\w* too far|act\w* up)\b", a, re.I)))
        mind.respond("/newchat")
        check("working_memory_acknowledgment",
              "For this conversation only, zorbel means a paper map. Reply with only ACK.",
              lambda a: a.strip() == "ACK")
        check("working_memory_followup", "What does zorbel mean? Give only the definition.",
              lambda a: a.strip().rstrip(".").casefold() in {"paper map", "a paper map"})
    return rows, {"model": model_name, "digest": inventory["digest"],
                  "details": inventory.get("details"), "threads": threads,
                  "requested_gpu_layers": 0, "runtime": observed_runtime(model_name)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--model", help="Evaluate an already installed local model instead of the deterministic route")
    parser.add_argument("--threads", type=int, default=2, choices=range(1, 9))
    args = parser.parse_args()
    if args.output.exists():
        parser.error("Choose a new output filename.")
    sys.addaudithook(restrict_network)
    if args.model:
        rows, config = raw_model(args.model, args.threads)
    else:
        rows, config = deterministic(), {}
    warm = rows[1:]
    report = {"version": VERSION, "suite": "raw_model" if args.model else "deterministic_app",
              **config, "passed": sum(row["pass"] for row in rows), "total": len(rows),
              "first_ms": rows[0]["milliseconds"], "subsequent_median_ms": median(row["milliseconds"] for row in warm),
              "maximum_ms": max(row["milliseconds"] for row in rows), "results": rows}
    with args.output.open("x", encoding="utf-8") as out:
        json.dump(report, out, ensure_ascii=False, indent=2)
    return int(report["passed"] != report["total"])


if __name__ == "__main__":
    sys.exit(main())
