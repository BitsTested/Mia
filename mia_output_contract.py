"""Bounded ordinary-output validation; no retry, repair, or response synthesis."""
import json
import re

class OutputContractError(ValueError):
    pass

_JSON_REQUEST=re.compile(r"\b(?:as|in|into|only|valid|raw|return|output|produce|generate|give|provide|respond|format|en|como|solo|sólo|devuelve|genera|dame|entrega|responde|formato)\s+(?:(?:a|an|the|un|una|el|la|valid|válido|raw|only|solo|object|objeto|array|arreglo)\s+){0,3}json\b|\bjson\s+(?:only|solamente)\b",re.I)
_JSON_START=re.compile(r"^\s*(?:[A-Za-zÀ-ÿ]{1,12}\s*)?\{(?:\s|\"|$)|^\s*\[\s*(?:\{|\"|[\d\-]|true\b|false\b|null\b|$)|^\s*\x60{1,3}(?:json)?(?:\s|$)",re.I)
_INTERNAL_KEYS=re.compile(r'"(?:context|question_subject|glosses|language_hints|verified_rule|what_is_held_constant|what_changes|assumptions|reasoning_evidence|physical_relationships|saved_operator_identity|active_operator_profile|self_model|recent_session_turns)"\s*:',re.I)
_FENCE=re.compile(r"^\s*\x60{3}(?:json)?\s*(.*?)\s*\x60{3}\s*$",re.I|re.S)

def wants_json(request):
    return bool(_JSON_REQUEST.search(request))

def structured_prefix(text):
    return bool(_JSON_START.search(text) or (_INTERNAL_KEYS.search(text[:800]) and "{" in text[:800]))

def rejection_reason(answer,request,done_reason):
    if done_reason=="length" or len(answer.strip())>8000:
        return "truncated_output"
    explicit=wants_json(request)
    stripped=answer.strip()
    fence=_FENCE.fullmatch(stripped)
    candidate=fence.group(1) if fence else stripped
    if not structured_prefix(stripped):
        return None
    try:
        obj=json.loads(candidate)
    except (ValueError,TypeError):
        # Code examples and Markdown links without internal fields remain valid.
        if explicit or _INTERNAL_KEYS.search(candidate) or re.match(r'^\s*(?:(?:[A-Za-zÀ-ÿ]{1,12}\s*)?\{\s*"|\[\s*(?:\{|\"|[\d\-]|true\b|false\b|null\b))',candidate):
            return "malformed_structured_output"
        return None
    if explicit:
        return None
    if isinstance(obj,dict):
        keys=set(obj)
        nested=obj.get("context")
        if isinstance(nested,dict):
            keys.update(nested)
        if isinstance(nested,dict) or keys & {"question_subject","glosses","language_hints","verified_rule","reasoning_evidence","physical_relationships","saved_operator_identity","active_operator_profile","self_model","recent_session_turns","what_is_held_constant","what_changes","assumptions"}:
            return "internal_reference_output"
    return None

_EXPLANATION=re.compile(r"^\s*[¿¡]?(?:why\b|how\b|explain\b|compare\b|what happens\b|what causes\b|por qué\b|por que\b|cómo\b|como\b|explica\w*\b|compara\w*\b|qué pasa\b|que pasa\b|qué ocurre\b|que ocurre\b)",re.I)

_FLOATING = re.compile(r"\b(?:buoyan(?:cy|t)|float(?:s|ing|ed)?|flot(?:a|an|ar|ando|abilidad|aci[oó]n))\b", re.I)
_LIQUID_BODY = re.compile(
    r"\b(?:boats?|ships?|hulls?|rafts?|vessels?|water|liquid|ice|sinks?|submerged|"
    r"barcos?|buques?|cascos?|balsas?|lanchas?|embarcaci[oó]n(?:es)?|agua|l[ií]quido|hielo|hundir\w*|hunden?|sumergid[ao]s?)\b", re.I)

_HYDRAULICS = re.compile(r"\b(?:hydraulic|hidr[aá]ulic[oa]s?)\b", re.I)
_PISTON = re.compile(r"\b(?:pistons?|pist[oó]n(?:es)?|[eé]mbolos?)\b", re.I)
_SEALED = re.compile(r"\b(?:sealed|airtight|cerrad[oa]s?|sellad[oa]s?|herm[eé]tic[oa]s?)\b", re.I)
_GAS_VESSEL = re.compile(r"\b(?:air|gas|bottle|container|vessel|syringe|aire|botella|recipiente|jeringa)\b", re.I)
_STATE = re.compile(r"\b(?:cool\w*|warm\w*|heat\w*|temperatur\w*|pressure|volume|presi[oó]n|volumen|enfr[ií]\w*|calent\w*)\b", re.I)
_RIGID = re.compile(r"\b(?:rigid|stiff|r[ií]gid[oa]s?)\b", re.I)
_FLEXIBLE = re.compile(r"\b(?:flexible|compliant|deform\w*|el[aá]stic[oa]s?)\b", re.I)
_GAUGE = re.compile(r"\b(?:gauge|man[oó]metro|presi[oó]n manom[eé]trica)\b", re.I)
_FAN = re.compile(r"\b(?:(?:ceiling|desk|box|electric|window) fans?|ventilador(?:es)?)\b", re.I)
_ROOM_COOLING = re.compile(r"\b(?:cool\w*|heat|enfr[ií]\w*|calor|temperatur\w*)\b", re.I)
_WATER = re.compile(r"\b(?:water|wet|damp|humidity|humid|agua|humedad|h[uú]med\w*|mojad\w*)\b", re.I)
_DRYING = re.compile(r"\b(?:dries|drying|dry faster|evaporat\w*|seca|secan|secar(?:se)?|secad[oa]s?|evapor\w*)\b", re.I)
_CONDENSATION = re.compile(r"\b(?:condensation|condensaci[oó]n|empa[nñ]\w*|vaho)\b", re.I)
_FOGGED_GLASS = re.compile(r"\b(?:fog(?:s|ging|ged)? up|fogged)\b.*\b(?:window|glass|mirror|windshield)\b|"
                           r"\b(?:window|glass|mirror|windshield)\b.*\b(?:fog(?:s|ging|ged)? up|fogged)\b", re.I)


