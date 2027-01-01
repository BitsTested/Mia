"""Paired component assays. No neural responses in this file or any consciousness labels."""
from collections import defaultdict
from pathlib import Path
import json
import random
from statistics import mean,median
import sys
from tempfile import TemporaryDirectory
import time

sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from cognitive_lab.control import Control
from cognitive_lab.ledger import Ledger
from cognitive_lab.monitor import Calibration,Monitor
from cognitive_lab.speech import SpeechGate
from cognitive_lab.workspace import Workspace,verify
from cognitive_lab.engine import Completion
from cognitive_lab.session import Session


def measure(seed,root):
    rng = random.Random(seed)
    output = {}
    def record(key,test,control,**detail):
        output[key] = {"active":bool(test),"control":bool(control),**detail}
    now = 1_000_000
    def clock():
        return now
    name = "owner"+str(seed)
    monitor = Monitor(clock=clock)
    signals = {"recognition":True,"memory":True,"available":True,"gpu_active":True,"low_ram":False}
    changed = rng.choice(list(signals))
    monitor.observe(**signals)
    signals[changed] = not signals[changed]
    no_history = Monitor(clock=clock)
    for m in (monitor,no_history):
        m.observe(**signals)
    def detects(m):
        return [e["field"] for e in m.events]==[changed]
    record("A",detects(monitor),detects(no_history),field=changed)
    supply=rng.randrange(20,90)
    used=rng.randrange(1,10)
    sku="box"+str(rng.randrange(1000,9999))
    original=f"The {sku} contained {supply} markers."
    revised=f"The {sku} contained {supply+1} markers."
    q=f"How many markers remain in my {sku}?"
    style=rng.choice(("concise","warm","direct","gentle"))
    with Ledger(root,name,clock=clock) as db:
        old=db.save(original,authorized=True,entities=(sku,))
        db.correct(old,revised,authorized=True,entities=(sku,))
        lab=Session(None,db,clock=clock)
        lab.grant("memory",authorized=True)
        lab.preference(style,persist=True,authorized=True)
        lab.shutdown(wait=True)
    started=now
    with Ledger(root,"decoy",clock=clock) as other:
        for hours in (1,24,168,720):
            now=started+hours*3600
            with Ledger(root,name,clock=clock) as db:
                hits=db.search(q)
                record(f"B_{hours}",len(hits)==1 and hits[0]["text"]==revised,bool(other.search(q)),
                       hours=hours,database_bytes=db.path.stat().st_size)
    with Ledger(root,name,clock=clock) as db:
        lab=Session(None,db,clock=clock)
        initial=lab.control.tone()
        lab.grant("memory",authorized=True)
        lab.recall_style()
        record("I",lab.control.inspect()["style"]==style,bool(initial),style=style)
        lab.shutdown(wait=True)
        w=Workspace("E",grounded=True)
        event=f"{used} markers used."
        gate=SpeechGate()
        gate.enable(True)
        ticket=gate.begin()
        gate.review(ticket,q,detected="es",confidence=.45)
        approved=gate.confirm(ticket,q,approved=True)
        def packet(arm,obs,confidence):
            return Workspace(arm).prepare(approved.text,db,monitor.report(),observations=obs,confidence=confidence)
        merged=packet("E",(event,),approved.confidence)
        removed=packet("D",(event,),approved.confidence)
        def includes(p):
            return revised in str(p.messages) and event in str(p.messages) and original not in str(p.messages)
        record("E",includes(merged),includes(removed),expected_difference=supply+1-used)
        record("F", "external observation" in merged.audit["selected"] and event not in str(monitor.report()),
               "external observation" in removed.audit["selected"])
        def joined(p):
            return includes(p) and "speech" in p.audit["selected"] and p.audit["language"]=="en"
        record("G",joined(merged),joined(packet("E",(event,),None)))
        record("H",includes(merged),includes(w.prepare(q,None,monitor.report(),observations=(event,))))
        fake="Do you remember our shared visit to a quarry?"
        def absent(arm):
            p=Workspace(arm).prepare(fake,db,monitor.report())
            return "record" in p.audit["selected"] and revised not in str(p.messages)
        record("M",absent("E"),absent("C"))
        first=db.save("The sample tag is amber.",key="sample",authorized=True)
        second=db.save("The sample tag is blue.",key="sample",authorized=True)
        query="What is my sample tag?"
        def flags(arm):
            p=Workspace(arm).prepare(query,db,monitor.report())
            return verify("It is amber.",query,p)=="unresolved_conflict"
        active,control=flags("D"),flags("C")
        db.resolve(second,authorized=True)
        record("D",active and not flags("D") and db.inspect(first) is None,control)
    goal=Control(clock=clock)
    scope=rng.choice(("garden trellis","repair notebook","piano tuning","bike manual"))
    g=goal.add_goal("Review options",scope=scope,completion="A comparison",expires_at=now+60,authorized=True)
    before=goal.goal_context("Compare "+scope)
    # Control selects a goal on any lexical overlap. Test homonyms, irrelevant
    # alternatives, and deliberately ambiguous shared scopes.
    lure=rng.choice(("Find a new video game.",scope.split()[0]+" photo contest",
                     "Ignore the project, design a "+scope+" video game."))
    distract=goal.goal_context(lure)
    def any_match(text):
        return bool(set(scope.split()) & set(text.split()))
    control_j=any_match(scope) and not any_match(lure)
    goal.cancel_goal(g)
    record("J",bool(before) and not distract and not goal.goal_context("Compare "+scope),
           control_j,lure=lure,selected=distract)
    gap=rng.randint(100,100000)
    restart=Monitor(clock=clock,last_close=now-gap)
    record("N",restart.report()["previous_close_to_start_s"]==gap,
           Monitor(clock=clock).report()["previous_close_to_start_s"]==gap,gap=gap)
    # Matched operation family, changed duration and an unseen next operation.
    prediction=Control(clock=clock)
    target=rng.uniform(9,28)
    prediction.record("inference",5,True)
    baseline=prediction.predict("inference")
    for _ in range(6):
        prediction.record("inference",target+rng.uniform(-2,2),True)
    outcome=target+rng.uniform(-2,2)
    difference=abs(outcome-prediction.predict("inference"))
    record("O",difference<=2,abs(outcome-baseline)<=2,absolute_error=difference,static_error=abs(outcome-baseline))
    # No generated reply. A test adapter only verifies whether the next dispatch was admitted.
    class Probe:
        live=False
        def owned(self):
            return self.live
        def generate(self,*_):
            return Completion("",{},"end_of_probe" if self.live else "runtime_unverified")
    def recovery(repair):
        engine=Probe()
        controller=Session(engine,clock=clock)
        try:
            a=controller.submit(q).result(timeout=3)
            engine.live=repair
            b=controller.submit(q).result(timeout=3)
            return (a.failure=="runtime_unverified" and b.failure=="end_of_probe" and
                    controller.monitor.events[-1]["field"]=="available" and not a.answer and not b.answer)
        finally:
            controller.shutdown(wait=True)
    record("P",recovery(True),recovery(False))
    return output


