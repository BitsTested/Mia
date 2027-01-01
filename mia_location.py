"""On-demand profile location. Only an explicit desktop action can contact an IP service."""
from datetime import datetime, timezone
import http.client
import json
import math
import os
import re
import subprocess
from pathlib import Path
from urllib.request import build_opener

from mia_awareness import local_question


def windows_fix():
    """Request the Windows location service, respecting the OS permission result."""
    if os.name != "nt":
        raise OSError("Windows location unavailable")
    import ctypes
    directory = ctypes.create_unicode_buffer(32768)
    if not 0 < ctypes.windll.kernel32.GetSystemDirectoryW(directory, len(directory)) < len(directory):
        raise OSError("No system directory")
    executable = Path(directory.value)/"WindowsPowerShell/v1.0/powershell.exe"
    script = """
$ErrorActionPreference='Stop'
Add-Type -AssemblyName System.Device
$w=New-Object System.Device.Location.GeoCoordinateWatcher
try {
    if (!$w.TryStart($false, [TimeSpan]::FromSeconds(5)) -or
        $w.Permission -ne 'Granted' -or $w.Status -ne 'Ready') {exit 1}
    $p=$w.Position
    if ($p.Location.IsUnknown) {exit 1}
    @($p.Location.Latitude,$p.Location.Longitude,$p.Location.HorizontalAccuracy,
      $p.Timestamp.ToUnixTimeSeconds()) | ConvertTo-Json -Compress
} finally { $w.Dispose() }
"""
    data = subprocess.check_output([str(executable), "-NoProfile", "-NonInteractive", "-Command", script],
                                   stderr=subprocess.DEVNULL, timeout=8, creationflags=subprocess.CREATE_NO_WINDOW)
    return parse_fix(json.loads(data))


def parse_fix(data):
    lat, lon, accuracy, stamp = data
    if not all(type(v) in (int, float) and math.isfinite(v) for v in data):
        raise ValueError("Unknown measurement")
    when = datetime.fromtimestamp(stamp, timezone.utc)
    if (not -90 <= lat <= 90 or not -180 <= lon <= 180 or accuracy <= 0 or
            not -5 <= (datetime.now(timezone.utc)-when).total_seconds() <= 120):
        raise ValueError("No recent fix")
    return f"{lat:.5f}, {lon:.5f} (±{math.ceil(accuracy)} m)", when.isoformat(timespec="seconds")


def _ip_once():
    from mia_maintenance import NoRedirect
    with build_opener(NoRedirect()).open("https://ipwho.is/?fields=success,city,region,country", timeout=5) as response:
        payload = response.read(4097)
    if len(payload)>4096:
        raise ValueError("Response too large")
    data = json.loads(payload)
    parts = [data.get(k) for k in ("city","region","country")] if isinstance(data,dict) else []
    if not parts or data.get("success") is not True or not all(
            isinstance(v,str) and re.fullmatch(r"[\w .,'’()-]{1,80}",v) and v.strip() for v in parts):
        raise ValueError("Unavailable")
    return ", ".join(dict.fromkeys(parts)), datetime.now(timezone.utc).isoformat(timespec="seconds")


def _state(awareness):
    return awareness.db.execute("SELECT mode,source,value,stamp FROM location_sample WHERE id=1").fetchone()


def _describe(awareness, es=False, *, fresh=False):
    row = _state(awareness)
    if row and row[1]:
        _, source, value, stamp = row
        label = ("Windows" if source=="windows" else ("IP aproximada" if es else "approximate IP"))
    else:
        loc = awareness.location()
        if not loc:
            return ("No hay ubicación configurada ni GPS confirmado." if es else
                    "No configured location or verified GPS fix.")
        label, value, stamp = "manual", loc["city"], loc["reported_at"]
    prefix = ("Lectura reciente" if es else "Recent reading") if fresh else (
        "Última ubicación guardada, sin verificar ahora" if es else "Last saved location, unverified now")
    return f"{prefix} ({label}, {stamp}) — {value}."


