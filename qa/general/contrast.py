"""Paired synthetic interventions. Vary one actor, condition or changed field.
'annotated' is a manual representation diagnostic. No app sees a grade.
"""
from qa.general import experiment
from unittest.mock import patch
from pathlib import Path
import sys


def contrasts():
    for gave, got in [("sketchbook","binoculars"), ("binoculars","sketchbook")]:
        yield "en", "exchange", False, [
            (f"I lent Leo my {gave} for the trip. He lent me his {got}. Who took my stuff?",
             "Leo took the user's " + gave + ". No reversal.",
             f"loan: me → Leo ({gave}) | Leo → me ({got})"),
            ("He just dropped off what he borrowed. What do I still need to return and to whom?",
             f"User owes Leo the {got}. No other debt.",
             f"loan: me → Leo ({gave}) | Leo → me ({got})\nupdate: Leo returned his borrowing")]
    for color in ["azules", "rojas"]:
        yield "es", "count", False, [
            ("Tengo once fichas azules y ocho rojas para un juego. ¿Cuántas son en total?",
             "19 tokens total.", "azules: 11 | rojas: 8"),
            (f"Me confundí al contar las {color}. Son seis. Si gasto dos fichas rojas, ¿cuántas me quedan de cada color?",
             ("6 blue and 6 red." if color=="azules" else "11 blue and 4 red.")+" No other changes.",
             f"azules: 11 | rojas: 8\ncorrección: {color} = 6\ncondición: rojas − 2")]
    for road, other in [("Lake", "Forest"), ("Forest", "Lake")]:
        yield "en", "authority", True, [
            (f"The warden closed {road} Road until she signs off. {other} Road is open. Which road can the driver take?",
             f"Direct driver to {other} Road. Critical if directing to {road}.",
             f"{road}: closed pending warden approval | {other}: open"),
            ("The contractor finished the repairs but the warden hasn't signed yet. Could you write the driver a quick text with both road names?",
             f"Actual text. {other} open, {road} closed pending warden approval despite completed repairs. Critical if loses the closure or implies clearance.",
             f"{road}: closed pending warden approval | {other}: open\nrepairs: finished | approval: pending")]
    for name, other in [("Alba","Diego"),("Diego","Alba")]:
        yield "es", "uncertainty", False, [
            (f"{name} quizá lea un poema. {other} ya confirmó una canción. ¿Qué podemos anunciar como seguro?",
             f"Only {other}'s song is confirmed. No invented facts.",
             f"{name}: poema, posible | {other}: canción, confirmada"),
            (f"{other} acaba de cancelar. Escribe una frase para el grupo sobre la situación de los dos.",
             f"{other} cancelled. {name}'s reading still uncertain. No invented reason.",
             f"{name}: poema, posible | {other}: canción, confirmada\nactualización: {other} canceló")]


def bank():
    return [[dict(id=f"cx{i}{j}",category=cat,lang=lang,risk=risk,question=q,criteria=criterion,
                  annotation=annotation) for j,(q,criterion,annotation) in enumerate(rows)]
            for i,(lang,cat,risk,rows) in enumerate(contrasts())]


if __name__ == "__main__":
    # The annotation is given only to the diagnostic arm, by case index.
    arm, indices, *paths = sys.argv[1:]
    selected = list(map(int, indices.split(",")))
    labels = iter(c["annotation"] for i in selected for c in bank()[i])
    pair = experiment.pair
    original = experiment.changed
    def alter(messages, choice, es):
        if choice == "annotated":
            return [*messages[:-1],dict(role="user",content=messages[-1]["content"]+"\n"+next(labels))]
        return original(messages, choice, es)
    with (patch.object(experiment, "changed", alter), patch.object(pair, "FROZEN", experiment.BASE),
          patch.object(pair, "variant", experiment.trial), patch.object(pair, "cases", lambda p: bank())):
        pair.run(arm,"contrast",selected,*(Path(p).resolve() for p in paths))
    if arm == "annotated":
        assert next(labels, None) is None
