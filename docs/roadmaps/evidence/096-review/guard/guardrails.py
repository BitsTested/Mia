"""Replay allocation choices only. No network, GPU request, subprocess, model, or performance simulation."""
from mia_acceleration import AllyRequestPolicy, Z2_A, CPU_FALLBACK, GIB
from mia_runtime_probe import PINNED_DIGEST,PINNED_TAG
import itertools,json,sys
from pathlib import Path
from collections import Counter
inventory={"models":[{"name":PINNED_TAG,"digest":PINNED_DIGEST}]}
host={"device":Z2_A,"operating_system":"Windows","logical_cpus":8}
small={"messages":[{"role":"user","content":"Short."}],"options":{"num_predict":384}}
large={"messages":[{"role":"user","content":"p"*4900}],"options":{"num_predict":768}}
def cold():
 return dict(runtime_verified_owned=True, runtime_trial=True, ollama_version="0.15.6", external_power=True, battery_percent=75, owned_launch_vulkan_setting="1", requested_vulkan=True, devices_before_filtering=1, integrated_radeon_vulkan=True, radeon_vulkan_discovered=True, resident_models_count=0, allocation={"placement":"not_loaded"}, available_ram_bytes=8*GIB, available_commit_bytes=9*GIB, os_visible_ram_bytes=10413916160, engine_cpu_slots=8)
def loaded(r,layers=37,ctx=4096):
 size=3*GIB
 return r | dict(runner_generation=3,runner_batch=512,runner_threads=2 if layers==37 else 4,offloaded_layers=layers,total_layers=37,resident_models_count=1,backend='vulkan' if layers else 'cpu',allocation=dict(placement='gpu' if layers==37 else 'hybrid' if layers else 'cpu',model_bytes=size,gpu_bytes=(size*layers)//37,digest=PINNED_DIGEST,context_length=ctx))
def policy(r):
 return AllyRequestPolicy(host,lambda:(r,inventory),lambda x:None)
def ask(p,payload=small):
 return p.before_payload(CPU_FALLBACK,payload)
def choice(r):
 return ask(policy(r))
def after():
 r=cold()
 p=policy(r)
 assert ask(p)['num_gpu']==37
 r.update(loaded(r))
 p.after(True)
 return p,r
results=dict(scope="Allocation guardrails only. No new device measurements, latency, GPU binding or utilization claims.")
if len(sys.argv)>1:
 diag=json.loads(Path(sys.argv[1]).read_text())
 samples=[]
 for t in diag['turns']:
  s=t.get('resource_samples')
  if not s:continue
  r=cold() if not s.get('resident_context_before') else loaded(cold(),0,s['resident_context_before'])
  r.update(available_ram_bytes=s['available_ram_before'],available_commit_bytes=s['available_commit_before'],battery_percent=s['battery_percent_before'],external_power=s['external_power'],engine_cpu_slots=s['engine_cpu_slots_before'])
  samples.append(dict(available_ram_bytes=r['available_ram_bytes'],available_commit_bytes=r['available_commit_bytes'],resident_context=s.get('resident_context_before'),power=r['external_power'],short_options=choice(r)))
 results['historical_windows_inputs']=samples
points=[None,0,GIB,5*GIB,23*GIB//4-1,23*GIB//4,6*GIB-1,6*GIB,27*GIB//4-1,27*GIB//4,7*GIB-1,7*GIB,8*GIB-1,8*GIB,9*GIB]
count=Counter();errors=[]
for (ac,level),ram,commit in itertools.product([(True,65),(False,35),(False,34),(None,80),(False,None)],points,points):
 r=cold()|dict(external_power=ac,battery_percent=level,available_ram_bytes=ram,available_commit_bytes=commit)
 options=choice(r)
 expected=0
 if type(ram)==int and type(commit)==int:
  if ac is True and ram>=8*GIB and commit>=8*GIB:expected=37
  elif ac is True and ram>=23*GIB//4 and commit>=6*GIB:expected=16
  elif ac is False and level==35 and ram>=27*GIB//4 and commit>=7*GIB:expected=16
 if expected!=options['num_gpu']:errors.append([ac,level,ram,commit,expected,options])
 count[options['num_gpu']]+=1
results['fresh_synthetic']=dict(n=sum(count.values()),counts=count,mismatches=errors)
alternatives={}
for name,fn in {
 'requested_vulkan_false':lambda r:r.update(requested_vulkan=False),
 'ambiguous':lambda r:r.update(ambiguous_vulkan_devices=True),
 'software':lambda r:r.update(software_vulkan=True),
 'unowned':lambda r:r.update(runtime_verified_owned=False),
 'radeon_not_discovered':lambda r:r.update(radeon_vulkan_discovered=False),
 'only_external_radeon_reported':lambda r:r.update(integrated_radeon_vulkan=False),
 'expired_allocation_sample':lambda r:r['allocation'].update(expires_at='2001-01-01T00:00:00+00:00'),
 'absent_runner_batch':lambda r:r.pop('runner_batch'),
 'absent_runner_threads':lambda r:r.pop('runner_threads'),
 'absent_total_layers':lambda r:r.pop('total_layers'),
 'mismatched_batch':lambda r:r.update(runner_batch=128),
 'mismatched_threads':lambda r:r.update(runner_threads=4),
 'resize_needs_headroom':lambda r:None,
 'resize_roomy':lambda r:r.update(available_ram_bytes=8*GIB),
 'mismatched_threads_roomy':lambda r:r.update(available_ram_bytes=8*GIB,runner_threads=4),
 'mismatched_batch_roomy':lambda r:r.update(available_ram_bytes=8*GIB,runner_batch=128),
 'power_change':lambda r:r.update(external_power=False),
 'commit_limit':lambda r:r.update(available_commit_bytes=4*GIB-1),
 'new_generation':lambda r:r.update(runner_generation=4),
 'verified_reuse':lambda r:None}.items():
 p,r=after();r['available_ram_bytes']=5*GIB;fn(r)
 try: options=ask(p,large if name.startswith('resize_') else small)
 except ConnectionError: options='blocked'
 alternatives[name]=dict(options=options,reason=p.last.get('fallback_reason'),overlap=p.speech_overlap_allowed())
results['synthetic_after_verified_gpu']=alternatives
print(json.dumps(results,indent=2))
