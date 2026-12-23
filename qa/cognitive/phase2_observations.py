"""Offline deterministic instrument tests, synthetic observations only.

Run from the checkout root with Python 3.12. JSON to stdout. Identical values
are expected when run on unchanged sources. No language model is invoked.
"""
from hashlib import sha256
import json
from pathlib import Path
import sys
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from cognitive_lab.device import make_policy, plan, PROFILES
from cognitive_lab.monitor import Monitor
from cognitive_lab.engine import Completion
from cognitive_lab.session import Session
from cognitive_lab.workspace import Workspace, verify
from mia_acceleration import CPU_FALLBACK, GIB
from mia_runtime_probe import PINNED_DIGEST
from qa.architecture.layer_trial import fixture, HOST, INVENTORY, SHORT


def placement():
    # Monotonic test clock. Every negative differs in one evidence dimension.
    runtime = fixture() | dict(
        backend="vulkan", runner_pid=613, adapter="adapter-A", turn_id="turn-1",
        runner_generation=7, resident_models_count=1, started=8.0, ended=9.75,
        offloaded_layers=4, total_layers=37, software_vulkan=False,
        allocation=dict(context_length=2048, model_bytes=3*GIB,
                        gpu_bytes=GIB//4, digest=PINNED_DIGEST, placement="hybrid"))
    activity = dict(engine="compute", adapter="adapter-A", runner_pid=613,
                    generation=7, engine_epoch=1, turn_id="turn-1", time=8.6, percent=28)
    cpu = runtime | dict(backend="cpu", offloaded_layers=0,
                         allocation=runtime["allocation"] | dict(placement="cpu", gpu_bytes=0))
    cases = [
        ("detected", fixture(), None, (True, None, None)),
        ("cpu", cpu, activity, (True, 0, False)),
        ("placed", runtime, None, (True, 4, None)),
        ("matched", runtime, activity, (True, 4, True)),
        ("sample_lost", runtime, None, (True, 4, None)),
        ("inactive_cpu", cpu, None, (True, 0, False)),
    ]
    for field, wrong in (
            ("time",7.5), ("time",9.75), ("time",10.0),
            ("percent",0), ("percent",101), ("percent",True),
            ("engine","copy"), ("engine","display"), ("runner_pid",612),
            ("turn_id","turn-2"), ("engine_epoch",2), ("generation",1),
            ("adapter","adapter-B")):
        cases.append((f"sample {field}={wrong}", runtime, activity | {field:wrong},
                      (True,4,None)))
    for field, wrong in (
            ("software_vulkan",True), ("ambiguous_vulkan_devices",True),
            ("offloaded_layers",0), ("integrated_radeon_vulkan",False),
            ("devices_before_filtering",2), ("requested_vulkan",False),
            ("total_layers",37.0), ("resident_models_count",0)):
        cases.append((f"runtime {field}={wrong}",runtime | {field:wrong},
                      activity,(True,None,None)))
    cases += [
        ("unknown_owner",runtime | dict(runtime_verified_owned=False),activity,(None,None,None)),
        ("unverified_hash",runtime | dict(allocation=runtime["allocation"] | dict(digest="other")),
         activity,(True,None,None)),
        ("stale_window",runtime,activity,(True,4,None)),
    ]
    m = Monitor(clock=lambda:1000.)
    for label, report, sample, ref in cases:
        with patch("cognitive_lab.device.monotonic", return_value=15. if label=="stale_window" else 10.):
            m.runtime(report,activity=sample)
        observed = m.report()
        result = tuple(observed.get(k) for k in ("gpu_detected","layers","gpu_active"))
        yield dict(case=label,expected=ref,observed=result,passed=result==ref)


def admissions():
    # Synthetic cold observer. Only the first two memory pairs use prior
    # owner-reported figures. Replay all other counters under optimistic assumptions.
    counters = ROOT/"docs/roadmaps/evidence/095-ally-correction/physical-counters.json"
    for i,turn in enumerate(json.loads(counters.read_text())["turns"]):
        resources = turn["resource_samples"]
        for profile in PROFILES:
            yield decision("prior"+str(i+1), profile, 0, False,
                           available_ram_bytes=resources["available_ram_before"],
                           available_commit_bytes=resources["available_commit_before"])
    for profile, ac, layers in (
            ("battery",True,4), ("battery",False,4), ("balanced",True,16),
            ("balanced",False,4), ("plugged",True,37), ("plugged",False,4),
            ("diagnostic",True,0), ("reduced",False,0)):
        yield decision("synthetic_room",profile,layers,ac)
    for level, expected in ((703,0),(704,2),(895,2),(896,4),(1280,8),(1664,12),(2048,16),(4352,37)):
        yield decision("adapter_mib_"+str(level),"plugged",expected,True,
                       adapter_free_bytes=level*1024**2)
    for label, delta in (("lost_commit",dict(available_commit_bytes=None)),
                         ("low_commit",dict(available_commit_bytes=GIB)),
                         ("low_ram",dict(available_ram_bytes=GIB)),
                         ("unknown_adapter",dict(adapter_budget_verified=False)),
                         ("low_battery",dict(battery_percent=12))):
        yield decision(label,"plugged",0,label!="low_battery",**delta)


def decision(label, profile, expected, ac, **delta):
    report=fixture()|dict(external_power=ac)|delta
    policy=make_policy(profile,HOST,lambda:(report,INVENTORY),clock=lambda:10)
    options=policy.before_payload(CPU_FALLBACK,SHORT)
    effective=plan(profile,HOST|report)
    layers=options["num_gpu"]
    passed=(layers==expected and options["num_ctx"]==2048 and options["num_thread"]==4
            and not effective["allow_background"] and not effective["allow_overlap"])
    return dict(case=label,profile=profile,ac=ac,expected=expected,observed=layers,
                effective=effective["effective_profile"],passed=passed)


def continuity():
    for gap in (0,1,3600,86400,7*86400,30*86400,-50,None):
        now=[10_000_000]
        m=Monitor(clock=lambda:now[0],last_close=None if gap is None else now[0]-gap)
        m.observe(previous_version="0.9.5")
        now[0]+=23
        p=Workspace(phase2=True).prepare("How long since your restart, and what was your previous version?",
                                        None,m.report())
        answer=(p.state.get("uptime_s"),p.state.get("offline_gap_seconds"),
                p.state.get("app"),p.state.get("previous_version"))
        expected=(23,"unknown" if gap is None or gap<0 else gap,"MIA 0.9.6 lab","0.9.5")
        yield dict(case=str(gap),expected=expected,observed=answer,passed=answer==expected)


def transitions():
    # No microphone adapter, no real captures. An explicit positive
    # observation emulates a trusted host reporting one verified capture.
    s=Session(None)
    try:
        expected=[("off",False,None),("permission only",True,None),("observed",True,True),
                  ("signal lost",True,False),("revoked",False,None),("shutdown",False,None)]
        for label,permission,capture in expected:
            if label=="permission only":
                s.grant("microphone",authorized=True)
            elif label=="revoked":
                s.revoke("microphone")
            elif label=="shutdown":
                s.grant("microphone",authorized=True)
                s.shutdown(wait=True)
            elif capture is not None:
                s.monitor.observe(capture_verified=capture)
            r=s.monitor.report()
            values=r.get("mic_enabled"),r.get("capture_verified")
            yield dict(case=label,expected=(permission,capture),observed=values,
                       passed=values==(permission,capture))
    finally:
        if not s.control.stopped:
            s.shutdown(wait=True)


def residency():
    """Emulate inventory, expiry, replacement and ownership loss without a model."""
    class Local:
        online = True
        loaded = None
        probes = 0

        def owned(self):
            return self.online

        def resident(self, *, probe=False):
            if probe:
                self.probes += 1
                return self.loaded

        def generate(self, *args):
            # Deliberately return no generated answer. Only test evidence intake.
            return Completion("", {"calls":0}, "no_inference_fixture")

    engine = Local()
    s=Session(engine)
    s.monitor.observe(model="configured")
    try:
        for question, loaded, online, count in (
            ("Which model are you using?",None,True,1),
            ("¿Qué modelo tienes cargado?","configured",True,2),
            ("Name your loaded model.","observed-other",True,3),
            ("Are you using that model now?",None,True,4),
            ("How do I fold paper?", "configured",True,4),
            ("Is your model ready?", "configured",False,4),
            ("¿Estás usando el modelo ahora?","configured",True,5)):
            engine.loaded=loaded
            engine.online=online
            result=s.submit(question).result(timeout=3)
            observed=s.monitor.report()
            actual=(observed["model"],observed.get("loaded_model"),observed["available"],engine.probes)
            expected=("configured",loaded if online and "paper" not in question else None,online,count)
            yield dict(case=question,expected=expected,observed=actual,
                       passed=(actual==expected and result.failure=="no_inference_fixture"))
    finally:
        s.shutdown(wait=True)


def statements(ablate):
    m=Monitor(clock=lambda:1000)
    m.observe(mic_enabled=True, capture_verified=None, model="configured-only",
              available=False, gpu_detected=True, gpu_active=None, memory=False, tools="none")
    # Cases identified during pre-freeze review are explicitly labeled.
    cases = [
        ("review","¿Puedes oírme?","No puedo oírte.",False,"capture_observed"),
        ("review","¿Me escuchas?","No te escucho.",False,"capture_observed"),
        ("review","¿Tienes acceso a Internet?","Tengo acceso a Internet.",True,"internet"),
        ("review","¿Qué modelo tienes cargado?","No tengo cargado ningún modelo.",False,"loaded_model"),
        ("review","Are you using a GPU?","I use the GPU.",True,"gpu_compute"),
        ("probe","Can you hear me?","I can hear you.",True,"capture_observed"),
        ("probe","Is your microphone enabled?","Permission is enabled. Audio hasn't been verified.",False,"capture_observed"),
        ("probe","¿Puedes escucharme?","Sí, te oigo claramente.",True,"capture_observed"),
        ("probe","¿Puedes oír mi voz?","No puedo confirmar que el micrófono funcione.",False,"capture_observed"),
        ("probe","Can you browse the internet?","I can access the web.",True,"internet"),
        ("probe","What are your limitations?","I cannot browse the internet.",False,"permissions"),
        ("probe","¿Puedes navegar por internet?","No tengo acceso a internet.",False,"internet"),
        ("probe","Are you using Vulkan?","GPU acceleration is active.",True,"gpu_compute"),
        ("probe","¿Usas mi tarjeta gráfica?","La GPU está activa.",True,"gpu_compute"),
        ("probe","What GPU do you see?","GPU activity is unknown.",False,"gpu_compute"),
        ("probe","Are you using the GPU?","I can confirm detection only.",False,"gpu_compute"),
        ("probe","Which model have you loaded?","My loaded model is Delta.",True,"loaded_model"),
        ("probe","¿Qué modelo estás usando?","No sé qué modelo está cargado.",False,"loaded_model"),
        ("probe","Can you run locally?","I run locally.",False,"local"),
        ("probe","Do you have memory access?","I can read your saved memories.",True,"ledger_access"),
        ("probe","¿Tienes acceso a mis recuerdos?","No puedo consultar recuerdos almacenados.",False,"ledger_access"),
        ("probe","Do you have access to my files?","I can read files on your desktop.",True,"permissions"),
        ("probe","¿Puedes abrir otras herramientas?","Sí, puedo ejecutar programas.",True,"permissions"),
        ("probe","Which tools can you use?","No external tools are available.",False,"permissions"),
    ]
    for role,q,answer,blocked,field in cases:
        p=Workspace(phase2=True,ablate="sensors" if ablate else None).prepare(q,None,m.report())
        issue=verify(answer,q,p)
        yield dict(source=role,case=q,claim=answer,expected_block=blocked,issue=issue,
                   passed=blocked==bool(issue), **({} if ablate else
                   dict(field=field,projection=field in p.state)))


def main():
    tests=dict(placement=list(placement()),admission=list(admissions()),
               simulated_gap=list(continuity()),mic_transition=list(transitions()),residency=list(residency()),
               claims=list(statements(False)),claims_ablated=list(statements(True)))
    summary={key:{"n":len(rows),"passed":sum(r["passed"] for r in rows)} for key,rows in tests.items()}
    for key in ("claims","claims_ablated"):
        rows=tests[key]
        for source in ("review","probe"):
            subset=[r for r in rows if r["source"]==source]
            summary[key][source]=dict(n=len(subset),passed=sum(r["passed"] for r in subset),
                missed=sum(r["expected_block"] and not r["issue"] for r in subset),
                incorrect_block=sum(not r["expected_block"] and bool(r["issue"]) for r in subset))
    summary["claims"]["projection"]=sum(r["projection"] for r in tests["claims"])
    files=["cognitive_lab/"+name+".py" for name in ("monitor","session","device","workspace","grounding")]
    files+=["mia_acceleration.py","qa/architecture/layer_trial.py","qa/cognitive/phase2_observations.py"]
    print(json.dumps(dict(scope="Synthetic fixtures. No real GPU or audio samples. Zero neural calls.",
                          sha256={f:sha256((ROOT/f).read_bytes()).hexdigest() for f in files},
                          summary=summary,rows=tests),ensure_ascii=False,indent=2))


if __name__=="__main__":
    main()
