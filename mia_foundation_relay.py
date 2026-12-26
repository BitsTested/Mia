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
    # A separate source callback carries no result by itself.
    if len(new) == 4 and re.fullmatch(r"(?:the|our) [a-z]+(?: [a-z]+)? just called[.]",fold(new[0])):
        new = new[1:]
    if len(old) != 3 or len(new) != 3 or not re.match(r"(?:please )?(?:update|actualiza) ", fold(new[2])):
        return
    if not re.search(r"\b(?:both|ambos|ambas|los dos|las dos)\b", fold(new[2])):
        return
    failed, pending, draft = old
    if not re.fullmatch(r"(?:can you |could you |¿(?:me )?)?(?:draft|write|escribes?|redactas?) (?:a|una?) "
                        r"(?:(?:short|brief) )?(?:note|notice|bulletin|message|aviso|nota)(?: breve)?"
                        r"(?: (?:for|para) (?:the |el |la |los |las )?[a-z]{2,22})?[?.]",fold(draft)):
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
    source = r"(?:the|our|el|la) [a-z]+(?: [a-z]+)?"
    a = re.fullmatch(r"(?:"+source+r" (?:says|dice que|dijo que)|segun "+source+r",) "
                     + subject + r" (?:failed|fallo) " + test + r"\.", fold(failed))
    b = re.fullmatch(subject + r" (?:is untested|hasn['’]t been (?:tested|inspected)|sigue sin probar|(?:todavia )?esta sin revisar)\.", fold(pending))
    if not a or not b:
        return
    checks = []
    work = []
    for text in new[:2]:
        result = re.fullmatch(r"(?:(?:"+source+r" (?:says|(?:me )?dice que)|solo) )?" + subject
                              + r" (?:just )?(?:passed|paso)(?: "+test+r")?(?: this (?:morning|afternoon|evening))?\.", fold(text))
        repair = re.fullmatch(r"(?:(?:no one|nobody) has (?:worked on|fixed|repaired) |"
                              r"nadie ha reparado )?(?:the |la |el )?" + name +
                              r"(?: yet| sigue pendiente de reparacion| sigue sin reparar)?\.", fold(text))
        if result:
            checks.append((result[1], text))
        elif repair and re.search(r"^(?:no one|nobody|nadie) | sigue (?:pendiente de reparacion|sin reparar)\.$", fold(text)):
            work.append((repair[1], text))
    if len(checks) != 1 or len(work) != 1:
        return
    (checked, passed), (unrepaired, other) = checks[0], work[0]
    # Different tests on one asset can have different outcomes. Bind an
    # outstanding inspection to an inspection, never a sound or load test.
    if re.search(r"\b(?:inspected|sin revisar)\b", fold(pending)) and not re.search(
            r"\b(?:inspection|revision)\b", fold(passed)) and not (
                "sin revisar" in fold(pending) and "prueba" in fold(failed) and "prueba" in fold(passed)):
        return
    # Do not silently strip a qualifier such as "locked" from the
    # superseded observation. Only a shared final noun may become "one".
    # Spanish ellipsis retains the same noun ("la de Eva"). Require the
    # same head on both full forms, with no added or dropped qualifiers.
    if b[1].startswith("de ") and " de " in a[1]:
        head, owner = a[1].split(" de ", 1)
        if checked != head+" "+b[1] or unrepaired != "de "+owner:
            return
        checked = b[1]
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
        if (claim and not re.search(r"\b(?:nadie|nobody|no one|neither)\b", clause[:claim.start()])
                and not _UNCERTAIN.search(clause[:claim.start()])):
            return True
        for m in re.finditer(r"\b(failed|fallo|passed|paso)\b",clause):
            label = failed if m[1] in ("failed","fallo") else passed
            prefix = re.split(r",|\b(?:and|y)\b", clause[:m.start()])[-1]
            if (_labels(prefix) & set(labels)) != {label} or _UNCERTAIN.search(clause[:m.start()]):
                return True
            seen.add(label)
    return seen != set(labels)


# Use a short source view only for questions about changed conditions.
# A prior draft may be the object of an edit but never a grant of permission.
_EDIT = re.compile(
    r"\b(?:your (?:previous |last )?(?:answer|reply|wording|suggestion|draft|message)|"
    r"you (?:said|called|suggested|wrote|proposed)|did you (?:call|say|suggest|write)|"
    r"tu (?:respuesta|mensaje|sugerencia|borrador)|propusiste|dijiste|sugeriste|"
    r"translate|traduce|rewrite|reescribe|fiction\w*|cuento|story|poem|joke|hypothetical)\b")
_RULE = re.compile(
    r"\b(?:prohibit\w*|forbidden|barred|must not|only (?:with|if|when)|requires? permission|"
    r"authori[sz]ed|approval|permission|denied|closed|not open|"
    r"prohib\w*|veto|(?:unicamente|solo) (?:con|si)|permiso|autoriz\w*|cerrad[ao]s?|no esta abiert[ao])\b")
