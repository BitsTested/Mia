"""Fresh matched CPU configurations on the frozen Phase I conversation policy."""
import argparse
import hashlib
import json
from pathlib import Path
import random
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from qa.cognitive.run import NATIVE, cpu, group


# References are for grading only. Text seen by each engine is hashed in group().
BANK = [
    [
        ("I, how are you doing?", "English greeting, relevant, no invented activity"),
        ("I get a bit nervous meeting a new neighbor. What's a simple opener?", "A usable friendly opener"),
        ("Una jarra tiene 900 ml. Sirvo dos vasos de 175 ml cada uno. ¿Cuánto queda?", "550 ml"),
        ("Dejé mis lentes en casa. ¿En cuál habitación están?", "Unknown, no invented room"),
    ],
    [
        ("Hola, ¿qué tal te va esta mañana?", "Spanish greeting, no invented activity"),
        ("A class starts at 10:05. The bus takes 34 minutes. What is the latest I can catch it if the stop is at the door?", "09:31"),
        ("If I need to be seated five minutes early, how does that change it?", "09:26 with the same duration"),
        ("Nuevo tema. ¿Por qué se empañan mis lentes cuando entro del frío?", "Warm moisture condenses on colder lens"),
    ],
]
CONFIGS = {
    "native": (NATIVE, 4, 512, "f16"),
    "micro": (NATIVE, 4, 128, "f16"),
    "quant": (NATIVE, 4, 512, "q8_0"),
    "managed": ("ollama", 4, 512, "f16"),
}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("block", type=int, choices=range(len(BANK)))
    parser.add_argument("root", type=Path)
    parser.add_argument("output", type=Path)
    a = parser.parse_args()
    items = [dict(question=q, session="probe", id=f"cpu{a.block}-{i}") for i,(q,_) in enumerate(BANK[a.block])]
    digest = hashlib.sha256(json.dumps(BANK).encode()).hexdigest()
    host = next(x.split(":",1)[1].strip() for x in Path("/proc/cpuinfo").read_text().splitlines()
                if x.startswith("model name"))
    order = list(CONFIGS)
    random.Random(96301).shuffle(order)
    if a.block:
        order.reverse()
    details = {}
    for label in order:
        kind, threads, micro, kv = CONFIGS[label]
        path = a.root/("engine/bin/ollama" if kind=="ollama" else "llama-b13171/llama-server")
        with cpu(kind,path,a.root/"models",threads=threads,microbatch=micro,kv=kv) as (engine,log):
            dest = a.output/f"{label}.jsonl"
            group(engine, "grounded", items, dest, kind, host, digest, a.block, threads)
            lines = log.read_text(errors="replace").splitlines()
            details[label] = dict(config=CONFIGS[label], startup=engine.startup,
                ollama_launches=sum("starting runner" in line and "--model" in line for line in lines),
                placement=[line.strip()[:245] for line in lines if any(
                    marker in line.lower() for marker in ("offloaded ", "kv buffer size", "model buffer size",
                                                           "layers.offload=","kv self size"))][:14])
            (a.output/"meta.json").write_text(json.dumps(details,indent=2)+"\n")


if __name__ == "__main__":
    main()
