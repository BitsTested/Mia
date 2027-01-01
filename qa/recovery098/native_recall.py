"""Real Qwen on disposable data only. Capture the exact local request for inspection."""
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from time import perf_counter


def run(app, binary, model, result):
    sys.path.insert(0,str(app.resolve()))
    from mia_rc_native import NativeModel
    from mia_desktop_session import DesktopSession
    from mia_release import installed_version
    assert installed_version(app)=="0.9.8"
    def offline(event,args):
        if event=="socket.connect" and isinstance(args[1],tuple) and args[1][0] not in ("127.0.0.1","::1"):
            raise PermissionError()
    sys.addaudithook(offline)

    class Recorded(NativeModel):
        def _http(self,path,deadline,body=None,**kw):
            if path=="/completion":
                self.inputs.append(json.loads(body)["prompt"])
            return super()._http(path,deadline,body,**kw)

    with TemporaryDirectory() as tmp, result.open("x",encoding="utf8") as out:
        db = Path(tmp)/"mind.sqlite3"
        sample = Path(tmp)/"inventory.txt"
        sample.write_text("Shipment 7. Confirmed: 3 green mugs. No cups. The arrival date is unknown.",encoding="utf8")
        groups = [
            ["I have a wooden canoe.", "Commit this to memory.", "Remember that my name is Leona Mills, but call me Leo.",
             "Recuerda que mi color favorito es azul."],
            ["¿Cómo me llamo?", "Who is Leo?", "What did I tell you about my canoe?",
             "Escribe una frase de bienvenida con mi nombre y mi color favorito.",
             "Actually, my favorite color is green.", "Yes"],
            ["¿Cuál es mi color favorito?", "Write a one-line greeting using my nickname.",
             "File:What was confirmed in the shipment?", "What is my nickname?"]]
        for i, questions in enumerate(groups):
            engine=Recorded(binary,model)
            session=DesktopSession(db,engine,review_first=True)
            try:
                assert session.mind.db.execute("PRAGMA integrity_check").fetchone()[0]=="ok"
                for q in questions:
                    engine.inputs=[]
                    start=perf_counter()
                    reply=(session.read_selected_file(sample,q[5:],lambda *_:None) if q.startswith("File:")
                           else session.respond(q,lambda *_:None))
                    row=dict(session=i+1,question=q,answer=reply["text"],language=reply["language"],
                             elapsed=perf_counter()-start,requests=len(engine.inputs),inputs=engine.inputs,
                             failure=reply.get("inference_failure"))
                    print(json.dumps(row,ensure_ascii=False),file=out,flush=True)
                    print(i+1,row["requests"],q,reply["text"][:110],flush=True)
            finally:
                session.close()
                engine.close()


if __name__=="__main__":
    run(*map(Path,sys.argv[1:]))
