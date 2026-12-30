"""Hosted Linux only. Run python -I -B qa/recovery097/tk097.py > tk097.json.

Provide an extracted application and its local build receipt in candidate/
under /dev/shm/mia097, plus the same b13171 CPU and Qwen control as desktop.py.
No physical input, audio output, network update check or installation.
"""
from hashlib import sha256
from importlib.machinery import SourceFileLoader
from importlib.util import module_from_spec, spec_from_loader
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import monotonic, sleep
from zipfile import ZipFile

BASE = Path("/dev/shm/mia097")
EXE = Path("/tmp/mia-1ef3-native/llama-b13171/llama-server")
WEIGHTS = Path("/tmp/mia-1ef3-model/blobs/sha256-85e4a5b7b8ef0e48af0e8658f5aaab9c2324c76c1641493f4d1e25fce54b18b9")
XVFB = Path("/tmp/mia-native-display/usr/bin/Xvfb")
FIRST = [
    "Hi, how are you?", "Who are you?", "How old is your character?",
    "Where was Project MIA created?", "Who created you?", "¿Cómo te llamas?", "¿De dónde eres?",
    "Remember that my name is Vera León.", "Recuerda que mi color favorito es azul.",
    "/location Maracaibo", "What is my name?",
]
REOPEN = [
    "¿Cómo me llamo?", "What is my favorite color?", "What do you remember about me?",
    "¿Qué recuerdas de mí?", "What did we discuss previously?", "What day is it today?",
    "What time is it?", "What is the next holiday?", "What city did I configure?", "¿Qué fecha es hoy?",
]


def session(app, prompts):
    started = monotonic()
    sys.path.insert(0, str(app))
    import tkinter as tk
    from mia_rc_native import NativeModel
    loader = SourceFileLoader("desktop", str(app / "mia_desktop.pyw"))
    desktop = module_from_spec(spec_from_loader(loader.name, loader))
    loader.exec_module(desktop)
    model = NativeModel(EXE, WEIGHTS)
    root = tk.Tk()
    errors, rows = [], []

    def failed(kind, error, trace):
        errors.append(error.with_traceback(trace))
        root.quit()
    root.report_callback_exception = failed
    ui = desktop.App(root, check_on_start=False, runtime=model)
    stage, child, sent, before = "choose", None, None, None
    evidence = {"turns": rows}

    def tick():
        nonlocal stage, child, sent, before
        if monotonic() - started > 150:
            raise TimeoutError(stage)
        if ui.busy:
            root.after(20, tick)
            return
        root.update_idletasks()
        if stage == "choose":
            assert root.winfo_viewable() and ui.build_version == "0.9.7"
            assert ui.runtime_state == "ready" and model.owned() and not ui.profile_selected
            child = model.proc
            evidence.update(title=root.title(), profile_picker_s=monotonic() - started)
            ui.profile_box.set("Owner")
            ui.profile_box.event_generate("<<ComboboxSelected>>")
            stage = "select"
        elif stage == "select":
            assert ui.profile_selected and ui.active_id == "owner"
            assert ui.language.get() == "auto" and ui.selected_voice == "Dora" and ui.regional_voice_enabled
            assert ui.spoken.get() == (prompts is FIRST)
            evidence.update(asr=ui.language.get(), initial_auto_speak=ui.spoken.get(),
                            voice=ui.selected_voice, regional_voice=ui.regional_voice_enabled)
            if ui.spoken.get():
                ui.spoken_box.invoke()
            stage = "send"
        elif stage == "send":
            assert not ui.spoken.get() and ui.send_button.winfo_viewable() and ui.entry.winfo_viewable()
            before = model.diagnostics()["requests"]
            ui.entry.insert(0, prompts[len(rows)])
            sent = monotonic()
            ui.send_button.invoke()
            assert ui.busy and ui.current_job == "respond"
            stage = "read"
        elif stage == "read":
            elapsed = monotonic() - sent
            prompt = prompts[len(rows)]
            assert model.proc is child and model.owned()
            count = model.diagnostics()["requests"] - before
            assert count == int(prompt == FIRST[0]), (prompt, count)
            ranges = ui.chat.tag_ranges("assistant")
            assert len(ranges) == 2 * (len(rows) + 1)
            start, end = ranges[-2:]
            answer = ui.chat.get(start, end).rstrip("\n")
            assert answer and prompt in ui.chat.get("1.0", "end")
            assert ui.chat.bbox(f"{end} - 2 chars") is not None
            command = prompt.startswith("/")
            if not command:
                assert ui.replay_reply and ui.replay_reply["text"] == answer
            if count:
                assert model.last_metrics["eval_count"] and not model.last_metrics["output_rejection"]
            rows.append(dict(prompt=prompt, answer=answer, requests=count, idle_s=elapsed,
                             language=None if command else ui.replay_reply["language"],
                             visible_s=None if command else ui.last_visible_text_seconds,
                             internal_s=model.last_metrics["http_first_text_seconds"] if count else None))
            if len(rows) == len(prompts):
                evidence["runtime"] = model.diagnostics()
                stage = "closing"
                ui.close()
                return
            stage = "send"
        root.after(20, tick)

    try:
        root.after(20, tick)
        root.mainloop()
        if errors:
            raise errors[0]
        ui.worker.thread.join(10)
        assert stage == "closing" and ui.closing and not ui.worker.thread.is_alive() and child.poll() is not None
        evidence["closed"] = True
        return evidence
    finally:
        if ui.worker.thread.is_alive():
            ui.worker.submit("close")
            ui.worker.thread.join(10)
        model.close()


