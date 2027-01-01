"""Linux engineering console only. A new scratch profile is the default."""
import argparse
from pathlib import Path
import json
from tempfile import TemporaryDirectory
from threading import Lock

from mia_mind import AnswerCancelled, DEFAULT_MODEL
from .ledger import Ledger, launch_inspector
from .session import Session
from .device import snapshot, PROFILES
from qa.cognitive.owned import cpu, NATIVE


def console(session, db):
    io = Lock()
    def show(future):
        with io:
            if future.cancelled() or session.control.stopped:
                return
            try:
                result=future.result()
            except AnswerCancelled:
                return
            except Exception as exc:
                print("[worker error]",type(exc).__name__)
                return
            # Never let generated control codes reach a terminal or its input handler.
            print(json.dumps(result.answer,ensure_ascii=True) if result.answer else
                  "[withheld] "+result.failure,flush=True)

    print("Experimental local lab. /quit /stop /pause /resume /reset /state /inspect /allow /revoke")
    print("/profile NAME /save TEXT /style NAME (style stored only with /save-style NAME)")
    while True:
        try:
            line = input().strip()
            if not line:
                continue
            if not line.startswith("/"):
                session.submit(line).add_done_callback(show)
                continue
            op,_,arg=line.partition(" ")
            if op=="/quit":
                return
            if op=="/state":
                print(json.dumps(dict(system=session.monitor.report(),control=session.control.inspect(),
                                      last=list(session.trace)[-1:]),ensure_ascii=True))
            elif op=="/allow":
                session.grant("memory",authorized=True)
                session.recall_style()
            elif op=="/revoke":
                session.revoke("memory")
            elif op=="/pause":
                session.pause()
            elif op=="/resume":
                session.control.resume()
            elif op=="/stop":
                session.interrupt()
            elif op=="/reset":
                session.reset()
            elif op=="/profile":
                print(session.select(arg,snapshot()))
            elif op=="/style" or op=="/save-style":
                session.preference(arg,authorized=True,persist=op=="/save-style")
            elif op in ("/inspect","/save"):
                if not session.control.permitted("memory") or session.control.inspect()["busy"]:
                    raise PermissionError("Allow memory and wait until idle")
                if op=="/inspect":
                    session.reset()
                    from tkinter import TclError
                    window = launch_inspector(db)
                    try:
                        window.mainloop()
                    finally:
                        try:
                            window.destroy()
                        except TclError:
                            pass  # Window manager already closed this isolated root.
                else:
                    print(db.save(arg,authorized=True))
            else:
                print("Unknown control")
        except (KeyboardInterrupt,EOFError):
            return
        except (ValueError,PermissionError,RuntimeError) as exc:
            print(str(exc))


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("binary",type=Path)
    p.add_argument("store",type=Path,help="Isolated, pinned model inventory")
    p.add_argument("--runtime",choices=(NATIVE,"ollama"),default=NATIVE)
    p.add_argument("--profile",choices=PROFILES,default="balanced")
    p.add_argument("--lab-home",type=Path,help="Dedicated private lab directory. Default is disposable.")
    p.add_argument("--owner",default="synthetic")
    args=p.parse_args()
    with TemporaryDirectory() as scratch:
        root=Path(scratch) if args.lab_home is None else args.lab_home.expanduser().resolve()
        if root.is_relative_to((Path.home()/".mia").resolve()):
            p.error("A separate lab directory is required")
        from .device import plan
        readings=snapshot()
        threads=plan(args.profile,readings)["num_thread"]
        with cpu(args.runtime,args.binary.resolve(),args.store.resolve(),threads=threads) as (engine,_):
            with Ledger(root/"cognitive-experiment", args.owner) as db:
                lab=Session(engine,db)
                try:
                    lab.select(args.profile,readings)
                    lab.monitor.observe(engine=args.runtime, model=DEFAULT_MODEL, gpu_active=False,
                                        recognition=False,tools="none")
                    console(lab,db)
                finally:
                    lab.shutdown(wait=True)


if __name__=="__main__":
    main()
