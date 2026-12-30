"""Desktop routing tests. Synthetic device values, no performance claims."""
from datetime import datetime, timedelta, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from mia_awareness import describe_host, device_status, local_evidence, local_question
from mia_desktop_session import DesktopSession


class InspectRequest:
    foundation = native_rc = True
    answer_calls = 0

    def answer(self, message, context):
        self.answer_calls += 1
        self.context = context
        return "Synthetic model observation."


class NativeAwareness(TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "mind.sqlite3"
        self.model = InspectRequest()
        self.reopen()
        self.addCleanup(lambda: self.session.close())

    def reopen(self):
        if hasattr(self, "session"):
            self.session.close()
        self.session = DesktopSession(self.path, self.model, object())
        host = describe_host("Windows", "ASUS", "RC73YA", "fixture", "AMD64", 8)
        self.session.mind.awareness.configure_host(dict(host, processor="Fixture CPU"))

    def local(self, question, language=None):
        before = self.model.answer_calls
        result = self.session.respond(question, lambda _: None)
        self.assertEqual(self.model.answer_calls, before, question)
        if language:
            self.assertEqual(result["language"], language)
        return result["text"]

    def test_offline_calendar_and_clock_do_not_poll_hardware(self):
        with patch("mia_cognition.datetime") as clock, patch("mia_awareness.device_status", side_effect=AssertionError):
            clock.now.return_value.astimezone.return_value = datetime(
                2026, 12, 31, 23, 58, tzinfo=timezone(timedelta(hours=-5)))
            self.assertIn("11:58 PM", self.local("What time is it here?", "en"))
            self.assertIn("Thursday", self.local("MIA, could you tell me what day of the week it is?", "en"))
            self.assertIn("jueves", self.local("¿Qué fecha es hoy?", "es"))
            self.assertIn("Año Nuevo", self.local("¿Cuál es el próximo día festivo?", "es"))
            self.assertIn("2027-01-01", self.local("When is the next holiday?", "en"))
            self.assertIn("no tengo acceso", self.local("¿Puedes leer mi calendario?", "es").lower())
            clock.now.return_value.astimezone.return_value += timedelta(minutes=5)
            self.assertIn("12:03 AM", self.local("¿Me dices qué hora es?", "es"))
            self.assertIn("Friday, 2027-01-01", self.local("What day is it today?", "en"))
            self.assertIn("Martin Luther King", self.local("What is the next holiday?", "en"))

    def test_fresh_power_ram_and_cpu_are_distinct(self):
        status = dict(available_ram_bytes=3*2**30, ram_bytes=9*2**30, battery_percent=44,
                      external_power=True, charging=False)
        with patch("mia_awareness.device_status", return_value=status), \
                patch("mia_awareness.storage_status", side_effect=AssertionError):
            self.assertIn("44%", self.local("How much battery is left?", "en"))
            answer = self.local("Is the battery charging?", "en")
            self.assertIn("External power: connected", answer)
            self.assertIn("Battery charging: no", answer)
            self.assertIn("Available RAM: 3.0 GiB", self.local("How much RAM is available?", "en"))
            status.update(available_ram_bytes=2*2**30, battery_percent=43, charging=None)
            self.assertIn("43%", self.local("¿Cuánta batería me queda?", "es"))
            self.assertIn("desconocido", self.local("¿Se está cargando la batería?", "es"))
            self.assertIn("2.0 GiB", self.local("¿Cuánta memoria libre tengo?", "es"))
            self.assertIn("Fixture CPU", self.local("What processor do I have?", "en"))
            self.assertIn("Z2 A", self.local("¿En qué equipo funcionas?", "es"))
            self.session.mind.awareness.host = None
            self.assertIn("unavailable", self.local("How much battery is left?", "en"))

    def test_windows_battery_fields_are_independently_available(self):
        with patch("mia_awareness.platform.system", return_value="Windows"), \
                patch("ctypes.windll", create=True) as win:
            kernel = win.kernel32
            kernel.GlobalMemoryStatusEx.return_value = 0
            def power(output):
                value = output._obj
                value.ac, value.flag, value.percent = 1, flags, level
                return 1
            kernel.GetSystemPowerStatus.side_effect = power
            for flags, level, charging, percent in (
                (8, 255, True, None), (255, 50, None, 50), (128, 0, None, None)
            ):
                status = device_status()
                self.assertTrue(status["external_power"])
                self.assertIs(status["charging"], charging)
                self.assertEqual(status["battery_percent"], percent)

    def test_city_explicit_profile_local_and_not_a_gps_reading(self):
        self.local("Configura mi ciudad como Ciudad Prueba", "es")
        self.assertIn("Ciudad Prueba", self.local("What city did I configure?", "en"))
        self.session.create_profile("Other")
        self.assertNotIn("Ciudad Prueba", self.local("¿Qué ciudad configuré?", "es"))
        self.reopen()
        with patch("mia_awareness.device_status", side_effect=AssertionError):
            answer = self.local("¿Cuál es mi ciudad configurada?", "es")
            self.assertIn("Ciudad Prueba", answer)
            self.assertIn("GPS", answer)
        self.assertEqual(self.session.mind.state()["memory_count"], 0)
        self.assertNotIn("Ciudad Prueba", str(self.session.mind.session_turns))
        self.session.respond("Where are you from?", lambda _: None)
        self.assertNotIn("Ciudad Prueba", str(getattr(self.model, "context", {})))
        self.assertIsNone(local_question("where are you from"))
        self.assertIsNone(local_question("where are you in the story"))
        self.local("/location clear")
        self.assertIn("No configured location", self.local("What city did I configure?", "en"))

    def test_file_requires_selection_and_no_personal_context(self):
        self.local("/location Synthetic Town")
        for q in ("Could you read a local file?", "¿Puedes leer mis archivos?"):
            self.assertIn("Read selected text file", self.local(q))
        source = self.path.parent / "example.txt"
        source.write_text("Test-content-only", encoding="utf8")
        result = self.session.read_selected_file(source, "¿Qué dice el texto?", lambda _: None)
        self.assertFalse(result["replayable"])
        self.assertEqual(self.model.context["selected_file"]["text"], "Test-content-only")
        self.assertNotIn("Synthetic Town", str(self.model.context))
        self.assertNotIn("Test-content-only", str(self.session.mind.session_turns))

    def test_dedicated_readings_only(self):
        awareness = self.session.mind.awareness
        for q in ("do you know what day the fair is", "what is the battery in my car called",
                  "if my battery in my phone fails what do i do", "si mi bateria del automovil falla que hago",
                  "translate: if my battery dies what do i do", "what time will it be in berlin",
                  "where are you from", "if my car battery dies what do i do",
                  "what time is it in berlin", "translate what city did i configure", "hello",
                  "por que necesito una bateria", "from now on speak spanish", "how much memory can a goldfish retain"):
            self.assertIsNone(local_question(q), q)
            self.assertEqual(local_evidence(awareness, q), {}, q)
        with patch("mia_awareness.device_status", return_value=dict(available_ram_bytes=77)):
            self.assertEqual(local_evidence(awareness, "do i have enough ram for a new app?"),
                             {"available_ram_bytes": 77})
            self.assertEqual(set(local_evidence(awareness, "what time will it be one hour from now?")),
                             {"device_local_time"})
