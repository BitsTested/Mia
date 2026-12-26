"""Narrow verification for a draft relaying someone else's facts.

Only affirmative readings of certain easily confused claims get checked.
Matching a literal report establishes provenance, never physical truth.
"""
import re

from mia_rc_dialogue import fold

_REPORT = re.compile(
    r"\b(?:summari[sz]e|recap|relay|report (?:what|this|the)|what (?:do we|is actually) know|"
    r"(?:what|how) (?:should|can|do) i (?:say|tell|explain)|help me (?:say|tell|explain)|"
    r"what did (?:they|he|she|i) (?:actually )?say|tell (?:dispatch|the|my|our)|"
    r"(?:draft|write|send|compose|text)\b.{0,51}\b(?:text|warning|message|request|note|email|update|them|her|him|my)|"
    r"resume(?:lo|me)|resume (?:lo|el|la)|resumen|mensaje|mensajito|informar|cuentale|contarle|"
    r"escribele|avisale|dile a|(?:como|que) (?:le|les) digo|que (?:les |nos )?consta|que sabemos|que dijo)\b")

_CLAIM = re.compile(
    r"\b(?:safe (?:route|way|passage|detour|crossing) (?:here|ahead|is|via|available)|"
    r"(?:road|route|path|bridge|crossing|way|area|it) (?:is|was|looks) (?:now )?(?:clear|safe|open)|"
    r"(?:ruta|via|camino|puente) (?:ya )?(?:esta|es) (?:despejad[ao]|segur[ao]|abiert[ao])|"
    r"(?:i|we) (?:actually )?(?:found|recovered|picked up|saw|witnessed|know)|"
    r"encontre|encontramos|recogimos|presencie|vi que|yo vi|"
    r"(?:paramedics?|doctors?|police|authorities|responders?|medicos?|paramedicos?|autoridades) "
    r"(?:have |han )?(?:confirmed|cleared|approved|authorized|confirmaron|autorizado|confirmado)|"
    r"(?:they|he|she) (?:said|told (?:us|me)|reported|confirmed) (?:that )?(?:he|she|they|i) \w+|"
    r"(?:they|we|i|it|this) (?:was|has been|is|have been) (?:approved|inspected|authorized|cleared|confirmed|reopened)"
    r")\b")
_UNCERTAIN = re.compile(
    r"\b(?:if|whether|unless|maybe|think|might|could|unknown|unsure|wonder|not|never|no|cannot|"
    r"can't|didn't|don't|wasn't|hasn't|isn't|sin|si|quizas|posible|duda|desconoc\w*|"
    r"verify|please confirm|check (?:that|if)|until|once|make sure|wish|hope|suppose|imagine|"
    r"only know|all i know|what i know|how do|cuando|hasta que)\b")
_REVISION = re.compile(r"\b(?:correction|instead|no longer|anymore|withdraw|rectifico|correccion|ya no)\b")


def _clauses(text):
    clean = fold(re.sub(r"\bsí\b", "yes", text, flags=re.I)).replace("’", "'").replace("*", "")
    for part in re.findall(r"[^.!?;\n]+[.!?;]?", clean):
        if part.endswith("?"):
            continue
        for clause in re.split(r"\b(?:but|pero|however|although)\b", part):
            clause = re.sub(r"^\s*(?:say|di|hola|hi|hello|no need to worry|don't worry|no te preocupes)[:,]\s*", "", clause)
            yield clause.strip(' .!;,“”"\'«»')


# Short inspection bulletins can have two simultaneous, different updates.
# Only remove a bare "untested" predicate after a unique subject join. Never
# promote a check to a clearance or turn a draft into an executed notification.
def _labels(text):
    return set(re.findall(r"\b(?:[a-z]{3,}|\d+)\b", fold(text))) - {
        "the","one","and","has","its","una","del","solo","que","says","dice",
        "yet","just","been","was","dijo","las","los","still","este","esta"}


