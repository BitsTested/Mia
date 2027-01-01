"""Development-only mechanism comparisons, including non-activation controls."""
import re
from mia_rc_dialogue import fold
from qa.conversation.amounts import check

GROUPS=[
 ("AR",["q13","q14","q15","q16"]),
 ("RA",["q17","q18","q37","q38"]),
 ("AR",[
 ("o1","I lent Luz my scarf.","Which of us needs to return it?","Luz returns user's scarf."),
 ("o2","I borrowed the pump from Zoey.","¿A quién se lo devuelvo?","User returns pump to Zoey."),
 ("o3","Teo me prestó su mapa.","¿El mapa es mío o de él?","Teo owns it, user has borrowed it."),
 ("o4","I lent Maya my key.","Correction, I lent it to Nelly instead. Who has the key?","Nelly has user's key.")]),
 ("MA",["q09","q39","q10",("a1","I paid 28 and Elsa paid 16. Split it equally.","Who owes what?","Elsa pays user 6.")]),
 ("AM",[
 ("a2","","We bought 17 boxes of 36 nails. 128 are broken. How many remain?","484"),
 ("a3","","Reparte 1976 por igual entre 26 personas.","76"),
 ("a4","","I must arrive by 18:07. It takes 38 minutes. When should I leave?","17:29"),
 ("a5","","How many minutes from 08:48 to 10:11?","83")]),
 ("MA",[
 ("a6","","¿Cuántos minutos hay de 14:57 a 16:21?","84"),
 ("a7","","The field is open from 4 until 7. Rae cannot arrive before half past 5. Do we have enough time to play for a full hour?","90 minutes available, yes"),
 ("a8","Yo puse 38 y Lupe puso 22, a partes iguales.","¿Quién le debe a quién?","Lupe pays user 8."),
 ("a9","","Compramos 21 cajas de 24 vasos. 77 se rompieron. ¿Cuántos quedan?","427")]),
 ("AL",["q05","q02","q03","q01"]),
 ("LA",[
 ("l1","","I, how are you doing?","Natural English greeting, no invented activities"),
 ("l2","","Hi, how are you doing?","Natural English greeting"),
 ("l3","I just got back from my recital.","Y es que me puse a temblar cuando vi a toda la gente.","Supportive Spanish response to stage fright."),
 ("l4","","Hey Mia, got a minute?","Natural brief acknowledgement")])
]


def blocks(index):
    order,cases=GROUPS[index]
    return cases,order


def transform(original,mind,question,ctx,arm):
    if arm=="L" and len(set(re.findall(r"\w+",fold(question)))&set("la que cuando toda del otra mas me las los una es como con a y".split()))>=4:
        ctx=dict(ctx,language="es")
    payload,risk=original(question,ctx)
    if risk:
        return payload,risk
    if arm=="M":
        hint=check(question,[r['user'] for r in ctx['recent_session_turns']])
        if hint:
            payload[-1]["content"]+="\nCalculation note: "+hint
    if arm=="L":
        payload[0]["content"]=payload[0]["content"].replace(
            "Use one or two short spoken sentences unless more detail is needed or requested.",
            "In casual chat use one short natural sentence. Give details when needed.")
    return payload,risk
