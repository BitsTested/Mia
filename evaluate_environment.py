"""Actual hosted OS readings, synthetic profile, no personal data or network."""
import json
import tempfile
from pathlib import Path
from time import perf_counter
from mia_awareness import host_identity
from mia_cognition import CognitiveMind
class NoModel:
    def answer(self,*args):raise AssertionError("No model expected")
with tempfile.TemporaryDirectory() as tmp:
    mind=CognitiveMind(Path(tmp)/"qa.sqlite3",NoModel())
    try:
        mind.awareness.configure_host(host_identity())
        status=mind.awareness.live_device()
        print(json.dumps({"actual_host":status,"proxy_only":True},ensure_ascii=False),flush=True)
        for q in ("What is the date and time?","¿Qué día es mañana?","What is the next observed holiday?","/calendar","/device","/environment","/resources","Are you docked?","What GPU do you have?","What is your configured location?","What is on my calendar today?"):
            t=perf_counter();reply=mind.respond(q)
            print(json.dumps({"query":q,"reply":reply,"ms":(perf_counter()-t)*1000,"route":mind.state()["last_decision"]},ensure_ascii=False),flush=True)
        assert mind.state()["memory_count"]==0
    finally:mind.close()
