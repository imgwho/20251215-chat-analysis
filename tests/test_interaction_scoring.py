import unittest

from src.chat_analysis.interaction_scoring import calculate_interaction_score


class InteractionScoringTest(unittest.TestCase):
    def test_short_replies_are_downweighted(self):
        metric = {"sales_message_count": 4, "customer_message_count": 4, "round_count": 4,
                  "customer_text_length": 8, "customer_aux_count": 0}
        short = calculate_interaction_score(metric, ["嗯", "哦", "好", "行"], 5)
        useful = calculate_interaction_score(metric, ["最近项目很忙", "团队沟通比较多", "月底会好一些", "谢谢关心"], 5)
        self.assertLess(short["score"], useful["score"])
        self.assertEqual(short["low_value_reply_ratio"], 1.0)


if __name__ == "__main__":
    unittest.main()
