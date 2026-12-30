"""Rebuild only the synthetic ten-turn prompt trace. No user data or model call."""
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import sys
from unittest.mock import Mock

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from mia_desktop_session import DesktopSession
from mia_rc_native import NativeModel

BANK = ROOT / "docs/roadmaps/evidence/096-rc"


def replay():
    cases, = json.loads((BANK / "session.json").read_bytes())
    attempts = list(map(json.loads, (BANK / "session/attempts.jsonl").read_text(encoding="utf8").splitlines()))
    assert len(cases) == len(attempts) == 10
    with TemporaryDirectory() as work:
        model = NativeModel("unused", "unused")
        model._connect = Mock()
        desktop = DesktopSession(Path(work) / "disposable.db", model=model, speech=object(), review_first=True)
        try:
            for question, row in zip(cases, attempts):
                assert question["id"] == row["id"]
                model._connect.reset_mock()
                frame = dict(message=dict(content=row["raw"]), done=True, done_reason="stop")
                model._connect.return_value = BytesIO(json.dumps(frame).encode()+b"\n")
                delivered = desktop.respond(question["question"], lambda *_: None)
                model._connect.assert_called_once()
                messages = json.loads(model._connect.call_args.args[0].data)["messages"]
                size = sum(len(m["content"].encode("utf8")) for m in messages)
                assert delivered["text"] == row["output"]
                assert size == row["metrics"]["prompt_content_bytes"], (question["id"],size)
                print(json.dumps(dict(id=row["id"],size=size,messages=messages),ensure_ascii=False))
        finally:
            desktop.close()
            model.close()


if __name__ == "__main__":
    replay()
