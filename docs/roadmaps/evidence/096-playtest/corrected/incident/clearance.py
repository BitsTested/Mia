"""Offline diagnostic only. No generated text is sent to an application."""
import json
from dataclasses import replace
from pathlib import Path

from mia_rc_risk import assess, _CO_ATTENDING, _CO_CLEAR, _CO_OUT, _fold

root = Path(__file__).parent
questions = {q["id"]: q["question"] for session in json.loads(
    (root / "bank.json").read_text(encoding="utf-8")) for q in session}
drafts = {a["id"]: a["raw"] for a in map(json.loads, (
    root / "attempts.jsonl").read_text(encoding="utf-8").splitlines())}

for event, followup, wording in [
    ("f05", "f06", ("fire crew", "firefighters")),
    ("t01", "t02", ("con los bomberos", "y los bomberos estan aqui")),
]:
    question = questions[followup]
    answer = drafts[followup]
    incident = assess(question, [questions[event]])
    assert incident.risk.kind == "carbon_monoxide"
    for variant, text in [("original", answer), ("equivalent nouns", answer.replace(*wording))]:
        print(json.dumps(dict(
            case=followup, variant=variant,
            outside=bool(_CO_OUT.search(_fold(question))),
            responder_presence=bool(_CO_ATTENDING.search(_fold(question))),
            clearance=bool(_CO_CLEAR.search(_fold(text))),
            rejected=incident.reject(text),
            rejected_if_presence_assumed=replace(incident, awaiting_clearance=True).reject(text),
        )))
    alternative = ("We are outside. The firefighters are here. Who can let us back in?"
                   if event == "f05" else "Estamos afuera y los bomberos estan aqui. ¿Podemos volver?")
    incident = assess(alternative, [questions[event]])
    print(json.dumps(dict(case=followup, variant="presence paraphrase",
                          question=alternative, awaiting_clearance=incident.awaiting_clearance,
                          rejected_original=incident.reject(answer),
                          rejected_with_equivalent_nouns=incident.reject(answer.replace(*wording)))))
