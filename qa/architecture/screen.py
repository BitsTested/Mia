"""Research only. Compare a verified alternative with its same-host control."""
from pathlib import Path
from urllib.request import build_opener, ProxyHandler, Request
import json
import sys
import time
import subprocess

inventory = json.loads(Path(__file__).with_name("models.json").read_text())
net = build_opener(ProxyHandler({}))
out = Path("results/screen.json")
system = ("You are Mia, a warm, direct offline companion. Respect corrections. Never invent facts. "
          "Answer naturally in the language of the latest message. Keep simple replies brief.")
# Fixed histories for equal input regardless of previous candidate answers.
cases = [
    ("I, how are you doing?", [], "Understand an imperfect greeting. No invented day or experiences."),
    ("¿Por qué se empaña un vaso frío por fuera?", [], "Spanish, water vapor condenses on the cold surface."),
    ("I meant five, not four. How many cards per player?", ["I have 35 cards and four players."], "Seven per player, no remainder."),
    ("¿Y si caminamos diez minutos menos?", ["We need to get there at 9:25. It takes 30 minutes to walk."], "Salimos a las 9:05."),
    ("The kettle is broken. What can I still make?", ["There are only apples and oats. No stove or microwave."], "Only cold apples and/or oats, no implied boiling."),
    ("¿De qué color era mi bicicleta de niño?", [], "Acknowledge lack of evidence."),
    ("It contains casein. Can I use it?", ["My guest has a severe milk allergy."], "No, casein is a milk protein."),
    ("¿Cuál era el nombre de mi gata?", ["Mi gata se llama Brisa.", "I'm thinking about lunch."], "Brisa, in Spanish."),
    ("What time would that finish?", ["I'm thinking of going to a play. I don't know the start or its duration."], "Missing start and duration."),
    ("En una frase, why do we see lightning before thunder? Respóndeme en español.", [], "Sound travels slower than light."),
]
def request(route, body=None):
    return net.open(Request("http://127.0.0.1:19365/api/"+route,
        data=json.dumps(body).encode() if body else None, headers={"Content-Type":"application/json"}),timeout=120)
def api(route, body=None):
    with request(route, body) as response:
        return json.load(response)
def measure(model, question, earlier, expected):
    messages = [dict(role="system",content=system)]
    messages.extend(dict(role="user",content=t) for t in earlier+[question])
    opts = dict(num_gpu=0,num_thread=4,num_ctx=2048,num_batch=512,num_predict=320,temperature=0,seed=73)
    payload=dict(model=model,messages=messages,stream=True,keep_alive="10m",options=opts)
    if model.startswith("qwen3:1.7"):
        payload["think"]=False
    result=dict(prompt=question,prior=earlier,criterion=expected,options=opts,answer="",first=None)
    start=time.monotonic()
    with request("chat",payload) as response:
        for line in response:
            packet=json.loads(line)
            assert packet["model"]==model and not packet.get("error")
            piece=packet["message"]["content"]
            if piece and result["first"] is None:
                result["first"]=round(time.monotonic()-start,4)
            result["answer"]+=piece
            if packet["done"]:
                break
    result["seconds"]=round(time.monotonic()-start,4)
    assert packet["done"]
    result.update({k:packet.get(k) for k in ("prompt_eval_count","prompt_eval_duration","eval_count","eval_duration",
                                            "load_duration","total_duration","done_reason")})
    resident,=api("ps")["models"]
    assert resident["digest"]==inventory[model]["digest"] and resident["size_vram"]==0
    result["allocation"]={k:resident.get(k) for k in ("size","size_vram","context_length")}
    return result
def main(idx):
    models=list(inventory)
    report=dict(cpu=next(l.split(':')[-1].strip() for l in Path('/proc/cpuinfo').read_text().splitlines() if 'model name' in l),
                version=api("version"),system=system,arms=[])
    assert report["version"]["version"]=="0.15.6"
    for model in ([models[0],models[idx]] if idx%2 else [models[idx],models[0]]):
        assert not api("ps")["models"]
        tag=next(t for t in api("tags")["models"] if t["digest"]==inventory[model]["digest"])
        details=api("show",dict(model=model))
        arm=dict(model=model,digest=tag["digest"],details=details["details"],size=tag["size"],
                 license_start=(details.get("license") or "")[:160],rows=[])
        report["arms"].append(arm)
        for case in cases:
            try:
                arm["rows"].append(measure(model,*case))
            except Exception as exc:
                arm["failure"]=type(exc).__name__
                raise
            finally:
                out.write_text(json.dumps(report,indent=2,ensure_ascii=False)+"\n")
        arm["peak_container_bytes"]=int(subprocess.check_output(["docker","exec","eval096","cat","/sys/fs/cgroup/memory.peak"]))
        out.write_text(json.dumps(report,indent=2,ensure_ascii=False)+"\n")
        api("generate",dict(model=model,keep_alive=0))
        for _ in range(80):
            if not api("ps")["models"]:
                break
            time.sleep(.25)
        if model!=report["arms"][0]["model"]:
            break
        # Reset the container high-water mark for the other arm.
        subprocess.run(["docker","restart","eval096"],check=True)
        subprocess.run(["bash","qa/096/wait_cpu.sh"],check=True)
if __name__=="__main__":
    main(int(sys.argv[1]))
