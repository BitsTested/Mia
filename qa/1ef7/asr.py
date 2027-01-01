"""Targeted evaluation on OpenSLR 75 es-VE female read speech (CC BY-SA 4.0).

Only the selected WAV ranges are acquired. The report contains measured texts
and source IDs. Native audio stays in the engineering scratch directory.
"""
import argparse
import io
import json
import re
import subprocess
from pathlib import Path
import unicodedata
from time import perf_counter
import zipfile
from urllib.request import Request, urlopen

URL = "https://openslr.elda.org/resources/75/es_ve_female.zip"
SIZE = 517000277
PIN = "ebe41f70d5b6dfa9166e2c581c45c9c0cfc57b66"
SHA = "d01c3014881c9c6f3133c182f3d2887eb6ca1c789a7538c5c007196857a0a6a9"
CRITICAL = {"vef_02484_01513680092": (), "vef_06136_01246918517": ("olimpiadas", "gimnasia"),
            "vef_07508_01579674640": (), "vef_06136_00532016695": ("una semana",),
            "vef_04310_00014572118": ("santiago de chile",),
            "vef_02484_00393832898": ("treinta y cinco",),
            "vef_08784_00119724274": ("viernes", "nueve de septiembre")}
IDS = tuple(CRITICAL)


class RangedArchive(io.RawIOBase):
    def __init__(self, url=URL, size=SIZE):
        self.offset = 0
        self.url = url
        self.size = size

    def tell(self):
        return self.offset

    def seekable(self):
        return True

    def seek(self, offset, whence=0):
        self.offset = (0,self.offset,self.size)[whence] + offset
        if self.offset < 0:
            raise ValueError("Invalid archive offset.")
        return self.offset

    def read(self, count=-1):
        count = min(self.size-self.offset,count) if count >= 0 else self.size-self.offset
        if count <= 0:
            return b""
        if count > 4*1024**2:
            raise ValueError("Unexpected corpus transfer size.")
        # The range-specific query avoids a proxy cache sending a response for
        # a different Range header. The response still has to match exactly.
        bounds=f"{self.offset}-{self.offset+count-1}"
        req=Request(self.url+"?mia_range="+bounds,headers={"Range":"bytes="+bounds,"Accept-Encoding":"identity"})
        with urlopen(req,timeout=30) as response:
            if response.status != 206 or response.headers.get("Content-Range") != f"bytes {bounds}/{self.size}":
                raise ValueError("Corpus mirror did not return the requested WAV range.")
            data=response.read(count+1)
        if len(data)!=count:
            raise ValueError("Incomplete corpus range.")
        self.offset+=count
        return data


def fetch(folder):
    folder.mkdir(parents=True,exist_ok=True)
    index="https://openslr.elda.org/resources/75/line_index_female.tsv"
    with urlopen(index,timeout=20) as response:
        reference=dict(line.split("\t",1) for line in response.read(1024**2).decode("utf-8").splitlines() if "\t" in line)
    with zipfile.ZipFile(RangedArchive()) as archive:
        wanted={Path(name).stem:name for name in archive.namelist()}
        for id in IDS:
            name=wanted[id]
            if archive.getinfo(name).file_size>2*1024**2:
                raise ValueError("Recording unexpectedly large.")
            (folder/f"{id}.wav").write_bytes(archive.read(name))
    (folder/"texts.json").write_text(json.dumps({id:reference[id].replace("_letter","") for id in IDS},
                                               ensure_ascii=False,indent=2)+"\n")


def words(text):
    text="".join(c for c in unicodedata.normalize("NFKD",text.casefold()) if not unicodedata.combining(c))
    return re.findall(r"\w+",text)


def errors(reference, prediction):
    row=list(range(len(prediction)+1))
    for n,token in enumerate(reference,1):
        previous,row=row,[n]
        for i,observed in enumerate(prediction,1):
            row.append(min(row[-1]+1,previous[i]+1,previous[i-1]+(token!=observed)))
    return row[-1]


def read_signal(path):
    import numpy as np
    result=subprocess.run(["ffmpeg","-v","error","-i",str(path),"-ac","1","-ar","16000",
                           "-f","f32le","-"],capture_output=True,check=True,timeout=20)
    return np.frombuffer(result.stdout,dtype="<f4")


def examine(folder, out, model_dir, acquire):
    import sys
    sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
    from mia_voice import LocalSpeech
    import mia_voice
    from huggingface_hub import snapshot_download
    from faster_whisper import WhisperModel
    from hashlib import file_digest
    mia_voice.MODEL_CACHE=model_dir
    pinned=Path(snapshot_download("Systran/faster-whisper-base",revision=PIN,cache_dir=model_dir,
                                  local_files_only=not acquire,allow_patterns=["*.json","*.bin","*.txt"]))
    with (pinned/"model.bin").open("rb") as source:
        if file_digest(source,"sha256").hexdigest()!=SHA:
            raise ValueError("Whisper snapshot failed its exact model check.")
    references=json.loads((folder/"texts.json").read_text())
    speech=LocalSpeech()
    now=perf_counter()
    speech.model=WhisperModel(str(pinned), device="cpu",compute_type="int8",cpu_threads=4,local_files_only=True)
    init_ms=(perf_counter()-now)*1000
    rows=[]
    for id,text in references.items():
        audio=read_signal(folder/f"{id}.wav")
        for mode in ("auto","es"):
            started=perf_counter()
            result=speech.transcribe(audio,mode)
            elapsed=perf_counter()-started
            ref,actual=words(text),words(result.text)
            recognized=" ".join(actual).replace("35","treinta y cinco").replace("9 de septiembre","nueve de septiembre")
            critical={phrase: bool(re.search(rf"\b{re.escape(phrase)}\b",recognized)) for phrase in CRITICAL[id]}
            rows.append({"id":id,"expected":text,"recognized":result.text,"mode":mode,"actual_language":result.language,
                         "reference_words":len(ref),"errors":errors(ref,actual),"elapsed_ms":round(elapsed*1000,3),
                         "critical":critical,"audio_seconds":round(len(audio)/16000,3),**speech.last_decode_metrics})
    out.write_text(json.dumps({"source":"OpenSLR 75 CC BY-SA 4.0","model":"multilingual base, CPU int8",
                              "revision":PIN,"model_sha256":SHA,"init_ms":init_ms,"rows":rows},
                              ensure_ascii=False,indent=2)+"\n")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("audio",type=Path)
    p.add_argument("--output",type=Path)
    p.add_argument("--model-cache",type=Path)
    p.add_argument("--acquire-model",action="store_true")
    a=p.parse_args()
    if a.output is None:
        fetch(a.audio)
    else:
        examine(a.audio,a.output,a.model_cache,a.acquire_model)
