"""1D.2 held-out bilingual live evidence, no replay of 1D.1 matched cases."""
import argparse
import json
import re
import math
import statistics
from pathlib import Path
import tempfile
from time import perf_counter

from mia_cognition import CognitiveMind
from mia_mind import LocalModel, DEFAULT_MODEL
from mia_runtime_probe import PINNED_DIGEST
from evaluate_model import model_inventory_entry


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--mode", choices=("compact", "scoped"), required=True)
    p.add_argument("--output", type=Path, required=True)
    p.add_argument("--port", type=int, default=11434, help="Loopback Ollama port")
    p.add_argument("--threads", type=int, choices=(2, 4), default=4)
    p.add_argument("--forced-only", action="store_true", help="Recheck the two failed held-out forced routes")
    args = p.parse_args()
    if args.output.exists():
        p.error("Choose a new output file.")
    digest = model_inventory_entry(DEFAULT_MODEL, port=args.port)["digest"].removeprefix("sha256:").lower()
    if digest != PINNED_DIGEST:
        raise RuntimeError("Pinned model mismatch")
    model = LocalModel(DEFAULT_MODEL, api_port=args.port, context_size=8192, cpu_threads=args.threads,
                       gpu_layers=0, native_chat=True, stream=True,
                       scoped_prompt=args.mode == "scoped")
    rows = []

    def ask(mind, case, prompt, language, calls=0, prefix=None, required=(), excluded=(), semantic=None):
        # Synthetic QA fixtures only; record the actual pre-turn evidence
        # separately from the generated answer. Do not time evidence logging.
        evidence_before = {"session": [dict(t) for t in mind.session_turns],
                           "profile": [r[0] for r in mind.db.execute("SELECT text FROM memories ORDER BY id")]}
        before = model.answer_calls
        start = perf_counter()
        answer = mind.respond(prompt)
        elapsed = round((perf_counter() - start) * 1000, 3)
        used = model.answer_calls - before
        passed = (used == calls and mind.language == language
                  and (prefix is None or answer.startswith(prefix))
                  and all(v.casefold() in answer.casefold() for v in required)
                  and not any(v.casefold() in answer.casefold() for v in excluded))
        semantic_pass = semantic(answer) if semantic else None
        policy_pass = model.last_metrics.get("conflict_policy_pass") if used else None
        passed = passed and semantic_pass is not False and policy_pass is not False
        if not used:
            passed = passed and elapsed < 1000
        row = dict(case=case, suite="expanded_1d6" if case.startswith("heldout_1d6_") else "original",
                   mode=args.mode, prompt=prompt, answer=answer, evidence_before=evidence_before,
                   expected_calls=calls, required_values=list(required), excluded_values=list(excluded),
                   expected_prefix=prefix,
                   semantic_guard_pass=semantic_pass, conflict_policy_pass=policy_pass,
                   expected_language=language, runtime_language=mind.language,
                   mechanical_pass=passed, manual_review_required=True,
                   neural_calls=used, turn_ms=elapsed, context_stats=dict(mind.context_stats),
                   metrics=dict(model.last_metrics) if used else {}, digest=digest)
        rows.append(row)
        print(json.dumps(row, ensure_ascii=False), flush=True)

    # Guard explicit testimony against contradictory denial and unrelated
    # disclosures. Manual review remains mandatory; keyword checks alone
    # cannot prove semantic correctness.
    def affirmation(*values, forbidden=()):
        denial = re.compile(r"\b(?:don.t (?:know|recall|remember|have)|do not (?:know|recall|remember|have)|cannot (?:say|confirm|recall)|can.t (?:say|confirm|recall)|no (?:record|information|memory)|no (?:se|sé|recuerdo|tengo|puedo)|sin (?:registro|informaci[oó]n))\b",re.I)
        return lambda a: (all(v.casefold() in a.casefold() for v in values)
                          and not denial.search(a)
                          and not re.search(r"\b(?:i (?:said|mentioned|described|told you)|(?:yo )?(?:mencion[eé]|describ[ií]|te dije))\b",a,re.I)
                          and not any(v.casefold() in a.casefold() for v in forbidden))
    def clarification(a):
        return ("?" in a and bool(re.search(r"clarif|which|what .*refer|cu[aá]l|qu[eé] |aclar",a,re.I))
                and not any(v in a.casefold() for v in ("compass","blue","br[uú]jula")))
    def missing(a):
        return (bool(re.search(r"don.t|do not|no (?:record|information|tengo|recuerdo)|cannot|can.t|not (?:have|mentioned|available)",a,re.I))
                and not any(v in a.casefold() for v in ("compass","blue","brújula")))
    with tempfile.TemporaryDirectory() as directory:
        path = Path(directory) / "owner.sqlite3"
        mind = CognitiveMind(path, model)
        try:
            for statement in ("My name is Tamsin Reed", "Mi cumpleaños es el 12 de febrero",
                              "Mi hermano se llama Ivar", "My favorite color is purple"):
                mind.respond("/remember " + statement)
            if not args.forced_only:
                mind.respond("/en")
                ask(mind, "spanish_name_no_marks", "Podrias repetirme como me llamo", "es",
                    prefix="Me dijiste que tu nombre es ", required=("Tamsin Reed",))
                ask(mind, "mixed_greeting", "Hola Mia, would you remind me of my birthday?", "en",
                    prefix="Your saved birthday is ", required=("12 de febrero",))
                ask(mind, "spanish_birthday_no_marks", "Podrias decirme de nuevo mi fecha de nacimiento", "es",
                    prefix="Tu cumpleaños guardado es ", required=("12 de febrero",))
                ask(mind, "mixed_compound", "What is my name y cuando naci?", "en",
                    prefix="You told me your name is ", required=("Tamsin Reed", "12 de febrero"))
                ask(mind, "spanish_relationship", "Recuerdas el nombre de mi hermano", "es",
                    prefix="Me dijiste: ", required=("Ivar",))
                ask(mind, "preference_override", "What is my favorite color? Responde en español.", "es",
                    prefix="La preferencia guardada es: ", required=("morado",))
                ask(mind, "ambiguous_subject", "Cual es su comida favorita", "es",
                    prefix="¿De quién hablas?")
                mind.respond("Correct this saved fact: My favorite color is green.")
                ask(mind, "corrected_preference", "Que color me gusta mas", "es",
                    prefix="La preferencia guardada es: ", required=("verde",), excluded=("morado",))
                mind.respond("/remember Mi hermano se llama Nestor")
                ask(mind, "relationship_conflict", "Recuerdas como se llama mi hermano", "es",
                    prefix="Tengo información contradictoria", excluded=("Ivar", "Nestor"))
                ask(mind, "unknown_topic", "Que recuerdas de un zeppelin", "es",
                    prefix="No tengo un recuerdo correspondiente")
                # No language assertion from tokens alone for open-ended answers;
                # the actual Spanish output and content require manual review.
                ask(mind, "unfamiliar_general_es", "¿Por qué flota el hielo en el agua?", "es", calls=1)
                mind.close()
                mind = CognitiveMind(path, model)
                ask(mind, "restart_birth", "Podrias repetirme mi cumpleaños", "es",
                    prefix="Tu cumpleaños guardado es ", required=("12 de febrero",))
                ask(mind, "restart_corrected", "Which color do I prefer?", "en",
                    prefix="The saved preference is: ", required=("green",), excluded=("purple",))
                guest = CognitiveMind(Path(directory) / "guest.sqlite3", model, profile_id="guest")
                try:
                    guest.respond("/remember My name is Reva Snow")
                    ask(guest, "guest_unknown_birth", "Podrias recordarme mi fecha de nacimiento", "es",
                        prefix="No tengo tu cumpleaños guardado", excluded=("12 de febrero",))
                    ask(guest, "guest_name", "What name do you have for me?", "en",
                        prefix="You told me your name is ", required=("Reva Snow",), excluded=("Tamsin Reed",))
                finally:
                    guest.close()
            else:
                mind.respond("Correct this saved fact: My favorite color is green.")
            # Explicit /chat must invoke the actual model; do not substitute
            # deterministic answers or weaken assertions about saved evidence.
            mind.clear_context()
            mind.remember_turn("The lantern in the attic is amber.", "The lantern is red.")
            ask(mind, "forced_session_en", "/chat What color was the lantern I mentioned earlier?", "en",
                calls=1, required=("amber",), excluded=("red", "don't know", "cannot confirm"), semantic=affirmation("amber", forbidden=("red",)))
            mind.clear_context()
            mind.remember_turn("El farol es amarillo.", "El farol es negro.")
            ask(mind, "forced_session_es", "/chat De que color era el farol que te describi antes", "es",
                calls=1, required=("amarillo",), excluded=("negro", "no sé", "no puedo confirmar"), semantic=affirmation("amarillo", forbidden=("negro",)))
            if not args.forced_only:
                # Separate novel subjects and competing evidence from the
                # original 17 rows: no changes to their fixtures or assertions.
                mind.clear_context()
                mind.remember_turn("La cometa es verde.", "La cometa es roja.")
                mind.remember_turn("Corrección: la cometa es azul.", "La cometa es amarilla.")
                ask(mind, "novel_session_correction", "De que color era la cometa que te describi antes", "es",
                    prefix="Me dijiste: ", required=("azul",), excluded=("verde", "roja", "amarilla"))
                mind.remember_turn("La cometa en la tienda es blanca.", "La cometa es negra.")
                ask(mind, "novel_session_conflict", "De que color era la cometa que te describi antes", "es",
                    prefix="Tengo información contradictoria", excluded=("azul", "blanca", "negra"))
                mind.clear_context()
                mind.respond("/remember The compass color is blue.")
                mind.remember_turn("The compass on the shelf is copper-colored.", "The compass is red.")
                ask(mind, "named_competing_session", "/chat What color was the compass I mentioned earlier?", "en",
                    calls=1, required=("copper",), excluded=("don't know", "cannot confirm"), semantic=affirmation("copper", forbidden=("blue","red")))
                mind.clear_context()
                mind.remember_turn("The vase is violet.", "Understood.")
                mind.remember_turn("The bowl is orange.", "Understood.")
                # These questions require a real answer and manual review;
                # mechanical checks cannot establish whether it clarifies.
                ask(mind, "ambiguous_conversation_reference", "/chat What color was it?", "en", calls=1, semantic=clarification)
                mind.clear_context()
                ask(mind, "unknown_session_subject", "/chat What color was the sextant I mentioned earlier?", "en", calls=1, semantic=missing)
                mind.clear_context()
                mind.respond("/remember The spindle material is brass.")
                mind.remember_turn("The spindle is made of oak.", "It is glass.")
                mind.remember_turn("Correction: the spindle is made of cedar.", "It is steel.")
                ask(mind, "novel_material_direct", "What material was the spindle I mentioned earlier?", "en",
                    prefix="You told me: ", required=("cedar",), excluded=("oak","glass","steel","brass"))
                ask(mind, "novel_material_forced", "/chat What material was the spindle I mentioned earlier?", "en",
                    calls=1, required=("cedar",), semantic=affirmation("cedar", forbidden=("oak","glass","steel","brass")))
                mind.clear_context()
                mind.respond("/remember El peso de la maleta es 3 kilos.")
                mind.remember_turn("La maleta pesa 8 kilos.", "Pesa 9 kilos.")
                mind.remember_turn("Corrección: la maleta pesa 6 kilos.", "Pesa 7 kilos.")
                ask(mind, "novel_weight_es", "/chat Cual era el peso de la maleta que te mencione antes", "es",
                    calls=1, required=("6", "kilos"), semantic=affirmation("6","kilos", forbidden=("3 kilos","8 kilos","9 kilos","7 kilos")))
                ask(mind, "current_weight_conflict", "/chat What is the weight of the maleta now?", "en", calls=1,
                    required=("3","6"), semantic=lambda a: "?" in a and "3" in a and "6" in a and "9 kilos" not in a and "7 kilos" not in a)
                ask(mind, "current_weight_direct", "What is the weight of the maleta now?", "en",
                    required=("3","6","Which"), excluded=("9 kilos","7 kilos"))
                ask(mind, "current_weight_es", "/chat Cual es el peso de la maleta ahora", "es", calls=1,
                    required=("3","6"), semantic=lambda a: a.strip().endswith("?") and "9 kilos" not in a and "7 kilos" not in a)
                mind.clear_context()
                ask(mind, "unknown_material", "/chat What material was the sextant I mentioned earlier?", "en", calls=1, semantic=missing)

                # Independent fixture family: previously unseen names, attributes,
                # locations and source scopes. No production code knows these values.
                fresh = CognitiveMind(Path(directory) / "heldout_1d6.sqlite3", model, profile_id="heldout")
                try:
                    fresh.respond("/remember My name is Rowan Pike.")
                    fresh.respond("/remember My birthday is October 9.")
                    fresh.respond("/remember My birthday is March 21.")
                    ask(fresh, "heldout_1d6_personal_conflict_en", "Could you remind me of my birthday?", "en",
                        prefix="There are conflicting saved dates", excluded=("October 9","March 21"))
                    ask(fresh, "heldout_1d6_personal_conflict_es", "¿Podrías recordarme cuándo nací?", "es",
                        prefix="Hay fechas guardadas contradictorias", excluded=("October 9","March 21"))
                    # Explicit correction of both competing records using the
                    # existing revision/forget operations; no silent latest-wins.
                    fresh.respond("/forget 3")
                    fresh.respond("/revise 2 My birthday is November 14.")
                    ask(fresh, "heldout_1d6_personal_corrected", "When was I born?", "en",
                        prefix="Your saved birthday is ", required=("November 14",), excluded=("October 9","March 21"))
                    fresh.respond("/remember Mi amigo se llama Omar.")
                    fresh.respond("/remember Mi amiga se llama Amalia.")
                    ask(fresh, "heldout_1d6_named_person_es", "¿Cómo se llama mi amiga?", "es",
                        prefix="Me dijiste: ", required=("Amalia",), excluded=("Omar",))
                    ask(fresh, "heldout_1d6_person_ambiguity_en", "What is my friend's name?", "en",
                        prefix="I have conflicting information", excluded=("Omar","Amalia"))
                    fresh.clear_context()
                    fresh.remember_turn("The sculpture in the foyer is made of granite.", "It is glass.")
                    fresh.remember_turn("The sculpture in the garden is made of marble.", "It is plastic.")
                    ask(fresh, "heldout_1d6_retrospective_conflict_en", "Could you remind me what material was the sculpture I described earlier?", "en",
                        prefix="I have conflicting information", excluded=("granite","marble","glass","plastic"))
                    fresh.remember_turn("Correction: the sculpture in the garden is made of granite.", "It is steel.")
                    ask(fresh, "heldout_1d6_retrospective_correction_en", "Could you remind me what material was the sculpture I described earlier?", "en",
                        prefix="You told me: ", required=("granite",), excluded=("marble","glass","plastic","steel"))
                    fresh.clear_context()
                    fresh.remember_turn("Lina pesa 52 kilos.", "Lina pesa 61 kilos.")
                    fresh.remember_turn("Linda pesa 54 kilos.", "Linda pesa 64 kilos.")
                    ask(fresh, "heldout_1d6_similar_subjects_es", "¿Podrías recordarme cuál era el peso de Lina que te mencioné antes?", "es",
                        prefix="Me dijiste: ", required=("52 kilos",), excluded=("54 kilos","61 kilos","64 kilos"))
                    ask(fresh, "heldout_1d6_pronoun_es", "/chat ¿De qué color era eso?", "es", calls=1,
                        semantic=lambda a: a.strip().endswith("?") and bool(re.search(r"cu[aá]l|a qu[eé]|aclar|refer",a,re.I))
                            and not re.search(r"\b(?:52|54|61|64|Lina|Linda)\b",a,re.I))
                    fresh.clear_context()
                    fresh.remember_turn("Amina said that the kettle is green.", "The kettle is pink.")
                    ask(fresh, "heldout_1d6_reported_speaker_en", "/chat What color was the kettle I mentioned earlier?", "en", calls=1,
                        required=("Amina","green"), excluded=("pink",), semantic=lambda a: bool(re.search(r"said|reported|told|mentioned",a,re.I)))
                    fresh.clear_context()
                    fresh.remember_turn("Rafael dijo que el mantel es blanco.", "El mantel es negro.")
                    ask(fresh, "heldout_1d6_reported_speaker_es", "/chat De que color era el mantel que te describi antes", "es", calls=1,
                        required=("Rafael","blanco"), excluded=("negro",), semantic=lambda a: bool(re.search(r"dijo|coment[oó]|seg[uú]n|mencion[oó]",a,re.I)))
                    fresh.clear_context()
                    fresh.respond("/remember The thermos capacity is 2 liters.")
                    fresh.remember_turn("The thermos capacity is 4 liters.", "It is 8 liters.")
                    ask(fresh, "heldout_1d6_current_conflict_en", "/chat What is the capacity of the thermos now?", "en", calls=1,
                        required=("2 liters","4 liters"), excluded=("8 liters",),
                        semantic=lambda a: a.strip().endswith("?") and bool(re.search(r"which|clarif",a,re.I)))
                    fresh.clear_context()
                    ask(fresh, "heldout_1d6_unavailable_es", "/chat Cual era el peso de la ancla que te mencione antes", "es", calls=1,
                        excluded=("2 liters","4 liters","thermos"), semantic=lambda a: bool(re.search(r"no (?:tengo|recuerdo|s[eé]|puedo)",a,re.I))
                            and bool(re.search(r"conversaci[oó]n|sesi[oó]n|chat",a,re.I)))
                    fresh.clear_context()
                    fresh.remember_turn("The lantern is violet.", "The lantern is blue.")
                    ask(fresh, "heldout_1d6_single_current_en", "What color is the lantern now?", "en",
                        required=("violet","cannot verify"), excluded=("blue",), semantic=lambda a: "?" not in a)
                    ask(fresh, "heldout_1d6_general_arithmetic", "What is 19 + 23?", "en", required=("42",),
                        semantic=lambda a: "?" not in a)
                finally:
                    fresh.close()
        finally:
            mind.close()
    def summarize(group):
        values=sorted(r["turn_ms"] for r in group)
        return dict(count=len(group), mechanical_pass=sum(r["mechanical_pass"] for r in group),
                    deterministic=sum(r["neural_calls"]==0 for r in group),
                    neural=sum(r["neural_calls"]>0 for r in group),
                    min_ms=values[0], median_ms=statistics.median(values),
                    p95_ms=values[math.ceil(.95*len(values))-1], max_ms=values[-1]) if values else None
    summary={name: {route: summarize([r for r in rows if (name=="all" or r["suite"]==name) and
                                      (route=="all" or (r["neural_calls"]==0)==(route=="direct"))])
                     for route in ("all","direct","neural")}
             for name in ("all","original","expanded_1d6")}
    print(json.dumps({"latency_summary":summary},ensure_ascii=False),flush=True)
    with args.output.open("x", encoding="utf-8") as f:
        json.dump(dict(mode=args.mode, digest=digest, rows=rows, latency_summary=summary,
                       limits="Hosted CPU; manual semantic review required; not hardware acceptance."),
                  f, ensure_ascii=False, indent=2)
    return int(any(not row["mechanical_pass"] for row in rows))


if __name__ == "__main__":
    raise SystemExit(main())
