"""Run actual Windows dependency download, verification, owned startup and reuse."""
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from threading import Event
from time import perf_counter

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from mia_installation import prepare
from tools.install_managed_ollama import verify_candidate


def main(output, *, exercise=None):
    rows = {}
    # The runner's default home is disposable. Keep this test's model and
    # runtime separate even from other workflow jobs and avoid duplicate pulls.
    with TemporaryDirectory(prefix="mia-native-install-") as tmp:
        home = Path(tmp)
        original_home = os.environ["USERPROFILE"]
        original_models = os.environ.get("OLLAMA_MODELS")
        os.environ["USERPROFILE"] = str(home)
        os.environ["OLLAMA_MODELS"] = str(home / ".mia" / "runtime" / "pinned-models")
        try:
            stage = None
            started = perf_counter()
            def progress(label, *_):
                nonlocal stage
                if label != stage:
                    print(label, flush=True)
                    stage = label
            prepare(ROOT, "a" * 40, progress, Event(), home=home)
            receipt = home / ".mia" / "installation" / ("ready-" + "a" * 40 + ".json")
            rows["clean_setup"] = json.loads(receipt.read_text(encoding="utf-8"))
            rows["clean_seconds"] = round(perf_counter()-started, 3)
            rows["x64_runtime_verified"] = verify_candidate(home).is_file()
            started = perf_counter()
            prepare(ROOT, "b" * 40, progress, Event(), home=home)
            receipt = home / ".mia" / "installation" / ("ready-" + "b" * 40 + ".json")
            rows["reused_verified_model_cache"] = json.loads(receipt.read_text(encoding="utf-8"))["model_mode"] == "standard"
            rows["reuse_seconds"] = round(perf_counter()-started, 3)
            assert rows["reused_verified_model_cache"]
            if exercise:
                output.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")
                exercise(home, Path(os.environ["OLLAMA_MODELS"]))
        finally:
            if original_models is None:
                os.environ.pop("OLLAMA_MODELS", None)
            else:
                os.environ["OLLAMA_MODELS"] = original_models
            os.environ["USERPROFILE"] = original_home
    output.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
