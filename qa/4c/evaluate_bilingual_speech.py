"""Independent 4C acoustic QA: paired same-model synthetic baseline and candidate.

No reference text, expected words or expected language are supplied to ASR.
No real speaker, microphone or accent acceptance is implied.
"""
import json
import re
import sys
import tempfile
import unicodedata
from pathlib import Path
from time import perf_counter
import numpy as np
from evaluate_voice import sample, reject_network
from mia_voice import LocalSpeech, MODEL_NAME, MIN_RMS

def words(text):
    text=unicodedata.normalize("NFKD",text.casefold())
    return re.findall(r"\w+(?:['-]\w+)*","".join(c for c in text if not unicodedata.combining(c)))

def wer(reference, hypothesis):
    a,b=words(reference),words(hypothesis)
    row=list(range(len(b)+1))
    for i,x in enumerate(a,1):
        following=[i]
        for j,y in enumerate(b,1):
            following.append(min(row[j]+1,following[-1]+1,row[j-1]+(x!=y)))
        row=following
    return row[-1]/max(1,len(a))

def main(model_name=MODEL_NAME,experimental=False):
    sys.addaudithook(reject_network)
    speech=LocalSpeech(model_name,experimental_adaptive=experimental)
    speech.load(download=False)
    results=[]
    with tempfile.TemporaryDirectory() as tmp:
        p=Path(tmp)/"sample.wav"
        def audio(voice,text):
            return sample(p,voice,text)
        def check(name,signal,reference,lang,required,forbidden=(),exploratory=False):
            # Same exact audio and model; original first-pass options kept.
            started=perf_counter()
            baseline,_,_=speech._decode(signal,"auto")
            base_ms=(perf_counter()-started)*1000
            started=perf_counter()
            candidate=speech.transcribe(signal,"auto")
            cand_ms=(perf_counter()-started)*1000
            def grade(t):
                normalized=" ".join(words(t.text))
                return ((lang is None or t.language==lang) and
                        all(re.search(pattern,normalized) for pattern in required) and
                        not any(re.search(pattern,normalized) for pattern in forbidden))
            row={"case":name,"reference":reference,"baseline":baseline.text,
                 "baseline_language":baseline.language,"baseline_pass":grade(baseline),
                 "baseline_wer":round(wer(reference,baseline.text),4),"baseline_ms":round(base_ms,3),
                 "candidate":candidate.text,"candidate_language":candidate.language,"pass":grade(candidate),
                 "candidate_wer":round(wer(reference,candidate.text),4),"candidate_ms":round(cand_ms,3),
                 "uncertain":list(candidate.uncertain),"decodes":dict(speech.last_recognition),
                 "seconds":round(len(signal)/16000,3),"exploratory":exploratory}
            results.append(row)
            print(json.dumps(row,ensure_ascii=False),flush=True)
        check("english_short",audio("en-us","Close the door."),"Close the door.","en",
              [r"\bclose\b",r"\bdoor\b"],[r"\bopen\b"])
        check("spanish_short",audio("es","Abre la ventana."),"Abre la ventana.","es",
              [r"\babre\b",r"\bventana\b"],[r"\bcierra\b"])
        ref="Do not delete forty seven files."
        check("english_negative_quantity",audio("en-gb",ref),ref,"en",
              [r"\b(?:not|don't)\b",r"\bdelete\b",r"\b(?:47|forty seven|forty-seven)\b",r"\bfiles\b"])
        ref="No cierres treinta ventanas."
        signal=audio("es",ref)
        noise=np.random.default_rng(812).normal(0,.009,len(signal)).astype(np.float32)
        check("spanish_noisy_negative_quantity",signal+noise,ref,"es",
              [r"\bno\b",r"\bcierres\b",r"\b(?:30|treinta)\b",r"\bventanas\b"])
        ref="Please keep nine folders."
        check("quiet_quantity",audio("en-us",ref)*.22,ref,"en",
              [r"\bkeep\b",r"\b(?:9|nine)\b",r"\bfolders\b"],[r"\bnot\b"])
        ref="Guarda veintitrés fotos."
        check("spanish_quantity",audio("es",ref),ref,"es",
              [r"\bguarda\b",r"\b(?:23|veintitres)\b",r"\bfotos\b"],[r"\bno\b"])
        left="Keep the lights on."
        right="No cierres la puerta."
        mixed=np.concatenate((audio("en-us",left),np.zeros(4800,dtype=np.float32),audio("es",right)))
        check("mixed_pause",mixed,left+" "+right,None,
              [r"\blights\b",r"\bon\b",r"\bno\b",r"\bcierres\b",r"\bpuerta\b"],exploratory=True)
        ref="Pana, esa vaina está chévere."
        check("venezuelan_vocabulary",audio("es",ref),ref,"es",
              [r"\bpana\b",r"\bvaina\b",r"\bchevere\b"],exploratory=True)
        ref="Youse are drawlin with that jawn."
        check("philly_vocabulary",audio("en-us",ref),ref,"en",
              [r"\b(?:youse|yous)\b",r"\b(?:drawlin|drawling)\b",r"\bjawn\b"],exploratory=True)
        # No-speech negative control must not hallucinate words or inject hints.
        check("silence",np.zeros(32000,dtype=np.float32),"",None,[],[r"\w"])
    graded=[x for x in results if not x["exploratory"]]
    print(json.dumps({"suite":"4C paired same-model acoustic quality","model":model_name,"experimental_adaptive":experimental,
                      "baseline_passed":sum(x["baseline_pass"] for x in graded),
                      "passed":sum(x["pass"] for x in graded),"total":len(graded),
                      "exploratory_passed":sum(x["pass"] for x in results if x["exploratory"]),
                      "exploratory_total":sum(x["exploratory"] for x in results)}))
    return 0 if all(x["pass"] for x in graded) else 1

if __name__=="__main__":
    import argparse
    from mia_voice import QA_MODEL_NAMES
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model",choices=QA_MODEL_NAMES,default=MODEL_NAME)
    parser.add_argument("--experimental-adaptive",action="store_true")
    args=parser.parse_args()
    sys.exit(main(args.model,args.experimental_adaptive))
