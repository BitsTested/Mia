"""Append a bounded status page to the existing permanent Word handoff.
Preserve all other ZIP members and previous body nodes; no replacement of history.
"""
import hashlib,io,json,zipfile,xml.etree.ElementTree as ET
from pathlib import Path
from xml.sax.saxutils import escape
p=Path("docs/MIA_Development_Handoff_0.8.5.docx")
old=p.read_bytes(); ns={"w":"http://schemas.openxmlformats.org/wordprocessingml/2006/main"}
tag="{"+ns["w"]+"}"
heading="MIA 0.9.2 | 1E-C.2E engineering checkpoint — 12 December 2026"
items=[
  "Authorized speech branch only. Accepted keyboard96db4bd and PR #23 unchanged; no merge, publish, physical install or model replacement.",
  "Recovered both completed 1E-C.2D jobs. Warm EN Scoped/Prefix/Guard38.542/29.860/24.713s; ES67.918/44.824/60.175s. Actual cache used ES544/870/905; semantic 7 complete/4 partial/1 fail. Prefix preferred for validation, not default promotion.",
  "Refined opt-in prefix retains evidence/model/budget, moves clock later, consolidates assumptions and nonrepetition instructions; ASR retry and Spanish question handling corrected, annotated synthesis instrumentation. Actual heldout EN/ES run48985038089; no unverified speed or quality claim.",
  "Targeted canonical updater48979218230 passed legacy migration, clean modern update, integrity, rollback, profile preservation. Archive18,361,138 bytes with unchanged legacy limits. Full corrected desktop regression48985150115 requires exact terminal review; public delivery untested.",
  "Review-only three-method desktop reconciliation patch and exact accepted keyboard file instructions preserved. Prior actual waveform12/12 instrumented, segmentation28/30 and strict ASR failures retained. No physical voice/GPU claim.",
  "Read 092_1EC2E_VALIDATION.md, manager/worker handoffs and physical protocol. Recover exact pending heldout and desktop results before bounded remote closure; no automatic default promotion or integration without management approval."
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
