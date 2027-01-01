"""Use official Windows engines and a single synthetic test model cache."""
from contextlib import closing
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from time import perf_counter
from functools import partial
from urllib.error import URLError
from urllib.request import Request, build_opener, ProxyHandler

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from mia_desktop_session import DesktopSession
from mia_mind import LocalModel, NoRedirect
from mia_runtime import CPU_FALLBACK, LocalRuntime, _local_json
from mia_runtime_probe import PINNED_TAG
from tools.acquire_pinned_model import verify_cache
from tools.install_managed_ollama import CANDIDATE_VERSION, VERSION, install


def main():
    old_zip, new_zip, output = map(Path, sys.argv[1:])
    old = install(old_zip, home=Path.home())
    install(new_zip, home=Path.home(), version=CANDIDATE_VERSION)
    runtime = LocalRuntime()
    model = LocalModel(PINNED_TAG, cpu_threads=4, gpu_layers=0, stream=True)
    report = {}
    opener = build_opener(ProxyHandler({}), NoRedirect())
    progress = partial(print, flush=True)

    def request(prompt, budget, timeout=90):
        payload = {"model": PINNED_TAG, "stream": True, "options": {
            **CPU_FALLBACK, "temperature": 0.2, "seed": 42, "num_predict": budget,
        }, "messages": [{"role": "user", "content": prompt}]}
        return opener.open(Request("http://127.0.0.1:11434/api/chat",
                               data=json.dumps(payload).encode(),
                               headers={"Content-Type": "application/json"}), timeout=timeout)

    def frames(prompt, budget):
        started = perf_counter()
        with request(prompt, budget) as response:
            rows = [{"elapsed_seconds": perf_counter() - started, "frame": json.loads(line)}
                    for line in response]
        assert rows[-1]["frame"].get("done") is True
        return rows

    def save():
        output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    try:
        assert runtime.prepare(progress, allow_unbound_timeout=True) in ("ready", "missing_model"), runtime.detail
        assert runtime.verified_owned() and _local_json("version")["version"] == VERSION
        subprocess.run([str(old / "ollama.exe"), "pull", PINNED_TAG], check=True,
                       env={**os.environ, "OLLAMA_HOST": "127.0.0.1:11434"}, timeout=250)
        report["model"] = verify_cache(os.environ["OLLAMA_MODELS"])
        assert runtime.prepare(progress) == "ready"
        selected, detail = runtime.select_runtime_trial(True, model, progress)
        report["candidate_selection"] = {"success": selected, "detail": detail, "status": runtime.status}
        assert selected and runtime.runtime_trial, detail
        start = runtime.owned.pid
        assert _local_json("version")["version"] == CANDIDATE_VERSION
        assert not LocalRuntime().select_runtime_trial(True, model, print)[0]
        assert runtime.owned.pid == start
        report["external_ownership_refused"] = True
        report["frames"] = {}
        report["frames"]["capped"] = frames("Write a numbered list of ten planets or dwarf planets.", 2)
        assert report["frames"]["capped"][-1]["frame"]["done_reason"] == "length"
        report["frames"]["spanish_followup"] = frames("Responde únicamente con la palabra ámbar.", 16)
        report["frames"]["english_followup"] = frames("Reply with only the word lavender.", 16)
        for name, expected in (("spanish_followup", "ámbar"), ("english_followup", "lavender")):
            rows = report["frames"][name]
            content = [row for row in rows if row["frame"].get("message", {}).get("content")]
            assert content
            assert content[0]["elapsed_seconds"] + .05 >= rows[-1]["frame"]["prompt_eval_duration"] / 1e9
            text = "".join(row["frame"]["message"]["content"] for row in content).strip().rstrip(".")
            assert text.casefold() == expected, text
        with request("List one hundred places in complete sentences.", 128) as response:
            for line in response:
                event = json.loads(line)
                if event.get("message", {}).get("content"):
                    assert not event.get("done")
                    report["cancelled_partial"] = event
                    break
        assert "cancelled_partial" in report
        report["frames"]["after_disconnect"] = frames("Responde únicamente con la palabra cobre.", 16)
        text = "".join(row["frame"].get("message", {}).get("content", "")
                       for row in report["frames"]["after_disconnect"])
        assert text.strip().rstrip(".").casefold() == "cobre", text
        try:
            with closing(request("Write a lengthy fictional description of a mountain.", 32, timeout=.001)):
                pass
        except (TimeoutError, URLError) as error:
            cause = error.reason if isinstance(error, URLError) else error
            assert isinstance(cause, TimeoutError), error
            report["short_client_timeout"] = True
        else:
            raise AssertionError("The timeout probe did not time out")
        with tempfile.TemporaryDirectory() as directory:
            session = DesktopSession(Path(directory) / "fixture.sqlite3", model=model, speech=object())
            try:
                session.respond("Remember that my name is Rowan Pike.", print)
                owner = session.active_profile
                profile = session.create_profile("Synthetic isolated")["active"]
                session.respond("Remember that my name is Inez Mar.", print)
                assert "Inez Mar" in session.respond("¿Cómo me llamo?", print)["text"]
                session.switch_profile(owner)
                assert "Rowan Pike" in session.respond("What is my name?", print)["text"]
                session.switch_profile(profile)
                assert "Inez Mar" in session.respond("What is my name?", print)["text"]
                report["profile_isolation"] = True
            finally:
                session.close()
        report["candidate_snapshot"] = runtime.performance_snapshot(PINNED_TAG, requested_layers=0)
        assert report["candidate_snapshot"]["backend"] == "cpu"
        assert report["candidate_snapshot"]["runtime_verified_owned"]
        restored, detail = runtime.select_runtime_trial(False, model, progress)
        report["rollback_selection"] = {"success": restored, "detail": detail, "status": runtime.status}
        assert restored and _local_json("version")["version"] == VERSION, detail
        assert runtime.verified_owned() and runtime.owned.pid != start
        report["restored_standard_version"] = VERSION
        assert verify_cache(os.environ["OLLAMA_MODELS"]) == report["model"]
    finally:
        runtime.close()
        save()


if __name__ == "__main__":
    main()
