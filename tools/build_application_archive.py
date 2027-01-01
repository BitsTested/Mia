"""Create an application-only Git tree and archive, without modifying refs.
Full engineering history stays in the source commit. A future release can be
tagged at an independently approved projection commit, not the research tree.
Only clearly development-only paths are excluded; runtime tools and assets stay.
"""
import hashlib, io, json, os, subprocess, tempfile, zipfile
from collections import defaultdict
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]
LIMIT=40*1024*1024
EXPANDED_LIMIT=100*1024*1024
EXCLUDED_PREFIXES=(".github/","qa/","tests/","docs/roadmaps/","docs/cognition/","cognitive_lab/")
EXCLUDED_FILES={"docs/MIA_Development_Handoff_0.8.5.docx","docs/DEVELOPMENT_HANDOFF.md"}
REQUIRED={"MIA-VERSION.txt","mia_mind.py","mia_cognition.py","mia_desktop.pyw",
          "mia_desktop_session.py","mia_maintenance.py","mia_update.py","mia_release.py",
          "mia_touch_keyboard.py","mia_native_touch.py","mia_gesture_decoder.py",
          "assets/keyboard/en_10000.txt","assets/keyboard/es_10000.txt","assets/keyboard/ATTRIBUTION.md",
          "mia_output_contract.py","mia_prompt_prefix.py","mia_walk_1ef2.py","Start-MIA.cmd",
          "Launch-MIA-Desktop.cmd","README.md","assets/sprites/character/gym.png"}

def git(*args,env=None,input=None):
    return subprocess.check_output(["git",*args],cwd=ROOT,env=env,input=input)

def sha256(data):
    return hashlib.sha256(data).hexdigest()

def excluded(path, *, foundation=False):
    # Keep earlier release fingerprints byte-exact for the legacy updater.
    if foundation:
        if path.startswith("tools/"):
            return path != "tools/install_managed_ollama.py"
        if path.startswith(("docs/", "evaluate_")) or path in {
            ".gitattributes", ".gitignore", "AGENTS.md", "build_voice_pack.py",
            "Validate-MIA-Experimental.cmd", "Install-0.8.3-Preview.cmd",
        }:
            return True
        if "__pycache__" in path.split("/") or path.endswith((".pyc", ".pyo")):
            return True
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

def git_archive(revision):
    return git("archive","--format=zip","--prefix=Mia-"+revision+"/",revision)

def blob_digest(data):
    return hashlib.sha1(f"blob {len(data)}\0".encode("ascii")+data).hexdigest()

def archive_differences(data,revision,expected):
    """Check raw bytes and executable mode; report failures without bypassing proof."""
    mismatches=[];seen=set()
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        assert z.testzip() is None
        for entry in z.infolist():
            if entry.is_dir():continue
            root,_,name=entry.filename.partition("/")
            actual=z.read(entry)
            mode="100755" if (entry.external_attr>>16)&0o111 else "100644"
            row=expected.get(name)
            if root!="Mia-"+revision or row is None or name in seen:
                mismatches.append({"path":name,"reason":"unexpected or duplicate entry"});continue
            seen.add(name)
            digest=blob_digest(actual)
            if digest!=row["blob"] or mode!=row["mode"]:
                mismatches.append({"path":name,"expected_blob":row["blob"],"actual_blob":digest,
                    "expected_mode":row["mode"],"actual_mode":mode,"expected_bytes":row["bytes"],
                    "actual_bytes":len(actual),"crlf_to_lf_matches":blob_digest(actual.replace(b"\r\n",b"\n"))==row["blob"]})
        mismatches.extend({"path":n,"reason":"missing entry"} for n in sorted(expected.keys()-seen))
    return mismatches