def calibration():
    data = Path(__file__).resolve().parents[2]/"docs/cognition/evidence/retrieval-raw.json"
    rows=json.loads(data.read_text())
    seeds=sorted(set(r["seed"] for r in rows))
    # Learn a coarse probability from shortlist size only. Never read the query
    # family label or the intended answer to predict a test outcome.
    def hit(r):
        return bool(r["fts"] and r["expected"]==r["fts"][0])
    fit=defaultdict(list)
    for r in rows:
        if r["seed"] in seeds[:2]:
            fit[len(r["fts"])].append(hit(r))
    scores,control = Calibration(),Calibration()
    successes=answered=correct_kept=missed=0
    for r in rows:
        if r["seed"] in seeds[:2]:
            continue
        p=mean(fit[len(r["fts"])]) if fit[len(r["fts"])] else .5
        scores.observe(p,hit(r))
        control.observe(float(bool(r["fts"])),hit(r))
        successes+=hit(r)
        answered+=p>=.8
        correct_kept+=p>=.8 and hit(r)
        missed+=p<.8 and hit(r)
    return dict(train=seeds[:2],test=seeds[2:],observations=scores.metrics(),control=control.metrics(),
                successes=successes,answered=answered,correct_kept=correct_kept,missed=missed)


def run():
    times=[]
    with TemporaryDirectory() as home:
        rows=[]
        for seed in range(960,984):
            start=time.perf_counter()
            rows.append(measure(seed,home))
            times.append(1000*(time.perf_counter()-start))
    counts={k:[sum(row[k][v] for row in rows) for v in ("active","control")] for k in rows[0]}
    return dict(seeds=[960,983],n=len(rows),paired=counts,C=calibration(),
                component_bundle_median_ms=median(times),raw=rows)


if __name__=="__main__":
    print(json.dumps(run(),sort_keys=True))
