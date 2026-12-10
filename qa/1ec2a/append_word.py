"""Append a bounded status page to the existing permanent Word handoff.
Preserve all other ZIP members and previous body nodes; no replacement of history.
"""
import hashlib,io,json,zipfile,xml.etree.ElementTree as ET
from pathlib import Path
from xml.sax.saxutils import escape
p=Path("docs/MIA_Development_Handoff_0.8.5.docx")
old=p.read_bytes(); ns={"w":"http://schemas.openxmlformats.org/wordprocessingml/2006/main"}
tag="{"+ns["w"]+"}"
heading="MIA 0.9.2 | 1E-C.2A engineering checkpoint — 10 December 2026"
items=[
"Isolated branch research/mia-092-1ec-speech; PR #23 remains c3c83c293d8ddbbbfd8d265bf450fd767e07aa1f. No default promotion, merge, release, physical installation, paid compute or Codex.",
"Recognition: original matched synthetic Base/Small WER 45.62%/33.21%, weighted semantic 47.5%/60%, median 1.401/4.468 s, peak RSS 565/1187 MiB. Held-out synthetic weighted 37.5%/65.625%. Small improves Spanish and numbers but corrupts Lucía Rivas and Mateo; retain Base default, no promotion.",
"Human Venezuelan SLR75: original download timeout corrected by bounded range reads; 12 human recordings (6 female, 6 male), CC BY-SA 4.0, 24 completed transcriptions. WER 15.08%/8.73%, median 0.991/2.485 s, complete semantic 7/12 and 9/12. Source IDs are anonymized, unique-speaker and subdialect coverage not established.",
"Original integrated pipeline: 24 correct core answers only after confirmation; 0/12 exact raw, 12 simulated edits, 9 neural repairs with zero accepted. Candidate review-first policy retains explicit confirmation, suppresses automatic repair only when opted in; no live human latency improvement claimed.",
"Isolated bridge now binds trusted explicit phrases to one active profile and cancellation token; stale/duplicate turns discarded. Candidate 06f2318ac0b4338e8a6d3bdaedca37915e26758e; 498/499 cognitive tests, one historical skip; 11 browser checks. Unchanged live speech baseline failed; preserve raw evidence.",
"QA: original synthetic comparison 69f570d888ce3512d57da3b8804351d70f86be8e; human correction 8bf6ef06ec72d59843344473e1b6a584225cfcc0; synthetic evidence 433e90f663e3fcdfd5510ea85b6f33687ef1169a. Read docs/roadmaps/092_1EC2A_VALIDATION.md and 092_1EC2A_WORKER_TO_MANAGER_HANDOFF.md for exact evidence and later terminal dispositions.",
"Acceptance withheld pending full actual bridge evidence, review-first human validation, authentic consented Venezuelan bilingual voice, resource contention and physical Ally acceptance. No advance to 1E-D."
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