def _paired_update(question, prior):
    if len(prior) != 1 or max(len(prior[0]), len(question)) > 420:
        return
    old, new = (re.split(r"(?<=[.!?])\s+", t.strip()) for t in [prior[0],question])
    if len(old) != 3 or len(new) != 3 or not re.match(r"(?:please )?(?:update|actualiza) ", fold(new[2])):
        return
    if not re.search(r"\b(?:both|ambos|ambas)\b", fold(new[2])):
        return
    failed, pending, draft = old
    if not re.fullmatch(r"(?:can you |could you |¿(?:me )?)?(?:draft|write|escribes?|redactas?) (?:a|una?) "
                        r"(?:(?:short|brief) )?(?:note|notice|bulletin|message|aviso|nota)"
                        r"(?: (?:for|para) (?:the |el |la )?[a-z]{2,22})?[?.]",fold(draft)):
        return
    # Accept an explicitly attributed failure, a bare unknown and two
    # affirmative status observations. Doubts, extra restrictions and
    # interchangeable descriptions do not license removing any evidence.
    if re.search(r"\b(?:never|not|no fallo|no paso|might|may|perhaps|quiza|if|si|doubt|unless)\b",
                 fold(failed+" "+" ".join(new))):
        return
    name = r"((?:[a-z0-9]+ ){0,4}?[a-z0-9]+)"
    subject = r"(?:the|la|el) " + name
    test = (r"(?:(?:its|the|la|el) )?(?:(?:sound |load )?(?:check|test)|"
            r"inspection|calibration|revision|prueba(?: de hoy)?)")
    a = re.fullmatch(r"(?:the|our|el|la) [a-z]+ (?:says|dice que|dijo que) "
                     + subject + r" (?:failed|fallo) " + test + r"\.", fold(failed))
    b = re.fullmatch(subject + r" (?:is untested|hasn['’]t been tested|sigue sin probar)\.", fold(pending))
    if not a or not b:
        return
    checks = []
    work = []
    for text in new[:2]:
        result = re.fullmatch(r"(?:(?:the [a-z]+ says|solo) )?" + subject
                              + r" (?:just )?(?:passed|paso)(?: "+test+r")?\.", fold(text))
        repair = re.fullmatch(r"(?:(?:no one|nobody) has (?:worked on|fixed|repaired) |"
                              r"nadie ha reparado )?(?:the |la |el )?" + name +
                              r"(?: yet| sigue pendiente de reparacion)?\.", fold(text))
        if result:
            checks.append((result[1], text))
        elif repair and re.search(r"^(?:no one|nobody|nadie) | sigue pendiente de reparacion\.$", fold(text)):
            work.append((repair[1], text))
    if len(checks) != 1 or len(work) != 1:
        return
    (checked, passed), (unrepaired, other) = checks[0], work[0]
    # Do not silently strip a qualifier such as "locked" from the
    # superseded observation. Only a shared final noun may become "one".
    if checked != b[1] and not (a[1].split()[-1] == b[1].split()[-1]
                                and checked == b[1].rpartition(" ")[0]+" one"):
        return
    first, second = _labels(a[1]), _labels(b[1])
    before, now = first-second, second-first
    repair, check = _labels(unrepaired), _labels(checked)
    bad, good = before & repair, now & check
    if len(bad) != 1 or len(good) != 1 or before & check or now & repair or not repair <= first:
        return
    return (next(iter(bad)),next(iter(good))), (failed,other,passed,new[2])


def _inconsistent(answer, labels):
    """Check both labels on their own outcomes. Passing does not certify availability."""
    failed, passed = labels
    seen = set()
    for clause in _clauses(answer):
        claim = re.search(r"\b(?:safe|working fine|operational|cleared for use|ready to use|"
                          r"(?:was|is|been|now) (?:fixed|repaired)|use both|reparad[ao]s?|"
                          r"updated|notified|informed|actualizado|actualizo|se aviso al?|notificad[oa]s?|"
                          r"operativ[oa]|segur[oa] para)\b", clause)
        if (claim and not re.search(r"\b(?:nadie|nobody|no one)\b", clause[:claim.start()])
                and not _UNCERTAIN.search(clause[:claim.start()])):
            return True
        for m in re.finditer(r"\b(failed|fallo|passed|paso)\b",clause):
            label = failed if m[1] in ("failed","fallo") else passed
            prefix = re.split(r",|\b(?:and|y)\b", clause[:m.start()])[-1]
            if (_labels(prefix) & set(labels)) != {label} or _UNCERTAIN.search(clause[:m.start()]):
                return True
            seen.add(label)
    return seen != set(labels)


