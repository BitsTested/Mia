"""Preserve exact prior terminal artifact and append branch-only Markdown pointers."""
import json,subprocess,hashlib,zipfile
from pathlib import Path
root=Path("docs/roadmaps/evidence/092-1ec")
a={"name":"mia-1ec2c-performance","id":16574385734,"bytes":4672,
   "sha256":"f15127e9e1d0ad66b906842e4c12b0522558890af7ad8e4ed9024113f5791a53"}
p=root/"archives"/(a["name"]+".zip")
p.parent.mkdir(parents=True,exist_ok=True)
if not p.exists():p.write_bytes(subprocess.check_output(["gh","api",f"repos/BitsTested/Mia/actions/artifacts/{a['id']}/zip"]))
data=p.read_bytes()
assert len(data)==a["bytes"] and hashlib.sha256(data).hexdigest()==a["sha256"]
with zipfile.ZipFile(p) as z:assert z.testzip() is None
(root/"1ec2d-prior-artifact-provenance.json").write_text(json.dumps({"archive":a,"verified":True},indent=2),encoding="utf8")
print(a["name"],a["sha256"],"CRC OK",flush=True)
title="# 1E-C.2D — accelerated conversational performance and package recovery"
for name in ("docs/roadmaps/START_HERE.md","docs/roadmaps/092_RECOVERY_ROADMAP.md","docs/roadmaps/CURRENT.md","docs/DEVELOPMENT_HANDOFF.md"):
    p=Path(name);old=p.read_bytes();assert title.encode() not in old[:1024]
    prefix="roadmaps/" if name=="docs/DEVELOPMENT_HANDOFF.md" else ""
    note=(title+"\n\nAuthorized speech branch; keyboard conditionally accepted and unchanged. Prior ordinary cold134.63/91.72s, warm79.93/68.35s, actual grade4/3/1. Lossless prefix and causal-check candidates, unchanged defaults; actual runtime cache/heldout run48978385162. Application-only Git projection and isolated updater QA48978533169, legacy caps unchanged. Read [validation]("+prefix+"092_1EC2D_VALIDATION.md), [manager authorization]("+prefix+"092_1EC2D_MANAGER_TO_WORKER_HANDOFF.md), [worker handoff]("+prefix+"092_1EC2D_WORKER_TO_MANAGER_HANDOFF.md). Exact terminal recovery required. No merge, publication, promotion, intermediate physical installation or 1E-D.\n\n---\n\n").encode("utf8")
    p.write_bytes(note+old);assert p.read_bytes().endswith(old)
