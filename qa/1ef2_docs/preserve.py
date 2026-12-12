import hashlib,io,json,subprocess,zipfile
from pathlib import Path
root=Path("docs/roadmaps/evidence/092-1ec")
expected=json.loads(Path("qa/1ef2_docs/expected_archives.json").read_text())
records=[]
for a in expected:
    p=root/"archives"/("1ef2-"+str(a["id"])+"-"+a["name"]+".zip")
    p.parent.mkdir(parents=True,exist_ok=True)
    try:
        data=p.read_bytes() if p.exists() else subprocess.check_output(["gh","api",f"repos/BitsTested/Mia/actions/artifacts/{a['id']}/zip"])
        assert len(data)==a["bytes"] and hashlib.sha256(data).hexdigest()==a["sha256"],a["name"]
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            assert z.testzip() is None
            members=z.namelist()
        # Keep the small exact ZIPs, preserve independent provenance for the
        # large historical animation audit without duplicating 11 MiB.
        retained=len(data)<=2*1024*1024
        if retained:p.write_bytes(data)
        records.append({**a,"verified":True,"crc":True,"retained":retained,"members":members})
        print(a["name"],a["sha256"],"CRC OK",flush=True)
    except (OSError,subprocess.CalledProcessError,AssertionError,zipfile.BadZipFile) as e:
        records.append({**a,"verified":False,"error":str(e)})
        print(a["name"],"not verified",str(e),flush=True)
(root/"1ef2-prior-artifact-provenance.json").write_text(json.dumps({"archives":records,"verified":all(a["verified"] for a in records)},indent=2),encoding="utf8")
