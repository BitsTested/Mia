"""Competing compact cues for three sources of cross-turn errors. Research only."""
import re
from mia_rc_dialogue import fold
from qa.experience.pilot import DRAFT


def cues(messages,arm,question,spanish):
    source=" ".join(m["content"] for m in messages if m["role"]=="user")
    text=fold(source)
    record=arm=="record"
    tip=""
    if re.search(r"\b(borrow\w*|lent|loan\w*|prest\w*)\b",text):
        tip=("Each borrower gives back what they received. A quote uses the writer’s point of view. "
             "Answer only the last question." if not record else
             "Base the return direction on the original loans. Read 'I' in a quote as its author. "
             "Name just the relevant item and whose it is.")
    elif re.search(r"\b(?:minut\w*|cuarto de hora)\b",text) and re.search(r"\b(delay\w*|late|retras\w*|tardo)\b",text):
        tip=("Calcula la hora de llegada sumando cada demora al viaje, no al plazo. Compara con el último plazo."
             if not record else "Compara dos horas distintas en cifras: llegada prevista más demora y trayecto restante, frente al horario actualizado del evento. Muestra la suma.")
    elif DRAFT.search(fold(question)) and re.search(r"\b(?:nobody|unknown|unchecked|not|hasn't|sin|nadie|no)\b",text):
        tip=(("En el aviso cita la fuente. Incluye TODOS los lugares por nombre, cada uno con lo observado y lo que falta verificar." if spanish
              else "Quote the source in the message. Include ALL locations by name, each with what was observed and what remains unverified.") if not record else
             ("Usa las palabras de la fuente. Conserva quién lo dijo y la condición de cada lugar por separado. Solo el mensaje." if spanish else
              "Use original wording. Retain who reported it and the latest status of each place separately. Give only the message."))
    if tip:
        if record:
            messages=[x for x in messages if x["role"]!="assistant"]
        messages[-1]["content"]+="\n"+tip
    return messages
