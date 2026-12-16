"""No inference. Measure actual desktop payloads on a populated synthetic profile."""
import argparse
from contextlib import closing
from pathlib import Path
import json
import sys
import tempfile
from unittest.mock import patch

from compare import FOLLOW, PAIR


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    sys.path.insert(0, str(args.source.resolve()))
    from mia_desktop_session import DesktopSession
    from mia_mind import LocalModel, DEFAULT_MODEL
    model = LocalModel(DEFAULT_MODEL, ordinary_prompt=True)
    rows = []
    with tempfile.TemporaryDirectory() as home, closing(DesktopSession(
            Path(home)/"test.sqlite3", model=model, speech=object())) as session:
        for command in ("Remember that my favorite sport is tennis.", "Remember that my full name is Ivy Z. Vale.",
                        "/goal learn more about city parks", "/feedback Prefer everyday words.", "/calculate 5+3"):
            session.respond(command, lambda _: None)
        for lang, question in FOLLOW + PAIR + [("es","¿Qué sabes de mí?"), ("en","Who am I?")]:
            fixture = b'{"message":{"content":"A reply supplied only for request-size analysis."},"done_reason":"stop"}'
            with patch.object(model, "_read_chat", return_value=fixture) as send:
                result = session.respond(question, lambda _: None, voice_language=lang)
            row = dict(question=question)
            if send.called:
                raw = send.call_args.args[0].data
                row.update(bytes=len(raw), route=model.last_metrics["context_scope"],
                           reason=model.last_metrics.get("route_reason"),
                           groups=model.last_metrics["prompt_input_bytes"])
            else:
                row["local"]=result["text"]
            rows.append(row)
            print(question, row.get("bytes"), row.get("route", row.get("local")))
    args.output.write_text(json.dumps(rows,ensure_ascii=False,indent=2)+"\n",encoding="utf8")

if __name__=="__main__":
    main()
