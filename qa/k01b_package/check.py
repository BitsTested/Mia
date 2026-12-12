"""Check exact source archive and updater manifest; no install or release."""
import hashlib,json,subprocess,sys,tempfile,zipfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT))
from mia_update import source_manifest
required=("mia_touch_keyboard.py","mia_native_touch.py","mia_gesture_decoder.py",
          "assets/keyboard/en_10000.txt","assets/keyboard/es_10000.txt","assets/keyboard/ATTRIBUTION.md")
sha=subprocess.check_output(["git","rev-parse","HEAD"],cwd=ROOT,text=True).strip()
with tempfile.TemporaryDirectory() as folder:
    root=Path(folder);archive=root/"source.zip";stage=root/"staged";stage.mkdir()
    subprocess.run(["git","archive","--format=zip","-o",str(archive),sha],cwd=ROOT,check=True)
    with zipfile.ZipFile(archive) as z:
        assert z.testzip() is None
        assert set(required).issubset(z.namelist())
        # Trusted git archive of the exact checkout, not an arbitrary external ZIP.
        z.extractall(stage)
    manifest=source_manifest(stage,sha)
    files={}
    for name in required:
        digest=hashlib.sha256((stage/name).read_bytes()).hexdigest()
        assert manifest["files"][name]==digest
        files[name]=digest
    assert "CC BY-SA 4.0" in (stage/required[-1]).read_text(encoding="utf8")
    result=dict(commit=sha,files=files,scope="Exact git source archive and updater source_manifest; no installed-package or installer execution")
    Path("evidence-k01b-package.json").write_text(json.dumps(result,indent=2))
    print(json.dumps(result),flush=True)
