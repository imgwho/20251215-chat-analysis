import unittest

from src.chat_analysis.topic_extractor import normalize_and_deduplicate


class TopicExtractorTest(unittest.TestCase):
    def test_topic_key_keeps_best_two_evidence_items(self):
        sessions = {}
        raw = []
        for index, score in enumerate([10, 30, 20], 1):
            session_id = f"session_{index}"
            sessions[session_id] = {"interaction_score": score, "customer_reply": "回复",
                                    "conversation_excerpt": "片段", "reply_minutes": 2, "round_count": 3}
            raw.append({"source_session_id": session_id, "include": True, "category": "地域天气",
                        "topic": "降温", "topic_key": "天气_降温问候", "opening": "最近降温了",
                        "follow_up": "您那里冷吗？", "applicable_customer": "通用", "risk": "low"})
        result = normalize_and_deduplicate(raw, sessions, max_per_topic=2)
        self.assertEqual(len(result), 2)
        self.assertEqual([item["evidence"]["interaction_score"] for item in result], [30, 20])


if __name__ == "__main__":
    unittest.main()
