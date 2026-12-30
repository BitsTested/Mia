"""Append a bounded status page to the existing permanent Word handoff.
Preserve all other ZIP members and previous body nodes; no replacement of history.
"""
import hashlib,io,json,zipfile,xml.etree.ElementTree as ET
from pathlib import Path
from xml.sax.saxutils import escape
p=Path("docs/MIA_Development_Handoff_0.8.5.docx")
old=p.read_bytes(); ns={"w":"http://schemas.openxmlformats.org/wordprocessingml/2006/main"}
tag="{"+ns["w"]+"}"
heading="MIA 0.9.2 | 1E-C.2D engineering checkpoint — 12 December 2026"
items=[
  "Authorized speech research only. Accepted keyboard production 86730917 and branch 96db4bd unchanged, PR #23 unchanged. No merge, publish, model replacement or physical install.",
  "Recovered actual prior ordinary output: cold Compact/Scoped 134.633/91.719 s; warm 79.933/68.350 s; Scoped warm prefill 51.215 s, generation 16.800 s. Eight answers: 4 full, 3 partial, 1 failed; bicycle gearing wrong. Raw rows and assessment preserved.",
  "Opt-in lossless stable reference prefix and general causal consistency guard implemented a6301f81, desktop control 6c344775. Runtime slot used/remaining verification and actual heldout EN/ES run 48978385162. No new speedup or quality claim before terminal review; defaults unchanged.",
  "Windows previous installed-update failed >40 MiB. Exact application-only Git projection builder 54a0a745 keeps historical engineering records, unchanged legacy 40/100 MiB caps; local projected package and integrity/legacy/modern rollback QA 48978533169. No public candidate.",
  "Read 092_1EC2D_VALIDATION.md and manager/worker handoffs for exact commits, integration instructions and first incomplete objective. Preserve ASR draft ownership, keyboard, speech completion, profile/memory and guarded Vulkan/CPU fallback.",
  "Management: recover exact terminal outputs and assess actual latency, reasoning and package integrity; no speech closure or 1E-D before independent acceptance. Physical Ally acceptance still required."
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
