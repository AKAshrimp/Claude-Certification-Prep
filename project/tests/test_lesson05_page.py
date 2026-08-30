import re
import unittest
from pathlib import Path


PAGE = Path(__file__).parents[2] / "lessons/05-agent-architecture.html"


class Lesson05PageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.html = PAGE.read_text(encoding="utf-8")

    def test_agent_workflow_drill_has_twelve_scenarios(self):
        self.assertIn('id="agent-workflow-drill"', self.html)
        self.assertEqual(12, len(re.findall(r'class="card scenario"', self.html)))

    def test_drill_has_reveal_control_and_answer_explanations(self):
        self.assertIn('id="reveal-answers"', self.html)
        self.assertIn('id="answer-key"', self.html)
        self.assertIn("Using an LLM does not make something an agent", self.html)


if __name__ == "__main__":
    unittest.main()

