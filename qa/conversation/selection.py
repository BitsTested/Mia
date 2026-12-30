"""Final component isolation before integration. All evidence remains local."""
import re
from mia_rc_dialogue import fold
from qa.conversation.relay import _REPORT
from qa.conversation.focus import GROUPS as FOCUS
from qa.conversation.continuity import adjust
from qa.conversation.amounts import check


def source_payload(payload,question,context):
    if not _REPORT.search(fold(question)):
        return payload
    # A previous generated draft is never a witness. Keep reports, drop the
    # questions we already answered. The latest request remains unmodified.
    records=[]
    for t in context["recent_session_turns"]:
        for s in re.split(r"(?<=[?.!])\s+", t["user"]):
            if not s.endswith("?"):
                records.append(s)
    payload[0]["content"]=payload[0]["content"].replace(" Address user actions in second person.","")
    src="\n".join("- "+r for r in records)
    tail=("Redacta solo el texto pedido. Usa las palabras originales siempre que sea posible. "
          "Diferencia lo observado de lo supuesto. No añadas detalles ni consejos." if context["language"]=="es"
          else "Write only the requested text. Use original wording where possible. "
          "Keep reported speech distinct from direct observations. Add no details or advice.")
    return [payload[0],dict(role="user",content=(("User reports:\n"+src+"\n" if src else "")+question+"\n"+tail))]


def balances(q, prior):
    if not prior or len(q)>160 or not re.search(r"\b(?:owes|debe|pays whom)\b",fold(q)):
        return ""
    m=re.fullmatch(r"(?:I paid|Yo puse) (\d{1,5}) (?:and|y) ([A-Z][a-z]{1,20}) (?:paid|puso) (\d{1,5})[.,] (?:Split it equally|a partes iguales|split evenly)[.]?",prior[-1])
    if not m or re.search(r"\d|\b(?:if|instead|plus|si|pero|except|already|ya|never|no|not)\b",fold(q)):
        return ""
    a,b=int(m[1]),int(m[3])
    if (a+b)%2 or a==b:
        return ""
    payer,receiver=(m[2],"user") if a>b else ("user",m[2])
    return f"Equal share {(a+b)//2}. {payer} pays {receiver} {abs(a-b)//2}."


def hint(question,prior):
    return balances(question,prior) or check(question,prior)


def use_spanish(q):
    words=set(re.findall(r"\w+",fold(q)))
    return (len(words & set("la que cuando toda del otra mas me las los una es como con a y".split()))>=4
            and not words & {"english","ingles","translate","traduce","the","please","what","my","can","you"})


def relate(payload,ctx):
    if any(re.search(r"\b(?:gave|regale|regalo)\b",fold(r["text"])) for r in ctx['relevant_memories']):
        payload[-1]['content']+="\nSeparate makers from current owners. A gift belongs to its recipient. 'I' in the saved report means the user."
    elif "Reported loans" in payload[0]["content"]:
        payload[-1]["content"]+="\nA borrower has possession, not title. State the borrower's name and the lender's name."
    return payload


def blocks(i,relay):
    return [
      (relay[0],"AS"),(relay[1],"SA"),(relay[2],"AS"),(relay[3],"SA"),(relay[4],"AS"),
      (FOCUS[0][1],"TA"),(FOCUS[1][1],"AT"),(FOCUS[2][1],"TA"),
      (["q05",FOCUS[7][1][2],FOCUS[4][1][1],FOCUS[3][1][-1],FOCUS[5][1][2]],"AP")
    ][i]


def transform(original,mind,question,ctx,arm):
    if arm=="P" and use_spanish(question):
        ctx=dict(ctx,language="es")
    payload,risk=original(question,ctx)
    if not risk:
        if arm=="S": payload=source_payload(payload,question,ctx)
        if arm=="T": payload=relate(payload,ctx)
        if arm=="P":
            note=hint(question,[t["user"] for t in ctx["recent_session_turns"]])
            if note: payload[-1]["content"]+=("\nCálculo: " if ctx["language"]=="es" else "\nCalculation note: ")+note
    return payload,risk
