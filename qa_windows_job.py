"""QA only: Windows Job Object commit ceiling, assigned before child starts."""
import argparse
import json
import os
import subprocess
import sys
import time
import uuid
import psutil
import win32api, win32con, win32job, win32process, win32event

MIB=1024**2
LIMIT=5632*MIB
FLOOR=2048*MIB

def attest():
    import ctypes
    name=os.environ["MIA_QA_WIN_JOB"]
    job=win32job.OpenJobObject(4,False,name) # JOB_OBJECT_QUERY
    try:
        inside=ctypes.c_int()
        kernel=ctypes.WinDLL("kernel32",use_last_error=True)
        fn=kernel.IsProcessInJob
        fn.argtypes=[ctypes.c_void_p,ctypes.c_void_p,ctypes.POINTER(ctypes.c_int)]
        fn.restype=ctypes.c_int
        assert fn(ctypes.c_void_p(-1),int(job),ctypes.byref(inside)) and inside.value
        limits=win32job.QueryInformationJobObject(job,win32job.JobObjectExtendedLimitInformation)
        assert limits["JobMemoryLimit"]==int(os.environ["MIA_QA_WIN_LIMIT"])
        assert limits["BasicLimitInformation"]["LimitFlags"]&win32job.JOB_OBJECT_LIMIT_JOB_MEMORY
    finally:job.Close()

def guarded(cmd,limit,label,probe=False):
    if psutil.virtual_memory().available<limit+FLOOR:raise RuntimeError("Host reserve preflight failed")
    name="MIA-QA-"+uuid.uuid4().hex
    job=win32job.CreateJobObject(None,name)
    hp=ht=None;minimum=psutil.virtual_memory().available;reason=None
    try:
        info=win32job.QueryInformationJobObject(job,win32job.JobObjectExtendedLimitInformation)
        info["BasicLimitInformation"]["LimitFlags"]=win32job.JOB_OBJECT_LIMIT_JOB_MEMORY|win32job.JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
        info["JobMemoryLimit"]=limit
        win32job.SetInformationJobObject(job,win32job.JobObjectExtendedLimitInformation,info)
        read=win32job.QueryInformationJobObject(job,win32job.JobObjectExtendedLimitInformation)
        assert read["JobMemoryLimit"]==limit
        env=dict(os.environ,MIA_QA_WIN_JOB=name,MIA_QA_WIN_LIMIT=str(limit),PYTHONUNBUFFERED="1",PYTHONUTF8="1",HF_HUB_OFFLINE="1",TRANSFORMERS_OFFLINE="1")
        hp,ht,pid,tid=win32process.CreateProcess(None,subprocess.list2cmdline(cmd),None,None,True,
            win32con.CREATE_SUSPENDED|win32con.CREATE_UNICODE_ENVIRONMENT,env,os.getcwd(),win32process.STARTUPINFO())
        try:win32job.AssignProcessToJobObject(job,hp)
        except BaseException:
            win32process.TerminateProcess(hp,1)
            raise
        win32process.ResumeThread(ht)
        start=time.monotonic();peak_working=0
        while win32event.WaitForSingleObject(hp,100)==win32con.WAIT_TIMEOUT:
            avail=psutil.virtual_memory().available;minimum=min(minimum,avail)
            try:
                proc=psutil.Process(pid)
                peak_working=max(peak_working,sum(p.memory_info().rss for p in [proc]+proc.children(recursive=True)))
            except psutil.Error:pass
            if avail<FLOOR or time.monotonic()-start>900:
                reason="host_floor" if avail<FLOOR else "timeout"
                win32job.TerminateJobObject(job,1);break
        win32event.WaitForSingleObject(hp,20000)
        rc=win32process.GetExitCodeProcess(hp)
        stat=win32job.QueryInformationJobObject(job,win32job.JobObjectExtendedLimitInformation)
        acct=win32job.QueryInformationJobObject(job,win32job.JobObjectBasicAccountingInformation)
        result={"label":label,"limit_bytes":limit,"peak_job_commit_bytes":stat["PeakJobMemoryUsed"],
                "peak_process_commit_bytes":stat["PeakProcessMemoryUsed"],"sampled_tree_working_set":peak_working,
                "minimum_sampled_available":minimum,"exit":rc,"reason":reason,"probe":probe,
                "total_processes":acct["TotalProcesses"],"active_processes":acct["ActiveProcesses"]}
        print(json.dumps({"win_job":result}),flush=True)
        if probe:
            # Child emits explicit expected MemoryError and returns 42;
            # parent propagates it. Nonzero alone is not proof.
            if rc!=42 or reason or acct["TotalProcesses"]<2:raise RuntimeError("Job memory allocation probe failed")
        elif rc or reason or stat["PeakJobMemoryUsed"]>limit or acct["ActiveProcesses"]:
            raise RuntimeError("Guarded worker failed or exceeded ceiling")
    finally:
        win32job.TerminateJobObject(job,1)
        if ht:ht.Close()
        if hp:hp.Close()
        job.Close()

if __name__=="__main__":
    if sys.argv[1]=="probe":
        code="from qa_windows_job import attest; attest(); import sys; exec('try:\\n a=bytearray(256*1024*1024)\\nexcept MemoryError:\\n print(\\\"KERNEL_COMMIT_DENIED\\\",flush=True);sys.exit(42)');sys.exit(0)"
        parent="import subprocess,sys;from qa_windows_job import attest;attest();sys.exit(subprocess.call([sys.executable,'-c',"+repr(code)+"]))"
        guarded([sys.executable,"-c",parent],128*MIB,"descendant_commit_probe",True)
    else:
        assert sys.argv[1]=="run" and sys.argv[3]=="--"
        guarded(sys.argv[4:],LIMIT,sys.argv[2])
