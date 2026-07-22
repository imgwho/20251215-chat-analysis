from typing import Any, Dict, List


SHORT_REPLIES = {"嗯", "哦", "好", "好的", "行", "哈哈", "呵呵", "知道", "收到", "嗯嗯", "是"}


def calculate_interaction_score(metric: Dict[str, Any], customer_texts: List[str], reply_minutes: float) -> Dict[str, float]:
    """计算可解释互动分，并返回分数及降权诊断。"""
    sales_count = int(metric["sales_message_count"])
    customer_count = int(metric["customer_message_count"])
    round_count = int(metric["round_count"])
    short_count = sum(text in SHORT_REPLIES or len(text) <= 2 for text in customer_texts)
    low_value_ratio = short_count / max(customer_count, 1)
    score = customer_count * 2 + round_count * 3 + min(int(metric["customer_text_length"]) / 20, 5)
    score += 3 if reply_minutes <= 60 else 0
    score += min(int(metric["customer_aux_count"]), 3) * 0.5
    if low_value_ratio >= 0.7:
        score *= 0.55
    if sales_count >= customer_count * 4:
        score *= 0.65
    return {"score": round(score, 2), "low_value_reply_ratio": round(low_value_ratio, 3)}
