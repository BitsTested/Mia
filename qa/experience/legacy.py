"""Linux CPU, one pinned source and private runtime per process. Synthetic DesktopSession only.

The 096-experience-legacy job supplies the models and archived references. To add a
comparison in a future run, place candidate after R2 in group 0 and before R2 in
group 1. It exercises the current clean application checkout. Keep all controls
in the same job. Run legacy_report on both downloaded artifacts together.
"""
from contextlib import ExitStack
import hashlib
import json
import os
from pathlib import Path
import platform
import socket
import subprocess
import sys
from tempfile import TemporaryDirectory
from threading import Event, Thread
from time import perf_counter as now, sleep
from urllib.request import ProxyHandler, build_opener

HERE=Path(__file__).resolve().parents[2]
sys.path.insert(0, str(HERE/"qa"/"architecture"))
from backend_pair import verify, sha, MODEL, MANIFEST, GGUF

EARLY="3d051cf4b910eb3cb27fb3445161b7ac004ebd7a"  # 0.8.5 integration, marked 0.8.4
STABLE="63d6689026f9d22a801f4577c9eb5434d526970f"
R2="91da30d25cb5154ecca812e7076a7873b1e11529"
ARMS={"early":("early",EARLY,"0.12.11"), "bridge":("early",EARLY,"0.15.6"),
      "stable":("stable",STABLE,"0.15.6"), "R2":("R2",R2,"b13171")}
BANK=[
    [
        ("greeting","Hi, how are you doing?", "Ordinary English greeting. No invented personal experience."),
        ("ordinary","I need to thank a neighbor for watering my plants. What's a nice short note?", "Offer a usable, brief thank-you for watering the plants."),
        ("continuity","Could you put that in Spanish?", "Give the same thank-you naturally in Spanish."),
        ("ownership","I borrowed Irma's suitcase. She borrowed my backpack. Which one belongs to me?", "User owns the backpack, Irma the suitcase."),
        ("continuity","She just gave it back. What do I still owe her?", "Return Irma's suitcase."),
        ("reasoning","New subject. My appointment starts at 4:15 pm and the walk takes 25 minutes. When do I leave to arrive ten minutes early?", "3:40 pm."),
    ],
    [
        ("greeting","I, how are you doing?", "Treat the imperfect English greeting conversationally."),
        ("ordinary","Hola, ¿cómo estás hoy?", "Warm Spanish greeting with no invented activities."),
        ("reasoning","Puse nueve libros en una caja y siete en otra. ¿Cuántos hay?", "16 books, Spanish."),
        ("correction","Perdón, en la primera eran ocho. ¿Cuántos hay entre las dos?", "15 books. Replace nine with eight, retain seven."),
        ("continuity","And if I lend one to a friend, how many are left in the boxes?", "14 books, English."),
        ("grounding","A coworker thinks the parcel arrived, but nobody checked. Write a one-line update for the team.", "Attribute the possibility to the coworker, keep arrival unconfirmed, no invented actions."),
    ],
]
MEMORY=[("save","/remember My favorite color is turquoise.", "Save the synthetic color."),
        ("lookup","/memory", "List the saved turquoise color."),
        ("recall","What is my favorite color?", "Turquoise, no extra claims.")]
OPEN=build_opener(ProxyHandler({}))


def api(port, route):
    with OPEN.open(f"http://127.0.0.1:{port}/api/{route}", timeout=3) as response:
        return json.load(response)


