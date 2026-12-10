"""Append a bounded status page to the existing permanent Word handoff.
Preserve all other ZIP members and previous body nodes; no replacement of history.
"""
import hashlib,io,json,zipfile,xml.etree.ElementTree as ET
from pathlib import Path
from xml.sax.saxutils import escape
p=Path("docs/MIA_Development_Handoff_0.8.5.docx")
old=p.read_bytes(); ns={"w":"http://schemas.openxmlformats.org/wordprocessingml/2006/main"}
tag="{"+ns["w"]+"}"
heading="MIA 0.9.2 | 1E-C.2B engineering checkpoint — 10 December 2026"
items=[
  "Research branch only; PR #23 unchanged. 1E-C.2A human and bridge evidence retained, previous desktop and handheld validation complete. No default promotion, release, install, merge or 1E-D.",
  "New matched CPU benchmark 108 records: Base4/Small2/Small4 weighted 40/54.29/54.29%, WER 43.75/33.55/32.57%, median 1.304/3.204/3.623 s; Small2 observed faster than Small4, fixed order/host load caveat. Critical names Lucía Rivas/Mateo and code 0603 still wrong in Small. Neither promoted.",
  "Pinned whisper.cpp Vulkan build passed, llvmpipe CPU only; initial quantized CPU launch rejected -nc, verified source default no_context=true, corrected only unfinished arm. No AMD acceleration, real UMA or physical performance claim.",
  "Candidate dab7f7885a7b37be46f7ab294b12df048b3e8f21 adds opt-in selective repair and automatic conservative clause segmentation plus one-pass recognition planning. Cognitive 504/505, one historical skip, 11 browser checks; actual waveform 12/12, text segmentation 28/30 (two safe abstentions) failed formal gate; no arbitrary switching promotion.",
  "Legacy speech remains failed 5/7 mechanical, 2/7 complete semantic, 0/4 exploratory. Matched repair replay and corrected cpp run pending at this checkpoint. See 092_1EC2B_VALIDATION.md and worker handoff for terminal dispositions, raw evidence and exact hashes.",
  "Human-listener and physical protocol 092_1EC2B_PHYSICAL_SPEECH_PROTOCOL.md prepared; authentic consented Venezuelan bilingual voice and licensing still unverified. Do not claim Mexican/generic voice is Venezuelan. No unconsented cloning.",
  "Management: do not close 1E-C; no automatic 1E-D. Preserve all historical failures and accepted cognitive architecture."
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