def phase_change_reference(question, previous_questions=()):
    """Supply the relevant water-vapor relationship for bounded public explanations."""
    topic = " ".join((*previous_questions, question))
    if _CONDENSATION.search(topic) or _FOGGED_GLASS.search(topic):
        principle = ("At the dew point cooling air reaches saturation. On a cooler surface water vapor "
                     "condenses into liquid droplets. The water comes from the air.")
        if not previous_questions and not re.search(
                r"\b(?:ventila\w*|humidity|humedad|if|si|open\w*|abr\w*|clear\w*|desempa\w*|equal|igual)\b", question, re.I):
            return principle
        return (principle + " Equal relative humidity at different air temperatures does not imply equal dew points. "
                "Ventilation can change both the dew point and surface temperature. "
                "If the resulting comparison is unknown, give the condition for clearing before offering any conclusion.")
    if _WATER.search(topic) and _DRYING.search(topic):
        return ("Net evaporation depends on water temperature, how far nearby air is from saturation, and air exchange. "
                "Airflow can replace a humid boundary layer. It cannot by itself restore net evaporation at equilibrium. "
                "An indoor or outdoor location alone supplies no temperature, humidity or airflow comparison.")
    return ""


def physics_reference(request, *, scenario=False):
    """Return bounded textbook relationships for explicit explanatory questions."""
    if (not scenario and not _EXPLANATION.search(request)) or wants_json(request):
        return ""
    if _FLOATING.search(request) and _LIQUID_BODY.search(request):
        return ("For free flotation at rest, weight equals buoyant force, the weight of displaced liquid. "
                "Only the submerged volume displaces liquid. Compare liquid density with the entire object's "
                "average density, including enclosed air, rather than its material alone.")
    if _FAN.search(request) and _ROOM_COOLING.search(request):
        return ("Air circulation speeds sweat evaporation and can increase heat loss to cooler air. "
                "A fan circulating air in a closed room removes no heat. Its motor adds heat.")
    if _HYDRAULICS.search(request) and _PISTON.search(request):
        return ("An unchanged piston specifies its area, not a fixed force, pressure or stroke. "
                "For ideal hydraulics neglecting losses and elevation head, pressure is force divided by area. "
                "Select the balance from what the question actually holds fixed. Required input effort "
                "F_in = load * A_in/A_out. Available output force F_out = applied F_in * A_out/A_in. "
                "At a specified lift distance d_out, input stroke d_in = d_out * A_out/A_in. "
                "It grows with the output/input area ratio because the displaced fluid volumes match.")
    gauge = _GAUGE.search(request)
    if _SEALED.search(request) and _GAS_VESSEL.search(request) and (_STATE.search(request) or gauge):
        common = ("For each sealed ideal gas with no phase change, gas amount stays fixed. "
                  "Compare that gas with itself using P_final/P_initial = (T_final/T_initial) * (V_initial/V_final), "
                  "with absolute pressure and temperature. The vessels need not contain equal amounts. "
                  "Outside pressure is an independent condition. If unspecified, its initial value and whether it changed are unknown. ")
        if gauge:
            common += ("A differential gauge reads inside pressure minus its reference pressure. "
                       "Either side can change the reading. A gauge reading alone does not separate them. ")
        rigid = ("A rigid vessel fixes V, so internal pressure varies directly with absolute temperature. "
                 "The rigid wall can sustain a pressure difference; no pressure equality is implied.")
        flexible = ("A flexible wall can change V, so temperature alone cannot determine P_inside. "
                    "Inward collapse requires outside pressure greater than inside by enough to overcome wall resistance. "
                    "Use the final pressure difference as well as the initial pressures and wall behavior. "
                    "The same gas and starting temperature do not establish equal initial pressures. "
                    "Do not rank the pressures of separate vessels without the required initial and boundary conditions.")
        rigid_mentioned, flexible_mentioned = _RIGID.search(request), _FLEXIBLE.search(request)
        if rigid_mentioned and not flexible_mentioned:
            return common + rigid
        if flexible_mentioned and not rigid_mentioned:
            return common + flexible
        return common + rigid + " " + flexible
    return ""


def explanation_guidance(request):
    """Natural prose constraint for ordinary causal/quantitative explanations.
    No topic-specific rules, examples, output budget or mandatory second call.
    """
    if wants_json(request) or not _EXPLANATION.search(request):
        return ""
    return (" Explain the actual mechanism and distinguish what changes from what remains fixed. "
            "State only necessary assumptions; qualify missing conditions rather than inventing them. "
            "If using an equation, use one consistent relation, check units, and substitute into that same equation. "
            "Do not present an unrelated formula or categorical consequence unsupported by the stated conditions. "
            "Give the requested level of detail without repeating the conclusion.")
