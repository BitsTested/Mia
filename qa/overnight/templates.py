"""Audit captured production prompts against the pinned GGUF template. No token generation."""
from contextlib import closing
from hashlib import sha256
import json
from pathlib import Path
import sys

from mia_rc_native import _chatml
from qa.architecture.backend_pair import verify, sha
from qa.overnight.review import joined
from qa.selection.run import Comparison


def inspect(native,store,folder):
    gguf=verify(store)
    with closing(Comparison(native,gguf,"q3")) as runner:
        if runner.ensure_ready() != "ready":
            raise RuntimeError("Native template service unavailable")
        print(json.dumps(dict(native=sha(native),gguf=sha(gguf),settings=runner.diagnostics()["options"])))
        cache={}
        for panel in ("target","controls","transfer","stress"):
            for r in joined(folder/panel,panel):
                if r["calls"]!=1:
                    raise ValueError("Need one real captured request")
                messages=r["request"]["messages"]
                actual=r["request"]["prompt"]
                app=_chatml(messages, embedded=True)
                digest=lambda text:sha256(text.encode("utf8")).hexdigest()
                if app not in cache:
                    cache[app]=runner.render(messages,embedded=True)
                rendered=cache[app]
                print(json.dumps(dict(panel=panel,id=r["id"],arm=r["arm"],same=actual==app==rendered,
                                      captured=digest(actual),application=digest(app),gguf=digest(rendered))))
        print(json.dumps(dict(unique=len(cache),starts=runner.diagnostics()["starts"])))


if __name__=="__main__":
    inspect(*map(Path,sys.argv[1:]))
