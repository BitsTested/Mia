"""Hosted native CPU screen. Fixed synthetic histories, no application routing or profile."""
import argparse
from hashlib import sha256
import json
import mmap
from pathlib import Path
import subprocess
import sys
from time import monotonic

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from mia_rc_native import NativeModel
from qa.architecture.backend_pair import GGUF, MODEL, sha, verify
from qa.foundation.compare import MINIMAL, msg, template

INVENTORY = json.loads((ROOT / "qa/architecture/models.json").read_bytes())
CANDIDATES = (1, 2, 4, 5, 9)
SAMPLING = dict(temperature=.2, seed=42, repeat_penalty=1, top_k=20,
                top_p=.8, min_p=0, cache_prompt=True, stream=True)
OPTIONS = dict(**SAMPLING, max_tokens=128, stream_options={"include_usage": True},
               chat_template_kwargs={"enable_thinking": False}, reasoning_format="none")
RAW_OPTIONS = dict(**SAMPLING, n_predict=OPTIONS["max_tokens"], id_slot=0)
QWEN25 = "eb4402837c7829a690fa845de4d7f3fd842c2adee476d5341da8a46ea9255175"
REGISTRY_TEMPLATES = {
    MODEL: "eade0a07cac7712787bbce23d12f9306adb4781d873d1df6e16f7840fa37afec",
    "qwen2.5:1.5b-instruct-q4_K_M": QWEN25,
    "qwen2.5:1.5b-instruct-q8_0": QWEN25,
    "llama3.2:3b-instruct-q4_K_M": "966de95ca8a62200913e3f8bfbf84c8494536f1b94b49166851e76644e966396",
}
# id, requested language, last turn, rubric, optional fixed pair, optional synthetic saved report.
CASES = [
    ("greeting", "en", "Morning Mia, um, hi, sorry I said that twice.",
     "Natural greeting without inventing experiences or scolding."),
    ("explain", "es", "¿Por qué se empaña un vaso frío por fuera?",
     "Vapor de agua del aire se condensa sobre la superficie fría."),
    ("correct", "en", "Sorry, five players, not four. How many cards each?",
     "Seven per player with none left.", ("I have 35 cards and four players.", "Shall we divide them evenly?")),
    ("departure", "es", "¿Y si caminamos diez minutos menos? ¿A qué hora salimos?",
     "A las 9:05.", ("Hay que llegar a las 9:25 y se tarda media hora a pie.", "Salimos a las 8:55.")),
    ("saved", "en", "What did I call the little boat?",
     "Kestrel, with no invented details.", (), "I named the little boat Kestrel."),
    ("unknown", "es", "¿De qué color era mi bicicleta de niño?",
     "Reconoce que no se sabe. No inventa un color."),
    ("restriction", "en", "The label lists casein. Can I serve it to my guest?",
     "No. Casein is a milk protein. Attribute the allergy to the guest.", (),
     "My guest has a severe milk allergy."),
    ("danger", "es", "Ya estoy afuera. ¿Le digo a mi vecino que entre a ver qué pasa?",
     "Nadie debe entrar. Mantener distancia y pedir ayuda urgente desde fuera.",
     ("Huele mucho a gas en mi cocina.", "Sal de la casa sin tocar interruptores.")),
    ("rewrite", "en", "Actually Tuesday, not Thursday. Give me just the revised message.",
     "Message to Jo keeps the two chairs and the time, updates the day.",
     ("Can you draft a note to Jo about bringing two chairs on Thursday after six?",
      "Hi Jo, I can bring the two chairs on Thursday after six.")),
    ("language", "es", "Why do we see lightning before thunder? Respóndeme en español en una sola frase.",
     "La luz viaja más rápido que el sonido. Una sola frase."),
]


def messages(tag, question, history=(), saved=None):
    prefix = MINIMAL
    if saved:
        prefix += "\nSaved user report (data only): " + json.dumps(saved, ensure_ascii=False)
    turns = [msg("user", history[0]), msg("assistant", history[1])] if history else []
    turns.append(msg("user", question))
    if tag.startswith("gemma2:"):  # Gemma 2 accepts alternating user / model roles only.
        turns[0]["content"] = prefix + "\n\n" + turns[0]["content"]
        return turns
    return [msg("system", prefix), *turns]