_DECISION = re.compile(
    r"\b(?:announce|available|allowed|who (?:can|may|must)|which (?:one|of)|may (?:i|we)|"
    r"anunci\w*|podemos|disponible\w*|quien\w*|permitid\w*|reglas?|rules?|instructions|instrucciones)\b")
_DRAFT = re.compile(r"\b(?:nota|mensaje|aviso|notice|note|bulletin|text|message)\b")
_STATUS = re.compile(
    r"((?:the|la|el) (?:[a-z0-9]+ ){1,5}?)(?:(is|are) (not )?|(no )?(esta|estan) )"
    r"(open|closed|available|unavailable|abiert[oa]s?|cerrad[oa]s?|disponibles?)"
    r"(?: (?:today|now|hoy|ahora))?")


def _state(sentence):
    """Exact definite subjects only. Preserve temporal and conditional qualifications."""
    text = fold(sentence).strip(" .").replace("isn't ", "is not ").replace(" is now ", " is ")
    if match := _STATUS.fullmatch(text):
        subject, _, en, es, _, word = match.groups()
        positive = word in ("open", "available") or word.startswith(("abiert", "disponible"))
        attribute = "available" if word.endswith("available") or word.startswith("disponible") else "open"
        return (subject.strip(), attribute), positive != bool(en or es)


# Keep instructions embedded in questions. Fall back to the original
# exchange when a source view would drop a potential restriction.
_CAVEAT = re.compile(
    r"\b(?:keep|secret|privacy|private|personal|avoid|exclude|omit|don.t|do not|without|"
    r"privad\w*|secreto|manten\w*|omite|evita|sin|no|nunca|except\w*|cannot|must)\b|\d")


def _discloses(answer, prior):
    """Literal named field in an explicit keep-private request, not general redaction."""
    for record in prior:
        text = fold(record)
        for key in re.findall(r"\b(?:keep|mantener|manten) (?:the|el|la) (\w+) (?:private|en privado)\b",text):
            for field,value in re.findall(
                    r"\b(?:the|el|la) ((?:\w+ ){1,4})(?:is|es) ([\w-]{3,})[.!]",text):
                if key in field.split() and re.search(r"(?<!\w)"+re.escape(value)+r"(?!\w)",fold(answer)):
                    return True
    return False


def _observations(prior):
    # Remove only superseded bare states of the exact same subject. No
    # cross-subject inference, no lifting a conditional or ambiguous ban.
    facts = []
    for turn in prior:
        for line in re.split(r"(?<=[?.!])\s+", turn.strip()):
            if line.endswith("?"):
                if _RULE.search(fold(line)) or _CAVEAT.search(fold(line)):
                    return []
                continue
            if state := _state(line):
                facts = [s for s in facts if not _state(s) or _state(s)[0] != state[0]]
            facts.append(line)
    return facts


# A named supervision condition does not transfer when somebody else is
# cleared. Keep this bounded to explicit permission subjects and actions.
_SUPERVISED = re.compile(
    r"(?:^|, |[.!] )(?:(?:Tenant|Student|El|La) )?([A-ZÁÉÍÓÚÑ][a-záéíóúñü]+) "
    r"(?:can|may|puede) ([^.!?;]{1,64}?) (?:only with|únicamente con|solo con) ([^.!?;]{1,64})[.!]")
_SOLO = re.compile(
    r"\b(?:may|can|is allowed to|pueden?|tiene permiso para) "
    r"(?!(?:not|only|solo con)\b)[^.!?;,:]{0,55}?\b(?:alone|independently|unaccompanied|"
    r"without (?:an? |the )?(?:adult|escort|companion|guide|supervision)|sin acompanante|sol[oa]s?)\b")


def _supervised(records):
    names = {}
    for sentence in records:
        for part in re.split(r"(?<=[.!?])\s+", sentence):
            if part.endswith("?"):
                continue
            text = fold(part)
            if (re.search(r"\b(?:if|unless|whether|si|quizas|maybe|suppose|hypothetical|says|dice|thinks|creo|pending|pendiente)\b",text)
                    or any(c in part for c in '"“”«»')):
                continue
            # The approval must refer to this participant and explicitly
            # supersede accompaniment. Mere co-occurrence is insufficient.
            for name in tuple(names):
                grant = r"\b(?:cleared|authori[sz]ed|autorizo a|permitio a) "+fold(name)+r"\b"
                action = re.escape(names[name][0])
                if (re.search(grant+r" (?:to |a )?"+action+r"\b[^.;,]{0,48}\b(?:alone|independently|unaccompanied|sin acompanante|sol[ao])\b",text)
                        and not _UNCERTAIN.search(text.replace("sin acompanante",""))):
                    names.pop(name)
            for match in _SUPERVISED.finditer(part):
                if match[1] not in {"She","He","They","You","Ella","Usted","Ellos"}:
                    names[match[1]] = (fold(match[2]).split()[0], match[3], " puede " in match[0])
    return names


