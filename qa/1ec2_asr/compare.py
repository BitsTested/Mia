"""1E-C.2 model comparison: identical archived PCM, fresh isolated model processes.
No production model changes. No benchmark references supplied to ASR. CPU only.
"""
import argparse,hashlib,json,os,platform,resource,subprocess,sys,wave
from pathlib import Path
from time import perf_counter,process_time
import numpy as np
from scipy.signal import resample_poly
from math import gcd
ROOT=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(ROOT),str(ROOT/"qa/1ec")]
from evaluate_speech import metrics,stats,save_wave
from evaluate_voice import sample,reject_network
from mia_voice import LocalSpeech,MODEL_CACHE
from evaluate_integrated_speech import PIN,SHA
from huggingface_hub import snapshot_download
from faster_whisper import WhisperModel

PINS={"base":(PIN,SHA),"small":("2ec96c5472da50d38d40c0cfe0602af2e94b4c8a","3e305921506d8872816023e4c273e75d2419fb89b24da97b4fe7bce14170d671")}
def hashfile(p):
    with p.open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()
def model_path(name,offline):
    revision,digest=PINS[name]
    path=Path(snapshot_download(repo_id="Systran/faster-whisper-"+name,revision=revision,
        cache_dir=str(MODEL_CACHE),local_files_only=offline))
    assert path.name==revision and hashfile(path/"model.bin")==digest
    return path
def read_pcm(path):
    with wave.open(str(path),"rb") as w:
        assert w.getsampwidth()==2 and w.getnchannels()==1 and w.getframerate()==16000
        return np.frombuffer(w.readframes(w.getnframes()),dtype="<i2").astype(np.float32)/32768
def frozen(out,original):
    out.mkdir(exist_ok=True,parents=True); audio=out/"audio";audio.mkdir(exist_ok=True)
    source=ROOT/"docs/roadmaps/evidence/092-1ec/archives/mia-1ec-asr.zip"
    assert hashfile(source)=="73ee76502883f987545ced7fe125d288d07c2567324c34b3096ac89e676c3a71"
    import zipfile
    with zipfile.ZipFile(source) as z:
        assert z.testzip() is None
        manifest=json.loads(z.read("manifest.json"))
        assert manifest["source"]=="05dd13690b854599294fc15109e90ed1ac1ead2b"
        cases=json.loads((ROOT/"qa/1ec/cases.json").read_text())["cases"]
        assert hashfile(ROOT/"qa/1ec/cases.json")==manifest["bank_sha256"] and len(cases)==40
        for name,digest in manifest["audio_sha256"].items():
            data=z.read("audio/"+name);assert hashlib.sha256(data).hexdigest()==digest
            (audio/name).write_bytes(data)
    for c in cases:c["corpus"]="original"
    cases.append(dict(id="CONTROL-silence",reference="",group="control",condition="silence",expected_language=None,corpus="control"))
    novel=json.loads(Path(__file__).with_name("heldout.json").read_text())["cases"]
    assert len(novel)==16 and not ({c["id"] for c in cases}&{c["id"] for c in novel})
    for i,c in enumerate(novel):
        parts=[sample(out/"temp.wav",v,t) for v,t in c["parts"]]
        signal=np.concatenate([x for j,p in enumerate(parts) for x in ((np.zeros(2400,dtype=np.float32),p) if j else (p,))])
        if c["condition"]=="quiet":signal*=.22
        if c["condition"]=="noise":signal+=np.random.default_rng(1926+i).normal(0,.009,len(signal)).astype(np.float32)
        save_wave(audio/(c["id"]+".wav"),signal);c["corpus"]="heldout_synthetic"
    (out/"temp.wav").unlink(missing_ok=True)
    cases.extend(novel)
    manifest=dict(cases=cases,audio_sha256={p.name:hashfile(p) for p in audio.glob("*.wav")},
        original_zip_sha256=hashfile(source),heldout_bank_sha256=hashfile(Path(__file__).with_name("heldout.json")),
        scope="original 40 plus 16 new synthetic and silence; no natural speaker claims")
    (out/"corpus.json").write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding="utf-8")
def human(out):
    """Separate public human Venezuelan speech corpus, selection frozen before model execution."""
    import zipfile,csv,io
    out.mkdir(exist_ok=True,parents=True);audio=out/"audio";audio.mkdir(exist_ok=True)
    base="https://openslr.trmal.net/resources/75/"
    for name in ("es_ve_female.zip","line_index_female.tsv","LICENSE"):
        subprocess.run(["curl","--fail","--location","--retry","2","--max-time","300",base+name,"-o",str(out/name)],check=True)
    archive=out/"es_ve_female.zip"
    index=out/"line_index_female.tsv"
    rows=list(csv.reader(index.read_text(encoding="utf-8-sig").splitlines(),delimiter="\t"))
    candidates=[(r[0].strip(),r[1].strip()) for r in rows if len(r)>=2 and r[0].strip() and r[1].strip()]
    cases=[]
    with zipfile.ZipFile(archive) as z:
        wavs={Path(n).stem:n for n in z.namelist() if n.lower().endswith(".wav")}
        ranked=sorted([(id,ref,wavs.get(Path(id).stem)) for id,ref in candidates if Path(id).stem in wavs],
            key=lambda r:hashlib.sha256(("MIA-1EC2-SLR75-v1:"+r[0]).encode()).hexdigest())
        assert len(ranked)>=12
        for i,(id,ref,member) in enumerate(ranked[:12]):
            data=z.read(member)
            with wave.open(io.BytesIO(data),"rb") as w:
                assert w.getsampwidth()==2
                rate=w.getframerate();channels=w.getnchannels()
                signal=np.frombuffer(w.readframes(w.getnframes()),dtype="<i2").astype(np.float32)/32768
                if channels>1:signal=signal.reshape(-1,channels).mean(axis=1)
            factor=gcd(rate,16000)
            signal=resample_poly(signal,16000//factor,rate//factor).astype(np.float32)
            case="VE%02d"%(i+1);save_wave(audio/(case+".wav"),signal)
            cases.append(dict(id=case,source_id=id,source_member=member,source_wav_sha256=hashlib.sha256(data).hexdigest(),
                reference=ref,group="es",expected_language="es",condition="public_recording",corpus="slr75"))
    manifest=dict(cases=cases,audio_sha256={p.name:hashfile(p) for p in audio.glob("*.wav")},
        source_archive_sha256=hashfile(archive),source_index_sha256=hashfile(index),
        source="OpenSLR SLR75, female volunteer recordings; CC BY-SA 4.0; Google Inc. 2018, 2019",
        citation="Guevara-Rukoz et al., Crowdsourcing Latin American Spanish for Low-Resource Text-to-Speech, LREC 2020, https://aclanthology.org/2020.lrec-1.801/",
        caveat="12 deterministically selected clips; speaker uniqueness and absence from Whisper training unverified; no voice cloning.")
    (out/"corpus.json").write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding="utf-8")
    archive.unlink();index.unlink()
