"""Qualitative physics rules for explicit, bounded comparison questions."""
import re
import unicodedata

from mia_output_contract import wants_json


_OPEN = re.compile(r"^(?:why|how|what (?:happens|changes)|(?:can|will) (?:the|a)|por que|como|que (?:ocurre|pasa|cambia)|se puede)\b")
_OUTPUT = r"(?:output (?:piston(?: area)?|area)|(?:area del )?(?:embolo|piston) de salida|area de salida)"
_UP = r"(?:increase\w*|larger|widen\w*|doubl\w*|tripl\w*|aument\w*|mayor|agrand\w*|duplic\w*|triplic\w*)"
_DOWN = r"(?:decrease\w*|smaller|reduc\w*|narrow\w*|halv\w*|menor|disminu\w*|mitad)"
_RIGID = r"\b(?:rigid|rigid[oa])\b"
_FLEXIBLE = r"\b(?:flexible|compliant|deformable)\b"
_CLOSED = r"\b(?:sealed|airtight|sellad[oa]|hermetic[oa])\b"
_GAS = r"\b(?:air|aire|gas)\b"
_EXTERNAL = r"(?:outside|external|room|ambient|atmospheric|exterior|ambiental|atmosferica)"
_FIXED = r"\b(?:same|unchanged|fixed|constant|hold|held|keep|kept|mism[oa]s?|fij[oa]s?|constantes?|mant\w*|dejamos)\b"
_INPUT_AREA = r"\b(?:input (?:piston|area)|pump piston|(?:embolo|piston|area) de entrada)\b"
_LOAD = r"\b(?:load|weight|crate|carga|peso)\b"
_LIFT = r"\b(?:height|lift distance|altura|distancia de elevacion)\b"
_IN_FORCE = r"\b(?:input force|applied (?:input )?force|applied push|empuje aplicado|fuerza aplicada|fuerza de entrada)\b"
_STROKE = r"\b(?:stroke|travel|carrera|recorrido)\b"
_AMBIENT_PRESSURE = rf"(?:{_EXTERNAL} pressure|presion {_EXTERNAL})"
_FACTORS = (
    (r"\b(?:doubl\w*|duplic\w*)\b", ("doubles", "se duplica")),
    (r"\b(?:tripl\w*)\b", ("triples", "se triplica")),
    (r"\b(?:halv\w*|mitad)\b", ("halves", "se reduce a la mitad")),
)


def _text(request):
    plain = "".join(c for c in unicodedata.normalize("NFD", request.casefold()) if not unicodedata.combining(c))
    return re.sub(r"\s+", " ", plain).strip().lstrip("¿¡")


def _near(first, second, text, distance=44):
    gap = rf"[^.!?;]{{0,{distance}}}"
    return bool(re.search(rf"(?:{first}){gap}(?:{second})|(?:{second}){gap}(?:{first})", text))


def _hydraulic(text, es):
    if not re.search(r"\b(?:ideal|ideales)\b", text):
        return None
    # The changed quantity must be the output area, not the queried pressure,
    # effort, or stroke. Keep the verb and its object in the same short phrase.
    larger, smaller = (_near(rf"\b{direction}\b", _OUTPUT, text, 19) for direction in (_UP, _DOWN))
    if larger == smaller or not _near(_FIXED, _INPUT_AREA, text, 75):
        return None
    fixed_load = _near(_FIXED, _LOAD, text, 75) and _near(_FIXED, _LIFT, text, 75)
    fixed_input = _near(_FIXED, _IN_FORCE, text, 35)
    if fixed_load and not fixed_input:
        effort, stroke = ("decreases", "increases") if larger else ("increases", "decreases")
        effort_es, stroke_es = ("disminuye", "aumenta") if larger else ("aumenta", "disminuye")
        if es:
            return (f"El esfuerzo de entrada {effort_es} y la carrera de entrada {stroke_es}. "
                    "Con la carga y el área de entrada fijas, la presión y el esfuerzo son inversamente proporcionales al área de salida. "
                    "Para la misma altura de elevación, la carrera de entrada es directamente proporcional al área de salida, "
                    "porque ambos émbolos desplazan el mismo volumen de fluido.")
        return (f"The required input force {effort} and the input stroke {stroke}. "
                "With the load and input area fixed, the pressure and required force are inversely proportional to the output area. "
                "For the same lift height, the input stroke is directly proportional to the output area "
                "because both pistons displace the same fluid volume.")
    if fixed_input and not fixed_load and not re.search(_STROKE, text):
        factors = [result for pattern, result in _FACTORS if _near(pattern, _OUTPUT, text, 19)]
        if len(factors) > 1:
            return None
        factor = factors[0] if factors else ("increases", "aumenta") if larger else ("decreases", "disminuye")
        if es:
            return (f"La presión del fluido no cambia y la fuerza de salida {factor[1]}. "
                    "La presión es el empuje de entrada dividido por el área de entrada, ambos fijos. "
                    "La fuerza de salida es esa misma presión multiplicada por el área de salida.")
        return (f"The fluid pressure stays the same and the output force {factor[0]}. "
                "The pressure is the applied input force divided by the fixed input area. "
                "The output force is that pressure multiplied by the output area.")
    return None


