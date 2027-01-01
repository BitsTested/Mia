"""Profile-scoped device settings. Neither the OS locator nor an IP service is contacted."""
from datetime import datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import Mock, patch

from mia_desktop_session import DesktopSession
from mia_location import configure, parse_fix
from mia_rc_native import NativeModel


class DeviceTests(TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.db = Path(tmp.name)/"mind.sqlite3"
        self.model = NativeModel(Path(tmp.name)/"server",Path(tmp.name)/"model")
        self.addCleanup(self.model.close)
        self.open_profile()
        self.addCleanup(lambda: self.ui.close())

    def open_profile(self):
        self.ui = DesktopSession(self.db, self.model, speech=object())
        self.device = self.ui.mind.awareness

    def ask(self, question):
        with patch.object(self.model,"answer",side_effect=AssertionError(question)):
            return self.ui.respond(question,lambda _: None)["text"]

    def test_ip_once_and_manual_override(self):
        with patch("mia_location.build_opener") as opener:
            for owner, permission in [(True,False),(False,True)]:
                with self.assertRaises(PermissionError):
                    configure(self.device,"ip",owner=owner,confirmed=permission)
            self.ask("Remember my location.")
            opener.assert_not_called()
            reply = opener.return_value.open.return_value.__enter__.return_value
            reply.read.return_value = b'{"success":true,"city":"Test City","region":"West","country":"Testland"}'
            result = configure(self.device,"ip",owner=True,confirmed=True)
            self.assertIn("approximate IP",result)
            self.ui.close()
            self.open_profile()
            self.assertIn("Test City",self.ask("¿Dónde estoy?"))
            self.assertIn("unverified",self.ask("Where am I?"))
            self.assertNotIn("Test City", str(self.ui.mind.session_turns))
            opener.return_value.open.assert_called_once()
            self.ask("Remember that my city is Sample Town.")
            self.assertIn("Sample Town",self.ask("What is my last known location?"))
            self.assertNotIn("Test City",self.ask("Where am I?"))
            self.ask("Forget my location.")
            self.assertIn("No configured",self.ask("What is my last known location?"))

    def test_windows_unavailable_cached_and_profile_isolation(self):
        with patch("mia_location.windows_fix",return_value=("12.345, 23.456 (±80 m)","2026-12-20T10:30:00+00:00")) as fix:
            configure(self.device,"windows",owner=True,confirmed=True)
            self.assertIn("±80 m",self.ask("Where am I?"))
            fix.side_effect = PermissionError()
            answer = self.ask("Where am I?")
            self.assertIn("No fresh",answer)
            self.assertIn("2026-12-20",answer)
            self.assertIn("Windows",answer)
            configure(self.device,"cached",owner=True,confirmed=True)
            self.assertIn("unverified",self.ask("Where am I?"))
            self.assertEqual(fix.call_count,3)
            self.ui.create_profile("Other")
            self.assertNotIn("12.345",self.ask("Where am I?"))
            self.assertEqual(fix.call_count,3)

    def test_fix_quality(self):
        t = datetime.now(timezone.utc).timestamp()
        self.assertIn("±51 m",parse_fix([40,-75,50.2,t])[0])
        for row in ([40,-75,10,t-180],[40,-75,None,t],[40,555,20,t],[float("nan"),0,2,t]):
            with self.assertRaises(ValueError):
                parse_fix(row)

    def test_calendar_timezone_and_appointments(self):
        for q in ("What time zone am I in?", "¿Cuál es mi zona horaria?"):
            self.assertIn("UTC",self.ask(q))
        self.assertIn("don't have access",self.ask("What appointments do I have today?"))
        self.assertIn("no tengo acceso",self.ask("¿Tengo citas mañana?"))

    def test_retry_only_pre_dispatch(self):
        m = self.model
        m.binary.touch()
        m.gguf.touch()
        m.startup_progress=Mock()
        with patch("mia_rc_native.subprocess.Popen") as child, patch("mia_rc_native._windows_job",return_value=None), \
             patch.object(m,"owned",side_effect=lambda: m.proc is not None), \
             patch.object(m,"_memory_ok",return_value=True), \
             patch.object(m,"_ready",side_effect=[ConnectionRefusedError(),True,ConnectionResetError(),True]):
            child.return_value.poll.return_value=None
            self.assertEqual(m.ensure_ready(),"ready")
            self.assertEqual(m.ensure_ready(),"ready")
            self.assertEqual(m.diagnostics()["requests"],0)
            child.assert_called_once()
            self.assertEqual(m.startup_progress.call_count,2)
            m.close()
