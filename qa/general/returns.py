"""Test a narrow context change in isolation on the four-thread Linux native path."""
import json
import os
from contextlib import closing
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import monotonic
from unittest.mock import patch
from qa.general.bridge import bridge
from qa.general.experiment import BASE, app, cases, pair, records
import mia_foundation_facts as facts

ORIGINAL = facts._resume_question


def recover(q, turns, revisions):
    return ORIGINAL(q, turns, revisions) or bridge(q, turns, revisions)


def questions(path):
    bank = json.loads(path.read_bytes())
    prior = records()
    for series in cases('pilot')[-2:]:
        bank.append(dict(**series[-1], prior=[dict(user=c["question"], mia=prior[c["id"]]["output"])
                                             for c in series[:-1]]))
    return bank


def run(bank, binary, model, folder):
    subprocess.run(["git", "diff", "--quiet", BASE, "--", "mia_*.py", "mia_desktop.pyw"], check=True)
    pair.verify("q3", model)
    data = questions(bank)
    folder.mkdir(parents=True, exist_ok=True)
    with (folder/"results.jsonl").open("x", encoding="utf8") as f, TemporaryDirectory() as work:
        with closing(pair.Comparison(binary, model, "q3")) as server:
            start = monotonic()
            status = server.ensure_ready()
            pair.write(f, phase="startup", application=BASE, status=status, cold_s=monotonic()-start,
                       demo=pair.sha(bank), proposal=pair.sha(Path(__file__).with_name("bridge.py")),
                       binary=pair.sha(binary), weights=pair.PINS["q3"]["sha256"], platform=os.uname(),
                       quota=Path("/sys/fs/cgroup/cpu.max").read_text().strip(), server=server.diagnostics())
            assert status == "ready"
            for i, item in enumerate(data):
                for arm in (["A", "bridge"] if i % 2 == 0 else ["bridge", "A"]):
                    with (closing(pair.DesktopSession(Path(work)/f"{i}-{arm}.db", model=server, review_first=True)) as ui,
                          patch.object(facts, "_resume_question", ORIGINAL if arm=="A" else recover)):
                        ui.mind.session_turns = [dict(**r, status="responded") for r in item["prior"]]
                        ui.mind._language(item["lang"])
                        server.trace = {}
                        r = pair.query(ui,item)
                        pair.write(f, phase="turn", arm=arm, inputs=item, **r, request=server.trace,
                                   kib=pair.sample(server), server=server.diagnostics())
                        print(arm, item["id"], r["elapsed_s"], flush=True)
                        assert r["calls"] == 1 and not r["failure"] and server.owned()
            owned = server.proc
        pair.write(f, phase="shutdown", retired=owned.poll() is not None)
        assert owned.poll() is not None


if __name__ == "__main__":
    run(*map(Path,sys.argv[1:]))
