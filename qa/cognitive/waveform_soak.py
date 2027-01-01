"""One resident CPU voice, repeated same text. Synthetic input. Offline. No sink."""
import gc
import hashlib
import json
from pathlib import Path
import resource
import sys
from time import perf_counter
import mia_neural_voice as voice


def rss():
    return int(next(x.split()[1] for x in Path('/proc/self/status').read_text().splitlines()
                    if x.startswith("VmRSS:")))


def run():
    sys.addaudithook(voice.prohibit_network)
    if not voice.ready("Dora"):
        raise ValueError("Missing verified voice")
    engine={"Dora":voice.load_engine("Dora",threads=1)}
    print(json.dumps(dict(start_kib=rss())),flush=True)
    texts=[("en","Can we talk about Jesus Christ?"),("es","¿Podemos hablar de Jesucristo?")]
    for i in range(16):
        lang,text=texts[i%2]
        start=perf_counter()
        pcm=voice.synthesize(text,"Dora",lang,engines=engine)
        cues=voice.wave_visemes(pcm)
        took=perf_counter()-start
        digest=hashlib.sha256(pcm).hexdigest()
        del pcm,cues
        gc.collect()
        print(json.dumps(dict(iteration=i+1,lang=lang,ready_s=took,sha256=digest,rss_kib=rss(),
                    peak_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)),flush=True)


if __name__=="__main__":
    run()
