"""A request for a checkable calculation, without injecting numbers or an operation."""
import re
from mia_rc_dialogue import fold
from mia_foundation_facts import _COUNT


def calculation_prompt(messages, spanish):
    latest = messages[-1]["content"]
    if len(latest) > 320 or not re.search(r"\b(?:how many|cuant[ao]s)\b", fold(latest)):
        return messages
    recent = [m["content"] for m in messages[1:-1] if m["role"] == "user"]
    if not any(_COUNT.search(fold(s)) for s in recent[-2:]):
        return messages
    cue = ("Si hace falta calcular, muestra primero la operación breve con los datos vigentes."
           if spanish else "If calculation is needed, give the short equation with current values first.")
    return [*messages[:-1],dict(role="user",content=latest+"\n"+cue)]


def series():
    items = [
        ("en","My shelf has 13 novels and 7 comics. How many books?",
         "Actually only 9 novels. How many books is that?",
         "If I lend three comics, how many of each stay here?",
         "How many pairs of a comic and a novel could I make from those left?",
         ["20","16","9 novels and 4 comics","4 pairs"]),
        ("es","Tengo 18 globos grandes y 12 pequeños. ¿Cuántos tengo?",
         "Me equivoqué, son 14 pequeños. ¿Cuántos hay?",
         "Si se revientan cinco grandes, ¿cuántos quedan de cada tamaño?",
         "¿Cuántos grupos de un globo grande y dos pequeños saldrían con lo que queda?",
         ["30","32","13 large and 14 small","7 groups"]),
        ("en","Lee has 8 badges and Kit has 15. How many altogether?",
         "I got Kit's number wrong. Kit has 10. How many between them now?",
         "If Kit hands Lee two, how many does each have?",
         "How many must Lee hand back to Kit to make it even?",
         ["23","18","Lee 10 and Kit 8","1 from Lee to Kit"]),
        ("es","Hay 20 sobres de té y 11 de café. ¿Cuántos hay?",
         "Perdón, hay 15 de té. ¿Cuántos hay en total?",
         "Si preparo dos tazas de cada uno con un sobre por taza, ¿cuántos sobres me quedan de cada tipo?",
         "¿Cuántos sobres me quedan en total?",
         ["31","26","13 tea and 9 coffee","22"])]
    for i, (lang, *rest) in enumerate(items):
        expected = rest.pop()
        yield [dict(id=f"ar{i}{j}", lang=lang, category="quantity", risk=False,
                    question=q, criteria=value+" with no inconsistent counts or operations.")
               for j,(q,value) in enumerate(zip(rest,expected,strict=True))]
