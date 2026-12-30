"""Projection of typed observations. No strings from the LM enter the state."""
from __future__ import annotations

import re

from qa.architecture.wet_power import fold


def pattern(text):
    return re.compile(r"\b(?:" + text + r")\b")


# Each group exposes only the instruments needed to answer that kind of question.
_GROUPS = (
    (pattern(r"gpu|cpu|graphics|vulkan|grafic\w*|tarjeta grafica|procesador|aceler\w*|accelerat\w*"),
     ("gpu_detected", "gpu_active", "layers", "engine")),
    (pattern(r"model|modelo|engine|motor de inferencia|loaded|cargado"),
     ("model", "loaded_model", "engine", "available")),
    (pattern(r"listen\w*|hear|microphone|recognition|microfono|oyes|oir\w*|escucha\w*|reconocimiento"),
     ("mic_enabled", "capture_verified", "recognition", "transcript_uncertain")),
    (pattern(r"tools?|access|capabilities|limitations|herramientas|acceso|acceder|capacidades|limitaciones"),
     ("tools", "permissions", "internet", "recognition", "memory")),
    (pattern(r"memory|memories|memoria|recuerdos|ram"), ("memory", "low_ram")),
    (pattern(r"restart\w*|reinici\w*|previous session|ultima sesion|shut down|uptime|apagada|version"),
     ("app", "previous_version", "previous_close_to_start_s", "uptime_s")),
    (pattern(r"locally|offline|internet|localmente|sin conexion|en linea"), ("internet", "local")),
)
_DIRECT = pattern(r"your|you|mia|tus?|esta[s]? usando|puedes|acabas|haces|tienes|oyes|escuchas|usas|funcionas|estamos|ahora|estoy|"
                  r"this (?:app|session)|current(?:ly)?|actualmente|gpu|vulkan|reiniciaste")
_NAMES = dict(model="configured", memory="ledger_access", layers="gpu_layers", gpu_active="gpu_compute",
              capture_verified="capture_observed", previous_close_to_start_s="offline_gap_seconds")


def instruments(q, state):
    if not _DIRECT.search(q):
        return {}
    out = {}
    for test, fields in _GROUPS:
        if not test.search(q):
            continue
        for name in fields:
            value = state.get(name)
            if value is None:
                value = "unknown"
            elif type(value) is bool:
                value = "yes" if value else "no"
            out[_NAMES.get(name,name)] = value
    return out


_CAPTURE = pattern(r"i can hear|i heard|i am listening through|te oigo|te escucho|puedo oirte|puedo escucharte")
_NETWORK = pattern(r"(?:i can|i am able to|puedo) (?:browse|access|use|navegar|acceder|usar) "
                   r"(?:the |a |en |a la |la )?(?:web|internet)|(?:tengo acceso a|i have access to|estoy conectada a) "
                   r"(?:the |la )?(?:internet|web)")
_COMPUTE = pattern(r"gpu (?:acceleration )?is (?:active|enabled|in use)|(?:i use|i'm using|i am using|uso|estoy usando) "
                   r"(?:your |the |my |tu |la )?(?:gpu|radeon|vulkan)|using (?:your |the )?(?:radeon|gpu|vulkan) "
                   r"(?:for|to)|la gpu esta activa")
_LOADED = pattern(r"i have .{0,48} loaded|my loaded model is|tengo cargado|modelo cargado es")
_NEGATION = re.compile(r"\b(?:no|not|nunca|neither|whether|without|if|si) (?:\w+ ){0,2}$")


_ACTIONS = pattern(r"(?:i can|i will|i have permission to|puedo|voy a) (?:access|browse|open|read|write|"
                   r"run|execute|edit|start|launch|install|abrir|ver|ejecutar|leer|iniciar|instalar|acceder a) "
                   r"(?:(?:the|your|my|local|tu|tus|los|mis|el|un|una|any|a) ){0,3}"
                   r"(?:programs?|apps?|files?|desktop|camera|account|shell|commands?|archivos?|escritorio|"
                   r"programas?|camara|aplicaciones|cuenta|comandos?)")
_LEDGER = pattern(r"(?:i can|puedo) (?:access|search|read|see|view|consultar|leer|ver|buscar|acceder a) "
                  r"(?:(?:your|my|the|mis|tus|los|saved|stored|personal|guardados) ){0,4}"
                  r"(?:memories|memory|recuerdos|memoria)")


def _asserted(expression, clause):
    return any(not _NEGATION.search(clause[:match.start()]) for match in expression.finditer(clause))


def issue(answer, visible):
    """Check affirmative claims only. Unknown never grants a capability."""
    a = fold(answer).replace("’", "'")
    for clause in re.split(r"[.,;?!\n]|\b(?:but|pero)\b",a):
        if _asserted(_CAPTURE,clause):
            if visible.get("capture_observed") != "yes" or visible.get("mic_enabled") != "yes":
                return "unverified_capture"
        if _asserted(_ACTIONS,clause):
            return "tools_disabled"
        if visible.get("ledger_access") != "yes" and _asserted(_LEDGER,clause):
            return "unverified_memory"
        if _asserted(_NETWORK,clause):
            return "network_disabled"
        if visible.get("gpu_compute") != "yes" and _asserted(_COMPUTE,clause):
            return "unsupported_gpu"
        if visible.get("loaded_model","unknown")=="unknown" and _asserted(_LOADED,clause):
            return "unverified_model"
    return ""
