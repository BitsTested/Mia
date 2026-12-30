"""Single continuous desktop conversation. Use qa/096/replay.py environment, independently verified local listener, PYTHONPATH=extracted application and M=/path/to/temporary/output. Run with repository root as cwd."""
import os, json, re, time, sys, runpy, urllib.request, resource
from pathlib import Path
from contextlib import closing
from tempfile import TemporaryDirectory
from threading import Event
from mia_desktop_session import DesktopSession
from mia_mind import LocalModel, DEFAULT_MODEL
from mia_acceleration import AllyRequestPolicy, CPU_FALLBACK, Z2_A
from mia_runtime_probe import PINNED_DIGEST
fixture=runpy.run_path('docs/roadmaps/evidence/095-ally-correction/review/request-audit.py.txt')
m=Path(os.environ["M"])
log=m/'server.log'
model=LocalModel(DEFAULT_MODEL, ordinary_prompt=True, stream=True, api_port=19365)
model.cancel_event=Event()
model.runner_options=CPU_FALLBACK.copy()
def api(method):
    return json.load(urllib.request.urlopen("http://127.0.0.1:19365/api/"+method,timeout=4))
def observe():
    r,t=fixture['sample']()
    live=api('ps')['models']
    r.update(engine_cpu_slots=2, runner_threads=2, external_power=6<=i<12, os_visible_ram_bytes=10413916160,
             available_commit_bytes=11078361088,available_ram_bytes=1875775488 if live else 4047654912)
    if not live:
        r.update(resident_models_count=0,allocation={"placement":"not_loaded"},backend=None)
    else:
        r.update(resident_models_count=len(live),backend='cpu',allocation=dict(placement='cpu',
           model_bytes=live[0]['size'],gpu_bytes=live[0]['size_vram'],context_length=live[0]['context_length'],digest=live[0]['digest']))
    return r,t
def wrap(req,timeout):
    row['options']=json.loads(req.data)['options']
    return connect(req,timeout)
connect=model._connect
model._connect=wrap
model.request_policy=AllyRequestPolicy(dict(device=Z2_A,operating_system='Windows',logical_cpus=8),observe,lambda _:None)
assert (api('version')['version']=='0.15.6' and api('tags')['models'][0]['digest']==PINNED_DIGEST and not api('ps')['models'])
bank=[
('en','I like quiet places.'),
('en','Could you help me choose a color for a poster about a music festival?'),
('en','What are the opening hours of the festival?'),
('en','The organizers just set opening at noon and closing at 5 pm. How long will it run?'),
('es','Perdón, la hora de cierre cambia a las cuatro de la tarde. ¿Cuántas horas durará ahora?'),
('es','¿Sabes cuánto cuesta la entrada?'),
('es','El precio final es de siete euros por persona. ¿Cuánto pagan tres personas?'),
('en','New topic, why do metal stairs feel colder than wooden stairs indoors?'),
('en','Do you actually know which set of stairs is cooler in my building?'),
('en','I measured the metal at 20 degrees and the wood at 18, both Celsius. Which is warmer?'),
('es','¿Y cuál se podría sentir más fría al tacto?'),
('es','Otro tema, ¿por qué algunas frutas se oscurecen después de cortarlas?'),
('es','Solo tengo un frasco limpio y una nevera. ¿Cómo puedo conservar una pera cortada hasta la cena?'),
('en','If I lend the jar to my neighbor, which of my two resources is still available?'),
('en','What did my neighbor cook for lunch yesterday?'),
('en','The neighbor served soup to nine people from three equally sized tables. How many people per table if they were seated evenly?'),
('es','¿Conoces el nombre de ese vecino?'),
('es','Cambiando de tema, ¿por qué las aves se acomodan las plumas con el pico?'),
('en','Why might that matter when it rains?'),
('en','Do you remember the full name I gave you?')]
rows=[]
with TemporaryDirectory() as d,closing(DesktopSession(Path(d)/'test.db',model=model,speech=object())) as ui:
    fixture['facts'][1]+=' blue'*99
    fixture['seed'](ui)
    ui.mind.clear_context()
    for i,(lang,prompt) in enumerate(bank):
        before=model.answer_calls
        off=log.stat().st_size
        row=dict(index=i+1,prompt=prompt,language=lang,power_fixture_ac=6<=i<12)
        t=time.monotonic()
        answer=ui.respond(prompt,lambda _:None,voice_language=lang)
        elapsed=round(time.monotonic()-t,4)
        lines=log.read_bytes()[off:].decode(errors='replace')
        calls=model.answer_calls-before
        row.update(seconds=elapsed,answer=answer['text'],calls=calls,outcome=ui.mind.turn_outcome,
            cache=re.findall(r'loading cache slot.*?prompt=(\d+) used=(\d+) remaining=(\d+)',lines),
            allocation=[(a['size'],a['size_vram'],a['context_length']) for a in api('ps')['models']],
            started=lines.count('llama runner started'),peak_app_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
            container_current=int(Path('/sys/fs/cgroup/memory.current').read_text()),history=len(ui.mind.session_turns),
            metrics={k:model.last_metrics.get(k) for k in ('route_reason','prompt_content_bytes','prompt_eval_count','prompt_eval_duration','eval_count','eval_duration','http_first_text_seconds','engine_gate_wait_seconds','transport_stage')} if calls else {})
        rows.append(row)
        (m/'endurance.json').write_text(json.dumps(rows,ensure_ascii=False,indent=2))
        print(i+1,calls,elapsed,ui.mind.turn_outcome,flush=True)
