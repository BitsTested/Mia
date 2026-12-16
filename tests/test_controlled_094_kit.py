from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from qa.release_acceptance import controlled_update as kit


class ControlledKitTests(TestCase):
    def test_cache_discovery_rejects_an_incomplete_override_and_uses_the_managed_cache(self):
        with TemporaryDirectory() as path:
            home = Path(path)
            managed = home / ".mia" / "runtime" / "pinned-models"
            override = home / "configured-models"
            blob = sha256(b"synthetic blob").hexdigest()
            data = json.dumps({"config": {"digest": "sha256:" + blob, "size": 14}, "layers": []}).encode()
            for cache in (managed, override):
                manifest = cache.joinpath(*kit.MODEL_TAG_PATH)
                manifest.parent.mkdir(parents=True)
                manifest.write_bytes(data)
            (managed / "blobs").mkdir()
            (managed / "blobs" / ("sha256-" + blob)).write_bytes(b"synthetic blob")
            with patch.object(kit, "MODEL_MANIFEST", sha256(data).hexdigest()), \
                    patch.dict(kit.os.environ, {"OLLAMA_MODELS": str(override)}):
                self.assertEqual(kit.existing_model_cache(home), managed.resolve())
                self.assertFalse((override / "blobs").exists())

    def test_reopening_a_manual_rehearsal_preserves_data_and_uses_the_same_home(self):
        with TemporaryDirectory() as path:
            outer = Path(path)
            work = outer / "rehearsal"
            home = work / "home"
            home.mkdir(parents=True)
            (work / "app").mkdir()
            (home / "fixture-data").write_text("retained", encoding="utf-8")
            cache = outer / "model-cache"
            cache.mkdir()
            (work / "rehearsal.json").write_text(json.dumps({
                "application": "a" * 40, "model_cache": str(cache),
            }), encoding="utf-8")
            with patch.object(kit, "check_kit", return_value={
                "projection_commit": "a" * 40, "baseline_version": "0.9.3",
            }), patch.object(kit.subprocess, "run") as seed, \
                    patch.object(kit.subprocess, "Popen") as start, patch("builtins.print"):
                kit.launch(outer, work)
            seed.assert_not_called()
            self.assertEqual(Path(start.call_args.kwargs["env"]["USERPROFILE"]), home)
            self.assertEqual(Path(start.call_args.kwargs["env"]["OLLAMA_MODELS"]), cache.resolve())
            self.assertEqual((home / "fixture-data").read_text(encoding="utf-8"), "retained")
