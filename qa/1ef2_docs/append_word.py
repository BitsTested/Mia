"""Append a bounded status page to the existing permanent Word handoff.
Preserve all other ZIP members and previous body nodes; no replacement of history.
"""
import hashlib,io,json,zipfile,xml.etree.ElementTree as ET
from pathlib import Path
from xml.sax.saxutils import escape
p=Path("docs/MIA_Development_Handoff_0.8.5.docx")
old=p.read_bytes(); ns={"w":"http://schemas.openxmlformats.org/wordprocessingml/2006/main"}
tag="{"+ns["w"]+"}"
heading="MIA 0.9.2 | 1E-F.2 integrated acceleration — 12 December 2026"
items=[
 "Director authorized continued integration branch only. Recovered exact accepted integrated 517/518 cognitive, Windows/Linux desktop, native 8/8, package18,494,257 bytes, legacy and modern rollback, seven earlier handheld proxy jobs and exact integrated proxy rerun.",
 "Actual prior warm EN76.242/67.744s, ES94.433/99.255s for existing/clock-last. Prefill38.9–51.9s, decode~5 tokens/s; load0.16–0.19s. No minor prompt change meets15s.",
 "890190f1: owned docked Vulkan plus GPU-first two CPU threads and adaptive residency, no external engine restart; larger CPU batch1024 opt-in, general causal equation guidance. Same model, no token budget cut. Live bilingual runner comparison49026403284 requires terminal review.",
 "859bf06f: additive walking loader and native test, identity/DOB cross-profile regression, guarded overlap after GPU fallback. V1 actual atlas6f5f5f3 kept40 original pixels and rendered80 walking cells, 44 exercise cells unchanged, but visual review rejects limb tearing; V2 candidate isolated and not promoted.",
 "Permanent terminal records and archive provenance, feature matrix and physical protocol updated; exact current handoff in 092_1EF2_WORKER_TO_MANAGER_HANDOFF.md. No merge, model replacement, avatar resizing, public release or physical install.",
 "Keep existing accepted configuration until actual new bilingual semantic/performance, Windows/Linux/cognitive, package and visual gates are independently reviewed. Physical Ally GPU/audio/touch and release-blocking defects remain."
]
def paragraph(s,head=False):
    prop='<w:pPr>'+('<w:pageBreakBefore/>' if head else '')+'<w:spacing w:after="100"/></w:pPr>'
    rpr='<w:rPr><w:rFonts w:ascii="Calibri" w:hAnsi="Calibri"/>'+('<w:b/>' if head else '')+'<w:sz w:val="'+("28" if head else "20")+'"/></w:rPr>'
    return '<w:p>'+prop+'<w:r>'+rpr+'<w:t xml:space="preserve">'+escape(s)+'</w:t></w:r></w:p>'
with zipfile.ZipFile(io.BytesIO(old)) as z:
    assert z.testzip() is None
    doc=z.read("word/document.xml")
    before=ET.fromstring(doc).find("w:body",ns)
    assert before is not None and before[-1].tag==tag+"sectPr"
    assert heading not in doc.decode("utf8")
    at=doc.rfind(b"<w:sectPr")
    assert at>0
    addition="".join([paragraph(heading,True)]+[paragraph(s) for s in items]).encode()
    new=doc[:at]+addition+doc[at:]
    after=ET.fromstring(new).find("w:body",ns)
    assert len(after)==len(before)+1+len(items)
    assert all(ET.tostring(a)==ET.tostring(b) for a,b in zip(list(before)[:-1],list(after)[:len(before)-1]))
    assert ET.tostring(after[-1])==ET.tostring(before[-1])
    buf=io.BytesIO()
    with zipfile.ZipFile(buf,"w") as dst:
        for info in z.infolist():dst.writestr(info,new if info.filename=="word/document.xml" else z.read(info.filename))
    data=buf.getvalue()
    with zipfile.ZipFile(io.BytesIO(data)) as check:
        assert check.testzip() is None
        assert check.namelist()==z.namelist()
        for name in z.namelist():
            if name!="word/document.xml":assert check.read(name)==z.read(name)
    p.write_bytes(data)
print(json.dumps({"original_sha256":hashlib.sha256(old).hexdigest(),"updated_sha256":hashlib.sha256(data).hexdigest(),"previous_body_nodes":len(before),"appended_nodes":1+len(items),"unchanged_other_members":True,"crc_pass":True,"visual_status":"not verified by structural check"},indent=2))
