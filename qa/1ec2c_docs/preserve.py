"""Preserve two exact terminal ZIPs and prepend conflict-safe branch-only pointers."""
import json,subprocess,hashlib,zipfile
from pathlib import Path
root=Path("docs/roadmaps/evidence/092-1ec")
archives=[
 {"name":"mia-1ec2b-cpp-recovered","id":16407275517,"bytes":3287118,"sha256":"a6881d22bce47a3dd6bbeedd6c60b3c041da52526d36f3ad91a0e52adac359ff"},
 {"name":"mia-1ec2b-repair","id":16407265650,"bytes":3064,"sha256":"3cbaa3590b02d0036a668d0acb9314e2ab10e68db82f93636a56210af26461dd"}]
for a in archives:
    p=root/"archives"/(a["name"]+".zip")
    if not p.exists():p.write_bytes(subprocess.check_output(["gh","api",f"repos/BitsTested/Mia/actions/artifacts/{a['id']}/zip"]))
    data=p.read_bytes()
    assert len(data)==a["bytes"] and hashlib.sha256(data).hexdigest()==a["sha256"],a["name"]
    with zipfile.ZipFile(p) as z:assert z.testzip() is None
    print(a["name"],a["sha256"],"CRC OK",flush=True)
(root/"1ec2c-artifact-provenance.json").write_text(json.dumps({"archives":archives,"verified":True},indent=2),encoding="utf8")
title="# 1E-C.2C — accelerated speech and integrated performance preparation"
for name in ("docs/roadmaps/START_HERE.md","docs/roadmaps/092_RECOVERY_ROADMAP.md","docs/roadmaps/CURRENT.md","docs/DEVELOPMENT_HANDOFF.md"):
    p=Path(name);old=p.read_bytes();assert title.encode() not in old[:1024]
    prefix="roadmaps/" if name=="docs/DEVELOPMENT_HANDOFF.md" else ""
    note=(title+"\n\nAuthorized research branch research/mia-092-1ec-speech. Keyboard conditional remote closure accepted; production86730917 unchanged. CPP36/36 median13.609s with critical name errors; selective repair3->1 calls, retain only useful correction; no promotion. Separate ASR draft/review and experimental repair control implemented; exact CI and ordinary performance run48881918523 require terminal review. Read [validation]("+prefix+"092_1EC2C_VALIDATION.md), [manager authorization]("+prefix+"092_1EC2C_MANAGER_TO_WORKER_HANDOFF.md), [worker handoff]("+prefix+"092_1EC2C_WORKER_TO_MANAGER_HANDOFF.md) and [physical protocol]("+prefix+"092_1EC2C_PHYSICAL_ACCEPTANCE_PROTOCOL.md). No merge, model promotion or 1E-D; independent management acceptance required.\n\n---\n\n").encode("utf8")
    p.write_bytes(note+old);assert p.read_bytes().endswith(old)
