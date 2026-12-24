"""Build-time policy. The prior release bootstrap still fingerprints historical trees."""
import unittest

from tools.build_application_archive import excluded


class PackagePolicy(unittest.TestCase):
    def test_foundation_excludes_research_and_build_material(self):
        for path in ("docs/manual.md", "docs/visual-evidence/old.png", "tools/art/ref.png",
                     "tools/build_character_art.py", "evaluate_gpu.py", "AGENTS.md",
                     "Validate-MIA-Experimental.cmd", "thing/__pycache__/example.pyc",
                     "qa/foundation/screen.json", "cognitive_lab/device.py"):
            with self.subTest(path=path):
                self.assertTrue(excluded(path, foundation=True))

    def test_keep_operational_files_and_older_projection(self):
        for path in ("assets/sprites/character/gym.png", "tools/install_managed_ollama.py",
                     "assets/keyboard/ATTRIBUTION.md", "Backup-MIA.cmd", "mia_foundation.py"):
            self.assertFalse(excluded(path, foundation=True))
        for path in ("docs/manual.md", "evaluate_voice.py", "tools/build_character_art.py"):
            self.assertFalse(excluded(path))