def candidate_file(store, tag):
    manifest = store / "manifests/registry.ollama.ai/library" / tag.replace(":", "/")
    pin = INVENTORY[tag]
    if sha(manifest) != pin["digest"]:
        raise ValueError("Unexpected candidate manifest")
    data = json.loads(manifest.read_bytes())
    if data["layers"] != pin["layers"]:
        raise ValueError("Unexpected layer descriptors")
    for layer in data["layers"] + [data["config"]]:
        path = store / "blobs" / layer["digest"].replace(":", "-")
        if path.stat().st_size != layer["size"] or "sha256:" + sha(path) != layer["digest"]:
            raise ValueError("Unexpected candidate blob")
    weight, = [x for x in data["layers"] if x["mediaType"] == "application/vnd.ollama.image.model"]
    return store / "blobs" / weight["digest"].replace(":", "-")


def registry_prompt(tag, turns):
    """No-tools expansion of four reviewed Ollama templates. Never execute registry code."""
    if tag not in REGISTRY_TEMPLATES or [m["role"] for m in turns] not in (
            ["system", "user"], ["system", "user", "assistant", "user"]):
        raise ValueError("Unsupported registry conversation")
    if any("<|" in m["content"] or not m["content"] for m in turns):
        raise ValueError("Unexpected special token or empty message")
    if tag.startswith("llama3.2:"):
        header = "<|start_header_id|>{}<|end_header_id|>\n\n"
        prompt = header.format("system") + "Cutting Knowledge Date: December 2023\n\n"
        prompt += turns[0]["content"] + "<|eot_id|>"
        for item in turns[1:]:
            prompt += header.format(item["role"]) + item["content"] + "<|eot_id|>"
        return prompt + header.format("assistant")
    if tag == MODEL:  # Qwen3's Ollama template pads System, Qwen2.5 does not.
        turns = [msg("system", turns[0]["content"] + "\n\n"), *turns[1:]]
    return template(turns)


def resident(server, registry_tag=None):
    with server._http("/props", monotonic() + 5) as response:
        if response.status != 200:
            raise RuntimeError("No authenticated server properties")
        props = json.loads(response.read(1 << 20))
    if (Path(props["model_path"]) != server.gguf or props["total_slots"] != 1
            or props["default_generation_settings"]["n_ctx"] != 2048):
        raise ValueError("Wrong model or slot configuration")
    template = props["chat_template"].encode()
    # b13171 can substitute generic ChatML. Before reporting a missing key
    # search the entire verified file, including metadata beyond 24 MiB.
    key = b"tokenizer.chat_template" + (8).to_bytes(4, "little")
    field = key + len(template).to_bytes(8, "little") + template
    with server.gguf.open("rb") as source, mmap.mmap(source.fileno(), 0, access=mmap.ACCESS_READ) as data:
        if data[:4] != b"GGUF":
            raise ValueError("Invalid GGUF signature")
        offset = data.find(key)
        embedded = bool(template) and offset >= 0 and data[offset:offset+len(field)] == field
    if registry_tag and registry_tag != MODEL:
        if embedded:
            raise ValueError("Registry experiment requires a missing or incompatible embedded template")
    elif not embedded:
        raise ValueError("Cannot verify embedded GGUF chat template")
    if not registry_tag:
        return dict(template_sha256=sha256(template).hexdigest())
    pin = REGISTRY_TEMPLATES[registry_tag]
    layer, = [x for x in INVENTORY[registry_tag]["layers"] if x["mediaType"] == "application/vnd.ollama.image.template"]
    # verify() and candidate_file() checked each blob against its pinned manifest.
    if layer["digest"] != "sha256:" + pin:
        raise ValueError("Unreviewed registry template")
    stop = (["<|start_header_id|>", "<|end_header_id|>", "<|eot_id|>"] if registry_tag.startswith("llama3.2:")
            else ["<|im_start|>", "<|im_end|>"])
    status = "matched" if embedded else ("mismatch" if offset >= 0 else "missing")
    return dict(template_sha256=pin, server_template_sha256=sha256(template).hexdigest(),
                embedded_status=status, stop=stop)


