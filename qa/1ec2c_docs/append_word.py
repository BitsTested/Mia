"""Append a bounded status page to the existing permanent Word handoff.
Preserve all other ZIP members and previous body nodes; no replacement of history.
"""
import hashlib,io,json,zipfile,xml.etree.ElementTree as ET
from pathlib import Path
from xml.sax.saxutils import escape
p=Path("docs/MIA_Development_Handoff_0.8.5.docx")
old=p.read_bytes(); ns={"w":"http://schemas.openxmlformats.org/wordprocessingml/2006/main"}
tag="{"+ns["w"]+"}"
heading="MIA 0.9.2 | 1E-C.2C engineering checkpoint — 11 December 2026"
items=[
  "Director-authorized speech research only; accepted keyboard production 86730917 remains unchanged; remote keyboard closure conditional, physical gate required.",
  "Recovered exact CPP 36/36, median/P95/max 13.609/14.229/14.231 s, critical names still wrong; Base stays default. Corrected language-label interpretation separately without changing original grades. Selective repair 3 to 1 calls and retained only useful correction; four replay cases, explicit confirmation retained; no default promotion.",
  "ASR draft ownership uses separate typed/review buffers and restores draft after confirm/discard; local typing during listen/respond/replay allowed, submission remains locked. Experimental selective repair control added. Exact source ad5356e and 85d5087; QA5663cb4. Initial legacy edit-lock assertion failures preserved.",
  "Ordinary latency remains above target in prior evidence, prefill dominates. Targeted distinct cold/warm actual bilingual CPU examination 48881918523; terminal output and semantic review required. No physical GPU claim or model change.",
  "Read 092_1EC2C_VALIDATION.md, manager and worker handoffs, updated physical protocol. Reconciliation preserves keyboard/voice barrier, no merge. Integrated speech, physical, installer/update/rollback gates remain.",
  "Management acceptance required before advancing; no Codex, paid compute requested, release or intermediate physical install. This page is an engineering checkpoint, not closure."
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
