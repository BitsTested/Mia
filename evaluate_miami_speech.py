"""Supplemental natural code-switch QA: two non-overlapping excerpts of the
Bangor Miami Corpus herring1. Public research corpus, no owner audio or training.
Source/attribution: Deuchar, M. & Parafita Couto, M. (2011), The Bangor Miami Corpus,
TalkBank, DOI 10.21415/T5J01D, https://talkbank.org/biling/access/Bangor/Miami.html.
GPL-3.0-or-later per corpus documentation; no audio redistributed.
"""
import argparse
import json
import subprocess
import sys
from pathlib import Path
from time import perf_counter
from statistics import median
import numpy as np
from faster_whisper import WhisperModel
from huggingface_hub import snapshot_download
from evaluate_human_speech import MODELS, ARMS, get, sha, load_wav, normalize
from evaluate_acoustic_diagnosis import waveform, peak_rss_mib
from evaluate_voice import reject_network
from evaluate_bilingual_speech import wer
from mia_voice import LocalSpeech, MODEL_CACHE

ROOT=Path("miami-fixtures")
# Independent transcript inspection, no recognition outputs used to select.
# beta/herring1.cha Git blob 64d7f94181fc72c1a01fc8973ed3555a72b795a7.
# Main tiers carry millisecond alignment. Both speakers were adults in the
# published Miami corpus; no claim of Venezuelan or Philadelphia origin.
CLIPS=[
    ("miami_short",141933,143812,"porque it's a lot cheaper"),
    ("miami_negative_quantity",1458784,1461299,"and no habían pasado diez minutos"),
]
URLS=["https://bangortalk.bangor.ac.uk/herring1.mp3",
      "https://media.talkbank.org/biling/Bangor/Miami/herring1.mp3"]
def prepare():
    ROOT.mkdir(exist_ok=True)
    audio=ROOT/"herring1.mp3"
    errors=[]
    for url in URLS:
        try:
            get(url,audio)
            # Ensure the source is actual decodable media, not a login page.
            subprocess.run(["ffprobe","-v","error",str(audio)],check=True)
            break
        except Exception as e:
            errors.append(str(e))
            audio.unlink(missing_ok=True)
    else: raise RuntimeError("Both public media endpoints failed: "+repr(errors))
    manifest=[]
    for name,a,b,ref in CLIPS:
        p=ROOT/(name+".wav")
        subprocess.run(["ffmpeg","-v","error","-y","-ss",str(a/1000),"-i",str(audio),
                        "-t",str((b-a)/1000),"-ac","1","-ar","16000","-c:a","pcm_s16le",str(p)],check=True)
        pcm,rate=load_wav(p)
        assert abs(len(pcm)/16000-(b-a)/1000)<.05
        row={"case":name,"source":url,"source_sha256":sha(audio),"source_alignment_ms":[a,b],
             "transcript_source":"https://github.com/donnekgit/miami/blob/master/beta/herring1.cha",
             "transcript_git_blob":"64d7f94181fc72c1a01fc8973ed3555a72b795a7",
             "license":"GPL-3.0-or-later (canonical documentation)",
             "speaker_basis":"Miami adult bilingual conversation; regional origin not established",
             "reference":ref,"file":p.name,"file_sha256":sha(p),"pcm":waveform(pcm)}
        manifest.append(row)
        print(json.dumps({"miami_fixture":row},ensure_ascii=False),flush=True)
    (ROOT/"manifest.json").write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding="utf-8")
    # Full exact snapshots, same as the main 4C.2 matrix.
    for name,(repo,rev,expected) in MODELS.items():
        p=Path(snapshot_download(repo_id=repo,revision=rev,cache_dir=str(MODEL_CACHE)))
        assert p.name==rev and sha(p/"model.bin")==expected
