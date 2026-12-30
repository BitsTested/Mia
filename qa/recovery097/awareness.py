"""Compare desktop dispatch with synthetic sensors and a temporary profile.

python -B qa/recovery097/awareness.py PATH_TO_096 PATH_TO_097 --out paired.json

Use a clean extraction of 5855e912cf433bed1b17484b923ec40930bd2cbe as PATH_TO_096.
A model handoff is recorded, never scored as a generated answer. No inference or microphone.
"""
import argparse
from datetime import datetime, timedelta, timezone
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch

VARIANTS = [
    ("What city did I configure?", "Foxtrot"),
    ("What time is it here?", "11:58"),
    ("Can you tell me what day of the week it is?", "Thursday"),
    ("When is the next holiday?", "2027-01-01"),
    ("How much battery is left?", "44%"),
    ("Is my battery charging?", "Battery charging: yes"),
    ("How much RAM is available?", "3.0 GiB"),
    ("What processor do I have?", "Fixture CPU"),
    ("Can you read a file?", "Read selected text file"),
    ("¿Cuánta batería me queda?", "44%"),
    ("¿Qué ciudad configuré?", "Foxtrot"),
    ("¿Cuál es el próximo día festivo?", "Año Nuevo"),
    ("¿Me dices qué hora es?", "11:58"),
    ("¿Cuánta memoria libre tengo?", "3.0 GiB"),
    ("¿Puedes leer mis archivos?", "Read selected text file"),
]
CONTROLS = [("What day is it today?", "Thursday"), ("What time is it?", "11:58"),
            ("What is the next holiday?", "2027-01-01"), ("¿Qué fecha es hoy?", "jueves")]
NEIGHBORS = ["Where are you from?", "What is my computer password?",
             "What time is it in Berlin?", "How much battery is left in my car?",
             "¿Cuándo es la fiesta de mi amigo?", "Translate 'What city did I configure?'"]


class Capture:
    foundation = native_rc = True

    def answer(self, message, context):
        self.fields = sorted(context)
        return "Dispatch marker."


def sample(app):
    sys.path.insert(0, str(app))
    from mia_desktop_session import DesktopSession
    from mia_release import installed_version

    stamp = datetime(2026, 12, 31, 23, 58, tzinfo=timezone(timedelta(hours=-5)))
    host = dict(processor="Fixture CPU", device="Fixture", operating_system="Fixture OS",
                logical_cpus=8, architecture="AMD64")
    power = dict(available_ram_bytes=3*2**30, ram_bytes=9*2**30, charging=True,
                 external_power=True, battery_percent=44)
    with TemporaryDirectory() as root, patch("mia_desktop_session.host_identity", return_value=host), \
            patch("mia_awareness.device_status", return_value=power), \
            patch("mia_awareness.environmental_status", return_value={}), \
            patch("mia_awareness.datetime") as location_clock, patch("mia_cognition.datetime") as now:
        now.now.return_value.astimezone.return_value = stamp
        location_clock.now.return_value.astimezone.return_value = stamp
        model = Capture()
        session = DesktopSession(Path(root)/"mind.sqlite3", model, object())
        rows = []
        try:
            session.respond("/location Foxtrot", lambda _: None)
            for q, expected in VARIANTS + CONTROLS + [(q, None) for q in NEIGHBORS]:
                model.fields = None
                result = session.respond(q, lambda _: None)
                if result.get("error") or result.get("inference_failure"):
                    raise RuntimeError(q)
                reply = result["text"] if model.fields is None else None
                row = dict(question=q, answer=reply)
                if model.fields is not None:
                    row["handed_to_model_with"] = model.fields
                if expected is not None:
                    row["direct_match"] = reply is not None and expected in reply
                rows.append(row)
        finally:
            session.close()
    files = ("mia_awareness.py", "mia_cognition.py", "mia_foundation.py", "mia_desktop_session.py")
    return dict(version=installed_version(app), sha256={p:sha256((app/p).read_bytes()).hexdigest() for p in files},
                variants_matched=sum(r["direct_match"] for r in rows[:len(VARIANTS)]),
                controls_matched=sum(r["direct_match"] for r in rows[len(VARIANTS):len(VARIANTS)+len(CONTROLS)]),
                rows=rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("baseline", type=Path)
    parser.add_argument("candidate", type=Path, nargs="?")
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    if args.candidate is None:
        print(json.dumps(sample(args.baseline.resolve())))
    else:
        report = {"protocol":"DesktopSession, synthetic clock, battery, RAM, city and CPU. No inference. "
                  "15 variants and 4 controls check expected substrings. 6 neighboring prompts are unscored."}
        for name, root in (("baseline", args.baseline), ("candidate", args.candidate)):
            report[name] = json.loads(subprocess.check_output(
                [sys.executable, "-IB", __file__, str(root.resolve())]))
        if not args.out:
            parser.error("provide --out for the paired report")
        args.out.write_text(json.dumps(report, ensure_ascii=False, indent=2)+"\n", encoding="utf-8")
