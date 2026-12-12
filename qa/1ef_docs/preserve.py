import hashlib,json,subprocess,zipfile
from pathlib import Path
root=Path("docs/roadmaps/evidence/092-1ec")
archives=[
 {"name":"mia-1ec2e-performance-en","id":16621377648,"bytes":17006,"sha256":"830a2d581be0d573c887f94af09f4cec87153dfd79765276f8dc09305fe767e1"},
 {"name":"mia-1ec2e-performance-es","id":16621647521,"bytes":16934,"sha256":"2d8a3b304dc024bf69cd31b81e236832a02ffad6447f25f885348779ab889fd9"}
]
for a in archives:
 p=root/"archives"/(a["name"]+".zip")
 p.parent.mkdir(parents=True,exist_ok=True)
 if not p.exists():p.write_bytes(subprocess.check_output(["gh","api",f"repos/BitsTested/Mia/actions/artifacts/{a['id']}/zip"]))
 data=p.read_bytes()
 assert len(data)==a["bytes"] and hashlib.sha256(data).hexdigest()==a["sha256"],a["name"]
 with zipfile.ZipFile(p) as z:assert z.testzip() is None
 print(a["name"],a["sha256"],"CRC OK",flush=True)
(root/"1ef-prior-artifact-provenance.json").write_text(json.dumps({"archives":archives,"verified":True},indent=2),encoding="utf8")
