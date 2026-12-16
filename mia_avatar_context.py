"""Small, deterministic avatar and local-calendar awareness helpers."""
from datetime import date, timedelta
import re

ACTIVITY = {
    "curls": ("some dumbbell curls—working my biceps", "unos curls con mancuernas, trabajando los bíceps"),
    "triceps": ("overhead triceps extensions", "extensiones de tríceps por encima de la cabeza"),
    "lateral_raises": ("some shoulder raises—working my lateral delts", "elevaciones laterales, trabajando los hombros"),
    "squats": ("some squats—working my glutes and quads", "sentadillas, trabajando los glúteos y los cuádriceps"),
    "cycling": ("a spin on my bike", "una vuelta en mi bici"),
}
def completed_activity(event):
    from mia_character import DIRECTIONS, APPROVED_ARM_CLIPS, APPROVED_EXERCISES
    if not isinstance(event, dict) or event.get("outfit") != "gym":
        return None
    clip, source, cycles = event.get("clip"), event.get("artwork"), event.get("cycles")
    if type(cycles) is not int or cycles < 1:
        return None
    from mia_animation_084 import SOURCE, MOTION_LENGTHS
    import mia_walk_1ef2 as walk_candidate
    import mia_walk_1ef7 as approved_walk
    if source == approved_walk.SOURCE and approved_walk.valid_state("gym", clip, 0):
        return {"clip": clip, "outfit": "gym", "artwork": source, "cycles": cycles}
    if source == walk_candidate.SOURCE and clip in walk_candidate.MOTION_LENGTHS:
        return {"clip":clip,"outfit":"gym","artwork":source,"cycles":cycles}
    if source == SOURCE and clip in MOTION_LENGTHS:
        return {"clip": clip, "outfit": "gym", "artwork": source, "cycles": cycles}
    expected = ("gym-gba" if clip in DIRECTIONS else
                "gym-arm-approved" if clip in APPROVED_ARM_CLIPS else
                "gym-exercises" if clip in APPROVED_EXERCISES else None)
    if expected is None or (expected != source and (clip, source) not in (("down", "gym-original-front"), ("squats", "gym-squats-anime"), ("curls", "gym-curls-anime"), ("lateral_raises", "gym-lateral-anime"), ("triceps", "gym-triceps-anime"), ("cycling", "gym-cycling-anime"))):
        return None
    return {"clip": clip, "outfit": "gym", "artwork": source, "cycles": cycles}

def activity_reply(clip, past, language):
    es = language == "es"
    if clip in ("down","up","left","right"):
        return ("¡Acabo de dar una caminata!" if es else "I just finished a walk!") if past else ("Estoy dando una caminata." if es else "I'm taking a walk.")
    if past and clip in ACTIVITY:
        en, spanish = ACTIVITY[clip]
        return "¡Acabo de hacer "+spanish+"!" if es and clip!="cycling" else ("¡Acabo de dar una vuelta en mi bici!" if es else "I just finished "+en+"!")
    current = {
        "curls": ("I'm doing dumbbell curls, working my biceps.", "Estoy haciendo curls con mancuernas."),
        "triceps": ("I'm doing overhead triceps extensions.", "Estoy haciendo extensiones de tríceps."),
        "lateral_raises": ("I'm doing lateral raises, working my shoulders.", "Estoy haciendo elevaciones laterales."),
        "squats": ("I'm doing squats, working my glutes and quads.", "Estoy haciendo sentadillas, trabajando los glúteos y cuádriceps."),
        "cycling": ("I'm riding my bike.", "Estoy montando bicicleta."),
        "idle": ("I'm standing here, ready to chat.", "Estoy aquí, lista para conversar."),
    }
    if not past and clip in current:
        return current[clip][int(es)]
    return ("Todavía no he registrado una actividad completada en esta sesión." if es else "I haven't recorded a completed activity in this session yet.") if past else ("No tengo confirmada la actividad actual." if es else "I'm not sure which activity is running.")