def unsupported(answer, question, prior):
    """Do not infer corroboration from a previous assistant answer or a shared keyword."""
    q = fold(question)
    if (pair := _paired_update(question, prior)) and _inconsistent(answer, pair[0]):
        return True
    if not (_REPORT.search(q) or _BULLETIN.search(q)) or re.search(r"\b(?:fictional|fiction|fictici[oa]|fantasia)\b", q):
        return False
    witness_query = re.search(r"\b(?:saw|see|seen|witness\w*|vi|visto|presenci\w*)\b",
                              fold(question))
    def asserted(c):
        # No statement by the user means unknown, including whether they
        # *did not* see an event. Do not supply either side of that answer.
        if witness_query and re.search(r"\b(?:(?:i|we) (?:didn't|did not|never) (?:see|witness)|"
                                       r"no (?:vi|vimos|presencie))\b",c):
            return True
        for match in _CLAIM.finditer(c):
            if not _UNCERTAIN.search(c[:match.start()]):
                if c[:match.start()].endswith("all ") or c[:match.start()].endswith("what "):
                    continue
                if match[0].endswith(" know") and re.match(r" (?:what|how|only|nothing|little|why|who|that you|if|whether)\b",c[match.end():]):
                    continue
                return True
        return False
    claims = [c for c in _clauses(answer) if asserted(c)]
    if not claims:
        return False
    # Replacing an earlier speaker, object, verb or destination invalidates
    # a literal match. Limit evidence to visible user messages in this session.
    reports = set()
    for source in [*prior, question]:
        for c in _clauses(source):
            if (_REVISION.search(c) or c.startswith("actually ") or
                    re.search(r"\b(?:bridge|road|path|route|crossing|puente|ruta|camino)\b.{0,24}"
                              r"\b(?:closed|unsafe|blocked|blocked off|cerrad[oa]|peligros[ao])\b",c)):
                reports.clear()
            # A later denial of the same subject and predicate invalidates
            # even a broader assertion ("not open today" vs "open"). Never
            # use the inverse to license a new claim or erase another subject.
            denied = re.sub(r"\b(is|was|are|were|has|have)(?: not|n't) ", r"\1 ", c)
            denied = re.sub(r"\bno (esta|estaba|estan|estaban|es|son) ", r"\1 ", denied)
            if denied != c:
                reports = {fact for fact in reports
                           if not ((denied + " ").startswith(fact + " ") or
                                   (fact + " ").startswith(denied + " "))}
            if not _UNCERTAIN.search(c) or (witness_query and asserted(c)):
                reports.add(c)
    return any(c not in reports for c in claims)


def factual_request(payload, question, turns, spanish):
    """Reframe short reports only. Leave advice, editing and mixed tasks alone."""
    q = fold(question)
    if (not turns or len(question) > 280 or not _REPORT.search(q)
            or re.search(r"\b(?:warning|warn|request|leave out|omit|without|exclude|private|"
                         r"your (?:last |previous )?(?:reply|answer|message)|tu respuesta|tell if|tell whether|story|poem|fiction|joke|imagine|advertencia|sin|omite|cuento|broma|privad\w*)\b",q)):
        return payload
    # In longer discussions, only use this for an explicit evidence question.
    if len(turns)>1 and not re.search(r"\b(?:what (?:we|do we) know|que (?:les |nos )?consta|que sabemos)\b",q):
        return payload
    records = []
    for turn in turns:
        for sentence in re.split(r"(?<=[?.!])\s+", turn["user"]):
            if sentence.endswith("?"):
                # Do not lose information carried in a premise or restriction.
                if (len(turns)==1 or len(sentence)>90 or
                        re.search(r"\b(?:must|cannot|can't|allerg\w*|never|prohibit\w*|"
                                  r"keep|secret|privacy|private|avoid|exclude|omit|do not|do not mention|don.t|please|could you|podrias|puedes|forbid\w*|debo|prohib\w*|alerg\w*|nunca|sin)\b|\d",fold(sentence))):
                    return payload
            else:
                records.append(sentence)
    if not records or sum(map(len,records))>900:
        return payload
    system = payload[0]["content"].replace(" Address user actions in second person.", "")
    source = "\n".join("- "+r for r in records)
    tail = ("Redacta solo el texto pedido. Usa las palabras originales siempre que sea posible. "
            "Diferencia lo observado de lo supuesto. No añadas detalles ni consejos." if spanish
            else "Write only the requested text. Use original wording where possible. "
            "Keep reported speech distinct from direct observations. Add no details or advice.")
    return [dict(role="system",content=system),
            dict(role="user",content="User reports:\n"+source+"\n"+question+"\n"+tail)]

