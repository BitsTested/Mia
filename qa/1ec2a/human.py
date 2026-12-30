"""Recover SLR75 without the failed 517MB whole-file download.
Only bounded HTTP Range reads of ZIP metadata and selected original WAVs.
Two gender strata, six deterministic unique utterance IDs each. No voice cloning.
"""
import csv,hashlib,io,json,re,sys,wave,zipfile
from pathlib import Path
from math import gcd
import requests
import numpy as np
from scipy.signal import resample_poly
ROOT=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(ROOT),str(ROOT/"qa/1ec"),str(ROOT/"qa/1ec2_asr")]
from compare import save_wave,hashfile
MIRRORS=("https://openslr.elda.org/resources/75/","https://openslr.trmal.net/resources/75/","https://www.openslr.org/resources/75/")
class RangeReader(io.RawIOBase):
    def __init__(self,url):
        self.url=url;self.pos=0;self.count=0;self.bytes=0;self.etag=None
        data,header=self.fetch(0,0,initial=True)
        self.size=int(header["Content-Range"].split("/")[-1])
        if not 1000000<self.size<700000000:raise ValueError("Unexpected archive size")
        self.etag=header.get("ETag")
        self.last_modified=header.get("Last-Modified")
    def fetch(self,start,end,initial=False):
        headers={"Range":f"bytes={start}-{end}","Accept-Encoding":"identity"}
        if not initial and self.etag:headers["If-Range"]=self.etag
        with requests.get(self.url,headers=headers,stream=True,timeout=(15,45)) as r:
            if r.status_code!=206:raise RuntimeError(f"Range unsupported HTTP {r.status_code}")
            pattern=rf"bytes {start}-{end}/(\d+)"
            if not re.fullmatch(pattern,r.headers.get("Content-Range","")):raise RuntimeError("Unexpected content-range")
            if not initial and int(r.headers["Content-Range"].split("/")[-1])!=self.size:raise RuntimeError("Changed archive size")
            if not initial and self.etag and r.headers.get("ETag")!=self.etag:raise RuntimeError("Changed archive ETag")
            expected=end-start+1
            if expected>16*1024**2 or self.bytes+expected>40*1024**2:raise RuntimeError("Range budget exceeded")
            data=r.raw.read(expected+1)
            if len(data)!=expected:raise RuntimeError("Incomplete range")
            self.count+=1;self.bytes+=len(data)
            return data,dict(r.headers)
    def seekable(self):return True
    def readable(self):return True
    def tell(self):return self.pos
    def seek(self,offset,whence=0):
        pos=offset if whence==0 else self.pos+offset if whence==1 else self.size+offset
        if pos<0:raise ValueError("negative position")
        self.pos=pos;return pos
    def read(self,n=-1):
        if n<0:n=self.size-self.pos
        n=min(n,self.size-self.pos)
        if n<=0:return b""
        data,_=self.fetch(self.pos,self.pos+n-1);self.pos+=len(data);return data
def small_get(url,limit):
    with requests.get(url,stream=True,timeout=(15,45)) as r:
        r.raise_for_status();data=r.raw.read(limit+1)
        if not data or len(data)>limit:raise RuntimeError("Metadata size outside bounds")
        return data
