"""Exercise the new physical reference in synthetic public conversations."""
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from time import perf_counter

sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from mia_acceleration import installed_digest
from mia_desktop_session import DesktopSession
from mia_mind import LocalModel
from mia_runtime import _local_json, model_allocation
from mia_runtime_probe import PINNED_DIGEST, PINNED_TAG

previous, output, port = Path(sys.argv[1]), Path(sys.argv[2]), int(sys.argv[3])
assert installed_digest(_local_json("tags",port))==PINNED_DIGEST
assert _local_json("version",port)["version"]=="0.15.6"
rows=json.loads(previous.read_text(encoding="utf-8"))["rows"]
model=LocalModel(PINNED_TAG,api_port=port,cpu_threads=2,gpu_layers=0,stream=True,standalone_prompt=True)
results=[]
with TemporaryDirectory() as profile:
    session=DesktopSession(Path(profile)/"fixture.sqlite3",model=model,speech=object())
    try:
        def ask(prompt,lang,kind):
            before=model.answer_calls
            start=perf_counter()
            reply=session.respond(prompt,lambda _status:None)
            elapsed=perf_counter()-start
            assert model.answer_calls-before==1
            results.append({"kind":kind,"language":lang,"prompt":prompt,"answer":reply["text"],
                            "elapsed_ms":round(elapsed*1000,3),"outcome":session.mind.turn_outcome,
                            "allocation":model_allocation(PINNED_TAG,_local_json("ps",port)),
                            "metrics":model.last_metrics})
            output.write_text(json.dumps(results,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")

        session.configure("en",False,None)
        for index in (1,2):
            session.mind.clear_context()
            for row in rows[:index]:
                session.mind.remember_turn(row["prompt"],row["answer"])
            ask(rows[index]["prompt"],"en","isolated recheck using archived preceding replies")

        session.configure("es",False,None)
        session.mind.clear_context()
        ask("¿Por qué aumenta la presión de un globo cuando se calienta el aire?","es","fresh conversation")
        ask("¿Y si el manómetro sube mientras el aire se enfría?","es","fresh conversation")
    finally:
        session.close()
