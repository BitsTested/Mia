"""Hosted QA only: fail-closed cgroup v2 process-tree memory enforcement."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import time
import uuid

MIB=1024**2
LIMIT=5632*MIB
FLOOR=2048*MIB
BASE=Path("/sys/fs/cgroup")

def available():
    return int(next(x.split()[1] for x in Path("/proc/meminfo").read_text().splitlines() if x.startswith("MemAvailable:")))*1024

def events(path):
    return {k:int(v) for k,v in (s.split() for s in (path/"memory.events").read_text().splitlines())}

def run(command,limit,seconds,label,probe=False):
    if os.geteuid()!=0 or not (BASE/"cgroup.controllers").is_file():
        raise RuntimeError("Requires root-controlled cgroup v2 on disposable QA runner")
    uid=int(os.environ["SUDO_UID"]);gid=int(os.environ["SUDO_GID"])
    if not uid:raise RuntimeError("QA worker must not run as root")
    if available()<FLOOR+limit:raise RuntimeError("Insufficient host available RAM for ceiling plus reserve")
    path=BASE/("mia-4c3-"+uuid.uuid4().hex)
    path.mkdir()
    proc=None
    before=available();minimum=before;reason=None;rc=None
    try:
        for key,value in (("memory.max",limit),("memory.swap.max",0),("memory.oom.group",1)):
            (path/key).write_text(str(value))
            if (path/key).read_text().strip()!=str(value):raise RuntimeError("Limit readback mismatch "+key)
        if not (path/"memory.peak").is_file() or not (path/"cgroup.kill").is_file():
            raise RuntimeError("No kernel high-water or tree kill support")
        # This callback runs in the forked child BEFORE exec/import/model load.
        # Attach while privileged, then drop uid, supplementary groups and gid.
        def enter():
            (path/"cgroup.procs").write_text(str(os.getpid()))
            os.setgroups([]);os.setgid(gid);os.setuid(uid)
        env=os.environ.copy()
        env["MIA_QA_CGROUP"]=str(path)
        env["MIA_QA_LIMIT"]=str(limit)
        env["HOME"]=os.environ["MIA_QA_HOME"]
        env["PYTHONUNBUFFERED"]="1"
        env["HF_HUB_OFFLINE"]="1";env["TRANSFORMERS_OFFLINE"]="1"
        proc=subprocess.Popen(command,env=env,preexec_fn=enter)
        start=time.monotonic()
        while proc.poll() is None:
            now=available();minimum=min(now,minimum)
            if now<FLOOR or time.monotonic()-start>seconds:
                reason="host_floor" if now<FLOOR else "timeout"
                (path/"cgroup.kill").write_text("1")
                break
            time.sleep(.1)
        rc=proc.wait(timeout=20)
        # Kill any remaining descendants even on successful parent exit.
        (path/"cgroup.kill").write_text("1")
        peak=int((path/"memory.peak").read_text())
        ev=events(path)
        result={"label":label,"limit_bytes":limit,"swap_bytes":0,"peak_bytes":peak,
                "host_available_before":before,"minimum_sampled_available":minimum,
                "exit":rc,"events":ev,"reason":reason,"probe":probe}
        print(json.dumps({"cgroup_result":result}),flush=True)
        if probe:
            # Real child exceeds limit; require kernel oom kill, not merely crash.
            if rc==0 or ev.get("oom_kill",0)<1 or peak>limit or reason:
                raise RuntimeError("Kernel enforcement probe failed")
        elif rc or reason or peak>limit or ev.get("oom_kill",0) or ev.get("oom",0):
            raise RuntimeError("Candidate did not satisfy enforced resource gate")
    finally:
        if proc and proc.poll() is None:
            (path/"cgroup.kill").write_text("1");proc.wait(timeout=20)
        (path/"cgroup.kill").write_text("1") if (path/"cgroup.kill").exists() else None
        for _ in range(100):
            if not (path/"cgroup.procs").read_text().strip():break
            time.sleep(.05)
        path.rmdir()

def attest():
    p=Path(os.environ["MIA_QA_CGROUP"]);limit=int(os.environ["MIA_QA_LIMIT"])
    actual=Path("/proc/self/cgroup").read_text().strip().split("::")[-1]
    assert actual=="/"+p.name and int((p/"memory.max").read_text())==limit
    assert int((p/"memory.swap.max").read_text())==0 and os.geteuid()!=0
    return p

if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("mode",choices=["probe","run"])
    parser.add_argument("--label",default="probe")
    # Split the worker argv explicitly: argparse REMAINDER would swallow --label.
    argv=sys.argv[1:]
    if "--" in argv:
        split=argv.index("--"); command=argv[split+1:]; argv=argv[:split]
    else: command=[]
    args=parser.parse_args(argv)
    if args.mode=="probe":
        # Parent and descendant both attach; the descendant's allocation must
        # be charged to the same group, and kernel must terminate on pressure.
        test="import subprocess,sys; from qa_memory_ceiling import attest; attest(); subprocess.run([sys.executable,'-c','from qa_memory_ceiling import attest; attest(); a=bytearray(256*1024*1024)'],check=True)"
        run([sys.executable,"-c",test],128*MIB,30,"descendant_oom_probe",True)
    else:
        cmd=command
        if not cmd:raise RuntimeError("Missing command")
        run(cmd,LIMIT,720,args.label)
