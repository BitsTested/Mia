"""Observer fixtures and a Windows child-handle smoke test. No models or graphics workloads."""
from contextlib import contextmanager
from subprocess import Popen,PIPE
import sys
import unittest
from unittest.mock import patch

from qa.qualification import observer as ob

LUID = "0x00000000_0x0000abcd"


class Observations(unittest.TestCase):
    def test_layers(self):
        line=b"load_tensors: offloaded 4/37 layers to GPU\n"
        self.assertEqual(ob.layers(line),dict(offloaded_layers=4,total_layers=37))
        self.assertEqual(ob.layers(line.replace(b"4/",b"0/"))["offloaded_layers"],0)
        for bad in (b"",line*2,line.replace(b"4/",b"38/"),line.replace(b"37",b"35"),
                    b"prompt: "+line,b"-ngl 16\nggml_vulkan: device 0",b"x"*(2**20)+line):
            self.assertIsNone(ob.layers(bad))

    def test_binding(self):
        path=ob._prefix(34,LUID)+"3_engtype_Compute_0"+ob._SUFFIX
        self.assertEqual(ob._paths(34,LUID,[path]),[path])
        for extra in (path,path.replace("pid_34","pid_341"),path.replace("abcd","bad0"),
                      path.replace("Compute","3D"),path.replace("Compute","Copy")):
            with self.assertRaises(OSError):
                ob._paths(34,LUID,[path,extra])
        with self.assertRaises(OSError):
            ob._paths(34,LUID,[])
        for bad in ("unknown","*","0x00000000_0x00000000",None):
            with self.assertRaises(ValueError):
                ob._prefix(34,bad)

    def setUp(self):
        self.id=(34,115,"llama-server.exe")
        self.now=10.
        self.wall=30
        self.pct=35.
        self.ac=False
        self.ram=4
        self.enterContext(patch.object(ob,"child_identity",side_effect=lambda _:self.id))
        self.enterContext(patch.object(ob,"monotonic",side_effect=lambda:self.now))
        self.enterContext(patch.object(ob,"memory",side_effect=lambda:dict(sample_s=self.now,
                    available_ram_bytes=self.ram,available_commit_bytes=7,external_power=self.ac)))
        @contextmanager
        def counters(pid,luid):
            self.assertEqual((pid,luid),(34,LUID))
            yield lambda first:(self.wall, None if first else self.pct)
        self.enterContext(patch.object(ob,"_counters",counters))
        self.probe=ob.Observer(object(),self.id,adapter=LUID,engine_epoch=1,generation=2)

    def test_turn(self):
        with self.probe.turn(1,9.98) as (sample,out):
            self.now,self.wall=10.25,31
            sample()
            self.now,self.wall,self.pct,self.ram=10.5,32,28,5
            sample()
            self.now=out["ended"]=10.6
        self.assertEqual(out["activity"],dict(engine_epoch=1,generation=2,turn_id=1,
            adapter=LUID,runner_pid=34,percent=35.,time=10.25,engine="compute"))
        self.assertEqual(out["available_ram_bytes"],4)
        self.assertEqual(out["sample_s"],10.5)
        with self.assertRaises(RuntimeError):
            sample()
        with self.assertRaises(ValueError):
            with self.probe.turn(1,10.59):pass

    def test_changed_child(self):
        with self.assertRaises(RuntimeError):
            with self.probe.turn(2,9.98) as (sample,_):
                self.id=(34,116,"llama-server.exe")
                sample()

    def test_no_second_read(self):
        with self.assertRaises(ValueError):
            with self.probe.turn(2,9.98) as (_,out):
                self.now=out["ended"]=10.02

    def test_counter_stale(self):
        with self.assertRaises(ValueError):
            with self.probe.turn(2,9.98) as (sample,_):
                self.now+=.2
                sample()

    def test_bad_counter(self):
        with self.assertRaises(ValueError):
            with self.probe.turn(2,9.98) as (sample,_):
                self.now,self.wall,self.pct=10.5,31,float("nan")
                sample()

    def test_stale_turn(self):
        with self.assertRaises(ValueError):
            with self.probe.turn(2,8.5):pass

    def test_power_transition(self):
        with self.assertRaises(ValueError):
            with self.probe.turn(2,9.98) as (sample,out):
                self.now,self.wall,self.ac=10.25,31,True
                sample()
                self.now=out["ended"]=10.3


@unittest.skipUnless(sys.platform=="win32","Requires Windows process and memory APIs")
class WindowsSmoke(unittest.TestCase):
    def test_owned_fixture_handle(self):
        with Popen([sys.executable,"-I","-c","import sys;sys.stdin.buffer.read(1)"],stdin=PIPE) as process:
            try:
                a=ob.child_identity(process)
                self.assertEqual(a,ob.child_identity(process))
                self.assertEqual(a[0],process.pid)
                self.assertGreater(a[1],0)
                self.assertTrue(a[2])
                with self.assertRaises(ValueError):
                    ob.Observer(process,a,adapter=LUID,engine_epoch=1,generation=1)
                snapshot=ob.memory()
                self.assertGreater(snapshot["os_visible_ram_bytes"],0)
                self.assertGreaterEqual(snapshot["available_commit_bytes"],0)
            finally:
                process.communicate(b"x",timeout=10)
            with self.assertRaises(ValueError):
                ob.child_identity(process)
