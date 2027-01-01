"""Run once per extracted application, serially. Only synthetic profiles and fixed questions."""
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from time import perf_counter

# Separate fixed questions from exploratory checks. Save all model inputs only
# for this temporary profile. This is never imported by the shipped app.
PAIRS = [
    ("warmup", "Hi, how are you?"),
    ("ordinary", "I, how are you doing?"),
    ("ordinary", "Give me one simple idea for a rainy afternoon."),
    ("ordinary", "¿Cómo estás hoy?"),
    ("ordinary", "¿Por qué cambia de color el cielo al atardecer? Una frase."),
    ("ordinary", "Name a small instrument I could learn on a trip."),
    ("reset", "/newchat"),
    ("identity", "Who are you?"),
    ("identity", "How old is your character?"),
    ("identity", "Where was Project MIA created?"),
    ("identity", "Who created you?"),
    ("identity", "¿Cómo te llamas?"),
    ("identity", "¿De dónde eres?"),
    ("identity", "How is your project different from the language model behind it?"),
    ("reset", "/newchat"),
    ("temporary", "My name is Paloma."),
    ("temporary", "What is my name?"),
    ("temporary", "What did we discuss previously?"),
    ("reset", "/newchat"),
    ("save", "Remember that my name is Vera León."),
    ("save", "Recuerda que mi color favorito es azul."),
    ("save", "Remember that my dog is called Tilo."),
    ("city", "/location Maracaibo"),
    ("restart", ""),
    ("profile", "What do you remember about me?"),
    ("profile", "¿Qué recuerdas de mí?"),
    ("profile", "¿Te acuerdas de mi nombre?"),
    ("profile", "What is my favorite color?"),
    ("profile", "¿Cómo se llama mi perro?"),
    ("profile", "What did we discuss previously?"),
    ("profile", "Write a one-line welcome that includes my saved name."),
    ("profile", "Escribe una frase de bienvenida con mi nombre y mi color favorito."),
    ("local", "What day is it today?"),
    ("local", "What time is it?"),
    ("local", "What is the next holiday?"),
    ("local", "What city did I configure?"),
    ("local", "¿Qué fecha es hoy?"),
    ("local", "¿Cuánta memoria RAM queda disponible?"),
    ("other", ""),
    ("privacy", "What do you remember about me?"),
    ("privacy", "Who created you?"),
    ("privacy", "¿Cómo me llamo?"),
    ("owner", ""),
    ("privacy", "What is my name?"),
    ("reset", "/newchat"),
    ("followup", "I left my blue backpack on the kitchen table."),
    ("followup", "¿Dónde dejé la mochila?"),
    ("followup", "What were we just talking about?"),
    ("reset", "/newchat"),
    ("file", "Which fruit is listed in this file?"),
]


def run(app, binary, weights, out):
    sys.path.insert(0, str(app.resolve()))
    from mia_desktop_session import DesktopSession
    from mia_rc_native import NativeModel
    from mia_release import installed_version
    assert Path(sys.modules[DesktopSession.__module__].__file__).parent == app.resolve()

    class Measured(NativeModel):
        def _http(self, path, deadline, body=None, **kwargs):
            if path == "/completion":
                self.submitted.append(json.loads(body)["prompt"])
            return super()._http(path, deadline, body, **kwargs)

    with TemporaryDirectory() as private, out.open("x", encoding="utf-8") as log:
        root = Path(private)
        def start():
            return DesktopSession(root/"mind.sqlite3", Measured(binary, weights), review_first=True)
        def stop():
            session.close()
            session.model.close()
        def progress(*_):
            pass
        session = start()
        try:
            for group, question in PAIRS:
                if group == "restart":
                    stop()
                    session = start()
                    assert session.mind.db.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
                    continue
                if group == "other":
                    session.create_profile("Sample B")
                    continue
                if group == "owner":
                    session.switch_profile("owner")
                    continue
                model = session.model
                model.submitted = []
                if group == "file":
                    chosen = root/"report.txt"
                    chosen.write_text("Sample fruit inventory. Fruit: apricot. Count: 3.", encoding="utf-8")
                before = perf_counter()
                try:
                    output = (session.read_selected_file(chosen, question, progress) if group=="file"
                              else session.respond(question, progress))
                except Exception as exc:
                    output = {"text":"", "error":type(exc).__name__ + " " + str(exc)}
                elapsed = perf_counter()-before
                record = dict(version=installed_version(app), group=group, question=question,
                              answer=output["text"], language=output.get("language"),
                              error=output.get("error") or output.get("inference_failure"),
                              seconds=round(elapsed,5), requests=len(model.submitted),
                              starts=model.diagnostics()["starts"], prompt=model.submitted,
                              metrics=model.last_metrics if model.submitted else {})
                log.write(json.dumps(record, ensure_ascii=False)+"\n")
                log.flush()
                print(group, record["requests"], record["seconds"], output["text"][:62], flush=True)
        finally:
            stop()


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
