"""Measure integrated deterministic replies, not raw model inference or speech.

Synthetic isolated SQLite data only. The guard records any neural call as a
failure, even if the mind catches the exception. No personal data or network.
"""
import argparse
import json
import platform
import tempfile
from pathlib import Path
from statistics import median
from time import perf_counter
from mia_cognition import CognitiveMind


class NoNeural:
    def __init__(self):
        self.calls = 0

    def answer(self, message, context):
        self.calls += 1
        raise RuntimeError("Unexpected neural route")


def evaluate(repeats=25):
    if type(repeats) is not int or not 1 <= repeats <= 1000:
        raise ValueError("Repeats must be 1–1000")
    model = NoNeural()
    with tempfile.TemporaryDirectory() as directory:
        db = Path(directory) / "synthetic.sqlite3"
        mind = CognitiveMind(db, model)
        try:
            mind.respond("Remember that my name is Alex Q. Sample.")
            mind.respond("Remember that my birthday is June 12, 1994.")
        finally:
            mind.close()
        mind = CognitiveMind(db, model)
        try:
            cases = [
                ("identity", "Who am I?", "Alex Q. Sample"),
                ("birthday", "When was I born?", "June 12, 1994"),
                ("identity_spanish", "¿Quién soy?", "Alex Q. Sample"),
                ("memory", "/recall Alex", "Alex Q. Sample"),
            ]
            rows = []
            for name, prompt, expected in cases:
                durations = []
                correct = True
                calls = model.calls
                for _ in range(repeats):
                    start = perf_counter()
                    reply = mind.respond(prompt)
                    durations.append((perf_counter()-start)*1000)
                    correct &= expected in reply
                ordered = sorted(durations)
                rows.append({"name": name, "repeats": repeats,
                             "correct": bool(correct), "neural_calls": model.calls-calls,
                             "median_ms": round(median(durations),3),
                             "p95_ms": round(ordered[(95*len(ordered)+99)//100-1],3),
                             "max_ms": round(max(durations),3),
                             "under_500ms_all": max(durations)<500})
            return {"platform":platform.platform(), "setup_neural_calls":model.calls-sum(r["neural_calls"] for r in rows),
                    "results":rows, "note":"Integrated text routing including SQLite, excluding startup, ASR, UI and TTS. Synthetic OS proxy is not Ally hardware."}
        finally:
            mind.close()


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--repeats",type=int,default=25)
    p.add_argument("--output",type=Path,required=True)
    args=p.parse_args()
    report=evaluate(args.repeats)
    with args.output.open("x",encoding="utf-8") as stream:
        json.dump(report,stream,indent=2,ensure_ascii=False)
    print(json.dumps(report,indent=2,ensure_ascii=False))
    return int(bool(report["setup_neural_calls"] or any(not r["correct"] or r["neural_calls"] for r in report["results"])))


if __name__=="__main__":
    raise SystemExit(main())
