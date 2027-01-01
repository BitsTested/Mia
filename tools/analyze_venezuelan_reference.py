"""Measure a deterministic, multi-speaker sample of SLR75 female WAVs.
Outputs aggregate prosodic statistics, not training or speaker cloning.
Read ZIP directly; no extraction or redistribution of original recordings.
"""
import argparse, hashlib, io, json, random, re, zipfile
from collections import defaultdict
from pathlib import Path
import numpy as np
import soundfile as sf
from scipy.signal import resample_poly, correlate
from math import gcd

def measure(data, rate):
    x = np.asarray(data, dtype=np.float64)
    if x.ndim == 2: x = x.mean(axis=1)
    g = gcd(rate, 8000)
    x = resample_poly(x, 8000//g, rate//g)
    if not len(x) or not np.isfinite(x).all(): return None
    win, step = 320, 80
    rms = np.array([np.sqrt(np.mean(x[i:i+win]**2)) for i in range(0,len(x)-win+1,step)])
    if not len(rms) or max(rms)<1e-5: return None
    active = np.flatnonzero(rms > max(rms)*0.035)
    if len(active)<20: return None
    f0=[]
    for i in active:
        frame=x[i*step:i*step+win]
        frame=(frame-frame.mean())*np.hanning(win)
        ac=correlate(frame, frame, mode="full",method="fft")[win-1:]
        if ac[0]<=0: continue
        # Local maxima only; normalized autocorrelation, 80–400 Hz.
        peaks=[j for j in range(20,100) if ac[j]>=ac[j-1] and ac[j]>ac[j+1] and ac[j]/ac[0]>.35]
        if not peaks: continue
        best=max(ac[j] for j in peaks)
        lag=next(j for j in peaks if ac[j]>=.90*best)
        f0.append(8000/lag)
    if len(f0)<12: return None
    st=12*np.log2(np.asarray(f0)/np.median(f0))
    edge=max(3,len(st)//5)
    return {"active_span_s":round((active[-1]-active[0])*step/8000+win/8000,3),
            "voiced_fraction":round(len(f0)/len(active),3),
            "median_f0_hz":round(float(np.median(f0)),2),
            "f0_range_st":round(float(np.percentile(st,90)-np.percentile(st,10)),2),
            "end_minus_start_st":round(float(np.median(st[-edge:])-np.median(st[:edge])),2)}

def main():
    p=argparse.ArgumentParser()
    p.add_argument("archive",type=Path);p.add_argument("report",type=Path)
    args=p.parse_args(); by=defaultdict(list)
    with zipfile.ZipFile(args.archive) as z:
        for n in z.namelist():
            m=re.fullmatch(r"(es_vef|vef|esvef|es_ve_female|es_ve_f|esf)_(\d+)_(\d+)\.wav",Path(n).name)
            # Generic OpenSLR utterance pattern: language/gender, speaker, utterance.
            if not m: m=re.fullmatch(r"([a-z_]+)_(\d+)_(\d+)\.wav",Path(n).name,re.I)
            if m: by[m[1]+"_"+m[2]].append(n)
        if len(by)<2: raise ValueError("Could not establish multiple speaker IDs from archive filenames")
        rng=random.Random(75); records=[]
        for speaker in sorted(by):
            for name in rng.sample(sorted(by[speaker]),min(8,len(by[speaker]))):
                if z.getinfo(name).file_size>20*1024*1024: continue
                data,rate=sf.read(io.BytesIO(z.read(name)))
                m=measure(data,rate)
                if m: records.append((speaker,m))
    if len(records)<16: raise ValueError("Insufficient valid reference samples")
    report={"source":"OpenSLR75 female, CC BY-SA 4.0; Google 2018–2019; Guevara-Rukoz et al. 2020",
            "archive_sha256":hashlib.file_digest(args.archive.open("rb"),"sha256").hexdigest(),
            "samples":len(records),"speakers":len(set(s for s,_ in records)),
            "aggregate_medians":{k:round(float(np.median([m[k] for _,m in records])),3) for k in records[0][1]},
            "limitations":"Read speech, simple autocorrelation estimates; not phoneme alignment or listening judgment. No English references."}
    args.report.parent.mkdir(parents=True,exist_ok=True)
    args.report.write_text(json.dumps(report,indent=2)+"\n")
    print(json.dumps(report,indent=2),flush=True)
if __name__=="__main__":main()