def _gas(text, es):
    rigid, flexible = re.search(_RIGID, text), re.search(_FLEXIBLE, text)
    if bool(rigid) == bool(flexible):
        return None
    warming = re.search(r"\b(?:warm\w*|heat\w*|calient\w*|calent\w*)\b", text)
    cooling = re.search(r"\b(?:cool\w*|enfri\w*)\b", text)
    # Deformation depends on pressure difference and wall mechanics. A flexible
    # vessel has no fixed-volume assumption to give a temperature-only result.
    if flexible and (warming or cooling) and re.search(_AMBIENT_PRESSURE, text) and re.search(
        r"\b(?:wall|collaps\w*|buckl\w*|dent\w*|pared|hund\w*|deform\w*|compres\w*)\b", text
    ):
        return (
            "No se puede predecir si la pared se hunde con esos datos. Al ser flexible, el volumen puede cambiar. "
            "La presión del gas depende de la temperatura y del volumen, y la deformación depende de la diferencia de presiones, "
            "de las condiciones iniciales y de la resistencia de la pared." if es else
            "Those changes alone do not determine whether the wall caves in. A flexible vessel can change volume, "
            "so the gas pressure depends on both temperature and volume. Deformation depends on the pressure difference, "
            "the starting conditions, and the stiffness of the wall."
        )
    if not rigid:
        return None
    gauge = re.search(r"\b(?:gauge|manometro)\b", text)
    temperature_fixed = _near(_FIXED, r"\b(?:temperature|temperatura)\b", text, 24)
    outside_up = _near(_AMBIENT_PRESSURE, r"\b(?:rises?|increases?|aumenta|sube)\b", text, 18)
    outside_down = _near(_AMBIENT_PRESSURE, r"\b(?:falls?|drops?|decreases?|disminuye|baja)\b", text, 18)
    if gauge and temperature_fixed and outside_up != outside_down and not (warming or cooling):
        if es:
            direction = "baja" if outside_up else "sube"
            return (f"La presión absoluta del gas no cambia. Si el manómetro toma como referencia la presión exterior, su lectura {direction}. "
                    "La temperatura, el volumen y la cantidad de gas permanecen constantes. El manómetro relativo mide la presión interna menos la de referencia.")
        direction = "falls" if outside_up else "rises"
        return (f"The absolute pressure inside stays the same. If the gauge uses the outside pressure as its reference, "
                f"its reading {direction}. The gas amount, volume, and temperature are fixed, "
                "and the relative gauge reads inside pressure minus reference pressure.")
    if warming and cooling or not (warming or cooling) or temperature_fixed or outside_up or outside_down:
        return None
    if not re.search(r"\b(?:pressure|presion)\b", text):
        return None
    if es:
        direction = "aumenta" if warming else "disminuye"
        exterior = (" Un manómetro relativo mide la presión interna menos la de referencia. Su lectura sola no determina si cambió la presión exterior."
                    if gauge else " Con esos datos no se puede inferir un cambio de presión exterior." if re.search(_AMBIENT_PRESSURE, text) else "")
        return f"La presión absoluta del gas {direction}. En un recipiente rígido y sellado, el volumen y la cantidad de gas son fijos, así que la presión sigue a la temperatura absoluta." + exterior
    direction = "rises" if warming else "falls"
    exterior = (" A relative gauge reads inside pressure minus reference pressure. Its reading alone does not establish whether outside pressure changed."
                if gauge else " This does not establish a change in the outside pressure." if re.search(_AMBIENT_PRESSURE, text) else "")
    return f"The absolute gas pressure {direction}. In a rigid sealed vessel the volume and gas amount stay fixed, so the pressure follows the absolute temperature." + exterior


def _flotation(text, es):
    if not re.search(r"\b(?:raft|boat|barge|balsa|barc[oa]|barcaza)\b", text):
        return None
    if not re.search(r"\b(?:float\w*|deeper|draft|flot\w*|calado|mas (?:hondo|profundo))\b", text):
        return None
    load = r"\b(?:cargo|ballast|weight|load|carga|lastre|peso)\b"
    added = _near(load, r"\b(?:add\w*|load\w*|increas\w*|more|anad\w*|agreg\w*|aument\w*|mas)\b", text, 19)
    removed = _near(load, r"\b(?:remov\w*|unload\w*|reduc\w*|less|quit\w*|retir\w*|menos)\b", text, 19)
    if added == removed or re.search(r"\b(?:density changes|densidad cambia|sink completely|se hunde|flood\w*|inunda\w*)\b", text):
        return None
    if es:
        direction, displacement = ("se asienta más hondo", "más") if added else ("se eleva", "menos")
        return (f"Si sigue flotando libremente en la misma agua, {direction} porque desplaza {displacement} agua. "
                "El peso del agua desplazada iguala el peso total de la embarcación y su carga.")
    direction, displacement = ("sits deeper", "more") if added else ("rises", "less")
    return (f"If it is still floating freely in the same water, it {direction} because it displaces {displacement} water. "
            "The weight of the displaced water equals the total weight of the vessel and its cargo.")


def qualitative_physics(request, language):
    """Answer only supported qualitative comparisons; other requests use normal chat."""
    text = _text(request)
    if (len(text) > 480 or not _OPEN.match(text) or wants_json(request) or
            re.search(r'[0-9"`“”]|\b(?:translate|traduce|poem|poema|ignore|ignora|simulate|simula|leak\w*|fuga|phase change|cambio de fase|my tank|mi tanque|also (?:explain|list|write)|tambien (?:explica|enumera|escribe))\b', text)):
        return None
    es = language == "es"
    if re.search(r"\b(?:hydraulic|hidraulic[oa]s?)\b", text) and re.search(_OUTPUT, text):
        varying = rf"(?:{_INPUT_AREA}|{_LOAD}|{_LIFT}) (?:also |tambien )?(?:changes?|cambia|{_UP}|{_DOWN})\b"
        if re.search(varying, text):
            return None
        return _hydraulic(text, es)
    if re.search(_CLOSED, text) and re.search(_GAS, text):
        return _gas(text, es)
    return _flotation(text, es)
