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
    (pattern(r"listen\w*|hear|microphone|recognition|microfono|oyes|escucha\w*|reconocimiento"),
     ("mic_enabled", "capture_verified", "recognition", "transcript_uncertain")),
    (pattern(r"tools?|access|capabilities|limitations|herramientas|acceso|acceder|capacidades|limitaciones"),
     ("tools", "permissions", "internet", "recognition", "memory")),
    (pattern(r"memory|memories|memoria|recuerdos|ram"), ("memory", "low_ram")),
    (pattern(r"restart\w*|reinici\w*|previous session|ultima sesion|shut down|uptime|apagada|version"),
     ("app", "previous_version", "previous_close_to_start_s", "uptime_s")),
    (pattern(r"locally|offline|internet|localmente|sin conexion|en linea"), ("internet", "local")),
)
_DIRECT = pattern(r"your|you|mia|tus?|esta[s]? usando|puedes|acabas|haces|tienes|oyes|usas|funcionas|estamos|ahora|estoy|"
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


def issue(answer, visible):
    """Check affirmative claims only. Unknown never grants a capability."""
    a = fold(answer).replace("’", "'")
    for clause in re.split(r"[.;?!\n]|\b(?:but|pero)\b",a):
        if re.search(r"\b(?:i can hear|i heard|i am listening through|te oigo|te escucho|puedo oirte)\b",clause):
            if visible.get("capture_observed") != "yes" or visible.get("mic_enabled") != "yes":
                return "unverified_capture"
        if (re.search(r"\b(?:i can|i am able to|puedo|tengo acceso a) (?:browse|access|use|navegar|acceder|usar) "
                      r"(?:the |a |en |a la |la )?(?:web|internet)\b",clause)
                and not re.search(r"\bno (?:puedo|tengo)\b",clause)):
            return "network_disabled"
        if visible.get("gpu_compute") != "yes" and re.search(
                r"\b(?:gpu (?:acceleration )?is (?:active|enabled|in use)|uso (?:tu |la )?gpu|"
                r"using (?:your |the )?(?:radeon|gpu|vulkan) (?:for|to)|la gpu esta activa)\b",clause):
            if not re.search(r"\b(?:no|not|whether|if|si)\b",clause):
                return "unsupported_gpu"
        if "loaded_model" in visible and visible["loaded_model"] == "unknown":
            if re.search(r"\b(?:i have .{0,48} loaded|my loaded model is|tengo cargado|modelo cargado es)\b",clause):
                return "unverified_model"
    return ""
