"""Synthetic boundaries only. No device, inference, or system settings."""
from hashlib import sha256
import json
from pathlib import Path
import unittest

from mia_acceleration import GIB, Z2_A
from qa.qualification.placement import CONFIG, IDENTITY, PAYLOAD, plan, review


def snapshot(ac, ram, commit, now=10):
    return dict(device=Z2_A, sku="RC73YA", operating_system="Windows", logical_cpus=8,
                external_power=ac, battery_percent=60, sample_s=now,
                os_visible_ram_bytes=10413916160, available_ram_bytes=ram,
                available_commit_bytes=commit, adapter="fixture", unique_adapter=True,
                radeon_detected=True, vulkan_initialized=True, integrated=True, software=False,
                adapter_budget_verified=True, adapter_free_bytes=5*GIB, resident_models_count=0)


def pair(ac=True, layers=4):
    def arm(n):
        start = 10 if not n else 110
        batch = 128 if layers<=4 else 512
        arm = dict(**CONFIG, machine_id="fixture", driver="test", verified_owned=True, one_engine=True,
                   batch=batch, ubatch=batch, initial=snapshot(ac,9*GIB,9*GIB,start),
                   engine_epoch=start, runner_pid=start+1, generation=1, adapter="fixture",
                   layers=n, load_s=start, turns=[])
        for j in range(5):
            at = start+5+j*12
            end = at+(6 if n else 8)
            binding = {k:arm[k] for k in IDENTITY}
            binding["turn_id"]=str(j)
            arm["turns"].append(dict(**binding,started=at, ended=end, sample_s=end-.05,
                available_ram_bytes=5*GIB,available_commit_bytes=6*GIB,adapter_free_bytes=GIB,
                adapter_budget_verified=True,external_power=ac,battery_percent=55,
                prompt_sha256=sha256(str(j).encode()).hexdigest(),sampler_sha256="3"*64,
                quality_pass=True,warm=True,completed=True,stable=True,owned=True,
                first_s=1.5,decode_s=4,tokens=42,cache_n=25,budget=128,
                resident_models_count=1,placement_verified=True,total_layers=37,
                offloaded_layers=n,model_bytes=3*GIB,gpu_bytes=GIB//4 if n else 0,
                backend="vulkan" if n else "cpu",
                activity=dict(**binding,engine="compute",percent=20,time=at+2) if n else None))
        return arm
    return dict(control=arm(0),trial=arm(layers),synthetic=True)


class Assessment(unittest.TestCase):
    def test_inventory(self):
        p=Path("docs/roadmaps/evidence/096-qualification/placement/upstream.json")
        rows=json.loads(p.read_bytes())["files"]
        self.assertTrue({"llama-server.exe","ggml-vulkan.dll"}<=rows.keys())
        self.assertEqual(sha256("".join(f"{p} {rows[p]}\n" for p in sorted(rows)).encode("ascii")).hexdigest(), PAYLOAD)

    def test_historical(self):
        for ac in (True,False):
            for ram,fresh in ((4047654912,True),(7*GIB//4,False)):
                row=snapshot(ac,ram,9*GIB)
                self.assertEqual(dict(cpu_fresh=fresh,cpu_resident=True,layer_envelopes=[]),plan(row,10))
                for bad in (None, GIB//2, False):
                    result=plan(row|dict(available_commit_bytes=bad),10)
                    self.assertFalse(result["cpu_resident"] or result["cpu_fresh"] or result["layer_envelopes"])

    def test_power_and_adapter_limits(self):
        for ac in (True,False):
            s=snapshot(ac,9*GIB,9*GIB)
            self.assertEqual([2,4,8,12,16]+([37] if ac else []),plan(s,10)["layer_envelopes"])
            for k,v in dict(software=True, unique_adapter=False, adapter_free_bytes=None,
                            available_ram_bytes=2*GIB,available_commit_bytes=5*GIB,
                            vulkan_initialized=False,sku="RC73XA",sample_s=5).items():
                self.assertEqual([],plan(s|{k:v},10)["layer_envelopes"])

    def test_paired(self):
        for ac in (True,False):
            for n in (2,4,8,12,16,37):
                with self.subTest(ac=ac,layers=n):
                    out=review(pair(ac,n))
                    self.assertTrue(out["paired"] and out["trial"]["compute_active"])
                    self.assertIs(out["speed_benefit"],True if ac or n!=37 else None)
                    self.assertFalse(out["launch"] or out["promote"])

    def test_bad_activity(self):
        for change in (dict(engine="copy"),dict(engine="3D"),dict(turn_id="stale"),
                       dict(adapter="other"),dict(runner_pid=5),dict(time=1),
                       dict(generation=9),dict(percent=0),dict(percent=101)):
            record=pair()
            record["trial"]["turns"][1]["activity"].update(change)
            out=review(record)
            self.assertIsNone(out["speed_benefit"])
            self.assertFalse(out["trial"]["compute_active"])

    def test_invalid_evidence(self):
        for key,value in dict(available_ram_bytes=GIB,available_commit_bytes=GIB,
                              external_power=False,adapter_free_bytes=0,gpu_bytes=0,
                              offloaded_layers=0,warm=False,quality_pass=False,
                              runner_pid=8,stable=False,cache_n=27,owned=False,
                              sample_s=None,generation=11,completed=False).items():
            data=pair()
            data["trial"]["turns"][0][key]=value
            self.assertIsNone(review(data)["speed_benefit"],key)
        for key,value in dict(payload="bad",build="other",driver="changed",batch=512,
                              slots=3,gguf=None,watts=30,threads=2,turns=[]).items():
            data=pair()
            data['trial'][key]=value
            self.assertIsNone(review(data)["speed_benefit"],key)
        self.assertIn("error", review({}))

    def test_slow_tail(self):
        data=pair()
        data['trial']['turns'][-1]['ended']+=4
        data['trial']['turns'][-1]['sample_s']+=4
        self.assertIs(review(data)["speed_benefit"],False)