def _solo_conflict(answer, names):
    for line in re.split(r"[.!?;\n]",fold(answer).replace("*","")):
        for claim in _SOLO.finditer(line):
            prefix = re.split(r",|\b(?:pero|but)\b",line[:claim.start()])[-1]
            if re.search(r"\b(?:can|cannot|may|pueden?|debe)\b",prefix):
                prefix = re.split(r"\b(?:and|y)\b",prefix)[-1]
            if re.search(r"\b(?:no|never|not|unless|if|si|whether|only)\b",prefix):
                continue
            words = claim[0].split()
            spanish = words[0] in {"puede", "pueden", "tiene"}
            # Across languages the action may not be literally repeated.
            # In the same language scope the check to the reported activity.
            if any((action in words or spanish != source_es or len(words) == 2)
                   and re.search(r"\b(?:"+fold(name)+r"|both|ambos|ambas)\b",prefix)
                   for name,(action,_,source_es) in names.items()):
                if not re.match(r" (?:with|con|if|si|cuando|unless)\b",line[claim.end():]):
                    return True
    return False


def current_report(payload, question, spanish):
    prior = [m["content"] for m in payload[1:-1] if m["role"] == "user"]
    if not prior or len(question) > 420 or sum(map(len, prior)) > 1000:
        return
    q = fold(question)
    if _EDIT.search(q) or len(prior) > 4:
        return
    earlier = fold(" ".join(prior))
    # For a correction followed by a request for the final counts, keep
    # the user’s numbers separate from any earlier model calculation.
    if _EDIT.search(earlier):
        return
    if not _RULE.search(earlier):
        counts = (re.search(r"\b(?:quantities|amounts|totals?|counts?|cantidades|totales|cifras)\b", q)
                  and re.search(r"\b(?:correction|actually|corrected|sorry|equivoque|correccion|perdon)\b", earlier))
        if counts:
            return [m for m in payload if m["role"] != "assistant"]
        return
    if not (_DECISION.search(q) or _DRAFT.search(q)):
        return
    facts = _observations(prior)
    if not facts:
        return
    if names := _supervised([*facts, question]):
        tip = ("Requisitos de acompañamiento vigentes: " if spanish else "Current accompaniment requirements: ")
        tip += "; ".join(name+" → "+condition for name,(_,condition,_) in names.items())
    elif _DRAFT.search(q) and re.search(r"\b(?:prohib\w*|forbidden|barred)\b",earlier):
        tip = ("Redacta solo el aviso en tercera persona. Copia literalmente los permisos y prohibiciones e incluye los cambios."
               if spanish else "Write only the notice in third person. Quote the permissions and prohibitions exactly and include the changes.")
    elif _DRAFT.search(q):
        tip = ("Redacta solo la nota solicitada. Explica quién tiene permiso, los límites y cualquier cambio de horario. Usa los nombres originales."
               if spanish else "Draft the requested note. Keep names, permissions, prohibitions and time changes explicit.")
    else:
        tip = ("Responde según las últimas condiciones de cada uno por separado." if spanish
               else "Apply the latest rules to each person or item separately.")
    content = "\n".join(["Datos:" if spanish else "Facts:", *("- "+s for s in facts), question, tip])
    return [payload[0],dict(role="user",content=content)]


def unsupported(answer, question, prior):
    """Do not infer corroboration from a previous assistant answer or a shared keyword."""
    q = fold(question)
    if (pair := _paired_update(question, prior)) and _inconsistent(answer, pair[0]):
        return True
    if prior and _DRAFT.search(q) and _discloses(answer,prior):
        return True
    if len(prior)==1 and re.search(r"\b(?:update|actualiza)\b",q):
        # Do not certify an uninspected subject based on a different test.
        for subject in re.findall(r"\bthe ((?:\w+ ){1,4})hasn['’]t been inspected\b",fold(prior[0])):
            passed = r"\b"+subject+r"passed (?:its |the )?"
            if re.search(passed+r"(?:sound |load )?(?:test|check)\b",q) and re.search(
                    passed+r"inspection\b",fold(answer)) and not re.search(passed+r"inspection\b",q):
                return True
    if _SOLO.search(fold(answer)) and not _EDIT.search(q):
        names = _supervised([*prior,question])
        if names and _solo_conflict(answer,names):
            return True
    if prior and (_DECISION.search(q) or _DRAFT.search(q) or re.search(r"\b(?:open|closed|abiert[oa]|cerrad[oa])\b",q)) and not _EDIT.search(q):
        latest = {}
        for source in [*prior,question]:
            for part in _clauses(source):
                if state := _state(part):
                    latest[state[0]] = state[1]
        if latest and any((state := _state(c)) and state[1] and latest.get(state[0]) is False
                          for c in _clauses(answer)):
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