def run_arm(name,corpus,out):
    sys.addaudithook(reject_network)
    path=model_path(name,True);manifest=json.loads((corpus/"corpus.json").read_text())
    for p,d in manifest["audio_sha256"].items():assert hashfile(corpus/"audio"/p)==d
    out.mkdir(exist_ok=True,parents=True)
    speech=LocalSpeech(name)
    start=perf_counter();cpu=process_time()
    speech.model=WhisperModel(str(path),device="cpu",compute_type="int8",cpu_threads=4,local_files_only=True)
    load=dict(model=name,revision=PINS[name][0],model_sha256=PINS[name][1],model_bytes=(path/"model.bin").stat().st_size,
        model_load_ms=(perf_counter()-start)*1000,model_load_cpu_ms=(process_time()-cpu)*1000,
        peak_rss_after_load_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        platform=platform.platform(),cpu_threads=4,backend="CPU int8",beam=5,
        corpus_sha256=hashfile(corpus/"corpus.json"))
    start=perf_counter();speech.transcribe(np.zeros(16000,dtype=np.float32),"auto")
    load["warmup_ms"]=(perf_counter()-start)*1000
    (out/"manifest.json").write_text(json.dumps(load,indent=2))
    print(json.dumps(load),flush=True)
    cases=manifest["cases"]
    # Same deterministic order within both arms, one resident engine per process.
    cases=sorted(cases,key=lambda c:hashlib.sha256(("MIA-1EC2-order:"+c["id"]).encode()).hexdigest())
    rows=[]
    for c in cases:
        audio=read_pcm(corpus/"audio"/(c["id"]+".wav"))
        start=perf_counter();cpu=process_time()
        row={k:c[k] for k in ("id","reference","group","corpus","expected_language","condition")}
        row.update(model=name,audio_seconds=len(audio)/16000)
        try:
            tr=speech.transcribe(audio,"auto")
            row.update(status="completed",transcript=tr.text,language=tr.language,language_probability=tr.language_probability,
                language_correct=None if c["expected_language"] is None else tr.language==c["expected_language"],
                uncertain=list(tr.uncertain),**metrics(c["reference"],tr.text))
        except Exception as e:row.update(status="error",error=type(e).__name__)
        row.update(wall_ms=(perf_counter()-start)*1000,cpu_ms=(process_time()-cpu)*1000,
            peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
        rows.append(row);print(json.dumps(row,ensure_ascii=False),flush=True)
        with (out/"rows.jsonl").open("a",encoding="utf-8") as f:f.write(json.dumps(row,ensure_ascii=False)+"\n")
    assert len(rows)==len(cases)
    summary={}
    for scope in sorted({r["corpus"] for r in rows}):
        r=[x for x in rows if x["corpus"]==scope];v=[x for x in r if x["status"]=="completed"]
        summary[scope]=dict(n=len(r),completed=len(v),literal_exact=sum(x["literal_exact"] for x in v),
            literal_micro_wer=sum(x["word_edits"] for x in v)/max(1,sum(x["reference_words"] for x in v)),
            language_correct=sum(x["language_correct"] is True for x in v),language_scored=sum(x["language_correct"] is not None for x in v),
            wall_ms=stats([x["wall_ms"] for x in v]),cpu_ms=stats([x["cpu_ms"] for x in v]),
            peak_rss_kib=max(x["peak_rss_kib"] for x in r))
    (out/"summary.json").write_text(json.dumps(summary,indent=2))
    print(json.dumps(dict(model=name,summary=summary)),flush=True)
    return int(any(x["status"]!="completed" for x in rows))
def main():
    a=argparse.ArgumentParser();a.add_argument("action",choices=["prepare","frozen","human","run"])
    a.add_argument("--corpus",type=Path);a.add_argument("--output",type=Path);a.add_argument("--model",choices=PINS)
    x=a.parse_args()
    if x.action=="prepare":
        for name in PINS:print(name,model_path(name,False),flush=True)
    elif x.action=="frozen":frozen(x.output,None)
    elif x.action=="human":human(x.output)
    else:return run_arm(x.model,x.corpus,x.output)
    return 0
if __name__=="__main__":raise SystemExit(main())
