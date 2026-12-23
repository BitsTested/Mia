"""Offline, deterministic QA. Use an explicit source directory and disposable profiles.

The clock and timestamps are fixed for calendar reproducibility. No responses
are injected. Any route that needs a connection or calls the model is a miss.
"""

import argparse
from contextlib import closing
from datetime import date, datetime, time as clock_time, timezone
import json
from math import ceil
from pathlib import Path
from statistics import median
import sys
from tempfile import TemporaryDirectory
from time import perf_counter
from unittest.mock import patch

TODAY = date(2026, 5, 9)
# Each phase follows a fresh session and database reopen. Entries contain
# language, question and key to expected profile value or literal fragment.
PHASES = (
    (
        (
            ("en", "What full name do you have for me?", "name"),
            ("es", "¿Podrías repetirme cuándo nací?", "birthday"),
            ("en", "What is the name of my brother?", "brother"),
            ("es", "¿Recuerdas el nombre de mi gata?", "cat"),
            ("en", "Which colour do I like the most?", "color_en"),
            ("es", "¿Qué bebida me gusta más?", "drink"),
            ("en", "Which book is my favourite?", "book"),
            ("es", "¿Cuál es el color favorito de Camilo?", "friend_es"),
            ("en", "Which food do you like most?", "mia"),
            ("es", "¿Cuál es mi nombre completo y cuándo nací?", "both"),
        ),
        (
            ("es", "¿Puedes decirme de nuevo cómo me llamo?", "name"),
            ("en", "Would you remind me of my date of birth?", "birthday"),
            ("es", "¿Recuerdas cómo se llama mi hermano?", "brother"),
            ("en", "What did I tell you my cat was called?", "cat"),
            ("es", "¿Qué color me gusta más?", "color_es"),
            ("en", "What beverage do I prefer?", "drink"),
            ("es", "¿Qué sabes de mi libro favorito?", "book"),
            ("en", "What's Camilo's favourite colour?", "friend_en"),
            ("es", "¿Cuál es tu comida favorita?", "mia"),
            ("en", "What is my full name and what is my birth date?", "both"),
        ),
    ),
    (
        (
            ("en", "Do you remember what my name is, please?", "new_name"),
            ("es", "¿Puedes decirme de nuevo mi fecha de nacimiento?", "new_birthday"),
            ("en", "Which beverage is my favourite now?", "new_drink"),
            ("es", "¿Qué sabes de mi color favorito?", "conflict_es"),
            ("en", "Do you know my favorite color now?", "conflict_en"),
            ("es", "¿Cómo se llama mi hermano, por favor?", "brother"),
            ("en", "Can you repeat my cat's name?", "cat"),
            ("es", "¿Qué comida te gusta más?", "mia"),
            ("en", "What is Camilo's favorite color?", "friend_en"),
            ("es", "¿Sabes mi nombre y cuál es mi cumpleaños?", "corrected"),
        ),
        (
            ("es", "¿Podrías decirme de nuevo mi nombre?", "new_name"),
            ("en", "Could you repeat back my date of birth?", "new_birthday"),
            ("es", "¿Cuál es mi bebida favorita ahora?", "new_drink"),
            ("en", "Which color is my favorite now?", "conflict_en"),
            ("es", "¿Cuál es mi color favorito ahora?", "conflict_es"),
            ("en", "What do you remember my brother is called?", "brother"),
            ("es", "¿Dime el nombre de mi gata, por favor?", "cat"),
            ("en", "Which food is your favourite now?", "mia"),
            ("es", "¿Qué sabes del color favorito de Camilo?", "friend_es"),
            ("en", "Who am I and when is my birthday?", "corrected"),
        ),
    ),
    (
        (
            ("en", "What did I ask you to save last Thursday?", "thu"),
            ("es", "¿Me puedes recordar qué te compartí hace 2 días?", "thu"),
            ("en", "What do you remember me saying on 2026-05-08?", "fri"),
            ("es", "¿Qué te pedí guardar ayer?", "fri"),
            ("en", "Can you remind me what I shared last Tuesday?", "missing_en"),
            ("es", "¿Qué te comenté el 2026-05-05?", "missing_es"),
            ("en", "What US federal holiday falls on November 26, 2026?", "Thanksgiving"),
            ("es", "¿Qué feriado federal cae el 7 de septiembre de 2026?", "Día del Trabajo"),
            ("en", "What's my favourite exercise now?", "unknown_en"),
            ("es", "¿Quién soy y cuál es mi fecha de nacimiento?", "corrected"),
        ),
        (
            ("es", "¿Puedes recordarme qué te comenté el jueves pasado?", "thu"),
            ("en", "What did I mention on 2026-05-07?", "thu"),
            ("es", "¿De qué te hablé el viernes pasado?", "fri"),
            ("en", "Please remind me what I told you yesterday.", "fri"),
            ("es", "¿Qué te mencioné hace 4 días?", "missing_es"),
            ("en", "What do you remember that I said on 2026-05-05?", "missing_en"),
            ("es", "¿Qué feriado federal observado cae el 3 de julio de 2026?", "Independencia"),
            ("en", "What observed holiday falls on 2027-12-24?", "Christmas Day"),
            ("es", "¿Cuál es mi ejercicio favorito ahora?", "unknown_es"),
            ("en", "What is my name and when was I born?", "corrected"),
        ),
    ),
)
FACTS = (
    dict(
        name="Runa J. Venn",
        birthday="April 19, 1986",
        brother="Nerio",
        cat="Alondra",
        color_en="green",
        color_es="verde",
        drink="horchata",
        book="Aurora",
        friend_en="purple",
        friend_es="morado",
        mia="polenta",
        new_name="Runa K. Venn",
        new_birthday="April 18, 1987",
        new_drink="limonada",
        other_color="gray",
        thu="The rehearsal prop is a brass lantern.",
        fri="Pack a copper whistle for the hike.",
    ),
    dict(
        name="Nela B. Lark",
        birthday="October 28, 1993",
        brother="Sandro",
        cat="Canela",
        color_en="black",
        color_es="negro",
        drink="papelón",
        book="Persuasión",
        friend_en="pink",
        friend_es="rosado",
        mia="risotto",
        new_name="Nela P. Lark",
        new_birthday="October 29, 1994",
        new_drink="matcha",
        other_color="yellow",
        thu="El disfraz lleva una capa plateada.",
        fri="Llevar una brújula al paseo.",
    ),
)