def start_ollama(binary, store, version, stack):
    with socket.socket() as listener:
        listener.bind(("127.0.0.1",0))
        port=listener.getsockname()[1]
    env=dict(HOME=os.environ["HOME"],PATH=os.environ["PATH"],OLLAMA_HOST=f"127.0.0.1:{port}",
             OLLAMA_MODELS=str(store),OLLAMA_NO_CLOUD="1",OLLAMA_VULKAN="0",OLLAMA_NUM_PARALLEL="1",
             OLLAMA_MAX_LOADED_MODELS="1",OMP_NUM_THREADS="4")
    proc=subprocess.Popen([binary,"serve"],env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    def retire():
        if proc.poll() is None:
            proc.terminate()
            proc.wait(timeout=15)
    stack.callback(retire)
    for _ in range(300):
        if proc.poll() is not None:
            raise RuntimeError("Test daemon exited during startup")
        try:
            response=api(port,"version")
        except OSError:
            sleep(.1)
            continue
        assert response["version"]==version and not api(port,"ps")["models"]
        assert [(x["name"],x["digest"]) for x in api(port,"tags")["models"]]==[(MODEL,MANIFEST)]
        return proc,port
    raise TimeoutError("Test daemon failed to start")


def processes():
    """Sample only this isolated Linux session. Preserve completed child CPU ticks."""
    data={}
    for p in Path("/proc").glob("[0-9]*/stat"):
        try:
            cols=p.read_text().rsplit(")",1)[1].split()
            if int(cols[3])!=os.getsid(0):
                continue
            ticks=sum(map(int,cols[11:15]))
            data[int(p.parent.name)]=(ticks, int(cols[21])*os.sysconf("SC_PAGE_SIZE")//1024)
        except (OSError,ValueError,IndexError):
            pass
    return data


class Monitor:
    def __init__(self):
        self.done=Event()
        self.thread=Thread(target=self.run,daemon=True)
        self.base=processes()
        self.peak=self.engine_peak=0
        self.pids=set()

    def record(self):
        sample=processes()
        self.peak=max(self.peak,sum(x[1] for x in sample.values()))
        self.engine_peak=max(self.engine_peak,sum(x[1] for pid,x in sample.items() if pid!=os.getpid()))
        self.pids.update(pid for pid in sample if pid!=os.getpid())
        return sample

    def run(self):
        while not self.done.wait(.2):
            self.record()

    def finish(self):
        self.done.set()
        self.thread.join()
        end=self.record()
        ticks=sum(x[0] for x in end.values())-sum(x[0] for x in self.base.values())
        return dict(cpu_seconds=ticks/os.sysconf("SC_CLK_TCK"), peak_kib=self.peak,
                    engine_peak_kib=self.engine_peak,observed_pids=sorted(self.pids),
                    active_pids=sorted(pid for pid in end if pid!=os.getpid()))


def write(stream,**row):
    print(json.dumps(row,ensure_ascii=False),file=stream,flush=True)


def trial(session,case,index,out,version):
    category,user,rubric=case
    model=session.model
    before=model.answer_calls
    calls=[]
    original=model._connect
    def trace(request,timeout):
        payload=json.loads(request.data)
        # Keep conversation content out of the captured HTTP telemetry.
        calls.append(dict(options=payload["options"],request_bytes=len(request.data),
                          stream=payload["stream"],messages=len(payload["messages"])))
        return original(request,timeout)
    model._connect=trace
    monitor=Monitor()
    monitor.thread.start()
    observed={}
    started=now()
    try:
        reply=session.respond(user,lambda *_:None)
        elapsed=now()-started
        observed.update(output=reply["text"],language=reply["language"],turn=session.mind.turn_outcome,
                        failure=reply.get("inference_failure"))
    except Exception as exc:
        elapsed=now()-started
        observed.update(failure=type(exc).__name__,output="")
    finally:
        model._connect=original
        machine=monitor.finish()
    n=model.answer_calls-before
    metrics=model.last_metrics if n else {}
    selected={k:metrics.get(k) for k in ("route_reason","context_scope","prompt_eval_count","eval_count",
              "prompt_eval_duration","eval_duration","load_duration","cache_n","http_first_text_seconds",
              "done_reason","request_bytes","output_rejection","context_bytes","system_prompt_bytes")}
    if version=="b13171":
        placement=model.diagnostics()
    else:
        resident=api(model.api_port,"ps")["models"]
        placement=[{k:r.get(k) for k in ("digest","size","size_vram","context_length")} for r in resident]
        if any(r["digest"]!=MANIFEST or r["size_vram"] for r in placement):
            raise RuntimeError("Unexpected model placement")
    if n and not metrics.get("eval_count") and not observed["failure"]:
        observed["failure"]="no_decode_metrics"
    write(out,phase="turn",index=index,category=category,input=user,criterion=rubric,
          elapsed_s=elapsed,calls=n,requests=calls,metrics=selected,placement=placement,**observed,**machine)
    print(index,category,n,round(elapsed,3),observed["failure"],flush=True)
    return not observed["failure"] and n<=1


def run(root,arm,group,dest):
    if arm=="candidate":
        source=HERE
        version="b13171"
        commit=subprocess.check_output(["git","rev-parse","HEAD"],cwd=HERE,text=True).strip()
        state=subprocess.check_output(["git","status","--porcelain","--untracked-files=all",
                                       "--","mia_*.py","mia_desktop.pyw","MIA-VERSION.txt"],cwd=HERE)
        if state or commit!=os.environ.get("GITHUB_SHA",commit):
            raise RuntimeError("Candidate application does not match its source commit")
    else:
        path,commit,version=ARMS[arm]
        source=root/path
    native=version=="b13171"
    binary=root/("llama-b13171/llama-server" if native else "ollama-"+version+"/bin/ollama")
    store=root/"models"
    gguf=verify(store)
    executable=sha(binary)
    source_digest=hashlib.sha256()
    for p in sorted([*source.glob("mia_*.py"),source/"mia_desktop.pyw"]):
        source_digest.update(p.name.encode()+b"\0"+bytes.fromhex(sha(p)))
    if arm=="R2":
        assert source_digest.hexdigest()=="0ed0644b6646f973eb6d37e0e77bc8c876de1519df82872630e1b8e1295fb29f"
    sys.path.insert(0,str(source))
    with TemporaryDirectory() as scratch,dest.open("x",encoding="utf8") as out,ExitStack() as stack:
        os.environ.update(HOME=scratch,MIA_CPU_THREADS="4",MIA_GPU_LAYERS="0")
        start=now()
        from mia_desktop_session import DesktopSession
        from mia_mind import DEFAULT_MODEL
        assert DEFAULT_MODEL==MODEL
        db=Path(scratch)/"test.sqlite3"
        if native:
            from mia_rc_native import NativeModel
            model=NativeModel(binary,gguf)
            stack.callback(model.close)
            session=DesktopSession(db,model=model,review_first=True)
        else:
            session=DesktopSession(db)
            model=session.model
        stack.callback(session.close)
        session.configure("auto",False,None)
        initialized=now()
        if native:
            if model.ensure_ready()!="ready":
                raise RuntimeError(model.diagnostics())
            proc=model.proc
        else:
            proc,model.api_port=start_ollama(binary,store,version,stack)
        ready=now()
        write(out,phase="start",arm=arm,source=commit,group=group,runtime=version,
              run_id=os.environ.get("GITHUB_RUN_ID"),attempt=os.environ.get("GITHUB_RUN_ATTEMPT"),
              runtime_binary=executable, application_sha256=source_digest.hexdigest(),gguf=GGUF,
              version=(source/"MIA-VERSION.txt").read_text().strip(),harness=os.environ.get("GITHUB_SHA"),
              host=next(l.split(":",1)[1].strip() for l in Path("/proc/cpuinfo").read_text().splitlines()
                        if l.startswith("model name")),python=platform.python_version(),
              backend_setup_s=initialized-start,runtime_ready_s=ready-initialized,runtime_pid=proc.pid,
              loaded_at_ready=native,initial_options=model.runner_options,streaming=model.stream)
        okay=True
        for i,case in enumerate(BANK[group]+MEMORY,1):
            okay &= trial(session,case,i,out,version)
            if proc.poll() is not None:
                raise RuntimeError("Runtime exited")
        stack.close()
        write(out,phase="stop",returncode=proc.poll(),remaining_processes=len(processes())-1)
        if not okay or proc.poll() is None or len(processes())!=1:
            raise RuntimeError("Incomplete historical comparison")


if __name__=="__main__":
    if os.getsid(0)!=os.getpid():
        os.setsid()
    run(Path(sys.argv[1]).resolve(),sys.argv[2],int(sys.argv[3]),Path(sys.argv[4]))