def configure(awareness, mode, *, owner, confirmed=False, es=False):
    """Desktop opt-in, never called by the model. Cached mode also suspends Windows updates."""
    if mode not in ("cached", "windows", "ip") or not owner or not confirmed:
        raise PermissionError("Confirm location settings in the owner profile.")
    if mode=="cached":
        with awareness.db:
            awareness.db.execute("UPDATE location_sample SET mode='cached' WHERE id=1")
        return _describe(awareness, es)
    try:
        value, stamp = windows_fix() if mode=="windows" else _ip_once()
    except (OSError, ValueError, TypeError, OverflowError, subprocess.SubprocessError, http.client.HTTPException):
        if mode=="windows":
            with awareness.db:
                awareness.db.execute("INSERT INTO location_sample(id,mode) VALUES(1,'windows') "
                                     "ON CONFLICT(id) DO UPDATE SET mode='windows'")
        return ("Sin lectura nueva. " if es else "No fresh reading. ") + _describe(awareness, es)
    with awareness.db:
        awareness.db.execute("INSERT OR REPLACE INTO location_sample VALUES(1,?,?,?,?)",
                             ("windows" if mode=="windows" else "cached",mode,value,stamp))
    return _describe(awareness, es, fresh=True)


def route(awareness, natural, n, language, *, owner=False):
    """Recognise bounded local requests before long-term memory capture."""
    if len(n)>200 or n.startswith("/"):
        return None
    if re.fullmatch(r"(?:what(?: is|'s) (?:my |the |our )?(?:local |system )?time ?zone|what time ?zone (?:am i|are we) in|"
                    r"cual es (?:mi |la |nuestra )?zona horaria|en que zona horaria (?:estamos|estoy))", n):
        es = "zona" in n
        now = datetime.now().astimezone()
        offset = now.strftime("%z")
        return ("es" if es else "en"), f"{now.tzname()} (UTC{offset[:3]}:{offset[3:]})."
    if re.fullmatch(r"(?:what (?:appointments|meetings) do i have|do i have (?:any )?(?:appointments|meetings)|"
                    r"que (?:citas|reuniones) tengo|tengo (?:citas|reuniones))(?: today| tomorrow| hoy| manana)?",n):
        if "tengo" in n:
            return "es", "Puedo consultar el calendario local, pero no tengo acceso a tu calendario personal ni a tus citas."
        return "en", "I can check the system calendar, but I don't have access to your personal calendar or appointments."
    if not re.search(r"\b(?:location|city|where|ubicacion|ciudad|donde|estoy en|i am in|i'm in)\b",n):
        return None
    set_city = re.fullmatch(r"(?:(?P<en>(?:please )?(?:remember|save|update|change|set) (?:that )?(?:(?:my|our) (?:current )?(?:location|city) (?:is|to)|i am in|i'm in))|"
                            r"(?:recuerda|guarda|actualiza|cambia) (?:que )?(?:(?:mi|nuestra) (?:ubicaci[oó]n|ciudad) (?:es|a)|estoy en)) (.+?)[.!]?",natural,re.I)
    if set_city and not re.search(r"[?¿;:]|\b(?:if|unless|si|instead|pero|then|and|y|or|o|maybe|quizas|not|no)\b",n):
        es = not set_city["en"]
        try:
            awareness.set_location(set_city[2])
        except ValueError:
            return ("es","Indica solo la ciudad y región.") if es else ("en","Please give only a city and region.")
        return ("es","Guardé la ciudad indicada: "+set_city[2]+".") if es else ("en","Saved your reported city: "+set_city[2]+".")
    if n in ("forget my location","forget my city","clear my location","olvida mi ubicacion","olvida mi ciudad"):
        awareness.clear_location()
        return ("es","Borré la ubicación guardada.") if n.startswith("olvida") else ("en","Cleared the saved device location.")
    query = local_question(n)
    last = bool(re.fullmatch(r"(?:what(?: is|'s) (?:my |the )?last known location|cual es (?:mi |la )?ultima ubicacion(?: conocida)?)",n))
    refresh = n in ("update my location","remember my location","refresh my location","actualiza mi ubicacion","recuerda mi ubicacion")
    if not (last or refresh or (query and query[0]=="location")):
        return None
    es = "ubicacion" in n if last or refresh else query[1]=="es"
    lang = "es" if es else "en"
    state = _state(awareness)
    if not last and not refresh and (not state or re.search(r"\b(?:configured|configure|configurada|report|reported|enter|set)\b",n)):
        return None  # Preserve the existing configured-city path.
    if owner and state and state[0]=="windows" and not last:
        return lang, configure(awareness,"windows",owner=owner,confirmed=True,es=es)
    if refresh:
        return lang, ("Elige Windows, IP o una ciudad en el menú." if es else "Choose Windows, approximate IP or a city in the menu.")
    return lang, _describe(awareness, es)
