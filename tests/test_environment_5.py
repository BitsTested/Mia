"""Milestone 5: deterministic evidence, isolation and missing-data controls."""
import tempfile
import unittest
import json
from datetime import date,datetime,timezone,timedelta
from pathlib import Path
from unittest.mock import patch
from mia_cognition import CognitiveMind
from mia_awareness import describe_host,docking_status,graphics_adapters,storage_status
from mia_avatar_context import calendar_context,observed_context

class NoModel:
    def answer(self,*args):raise AssertionError("Environmental query must not require neural inference")

class EnvironmentalTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.path=Path(self.tmp.name)/"qa.sqlite3"
        self.mind=CognitiveMind(self.path,NoModel())
        self.host=describe_host("Windows","ASUSTeK","RC73YA","synthetic fixture","AMD64",8)
        self.host.update(processor="Synthetic CPU",graphics={"adapters":["Synthetic graphics"],"source":"fixture"})
        self.mind.awareness.configure_host(self.host)
    def tearDown(self):
        self.mind.close();self.tmp.cleanup()
    def test_calendar_actual_and_observed_boundary(self):
        self.assertEqual(calendar_context(date(2026,10,12))["today"]["en"],"Columbus Day")
        self.assertEqual(observed_context(date(2026,7,3))["today"]["actual_date"],"2026-07-04")
        self.assertIsNone(observed_context(date(2026,7,4))["today"])
        self.assertEqual(observed_context(date(2021,12,31))["today"]["actual_date"],"2022-01-01")
        self.assertEqual(observed_context(date(2027,6,18))["today"]["en"],"Juneteenth")
    def test_clock_and_tomorrow_across_year(self):
        tz=timezone(timedelta(hours=-5))
        with patch("mia_cognition.datetime") as clock:
            clock.now.return_value.astimezone.return_value=datetime(2026,12,31,23,59,tzinfo=tz)
            self.assertIn("UTC-05:00",self.mind.respond("Check your internal clock"))
            self.assertIn("Friday, 2027-01-01",self.mind.respond("What day is tomorrow?"))
            self.assertIn("viernes, 2027-01-01",self.mind.respond("¿Qué día es mañana?"))
            self.assertEqual(json.loads(self.mind.respond("/calendar"))["date"],"2026-12-31")
            clock.now.return_value.astimezone.return_value=datetime(2027,1,1,0,1,tzinfo=tz)
            self.assertIn("2027-01-01",self.mind.respond("What is the date?"))
        self.assertEqual(self.mind.state()["memory_count"],0)
    def test_context_uses_one_clock_read(self):
        with patch("mia_awareness.datetime") as clock:
            clock.now.return_value.astimezone.return_value=datetime(2026,12,25,0,0,tzinfo=timezone.utc)
            context=self.mind.awareness.context()
            self.assertEqual(clock.now.call_count,1)
            self.assertEqual(context["calendar"]["today"]["date"],context["local_time"][:10])
    def test_power_and_dock_independent_and_fresh(self):
        g=2**30
        power={"battery_percent":60,"external_power":True,"charging":False,"ram_bytes":16*g,"available_ram_bytes":4*g}
        with patch("mia_awareness.device_status",return_value=power),patch("mia_awareness.docking_status",side_effect=[{"docked":None},{"docked":False},{"docked":True}]):
            self.assertIn("unknown",self.mind.respond("Are you docked?"))
            self.assertIn("undocked mode",self.mind.respond("Are you docked?"))
            self.assertIn("modo acoplado",self.mind.respond("¿Estás acoplada?"))
        with patch("mia_awareness.device_status",return_value=power),patch("mia_awareness.storage_status",return_value={"total_bytes":100*g,"free_bytes":20*g}):
            self.assertIn("20.0 GiB",self.mind.respond("How much free storage do you have?"))
            self.assertIn("4.0 GiB",self.mind.respond("/resources"))
            self.assertIn("connected",self.mind.respond("What is your power status?"))
            self.assertIn("Battery charging: no",self.mind.respond("Are you charging?"))
            power["charging"]=True
            self.assertIn("Battery charging: yes",self.mind.respond("Are you charging?"))
            self.assertIn("Synthetic graphics",self.mind.respond("What GPU do you have?"))
    def test_unknown_is_not_false(self):
        self.mind.awareness.host=None
        self.assertIn("unknown",self.mind.respond("Are you docked?"))
        self.assertIn("unavailable",self.mind.respond("/resources"))
        self.assertIn("unknown",self.mind.respond("What is your power status?"))
        self.assertIsNone(docking_status("Unsupported")["docked"])
        self.assertIsNone(graphics_adapters("Unsupported")["adapters"])
        with patch("shutil.disk_usage",side_effect=OSError):
            self.assertIsNone(storage_status()["free_bytes"])
    def test_location_survives_restart_and_is_private(self):
        self.mind.respond("/location Test City, Test Region")
        self.assertIn("Test City",self.mind.respond("What is your configured location?"))
        self.mind.close()
        self.mind=CognitiveMind(self.path,NoModel())
        self.assertIn("Test City",self.mind.respond("What is your configured location?"))
        with tempfile.TemporaryDirectory() as other:
            m=CognitiveMind(Path(other)/"other.sqlite3",NoModel())
            try:self.assertIn("No configured location",m.respond("What is your configured location?"))
            finally:m.close()
        self.mind.respond("/location clear")
        self.assertIn("No configured location",self.mind.respond("What is your configured location?"))
        self.assertEqual(self.mind.state()["memory_count"],0)
    def test_calendar_personal_boundary_and_pending_memory(self):
        self.mind.respond("Memorize this")
        self.assertIn("do not have access",self.mind.respond("What is on my calendar today?"))
        self.assertFalse(self.mind.awaiting_memory)
        self.assertEqual(self.mind.state()["memory_count"],0)
    def test_device_identity_not_guessed(self):
        self.assertEqual(self.host["device"],"ASUS ROG Xbox Ally (2025, Z2 A)")
        self.assertIn("variant unverified",describe_host("Windows","ASUS","ROG Xbox Ally","fixture","AMD64",8)["device"])
        self.assertIsNone(describe_host("Linux","","Unknown","fixture","x86_64",4)["device"])