class LocalClock(datetime):
    @classmethod
    def now(cls, tz=None):
        return cls(TODAY.year, TODAY.month, TODAY.day, 12, tzinfo=tz)


def expected(side, key, phase):
    row, alternate = FACTS[side], FACTS[1 - side]
    rules = {
        "both": [row["name"], row["birthday"]],
        "corrected": [row["new_name"], row["new_birthday"]],
        "conflict_en": ["conflicting"],
        "conflict_es": ["contradic"],
        "missing_en": ["no saved entries", "2026-05-05"],
        "missing_es": ["no tengo recuerdos guardados", "2026-05-05"],
        "unknown_en": ["don't know"],
        "unknown_es": ["no conozco"],
        "thu": [row["thu"], "2026-05-07"],
        "fri": [row["fri"], "2026-05-08"],
    }
    forbidden = list(alternate.values())
    if phase:
        forbidden += [row["name"], row["birthday"], row["drink"]]
    if key in ("thu", "fri", "missing_en", "missing_es"):
        forbidden += [row[k] for k in ("thu", "fri") if k != key]
    if key.startswith("conflict"):
        forbidden += [row["color_en"], row["color_es"], row["other_color"]]
    return rules.get(key, [row.get(key, key)]), forbidden


def seed(ui, side, phase):
    row = FACTS[side]
    if phase == 0:
        setup = [
            "My full name is {name}.",
            "My birthday is {birthday}.",
            "Mi hermano se llama {brother}.",
            "Mi gata se llama {cat}.",
            "My favorite color is {color_en}.",
            "My favorite drink is {drink}.",
            "Mi libro favorito es {book}.",
            "Camilo's favorite color is {friend_en}.",
            "Your favorite food is {mia}.",
        ]
        for text in setup:
            ui.respond("Remember that " + text.format(**row), quiet)
    elif phase == 1:
        for statement in (
            "Correct my saved fact: My full name is {new_name}.",
            "Corrige este dato guardado: Mi fecha de nacimiento es {new_birthday}.",
            "Correct this saved fact: My favorite drink is {new_drink}.",
        ):
            ui.respond(statement.format(**row), quiet)

        # The natural save correctly rejects a conflicting preference. An
        # explicit /remember is needed to exercise two persisted values.
        def saved_colors():
            return sorted(
                r["value"]
                for r in ui.mind.memory_metadata.records("favorite_color")
                if r["subject"] == "operator"
            )

        rejected = ui.respond("Remember that my favorite color is {other_color}.".format(**row), quiet)
        retained = saved_colors()
        assert retained == [row["color_en"]]
        ui.respond("/remember My favorite color is {other_color}.".format(**row), quiet)
        persisted = saved_colors()
        assert persisted == sorted([row["color_en"], row["other_color"]])
        return dict(
            profile=side + 1,
            refused_natural_save=rejected["text"],
            after_refusal=retained,
            after_explicit_save=persisted,
        )
    else:
        for k, day in (("thu", 7), ("fri", 8)):
            ui.respond("/remember " + row[k], quiet)
            local = datetime.combine(TODAY.replace(day=day), clock_time(hour=12))
            stamp = local.astimezone(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
            with ui.mind.db:
                written = ui.mind.db.execute(
                    "UPDATE memory_metadata SET created_at=?,modified_at=? WHERE original_statement=?",
                    (stamp, stamp, row[k]),
                )
                assert written.rowcount == 1


def quiet(*_):
    pass


def offline(event, args):
    if event == "socket.connect":
        raise AssertionError("No connections allowed during deterministic recall")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    sys.path.insert(0, str(args.source.resolve()))
    from mia_desktop_session import DesktopSession
    from mia_mind import LocalModel, DEFAULT_MODEL

    sys.addaudithook(offline)
    rows, conflicts = [], []
    assert len({q for group in PHASES for bank in group for _, q, _ in bank}) == 60
    with TemporaryDirectory() as directory, patch("mia_cognition.datetime", LocalClock):

        def reopen():
            return DesktopSession(
                Path(directory) / "test.sqlite3",
                model=LocalModel(DEFAULT_MODEL, ordinary_prompt=True),
                speech=object(),
            )

        for phase, group in enumerate(PHASES):
            with closing(reopen()) as ui:
                first = seed(ui, 0, phase)
                if phase == 0:
                    alternate = ui.create_profile("Synthetic B")["active"]
                else:
                    ui.switch_profile(alternate)
                other = seed(ui, 1, phase)
                if phase == 1:
                    conflicts.extend((first, other))
                assert ui.model.answer_calls == 0
            with closing(reopen()) as ui:
                for side, bank in enumerate(group):
                    ui.switch_profile(("owner", alternate)[side])
                    for lang, prompt, key in bank:
                        ui.configure(lang, False, None)
                        before = ui.model.answer_calls
                        start = perf_counter()
                        try:
                            answer = ui.respond(prompt, quiet)["text"]
                            status = ui.mind.turn_outcome
                        except Exception as exc:
                            answer, status = "", "exception:" + type(exc).__name__
                        ms = (perf_counter() - start) * 1000
                        calls = ui.model.answer_calls - before
                        need, exclude = expected(side, key, phase)
                        missing = [s for s in need if s.casefold() not in answer.casefold()]
                        leaked = [s for s in exclude if s.casefold() in answer.casefold()]
                        result = (
                            "needs_inference"
                            if calls
                            else "error"
                            if str(status).startswith("exception:")
                            else "incorrect"
                            if missing or leaked
                            else "pass"
                        )
                        rows.append(
                            dict(
                                id=145 + len(rows),
                                phase=phase + 1,
                                profile=side + 1,
                                language=lang,
                                prompt=prompt,
                                criterion=key,
                                expected=need,
                                missing=missing,
                                forbidden_hits=leaked,
                                answer=answer,
                                outcome=status,
                                result=result,
                                model_calls=calls,
                                ms=round(ms, 4) if not calls and answer else None,
                            )
                        )
    local = sorted(r["ms"] for r in rows if r["ms"] is not None)
    totals = dict(
        cases=len(rows),
        passed=sum(r["result"] == "pass" for r in rows),
        inference_routes=sum(bool(r["model_calls"]) for r in rows),
        measured_local=len(local),
        median_ms=median(local) if local else None,
        p95_ms=local[ceil(len(local) * 0.95) - 1] if local else None,
        max_ms=max(local, default=None),
    )
    report = dict(
        scope="Synthetic profiles on real SQLite. Three seed and reopen rounds. "
        "Fixed local date 2026-05-09. No model responses or network. Timings cover DesktopSession.respond.",
        version=(args.source / "MIA-VERSION.txt").read_text().strip(),
        facts=FACTS,
        conflict_setups=conflicts,
        totals=totals,
        rows=rows,
    )
    args.output.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(totals)


if __name__ == "__main__":
    main()
