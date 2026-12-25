"""Validate synthetic CI evidence without exposing any application content."""
import json
from pathlib import Path
import sys
from meters import Report


def check(directory, commit):
    paths = sorted(directory.glob("measurements-*.json"))
    assert len(paths) == 2
    for first, path in zip((True, False), paths):
        report = json.loads(path.read_text())
        validated = Report(commit, True)
        for row in report["samples"]:
            validated.add(**row)
        assert report == validated.data
        def sample(event):
            return [row for row in report["samples"] if row["event"] == event]
        assert sample("panel")[0]["first_launch"] == first
        assert sample("engine")[0]["engine_ready"]
        assert sample("hardware")[0]["gpu_admitted"] is False
        assert len(sample("turn")) == 6 and all(
            t["success"] and t["owned"] and t["starts"] == t["requests"] == 1
            and t["rss_bytes"] and t["runner_cpu_s"] and t["cpu_backend_loaded"]
            and t["gpu_backend_loaded"] is False and t["gpu_requested"] == 0
            and t["first_internal_s"] and t["decode_tokens"] and t["seconds"] < 60
            for t in sample("turn"))
        assert sample("frame") and sample("frame")[0]["frames"] > 0
        assert len(sample("result")) == (4 if first else 1)
        assert all(t["success"] and t["approved_sprites"] for t in sample("result"))
        assert not sample("heard")
        if first:
            for language in ("english", "spanish"):
                recognition, = sample(language)
                assert recognition["synthetic"] and recognition["recognition_s"] > 0
                assert recognition["capture_s"] is None and recognition["synthesis_s"] > 0
            assert sample("playback")[0]["success"] is None


if __name__ == "__main__":
    check(Path(sys.argv[1]), sys.argv[2])