def run(name,repeat):
    sys.addaudithook(reject_network)
    repo,rev,expected=MODELS[name]
    p=Path(snapshot_download(repo_id=repo,revision=rev,cache_dir=str(MODEL_CACHE),local_files_only=True))
    assert p.name==rev and sha(p/"model.bin")==expected
    speech=LocalSpeech(name,experimental_adaptive=False)
    t0=perf_counter()
    speech.model=WhisperModel(str(p),device="cpu",compute_type="int8",cpu_threads=4,local_files_only=True)
    print(json.dumps({"miami_model":name,"repeat":repeat,"revision":rev,"load_ms":(perf_counter()-t0)*1000,
                      "load_rss_mib":peak_rss_mib()}),flush=True)
    manifest=json.loads((ROOT/"manifest.json").read_text())
    if repeat: manifest.reverse()
    rows=[]
    for i,row in enumerate(manifest):
        p=ROOT/row["file"]
        assert sha(p)==row["file_sha256"]
        a,_=load_wav(p);assert waveform(a)==row["pcm"]
        # Mixed speech: test auto + both explicit operator selections, with
        # each multilingual flag independently enabled and disabled.
        arms=[("auto_multi","auto",True),("auto_single","auto",False),
              ("en_multi","en",True),("en_single","en",False),
              ("es_multi","es",True),("es_single","es",False)]
        if repeat: arms.reverse()
        arms=arms[i:]+arms[:i]
        for arm,lang,multi in arms:
            t0=perf_counter()
            t,info,_=speech._decode(a,lang,vad=True,multilingual=multi,beam=5)
            ms=(perf_counter()-t0)*1000
            # Numeral-normalization uses Spanish for the Spanish number token.
            # Exact phrase retains all actions, negation and numbers.
            ref=row["reference"]
            hyp=normalize(t.text,"es");expected_text=normalize(ref,"es")
            result={"model":name,"repeat":repeat,"case":row["case"],"arm":arm,
                    "selected":lang,"multilingual":multi,"reference":ref,"hypothesis":t.text,
                    "raw_wer":wer(ref,t.text),"numeral_wer":wer(expected_text,hyp),
                    "exact":expected_text==hyp,"reported_language":t.language,
                    "language_probability":t.language_probability,"uncertain":list(t.uncertain),
                    "flag":bool(t.uncertain or t.language_probability<.75),"decode_ms":ms,
                    "first_decode":not rows,"rss_mib":peak_rss_mib(),"pcm":waveform(a)}
            rows.append(result)
            print(json.dumps({"miami_trial":result},ensure_ascii=False),flush=True)
    Path(f"{name}-{repeat}-miami.json").write_text(json.dumps(rows,ensure_ascii=False,indent=2),encoding="utf-8")
def compare():
    rows=[]
    hashes=None
    for repeat in (0,1):
        for model in MODELS:
            r=json.loads(Path(f"{model}-{repeat}-miami.json").read_text())
            m={(x["case"],x["arm"]):x["pcm"]["sha256"] for x in r}
            assert len(m)==12 and (hashes is None or hashes==m)
            hashes=m;rows+=r
    for model in MODELS:
        for arm in sorted({x["arm"] for x in rows}):
            a=[x for x in rows if x["model"]==model and x["arm"]==arm]
            print(json.dumps({"miami_summary":{"model":model,"arm":arm,"n":len(a),
                "mean_raw_wer":sum(x["raw_wer"] for x in a)/len(a),
                "mean_numeral_wer":sum(x["numeral_wer"] for x in a)/len(a),
                "exact":sum(x["exact"] for x in a),
                "failed_flagged":sum(not x["exact"] and x["flag"] for x in a),
                "warm_median_ms":median(x["decode_ms"] for x in a if not x["first_decode"]),
                "peak_rss_mib":max(x["rss_mib"] for x in a)}}),flush=True)
if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("mode",choices=["prepare","run","compare"])
    p.add_argument("--model",choices=MODELS)
    p.add_argument("--repeat",type=int,choices=[0,1],default=0)
    a=p.parse_args()
    if a.mode=="prepare": prepare()
    elif a.mode=="compare": compare()
    else: run(a.model,a.repeat)
