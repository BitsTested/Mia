"""Verify prior terminal archives and preserve permanent project pointers."""
import hashlib,json,subprocess,zipfile
from pathlib import Path
root=Path("docs/roadmaps/evidence/092-1ec")
archives=[
 {"name":"mia-1ec2d-performance-en","id":16619290657,"bytes":20144,"sha256":"9fb80d9b102bf8251298c7a3ef15dff674a9c16fc710be95f5d386d3981d526b"},
 {"name":"mia-1ec2d-performance-es","id":16618349296,"bytes":20260,"sha256":"3258e68a9aed7befc86ac5d19fc7c5e1a354550bc8b3b83ac48f9a361805624e"},
 {"name":"mia-1ec2d-package-accepted","id":16618681718,"bytes":26152,"sha256":"593af98405abe567d6e7c8615c6b96a7b02977dbfd91aa77ba7dd96c39877ac5"}
]
for a in archives:
    p=root/"archives"/(a["name"]+".zip")
    p.parent.mkdir(parents=True,exist_ok=True)
    if not p.exists():p.write_bytes(subprocess.check_output(["gh","api",f"repos/BitsTested/Mia/actions/artifacts/{a['id']}/zip"]))
    data=p.read_bytes()
    assert len(data)==a["bytes"] and hashlib.sha256(data).hexdigest()==a["sha256"],a["name"]
    with zipfile.ZipFile(p) as z:assert z.testzip() is None
    print(a["name"],a["sha256"],"CRC OK",flush=True)
(root/"1ec2e-artifact-provenance.json").write_text(json.dumps({"archives":archives,"verified":True},indent=2),encoding="utf8")
title="# 1E-C.2E — bilingual performance optimization and bounded closure preparation"
for name in ("docs/roadmaps/START_HERE.md","docs/roadmaps/092_RECOVERY_ROADMAP.md","docs/roadmaps/CURRENT.md","docs/DEVELOPMENT_HANDOFF.md"):
    p=Path(name);old=p.read_bytes();assert title.encode() not in old[:1024]
    prefix="roadmaps/" if name=="docs/DEVELOPMENT_HANDOFF.md" else ""
    note=(title+"\n\nAuthorized speech branch; keyboard conditionally accepted unchanged. Recovered complete bilingual terminal results, reusable prefix preferred but not promoted. Targeted canonical updater provisionally accepted. Refined prefix, ASR fixes, annotated speech timing and review-only reconciliation patch prepared. Read [validation]("+prefix+"092_1EC2E_VALIDATION.md), [manager authorization]("+prefix+"092_1EC2E_MANAGER_TO_WORKER_HANDOFF.md), [worker handoff]("+prefix+"092_1EC2E_WORKER_TO_MANAGER_HANDOFF.md), [physical protocol]("+prefix+"092_1EC2E_PHYSICAL_ACCEPTANCE_PROTOCOL.md). Recover exact heldout48985038089 and complete desktop48985150115 results. No merge, publication, promotion, physical install or advancement without management acceptance.\n\n---\n\n").encode("utf8")
    p.write_bytes(note+old);assert p.read_bytes().endswith(old)