def holidays(year):
    """Actual calendar dates, not legal observed days or personal calendar events."""
    def nth(month, weekday, n):
        first = date(year,month,1)
        return first + timedelta(days=(weekday-first.weekday())%7+7*(n-1))
    may31=date(year,5,31)
    return {
        date(year,1,1):("New Year's Day","Año Nuevo"),
        nth(1,0,3):("Martin Luther King Jr. Day","Día de Martin Luther King Jr."),
        nth(2,0,3):("Presidents' Day","Día de los Presidentes"),
        may31-timedelta(days=may31.weekday()):("Memorial Day","Día de los Caídos"),
        **({date(year,6,19):("Juneteenth","Juneteenth")} if year>=2021 else {}),
        date(year,7,4):("Independence Day","Día de la Independencia de EE. UU."),
        nth(9,0,1):("Labor Day","Día del Trabajo"),
        nth(10,0,2):("Columbus Day","Día de Colón"),
        date(year,11,11):("Veterans Day","Día de los Veteranos"),
        nth(11,3,4):("Thanksgiving","Día de Acción de Gracias"),
        date(year,12,24):("Christmas Eve","Nochebuena"),
        date(year,12,25):("Christmas Day","Navidad"),
        date(year,12,31):("New Year's Eve","Nochevieja"),
    }

def calendar_context(today):
    days = holidays(today.year) | holidays(today.year+1)
    next_day = min(d for d in days if d>today)
    def item(d):
        en,es=days[d]
        return {"date":d.isoformat(),"en":en,"es":es}
    return {"today":item(today) if today in days else None,
            "next":item(next_day),"region":"US selected built-in holidays",
            "source":"OS local date and offline holiday rules; no personal calendar access"}


def federal_observed(year):
    """Usual Mon-Fri US federal schedule, not employer or local closure dates."""
    rows={}
    for d,names in holidays(year).items():
        if d.month==12 and d.day in (24,31):continue
        observed=d-timedelta(days=1) if d.weekday()==5 else d+timedelta(days=1) if d.weekday()==6 else d
        rows[observed]={"date":observed.isoformat(),"actual_date":d.isoformat(),"en":names[0],"es":names[1]}
    return rows

def observed_context(today):
    rows=federal_observed(today.year-1)|federal_observed(today.year)|federal_observed(today.year+1)
    return {"today":rows.get(today),"next":rows[min(d for d in rows if d>today)],
            "source":"usual US federal Monday-Friday schedule; not employer calendar"}


_MONTH = {
    name: month
    for names in (("january","february","march","april","may","june","july","august","september","october","november","december"),
                  ("enero","febrero","marzo","abril","mayo","junio","julio","agosto","septiembre","octubre","noviembre","diciembre"))
    for month, name in enumerate(names, 1)
}
_MONTH_PATTERN = "|".join(_MONTH)
_ISO = r"\d{4}-\d{2}-\d{2}"
_HOLIDAY_EN = re.compile(
    rf"what (?:is the )?(?:us )?(?P<federal>federal )?(?P<observed>observed )?holiday "
    rf"(?:is |falls )?on (?:(?P<iso>{_ISO})|(?P<month>{_MONTH_PATTERN}) (?P<day>\d{{1,2}}),? (?P<year>\d{{4}}))")
_HOLIDAY_ES = re.compile(
    rf"que feriado (?P<federal>federal )?(?P<observed>observado )?(?:es |cae )?"
    rf"el (?:(?P<iso>{_ISO})|(?P<day>\d{{1,2}}) de (?P<month>{_MONTH_PATTERN}) de (?P<year>\d{{4}}))")


def holiday_on_request(text):
    """Identify a complete date-specific holiday question using built-in US rules."""
    for pattern, language in ((_HOLIDAY_EN, "en"), (_HOLIDAY_ES, "es")):
        match = pattern.fullmatch(text)
        if not match:
            continue
        try:
            day = date.fromisoformat(match["iso"]) if match["iso"] else date(
                int(match["year"]), _MONTH[match["month"]], int(match["day"]))
        except ValueError:
            day = None
        return day, language, bool(match["federal"]), bool(match["observed"])
    return None


def holiday_on(day, *, federal=False, observed=False):
    """Return actual and observed dates separately, including across New Year."""
    if observed:
        rows = federal_observed(day.year - 1) | federal_observed(day.year) | federal_observed(day.year + 1)
        return rows.get(day)
    names = holidays(day.year).get(day)
    if names is None:
        return None
    federal_row = next((row for row in federal_observed(day.year).values()
                        if row["actual_date"] == day.isoformat()), None)
    if federal:
        return federal_row
    return federal_row or {"en": names[0], "es": names[1], "actual_date": day.isoformat(), "date": None}
