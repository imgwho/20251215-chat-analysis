import csv
import tempfile
import unittest
from pathlib import Path

from generate_conversations import SingleTableSessionGenerator


class InteractionPipelineTest(unittest.TestCase):
    def test_session_split_and_interaction_evidence(self):
        headers = ["UserName", "Talker", "Time", "Type", "IsSender", "Status", "Content", "Direct"]
        rows = [
            ["sales_a", "customer_a", 100, 1, 1, 0, "最近工作忙吗？", 100],
            ["sales_a", "customer_a", 160, 1, 0, 0, "最近项目比较多", 0],
            ["sales_a", "customer_a", 200, 1, 1, 0, "最忙的是哪一部分？", 100],
            ["sales_a", "customer_a", 260, 1, 0, 0, "主要是团队协调", 0],
            ["sales_a", "customer_a", 22000, 1, 1, 0, "新的一段", 100],
            ["sales_a", "customer_a", 22060, 1, 0, 0, "收到", 0],
        ]
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "messages.csv"
            with path.open("w", encoding="utf-8", newline="") as handle:
                writer = csv.writer(handle)
                writer.writerow(headers)
                writer.writerows(rows)
            result = SingleTableSessionGenerator(str(path)).generate(limit=10)
        self.assertEqual(result["total_candidates"], 1)
        session = result["sessions"][0]
        self.assertEqual(session["round_count"], 2)
        self.assertEqual(session["customer_reply"], "最近项目比较多")
        self.assertGreater(session["interaction_score"], 0)


if __name__ == "__main__":
    unittest.main()