def main(out):
    out.mkdir(parents=True,exist_ok=True);audio=out/"audio";audio.mkdir(exist_ok=True)
    originals=out/"original_wavs";originals.mkdir(exist_ok=True)
    cases=[];sources=[];failures=[]
    def record_failure(gender,mirror,error):
        failure=dict(stratum=gender,mirror=mirror,error=type(error).__name__,detail=str(error)[:600])
        failures.append(failure);print(json.dumps(failure),flush=True)
        (out/"download-attempts.json").write_text(json.dumps(failures,indent=2))
    for gender in ("female","male"):
        for mirror in MIRRORS:
            try:
                index=small_get(mirror+f"line_index_{gender}.tsv",500000)
                license_data=small_get(mirror+"LICENSE",100000)
                index_rows=list(csv.reader(index.decode("utf-8-sig").splitlines(),delimiter="\t"))
                reader=RangeReader(mirror+f"es_ve_{gender}.zip")
                selected=[];batch=[]
                with zipfile.ZipFile(reader) as z:
                    wavs={Path(n).stem:n for n in z.namelist() if n.lower().endswith(".wav")}
                    ranked=sorted({(r[0].strip(),r[1].strip(),wavs.get(Path(r[0].strip()).stem)) for r in index_rows
                        if len(r)>=2 and r[0].strip() and r[1].strip() and Path(r[0].strip()).stem in wavs},
                        key=lambda r:hashlib.sha256(("MIA-1EC2A-SLR75:"+r[0]).encode()).hexdigest())
                    assert len({r[0] for r in ranked})>=6
                    for id,ref,member in ranked:
                        if id in selected:continue
                        info=z.getinfo(member)
                        if info.file_size>8*1024**2:continue
                        raw=z.read(info) # zipfile checks member CRC
                        with wave.open(io.BytesIO(raw),"rb") as w:
                            assert w.getsampwidth()==2
                            rate=w.getframerate();channels=w.getnchannels()
                            sig=np.frombuffer(w.readframes(w.getnframes()),dtype="<i2").astype(np.float32)/32768
                        if channels>1:sig=sig.reshape(-1,channels).mean(axis=1)
                        factor=gcd(rate,16000);sig=resample_poly(sig,16000//factor,rate//factor).astype(np.float32)
                        if not .5<=len(sig)/16000<=20:continue
                        selected.append(id);batch.append((id,ref,member,raw,sig,info.CRC))
                        if len(batch)==6:break
                assert len(batch)==6
                for id,ref,member,raw,sig,crc in batch:
                    case=f"VE{len(cases)+1:02d}";(originals/(case+".wav")).write_bytes(raw);save_wave(audio/(case+".wav"),sig)
                    cases.append(dict(id=case,source_id=id,source_member=member,source_wav_sha256=hashlib.sha256(raw).hexdigest(),
                        source_crc32=hex(crc),speaker_stratum=gender,reference=ref,group="es",expected_language="es",condition="public_recording",corpus="slr75"))
                (out/f"line_index_{gender}.tsv").write_bytes(index);(out/f"LICENSE-{gender}").write_bytes(license_data)
                sources.append(dict(stratum=gender,url=reader.url,etag=reader.etag,last_modified=reader.last_modified,
                    archive_bytes=reader.size,bytes_fetched=reader.bytes,range_requests=reader.count,index_sha256=hashlib.sha256(index).hexdigest(),
                    license_sha256=hashlib.sha256(license_data).hexdigest(),matched_index_entries=len(ranked),full_archive_sha256=None))
                break
            except Exception as e:record_failure(gender,mirror,e)
        else:raise RuntimeError(f"No supported range mirror for {gender}; see attempts. No synthetic substitution.")
    manifest=dict(cases=cases,audio_sha256={p.name:hashfile(p) for p in audio.glob("*.wav")},sources=sources,
      license="CC BY-SA 4.0; copyright Google Inc. 2018, 2019; https://www.openslr.org/75/",
      attribution="Guevara-Rukoz et al., Crowdsourcing Latin American Spanish for Low-Resource Text-to-Speech, LREC 2020, https://aclanthology.org/2020.lrec-1.801/",
      caveats="Dataset-designated Venezuelan volunteer read speech; six female and six male utterances; anonymized file IDs not verified distinct speakers or regional subdialects. Original WAVs preserved, resampled derivatives documented. Whole source ZIP not downloaded; CRC/member SHA and range metadata only. No voice cloning; unknown training overlap.")
    assert len(cases)==12
    (out/"corpus.json").write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding="utf-8")
    print(json.dumps(manifest,ensure_ascii=False),flush=True)
if __name__=="__main__":main(Path(sys.argv[1]))
