"""Disposable Windows comparison. No changes to the installed application."""
from contextlib import contextmanager
from hashlib import sha256
import json
from pathlib import Path
import sys
from unittest.mock import patch
from zipfile import ZipFile

import mia_foundation as app
from qa.overnight import experiment as old
from qa.experience import pair

BASE = "5e81243bf9a697a7c3e0e8f2573789fb031f4c99"
ARMS = {
    "pilot": ("A", "direct", "labels", "example"),
    "contrast": ("A", "annotated", "check"),
    "arithmetic": ("A", "equation"),
    "compact": ("A", "short"),
    "notice": ("A", "scope"),
    "recovery": ("A", "candidate"),
    "unseen": ("A", "candidate"),
    "near": ("A", "candidate"),
    "long": ("A", "candidate"),
    "checks": ("A", "candidate"),
}
SOURCE = Path("docs/roadmaps/evidence/096-overnight")
ORIGINAL = app.messages
QUERY = pair.query


def cases(panel):
    if panel == "compact":
        from qa.general.arithmetic import more
        return cases("arithmetic") + list(more())
    if panel == "notice":
        return ([old.cases("transfer")[i] for i in (4,5,7,3)] + old.cases("stress")[:2] +
                [old.cases("target")[i] for i in (4,10,5,6,7,11)])
    if panel == "arithmetic":
        from qa.general.arithmetic import series
        return [cases("pilot")[i] for i in (10, 11, 2, 14)] + list(series())
    if panel == "contrast":
        from qa.general.contrast import bank
        return bank()
    if panel == "pilot":
        return (old.cases("transfer") + [old.cases("target")[i] for i in (0, 2, 8, 9)]
                + old.cases("stress"))
    if panel == "checks":
        from qa.general.checks import changes
        return cases("recovery")[:12] + list(changes()) + cases("recovery")[-4:]
    if panel == "recovery":
        from qa.general.returns import questions
        fixed = questions(Path(__file__).with_name("returns.json"))
        return ([[c] for c in fixed] + cases("contrast") +
                [cases("pilot")[i] for i in (4, 5, 12, 13)])
    if panel in ("unseen", "near", "long"):
        path = Path(__file__).with_name(panel + ".json")
        data = path.read_bytes().replace(b"\r\n", b"\n")
        assert sha256(data).hexdigest() == path.with_suffix(".sha256").read_text().split()[0]
        return json.loads(data)
    raise ValueError(panel)


def records():
    result = {}
    for name in ("transfer", "target", "stress"):
        with ZipFile(SOURCE / (name + ".zip")) as archive:
            for path in archive.namelist():
                if not path.endswith("/candidate.jsonl"):
                    continue
                head, _, *rows, last = map(json.loads, archive.read(path).splitlines())
                source = "5c396092dcdf7955ab6771fd2e6245fbbd88be9d" if name == "stress" else BASE
                assert head["application"] == source and last["retired"]
                for row in rows:
                    assert row["id"] not in result and row["calls"] == 1 and not row["failure"]
                    result[row["id"]] = row
    return result


def changed(messages, arm, es):
    if arm == "direct":
        # Preserve language, retrieved evidence and any safety guidance.
        system = messages[0]["content"]
        assert system.startswith(app.PREFIX)
        return [dict(role="system", content=system[len(app.PREFIX):].strip()), *messages[1:]]
    if len(messages) <= 2:
        return messages
    if arm == "check":
        cue = ("Haz lo pedido ahora. Comprueba cada dato por separado. "
               "Cambia solo lo que se actualizó y respeta las restricciones."
               if es else
               "Do the task now. Check each item separately. "
               "Change only what was updated and preserve restrictions.")
        return [*messages[:-1], dict(role="user", content=messages[-1]["content"] + "\n" + cue)]
    if arm == "short":
        from qa.general.arithmetic import short
        return short(messages, es)
    if arm == "equation":
        from qa.general.arithmetic import calculation_prompt
        return calculation_prompt(messages, es)
    if arm == "scope":
        cue = ("Da la respuesta o redacta el texto directamente. Para cada persona o cosa, "
               "indica qué sigue vigente y qué falta. No prometas cambios."
               if es else
               "Answer or draft directly. For each person or item, state what still applies "
               "and what is pending. Promise no changes.")
        return [*messages[:-1],dict(role="user",content=messages[-1]["content"]+"\n"+cue)]
    if arm == "labels":
        # Label sources in a compact quoted transcript. Keep ALL prior words,
        # including assistant mistakes and creative material needed for callbacks.
        rows = [[m["role"], m["content"]] for m in messages[1:-1]]
        data = json.dumps(rows, ensure_ascii=False, separators=(",", ":"))
        return [messages[0], dict(role="user", content="Transcript (assistant unverified)\n" + data),
                messages[-1]]
    if arm == "example":
        # A single contrast, unrelated to the tests. Same slots in both languages.
        note = ("Ejemplo de precisión: si Ana guarda mi violín y cambia de sala, "
                "ella lo tiene, sigue siendo mío y eso no da permiso para tocarlo."
                if es else
                "Precision example: if Ana keeps my violin and changes rooms, "
                "she holds it, I still own it and that gives no permission to play it.")
        return [dict(role="system", content=messages[0]["content"] + "\n" + note), *messages[1:]]
    raise ValueError(arm)


@contextmanager
def trial(arm):
    if arm in ("A", "candidate"):
        yield
        return

    def format_turn(q, ctx):
        messages, risk = ORIGINAL(q, ctx)
        return changed(messages, arm, ctx["language"] == "es"), risk

    with patch.object(app, "messages", format_turn):
        yield


def fixed_query(bank):
    # Match the history across interventions even if a previous answer changes.
    # Only for the diagnostic panel. Subsequent panels evolve independently.
    frozen = records()
    before = {}
    for block in bank:
        previous = []
        for case in block:
            key = case["id"]
            before[key] = previous.copy()
            row = frozen[key]
            assert row["turn"] != "output_rejected"
            previous.append(dict(user=case["question"], mia=row["output"], status="responded"))

    def query(ui, case):
        ui.mind.session_turns = before[case["id"]].copy()
        result = QUERY(ui, case)
        result["fixed_history"] = before[case["id"]]
        result["original_messages"] = frozen[case["id"]]["request"]["messages"]
        return result
    return query


def seeded_query(ui, case):
    if "prior" in case:
        ui.mind.session_turns = [dict(**r, status="responded") for r in case["prior"]]
        ui.mind._language(case["lang"])
    return QUERY(ui, case)


if __name__ == "__main__":
    arm, panel, blocks, *paths = sys.argv[1:]
    assert arm in ARMS[panel]
    replay = fixed_query(cases(panel)) if panel == "pilot" else QUERY
    if panel in ("recovery", "checks"):
        replay = seeded_query
    with (patch.object(pair, "FROZEN", BASE), patch.object(pair, "variant", trial),
          patch.object(pair, "cases", cases), patch.object(pair, "query", replay)):
        pair.run(arm, panel, list(map(int, blocks.split(","))), *(Path(p).resolve() for p in paths))
