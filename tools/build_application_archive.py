"""Create an application-only Git tree and archive, without modifying refs.
Full engineering history stays in the source commit. A future release can be
tagged at an independently approved projection commit, not the research tree.
Only clearly development-only paths are excluded; runtime tools and assets stay.
"""
import hashlib, json, os, subprocess, tempfile, zipfile
from collections import defaultdict
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]
LIMIT=40*1024*1024
EXPANDED_LIMIT=100*1024*1024
EXCLUDED_PREFIXES=(".github/","qa/","tests/","docs/roadmaps/")
EXCLUDED_FILES={"docs/MIA_Development_Handoff_0.8.5.docx","docs/DEVELOPMENT_HANDOFF.md"}
REQUIRED={"MIA-VERSION.txt","mia_mind.py","mia_cognition.py","mia_desktop.pyw",
          "mia_desktop_session.py","mia_maintenance.py","mia_update.py","mia_release.py",
          "mia_touch_keyboard.py","mia_prompt_prefix.py","Start-MIA.cmd",
          "Launch-MIA-Desktop.cmd","README.md","assets/sprites/character/gym.png"}

def git(*args,env=None,input=None):
    return subprocess.check_output(["git",*args],cwd=ROOT,env=env,input=input)

def sha256(data):
    return hashlib.sha256(data).hexdigest()

def excluded(path):
    return path in EXCLUDED_FILES or path.startswith(EXCLUDED_PREFIXES)

def inventory(revision):
    result={}
    for row in git("ls-tree","-r","-l","-z",revision).split(b"\0"):
        if not row:continue
        meta,name=row.split(b"\t",1)
        mode,kind,oid,size=meta.decode("ascii").split()
        path=name.decode("utf8")
        if kind!="blob" or mode not in ("100644","100755"):
            raise ValueError("Unsupported Git tree member "+path)
        result[path]={"mode":mode,"blob":oid,"bytes":int(size)}
    return result

def archive(revision):
    return git("archive","--format=zip","--prefix=Mia-"+revision+"/",revision)

def archive_groups(data):
    totals=defaultdict(lambda:{"files":0,"compressed":0,"expanded":0})
    with zipfile.ZipFile(__import__("io").BytesIO(data)) as z:
        assert z.testzip() is None
        for entry in z.infolist():
            if entry.is_dir():continue
            path=entry.filename.split("/",1)[1]
            key=("engineering_evidence" if path.startswith("docs/roadmaps/evidence/") else
                 "historical_development_documents" if path.startswith("docs/") else
                 "runtime_assets" if path.startswith("assets/") else
                 "development_tests_ci" if path.startswith((".github/","qa/","tests/")) else
                 "other_source_tools")
            s=totals[key];s["files"]+=1;s["compressed"]+=entry.compress_size;s["expanded"]+=entry.file_size
    return dict(totals)

def build(source,out):
    source=git("rev-parse",source+"^{commit}").decode().strip()
    files=inventory(source)
    kept={k:v for k,v in files.items() if not excluded(k)}
    removed={k:v for k,v in files.items() if excluded(k)}
    assert REQUIRED<=kept.keys(),REQUIRED-kept.keys()
    # When the accepted keyboard is integrated, these become mandatory too.
    if "mia_native_touch.py" in files or "assets/keyboard/en_10000.txt" in files:
        assert {"mia_native_touch.py","mia_gesture_decoder.py","assets/keyboard/en_10000.txt",
                "assets/keyboard/es_10000.txt","assets/keyboard/ATTRIBUTION.md"}<=kept.keys()
    full=archive(source)
    before=archive_groups(full)
    with tempfile.TemporaryDirectory(prefix="mia-package-index-") as tmp:
        env=dict(os.environ,GIT_INDEX_FILE=str(Path(tmp)/"index"),
                 GIT_AUTHOR_NAME="MIA isolated package builder",GIT_AUTHOR_EMAIL="mia-package@invalid",
                 GIT_COMMITTER_NAME="MIA isolated package builder",GIT_COMMITTER_EMAIL="mia-package@invalid",
                 GIT_AUTHOR_DATE="2026-12-12T00:00:00Z",GIT_COMMITTER_DATE="2026-12-12T00:00:00Z")
        git("read-tree",source,env=env)
        git("update-index","--force-remove","-z","--stdin",env=env,
            input=b"".join(k.encode("utf8")+b"\0" for k in removed))
        tree=git("write-tree",env=env).decode().strip()
        revision=git("commit-tree",tree,"-p",source,env=env,
                     input=("Application-only package projection of "+source+"\n").encode()).decode().strip()
    assert inventory(revision)==kept
    data=archive(revision)
    after=archive_groups(data)
    expanded=sum(x["expanded"] for x in after.values())
    report={"source":source,"projection_commit":revision,"projection_tree":tree,
            "archive_sha256":sha256(data),"archive_bytes":len(data),"expanded_bytes":expanded,
            "legacy_download_limit":LIMIT,"legacy_expanded_limit":EXPANDED_LIMIT,
            "full_source_archive_bytes":len(full),"full_source_groups":before,
            "package_groups":after,"kept_files":len(kept),"excluded_files":len(removed),
            "excluded_inventory":removed,
            "policy":"No ref update, release, publication or evidence deletion; local projection commit only."}
    out=Path(out);out.mkdir(parents=True,exist_ok=True)
    (out/"package-report.json").write_text(json.dumps(report,indent=2),encoding="utf8")
    print(json.dumps({k:v for k,v in report.items() if k!="excluded_inventory"}),flush=True)
    assert len(data)<=LIMIT,"Projected archive still exceeds unchanged legacy download limit"
    assert expanded<=EXPANDED_LIMIT,"Projected archive exceeds unchanged legacy expanded limit"
    (out/"application.zip").write_bytes(data)
    return report

if __name__=="__main__":
    build(sys.argv[1] if len(sys.argv)>1 else "HEAD",sys.argv[2] if len(sys.argv)>2 else "evidence-1ec2d-package")