def main():
    assert sys.platform == "linux" and __debug__ and not BASE.is_symlink()
    package = BASE / "candidate"
    info = json.loads((package / "package-report.json").read_text())
    app = package / ("Mia-" + info["projection_commit"])
    if len(sys.argv) == 2:
        home = Path.home()
        assert home.parent == BASE and home.name.startswith("tk097-") and Path.cwd() == app
        assert os.environ["DISPLAY"] == ":209"
        def local_only(event, args):
            if event == "socket.connect" and isinstance(args[1], tuple) and args[1][0] != "127.0.0.1":
                raise PermissionError("No external connections during the hosted desktop test")
        sys.addaudithook(local_only)
        phase = sys.argv[1]
        data = session(app, {"first": FIRST, "reopen": REOPEN}[phase])
        (home / (phase + ".json")).write_text(json.dumps(data))
        return
    archive = package / "application.zip"
    assert sha256(archive.read_bytes()).hexdigest() == info["archive_sha256"]
    with ZipFile(archive) as z:
        assert {p.relative_to(package).as_posix(): sha256(p.read_bytes()).digest()
                for p in app.rglob("*") if p.is_file()} == {
            row.filename: sha256(z.read(row)).digest() for row in z.infolist() if not row.is_dir()}
    result = {k: info[k] for k in ("source", "projection_commit", "archive_sha256")}
    result["scope"] = "Linux Xvfb, typed inputs, no physical display, speech or production profiles."
    with TemporaryDirectory(dir=BASE, prefix="tk097-") as name:
        env = dict(HOME=name, TMPDIR=name, DISPLAY=":209", PATH=os.defpath, LANG="C.UTF-8")
        display = subprocess.Popen([XVFB, ":209", "-screen", "0", "1440x900x24", "-nolisten", "tcp"], env=env)
        try:
            sleep(1)
            assert display.poll() is None
            for phase in ("first", "reopen"):
                subprocess.run([sys.executable, "-I", "-B", Path(__file__).resolve(), phase],
                               env=env, cwd=app, check=True, timeout=180, stdout=sys.stderr)
                result[phase] = json.loads((Path(name) / (phase + ".json")).read_text())
        finally:
            display.terminate()
            display.wait(timeout=10)
    assert "Vera León" in result["first"]["turns"][-1]["answer"]
    assert "Vera León" in result["reopen"]["turns"][0]["answer"]
    assert "blue" in result["reopen"]["turns"][1]["answer"]
    print(json.dumps(result, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