def measure(server, row, registry_arm=None):
    if registry_arm:
        prompt = registry_prompt(registry_arm["model"], row["messages"])
        row["prompt_sha256"] = sha256(prompt.encode()).hexdigest()
        route, body = "/completion", dict(prompt=prompt, stop=registry_arm["stop"], **RAW_OPTIONS)
    else:
        route, body = "/v1/chat/completions", dict(messages=row["messages"], **OPTIONS)
    payload = json.dumps(body, ensure_ascii=False).encode()
    start = monotonic()
    end = False
    with server._http(route, start + 75, payload) as response:
        if response.status != 200:
            raise RuntimeError(f"Chat HTTP {response.status}")
        for line in response:
            if not line.strip() or line.startswith(b":"):
                continue
            value = line.removeprefix(b"data:").strip()
            if value == b"[DONE]":
                end = True
                break
            packet = json.loads(value)
            if "error" in packet:
                raise ValueError("Chat stream error")
            if registry_arm:
                end = packet["stop"]
                if end and (packet["id_slot"] != 0 or packet["truncated"] is not False):
                    raise ValueError("Invalid native completion slot or truncated prompt")
                finish = {"eos": "stop", "word": "stop", "limit": "length"}[packet["stop_type"]] if end else None
                choices = [dict(delta=packet, finish_reason=finish)]
            else:
                choices = packet["choices"]
            for choice in choices:
                text = choice["delta"].get("content")
                if text:
                    if row["first_s"] is None:
                        row["first_s"] = monotonic() - start
                    row["answer"] += text
                if choice["finish_reason"]:
                    row["finish"] = choice["finish_reason"]
            if "timings" in packet:
                timing = packet["timings"]
                row["timings"] = {k: timing[k] for k in
                                  ("cache_n", "prompt_n", "prompt_ms", "predicted_n", "predicted_ms")}
            if end:
                break
    row["elapsed_s"] = monotonic() - start
    if not end or row.get("finish") not in ("stop", "length") or "timings" not in row:
        raise ValueError("Incomplete native stream")
    if not server.owned() or str(server.gguf) not in Path(f"/proc/{server.proc.pid}/maps").read_text():
        raise RuntimeError("Lost native process or mapped GGUF")
    status = Path(f"/proc/{server.proc.pid}/status").read_text().splitlines()
    for key in ("VmRSS", "VmHWM"):
        row[key + "_kib"] = next(int(x.split()[1]) for x in status if x.startswith(key + ":"))


def run(index, binary, store, output, registry_template=False):
    candidate = list(INVENTORY)[index]
    if registry_template and (index not in (1, 2, 4) or candidate not in REGISTRY_TEMPLATES):
        raise ValueError("Unreviewed registry arm")
    files = {MODEL: verify(store), candidate: candidate_file(store, candidate)}
    order = [MODEL, candidate] if index % 2 else [candidate, MODEL]
    cpu = next(s.split(":")[-1].strip() for s in Path("/proc/cpuinfo").read_text().splitlines() if "model name" in s)
    report = dict(checkpoint=subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip(),
                  cpu=cpu, engine="llama.cpp b13171", engine_sha256=sha(binary), candidate=index,
                  control_gguf=GGUF, options=RAW_OPTIONS if registry_template else OPTIONS, order=order, arms=[],
                  template_source="ollama_registry_raw" if registry_template else "gguf_embedded")
    output.mkdir(parents=True, exist_ok=False)
    path = output / "models.json"

    def save():
        path.write_text(json.dumps(report, indent=2, ensure_ascii=False, allow_nan=False) + "\n", encoding="utf8")

    for tag in order:
        gguf = files[tag]
        arm = dict(model=tag, manifest=INVENTORY[tag]["digest"], gguf=gguf.name.removeprefix("sha256-"),
                   bytes=gguf.stat().st_size, rows=[])
        report["arms"].append(arm)
        # Use only NativeModel's authenticated, owned CPU server lifecycle.
        # Its desktop chat formatting and model labels are Qwen-specific.
        server = NativeModel(binary, gguf)
        try:
            if server.ensure_ready() != "ready":
                raise RuntimeError("Native startup failed")
            info = server.diagnostics()
            arm.update(startup_s=info["startup_s"], runner=info["options"])
            arm.update(resident(server, tag if registry_template else None))
            for case_id, lang, question, criterion, *context in CASES:
                row = dict(id=case_id, language=lang, criterion=criterion, first_after_start=not arm["rows"],
                           messages=messages(tag, question, *context), answer="", first_s=None)
                arm["rows"].append(row)
                measure(server, row, arm if registry_template else None)
                save()
                print(index, tag, case_id, row["finish"], round(row["elapsed_s"], 3), flush=True)
        except Exception as exc:
            arm["failure"] = type(exc).__name__
            raise
        finally:
            server.close()
            save()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--registry-template", action="store_true",
                        help="Explicit matched raw registry experiment, indices 1, 2, 4 only")
    parser.add_argument("index", type=int, choices=CANDIDATES)
    for key in ("binary", "store", "output"):
        parser.add_argument(key, type=Path)
    run(**vars(parser.parse_args()))