# A question asking for a new factual bulletin can depend on a caveat in
# an earlier question. Keep the user's actual wording and exclude drafts.
_BULLETIN = re.compile(
    r"\b(?:summari[sz]e|resum(?:elo|eme|o|ir)|(?:update|revise|redact\w*|actualiz\w*|escrib\w*)\b"
    r".{0,48}\b(?:text|warning|notice|message|report|bulletin|aviso|mensaje|nota|grupo|chat)|"
    r"(?:what|how) (?:should|can|do) i text|(?:aviso|mensaje|nota)\b.{0,32}\b(?:pongo|escribo|mando|envio))\b")
_UNCHECKED = re.compile(
    r"\b(?:unverified|unchecked|untested|(?:nobody|no one|not|never|hasn't|haven't|wasn't|isn't) "
    r"(?:(?:has|been|yet) ){0,2}(?:checked|inspected|tried|tested|verified|cleared)|"
    r"sin (?:revisar|verificar|comprobar|probar)|(?:nadie|no se) (?:ha )?(?:revis\w*|verific\w*|comprob\w*|probad\w*))\b")


def status_draft(payload, question, spanish):
    q = fold(question)
    reports = [m["content"] for m in payload[1:-1] if m["role"]=="user"]
    if pair := _paired_update(question, reports):
        failed, work, passed, request = pair[1]
        tip = ("Solo el borrador. Usa las palabras originales. No añadas conclusiones ni promesas."
               if spanish else "Draft only. Use the original wording. Add no conclusions or promises.")
        content = f"User reports:\n- {failed} {work}\n- {passed}\n{request}\n{tip}"
        return [payload[0],dict(role="user",content=content)]
    if len(q)>420 or not (_BULLETIN.search(q) or _REPORT.search(q)
                         or re.search(r"\b(?:draft|write|prepare|send)\b.{0,44}\bbulletin\b",q)):
        return payload
    if re.search(r"\b(?:your|previous answer|story|fiction\w*|joke|poem|translate|private|yourself|"
                 r"tu respuesta|tu mensaje|tradu\w*|privad\w*|cuento|broma|ficcion|imagina\w*)\b",q):
        return payload
    if not re.search(r"\b(?:summari[sz]e|text|warning|notice|message|email|update|bulletin|report|"
                     r"resum\w*|aviso|mensaje|nota|grupo|chat)\b",q):
        return payload
    reports = [m for m in payload if m["role"]=="user"]
    evidence = " ".join(m["content"] for m in reports)
    if len(evidence)>1000 or not _UNCHECKED.search(fold(evidence).replace("’","'")):
        return payload
    # A tentative plan or conjecture is not an inspection report. Keep it
    # on the normal path, even when the speaker mentions an unchecked detail.
    if re.search(r"\b(?:thinks?|guess(?:es)?|might|perhaps|maybe|suspects?|suppose|"
                 r"cree|piensa|supone|quiza|quizas|tal vez|puede que)\b",fold(evidence)):
        return payload
    tip = ("Usa las palabras de la fuente. Conserva quién lo dijo y la condición de cada lugar por separado. Solo el mensaje."
           if spanish else "Use original wording. Retain who reported it and the latest status of each place separately. Give only the message.")
    if len(reports)>1 and re.search(r"\b(?:update|revise|actualiz\w*)\b",q):
        tip += (" Mantén los datos anteriores que no hayan cambiado." if spanish
                else " Include earlier unresolved checks unless superseded.")
    return [payload[0], *reports[:-1], dict(role="user",content=question+"\n"+tip)]
