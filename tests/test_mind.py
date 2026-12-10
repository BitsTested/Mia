import tempfile
import unittest
from pathlib import Path
from mia_mind import Mind


class FakeModel:
    def __init__(self):
        self.context = None

    def answer(self, message, context):
        self.context = context
        return "/remember Model output is not a command"


class BrokenModel:
    def answer(self, message, context):
        raise TimeoutError()


class MindTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.path = Path(self.temp.name) / "mind.sqlite3"
        self.mind = Mind(self.path)

    def tearDown(self):
        self.mind.close()
        self.temp.cleanup()

    def test_restart_and_recall(self):
        self.mind.respond("/remember Mia likes purple")
        self.mind.respond("/remember Mia studies music")
        self.mind.close()
        self.mind = Mind(self.path)
        self.assertEqual(self.mind.state()["memory_count"], 2)
        self.assertIn("purple", self.mind.respond("/recall purple"))
        self.assertNotIn("music", self.mind.respond("/recall purple"))

    def test_delete_memory(self):
        self.mind.respond("/remember removable")
        self.assertEqual(self.mind.respond("/forget 1"), "Updated.")
        self.assertEqual(self.mind.state()["memory_count"], 0)
        self.assertEqual(self.mind.respond("/forget 1"), "No matching entry.")

    def test_goal_lifecycle(self):
        self.mind.respond("/goal Learn Spanish")
        self.assertEqual(self.mind.state()["active_goals"], 1)
        self.mind.respond("/done 1")
        self.assertEqual(self.mind.state()["active_goals"], 0)
        self.assertIn("[completed]", self.mind.respond("/goals"))
        self.mind.respond("/dropgoal 1")
        self.assertEqual(self.mind.respond("/goals"), "None.")

    def test_feedback_lifecycle(self):
        self.mind.respond("/feedback Prefer concise responses")
        self.assertEqual(self.mind.state()["feedback_count"], 1)
        self.assertIn("concise", self.mind.respond("/feedbacks"))
        self.mind.respond("/forgetfeedback 1")
        self.assertEqual(self.mind.state()["feedback_count"], 0)

    def test_no_model_and_reflection(self):
        self.assertIn("configure", self.mind.respond("Hello"))
        self.assertEqual(self.mind.state()["last_decision"]["outcome"], "limited")
        self.assertIn("No language model configured", self.mind.respond("/reflect"))

    def test_model_context_and_no_implicit_writes(self):
        self.mind.respond("/remember purple")
        self.mind.respond("/goal Study")
        self.mind.respond("/feedback Be concise")
        model = FakeModel()
        self.mind.model = model
        self.assertTrue(self.mind.respond("Tell me about purple").startswith("/remember"))
        self.assertEqual(self.mind.state()["memory_count"], 1)
        self.assertEqual(model.context["relevant_memories"][0]["text"], "purple")
        self.assertEqual(model.context["active_goals"][0]["text"], "Study")
        self.assertEqual(model.context["recent_feedback"][0]["text"], "Be concise")

    def test_failure_preserves_memory(self):
        self.mind.respond("/remember durable")
        self.mind.model = BrokenModel()
        self.assertIn("unavailable", self.mind.respond("Hello"))
        self.assertEqual(self.mind.state()["memory_count"], 1)
        self.assertEqual(self.mind.state()["last_decision"]["outcome"], "model_unavailable")

    def test_validation(self):
        self.assertEqual(self.mind.respond(" "), "")
        self.assertIn("valid", self.mind.respond("/forget -1"))
        self.assertIn("valid", self.mind.respond("/forget " + "9" * 40))
        self.assertIn("Unknown", self.mind.respond("/invalid"))
        self.assertIn("characters", self.mind.respond("/remember " + "x" * 1001))
        self.assertEqual(self.mind.state()["memory_count"], 0)


if __name__ == "__main__":
    unittest.main()