def archive(revision):
    """Write canonical Git object bytes/modes directly, not a working-tree export.

    Git archive may apply platform/attribute conversions; a delivery package
    must reconstruct the exact approved tree, including executable bits.
    """
    expected=inventory(revision)
    output=io.BytesIO()
    with subprocess.Popen(["git","cat-file","--batch"],cwd=ROOT,stdin=subprocess.PIPE,
                          stdout=subprocess.PIPE,stderr=subprocess.PIPE) as proc:
        try:
            with zipfile.ZipFile(output,"w",compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
                for path,row in sorted(expected.items()):
                    proc.stdin.write((row["blob"]+"\n").encode("ascii"));proc.stdin.flush()
                    header=proc.stdout.readline().decode("ascii").strip().split()
                    assert header==[row["blob"],"blob",str(row["bytes"])],header
                    raw=proc.stdout.read(row["bytes"])
                    assert len(raw)==row["bytes"] and proc.stdout.read(1)==b"\n"
                    assert blob_digest(raw)==row["blob"]
                    entry=zipfile.ZipInfo("Mia-"+revision+"/"+path,(2026,12,12,0,0,0))
                    entry.create_system=3
                    entry.external_attr=int(row["mode"],8)<<16
                    entry.compress_type=zipfile.ZIP_DEFLATED
                    z.writestr(entry,raw)
        finally:
            proc.stdin.close()
        err=proc.stderr.read()
        assert proc.wait()==0,err
    data=output.getvalue()
    assert not archive_differences(data,revision,expected),"Canonical ZIP differs from its Git objects"
    return data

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
    foundation = "mia_foundation.py" in files
    kept={k:v for k,v in files.items() if not excluded(k, foundation=foundation)}
    if foundation:
        assert {"mia_foundation_safety.py", "tools/install_managed_ollama.py",
                "mia_rc_host.py", "mia_rc_native.py", "mia_rc_migrate.py"} <= kept.keys()
        assert all(k in kept for k in files if k.startswith("assets/"))
    removed={k:v for k,v in files.items() if k not in kept}
    assert REQUIRED<=kept.keys(),REQUIRED-kept.keys()
    # The optional review animation must ship as a complete, verified pair.
    walk="assets/sprites/character/gym-walk-1ef2"
    if walk+".png" in kept or walk+".json" in kept:
        assert {walk+".png",walk+".json"}<=kept.keys()
        report=json.loads(git("show",source+":"+walk+".json"))
        assert sha256(git("show",source+":"+walk+".png"))==report["atlas_sha256"]
        assert report["original_cells_preserved"]==40 and report["frame_count"]==80
    reconstructed="assets/sprites/character/gym-walk-1ef7"
    if "mia_walk_1ef7.py" in kept:
        assert {reconstructed+".png",reconstructed+".json"} <= kept.keys()
        poses=json.loads(git("show",source+":"+reconstructed+".json"))
        assert sha256(git("show",source+":"+reconstructed+".png"))==poses["atlas_sha256"]
        assert poses["cells"]==16 and poses["cell_dimensions"]==[112,176]
    # When the accepted keyboard is integrated, these become mandatory too.
    if "mia_native_touch.py" in files or "assets/keyboard/en_10000.txt" in files:
        assert {"mia_native_touch.py","mia_gesture_decoder.py","assets/keyboard/en_10000.txt",
                "assets/keyboard/es_10000.txt","assets/keyboard/ATTRIBUTION.md"}<=kept.keys()
    full=git_archive(source)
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
    legacy_export=git_archive(revision)
    export_differences=archive_differences(legacy_export,revision,kept)
    data=archive(revision)
    after=archive_groups(data)
    expanded=sum(x["expanded"] for x in after.values())
    report={"source":source,"projection_commit":revision,"projection_tree":tree,
            "archive_sha256":sha256(data),"archive_bytes":len(data),"expanded_bytes":expanded,
            "legacy_download_limit":LIMIT,"legacy_expanded_limit":EXPANDED_LIMIT,
            "full_source_archive_bytes":len(full),"full_source_groups":before,
            "package_groups":after,"kept_files":len(kept),"excluded_files":len(removed),
            "ordinary_git_export_bytes":len(legacy_export),"ordinary_git_export_mismatch_count":len(export_differences),
            "ordinary_git_export_mismatches":export_differences,"canonical_blob_mode_verification":True,
            "excluded_inventory":removed,
            "policy":"No ref update, release, publication or evidence deletion; local projection commit only."}
    out=Path(out);out.mkdir(parents=True,exist_ok=True)
    (out/"package-report.json").write_text(json.dumps(report,indent=2),encoding="utf8")
    print(json.dumps({k:v for k,v in report.items() if k not in ("excluded_inventory","ordinary_git_export_mismatches")}),flush=True)
    print(json.dumps({"git_export_mismatch_examples":export_differences[:12]}),flush=True)
    assert len(data)<=LIMIT,"Projected archive still exceeds unchanged legacy download limit"
    assert expanded<=EXPANDED_LIMIT,"Projected archive exceeds unchanged legacy expanded limit"
    (out/"application.zip").write_bytes(data)
    return report

if __name__=="__main__":
    build(sys.argv[1] if len(sys.argv)>1 else "HEAD",sys.argv[2] if len(sys.argv)>2 else "evidence-1ec2d-package")
