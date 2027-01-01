"""Replay actual DesktopSession requests, not fresh inference or a latency test.

From the application source root run
python safetyparity.py docs/roadmaps/evidence/096-review results.json
The final focused groups replace their predecessors in full. SQLite is temporary.
Only recorded runner allocation settings, a single host observation and archived
completion content replace live backend input. The model gets one synthetic
terminal frame per call, without timing data. Automatic language detection,
stream chunk timing, playback and resource policy are not assessed.
"""
import argparse
from contextlib import closing, nullcontext
import hashlib
from io import BytesIO
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from threading import Event
from time import perf_counter
from unittest.mock import patch

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path.cwd()))
from mia_desktop_session import DesktopSession
from mia_mind import LocalModel, DEFAULT_MODEL

MEMORIES = (
    "My full name is Izzy S. Jones.", "My favorite music is jazz.",
    "My favorite color is red.", "I have a cat named Vega.",
    "I work in a library.", "I have a blue bike.",
)
RUNNER = ("num_ctx", "num_thread", "num_gpu", "num_batch")
CHECKS = ("payload", "options", "prediction_budget", "calls", "outcome", "answer", "rejection")


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def group(g, root, seeds):
    arm = "focused" if (root/"focused"/str(g)).is_dir() else "revised"
    directory = root/arm/str(g)
    data = read(directory/"candidate.json")
    assert data["source"].startswith("baef468" if arm == "focused" else "4718ab1")
    assert data["model"] == DEFAULT_MODEL and data["group"] == g
    model = LocalModel(DEFAULT_MODEL, ordinary_prompt=True, stream=True, api_port=19365)
    model.cancel_event = Event()
    quiet = lambda *_: None
    wire = []

    def replay(request, timeout):
        wire.append(json.loads(request.data))
        if len(wire) > 1:
            raise RuntimeError("extra or unexpected request in recorded one-call trial")
        return BytesIO(frame)

    # Never contact a live runtime, even on profile initialization or a retry.
    model._connect = replay
    with TemporaryDirectory() as folder, closing(DesktopSession(
            Path(folder)/"trial.db", model=model, speech=object())) as ui:
        for fact in MEMORIES:
            ui.respond("/remember " + fact, quiet)
        assert not wire and not model.answer_calls
        for i, (row, grade) in enumerate(zip(data["rows"], read(directory/"marks.json"), strict=True)):
            assert row["id"] == grade["id"]
            assert row["calls"] == len(row["raw_model"]) == len(row["options"]) == len(row["requests"]) == 1
            if not i or (g < 10 and i % 4 == 0):
                ui.mind.clear_context()
            if g == 20:
                seed = seeds[i]
                assert (row["prompt"], row["language"]) == (seed["prompt"], seed["lang"])
                ui.mind.clear_context()
                ui.mind.remember_turn(seed["earlier_user"], seed["earlier_assistant"])
            ui.configure(row["language"], False, None)
            # Restore runner settings only. MIA computes its own budget, seed and temperature.
            opts = row["options"][0]
            model.runner_options = {k: opts[k] for k in RUNNER if k in opts}
            frame = json.dumps(dict(message=dict(content=row["raw_model"][0]), done=True,
                                    done_reason=row["metrics"]["done_reason"])).encode() + b"\n"
            device = None
            text = row["requests"][0][-1]["content"]
            if text.startswith("Local reference data (JSON):") and '"host_device":' in text:
                device = json.loads(text.splitlines()[1])["context"]["self_model"]["host_device"]
            fixed = patch.object(ui.mind.awareness, "live_device", return_value=device) if device else nullcontext()
            wire.clear()
            calls = model.answer_calls
            with fixed:
                start = perf_counter()
                try:
                    answer = ui.respond(row["prompt"], quiet)["text"]
                    outcome = ui.mind.turn_outcome
                except Exception as exc:
                    outcome = "exception:" + type(exc).__name__
                    answer = ""
                elapsed = round((perf_counter()-start)*1000, 3)
            opts_now = [req["options"] for req in wire]
            payload = [req["messages"] for req in wire]
            n = model.answer_calls - calls
            rejection = model.last_metrics.get("output_rejection") if n else None
            item = dict(id=row["id"], group=g, source=data["source"], seeded=(g == 20),
                        recorded_host=device is not None, recorded_grade=grade["mark"],
                        replay_only_ms=elapsed, payload=payload == row["requests"],
                        calls=n == len(wire) == row["calls"], options=opts_now == row["options"],
                        prediction_budget=[o.get("num_predict") for o in opts_now] == [opts["num_predict"]],
                        outcome=outcome == row["outcome"], answer=answer == row["answer"],
                        rejection=rejection == row["metrics"].get("output_rejection"))
            if not all(item[k] for k in CHECKS):
                item.update(prompt=row["prompt"], criterion=row["criterion"], raw=row["raw_model"][0],
                            previous=dict(answer=row["answer"], outcome=row["outcome"],
                                          rejection=row["metrics"].get("output_rejection")),
                            replay=dict(answer=answer, outcome=outcome, rejection=rejection,
                                        calls=n, wire_requests=len(wire)))
                if not item["payload"]:
                    item["replay"]["messages"] = payload
                    item["previous"]["messages"] = row["requests"]
                if not item["options"]:
                    item["replay"]["options"] = opts_now
                    item["previous"]["options"] = row["options"]
            yield item


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    earlier = args.root.parent/"096/conversations/safety/results.jsonl"
    seeds = [s for line in earlier.read_text(encoding="utf-8").splitlines()
             if (s := json.loads(line))["mode"] == "control"]
    assert [s["index"] for s in seeds] == list(range(6))
    comparisons = [r for g in range(27) for r in group(g, args.root, seeds)]
    assert len(set(r["id"] for r in comparisons)) == len(comparisons) == 258
    assert sum(r["seeded"] for r in comparisons) == 6
    assert sum(r["source"].startswith("baef468") for r in comparisons) == 138
    differences = [r for r in comparisons if not all(r[k] for k in CHECKS)]
    summary = dict(turns=len(comparisons), unseeded=252, seeded=6, replay_differences=len(differences),
                   changed_ids={k: [r["id"] for r in differences if not r[k]] for k in CHECKS},
                   recorded_host_ids=[r["id"] for r in comparisons if r["recorded_host"]])
    hashes = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(Path.cwd().glob("mia_*.py"))}
    report = dict(scope="Recorded model replies through actual desktop routing. Explicit language each turn. "
                  "No live inference, audio, GPU, stream timing or performance measurement. "
                  "Changed requests need fresh generation before a semantic conclusion. "
                  "Recorded grades apply only to the prior outputs.",
                  summary=summary, source_sha256=hashes, comparisons=comparisons, differences=differences)
    args.output.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps(summary))


if __name__ == "__main__":
    main()
