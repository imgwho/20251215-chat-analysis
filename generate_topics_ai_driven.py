#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""基于真实高互动 Session 的聊点提炼器（v2）。

AI 只负责分类、提炼和轻度整理；互动效果完全来自消息表的客观指标。
"""

import argparse
import json
import os
import time
from collections import defaultdict
from datetime import datetime
from typing import Any, Dict, Iterable, List

import requests
import yaml

DEFAULT_INPUT = "output_202511/interaction_sessions_v2.json"
DEFAULT_JSON_OUTPUT = "output_202511/topics_interaction_v2.json"
DEFAULT_MD_OUTPUT = "output_202511/topics_interaction_v2.md"
CONFIG_FILE = "config.yaml"

CATEGORIES = ["家庭生活", "工作事业", "健康习惯", "饮食生活", "地域天气", "兴趣爱好", "节日时令", "人生经历"]
TRANSACTION_TERMS = ["转账", "定金", "下单", "购买", "原始股", "借钱", "信用卡", "付款", "价格", "发货", "快递"]

SYSTEM_PROMPT = f"""
你是严谨的真实对话研究员。输入是历史聊天中已经引发客户回复的互动片段。
你只做话题提炼与轻度语言整理，不创造新的故事或人设。

必须遵守：
1. category 只能从以下八类选择：{', '.join(CATEGORIES)}。
2. 保持原素材的话题内核，不得虚构具体经历、身份、关系、地点或客户信息。
3. 不得引入交易、产品推销、投资、借贷、送礼或转账内容。
4. opening 必须能作为主动消息单独发送，只做必要的口语化整理。
5. 只输出一个 opening 和一个 follow_up；不强制表情、代际对比、固定称呼或固定人设。
6. topic_key 使用“领域_具体话题”的稳定短语，例如“天气_降温问候”。
7. risk 只能是 low、medium、high。
8. 如果素材本身主要是交易、暧昧操控、投资诱导或无法安全复用，include=false，并简述 reason。

返回严格 JSON 数组，不要 Markdown。每项结构：
{{
  "source_session_id": "...",
  "include": true,
  "reason": "",
  "category": "家庭生活",
  "topic": "年轻人与父母沟通",
  "topic_key": "家庭_父母沟通",
  "trigger": "向有家庭经验的客户请教",
  "opening": "...",
  "follow_up": "...",
  "applicable_customer": "愿意讨论家庭生活的客户",
  "risk": "low"
}}
"""


def load_config() -> Dict[str, Any]:
    with open(CONFIG_FILE, encoding="utf-8") as handle:
        config = yaml.safe_load(handle)
    if os.path.exists("config.local.yaml"):
        with open("config.local.yaml", encoding="utf-8") as handle:
            local = yaml.safe_load(handle) or {}
        config.setdefault("api", {}).update(local.get("api", {}))
    return config


def api_key_from_environment(config: Dict[str, Any]) -> str:
    key = os.getenv("DEEPSEEK_API_KEY", "").strip()
    if key:
        return key
    configured = str(config.get("api", {}).get("deepseek_key", "")).strip()
    if configured and configured != "YOUR_DEEPSEEK_API_KEY":
        return configured
    raise RuntimeError("缺少 DEEPSEEK_API_KEY。请只在本地环境变量中设置，不要提交到仓库。")


def batched(items: List[Dict[str, Any]], size: int) -> Iterable[List[Dict[str, Any]]]:
    for index in range(0, len(items), size):
        yield items[index:index + size]


class TopicExtractor:
    def __init__(self, config: Dict[str, Any]):
        self.api = config["api"]
        self.api_key = api_key_from_environment(config)

    def call(self, sessions: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        payload_sessions = [{
            "source_session_id": item["session_id"],
            "opening_message": item["opening_message"],
            "customer_reply": item["customer_reply"],
            "conversation_excerpt": item["conversation_excerpt"],
            "reply_minutes": item["reply_minutes"],
            "round_count": item["round_count"],
            "interaction_score": item["interaction_score"],
        } for item in sessions]
        response = requests.post(
            f"{self.api['base_url'].rstrip('/')}/chat/completions",
            headers={"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json"},
            json={
                "model": self.api["model"],
                "temperature": 0.2,
                "max_tokens": self.api.get("max_tokens", 4096),
                "messages": [
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user", "content": json.dumps(payload_sessions, ensure_ascii=False)},
                ],
            },
            timeout=120,
        )
        response.raise_for_status()
        content = response.json()["choices"][0]["message"]["content"].strip()
        if content.startswith("```json"):
            content = content[7:]
        elif content.startswith("```"):
            content = content[3:]
        if content.endswith("```"):
            content = content[:-3]
        content = content.strip()
        result = json.loads(content)
        if not isinstance(result, list):
            raise ValueError("DeepSeek 返回值不是 JSON 数组")
        return result


def select_diverse_candidates(sessions: List[Dict[str, Any]], limit: int) -> List[Dict[str, Any]]:
    """按互动分排序，但限制单个销售占比，避免候选被少数账号垄断。"""
    selected, per_sales = [], defaultdict(int)
    per_sales_limit = max(4, limit // 10)
    for item in sorted(sessions, key=lambda row: row["interaction_score"], reverse=True):
        opening = item.get("opening_message", "").strip()
        if len(opening) < 6 or any(term in opening for term in TRANSACTION_TERMS):
            continue
        if per_sales[item["sales_id"]] >= per_sales_limit:
            continue
        selected.append(item)
        per_sales[item["sales_id"]] += 1
        if len(selected) >= limit:
            break
    return selected


def normalize_and_deduplicate(raw_topics: List[Dict[str, Any]], source_map: Dict[str, Dict[str, Any]],
                              max_per_topic: int = 2, max_per_category: int = 8) -> List[Dict[str, Any]]:
    grouped, category_counts = defaultdict(list), defaultdict(int)
    for topic in raw_topics:
        session = source_map.get(topic.get("source_session_id"))
        category = topic.get("category")
        topic_key = str(topic.get("topic_key", "")).strip()
        if not session or not topic.get("include") or category not in CATEGORIES or not topic_key:
            continue
        topic["evidence"] = {
            "interaction_score": session["interaction_score"],
            "customer_reply": session["customer_reply"],
            "conversation_excerpt": session["conversation_excerpt"],
            "reply_minutes": session["reply_minutes"],
            "round_count": session["round_count"],
        }
        grouped[(category, topic_key)].append(topic)
    output = []
    ranked_groups = sorted(grouped.items(), key=lambda pair: max(
        item["evidence"]["interaction_score"] for item in pair[1]), reverse=True)
    for (category, _), items in ranked_groups:
        if category_counts[category] >= max_per_category:
            continue
        items.sort(key=lambda item: item["evidence"]["interaction_score"], reverse=True)
        keep = items[:min(max_per_topic, max_per_category - category_counts[category])]
        output.extend(keep)
        category_counts[category] += len(keep)
    return output


def write_markdown(path: str, topics: List[Dict[str, Any]], source: str) -> None:
    lines = ["# 真实互动驱动聊点库（v2）", "", f"> 数据源：`{source}`。AI 仅做分类和轻度整理，互动分来自真实回复与轮次。", ""]
    for index, item in enumerate(topics, 1):
        ev = item["evidence"]
        lines += [f"## {index}. {item['topic']}", "", f"- **分类**：{item['category']}",
                  f"- **话题键**：`{item['topic_key']}`", f"- **互动分**：{ev['interaction_score']}",
                  f"- **推荐开场**：{item['opening']}", f"- **后续追问**：{item['follow_up']}",
                  f"- **适用客户**：{item['applicable_customer']}", f"- **风险**：{item['risk']}",
                  f"- **真实客户回复**：{ev['customer_reply']}", "", "<details><summary>查看原始互动片段</summary>", "",
                  "```text", ev["conversation_excerpt"], "```", "", "</details>", "", "---", ""]
    with open(path, "w", encoding="utf-8") as handle:
        handle.write("\n".join(lines))


def run(input_path: str, json_output: str, md_output: str, candidate_limit: int = 80, batch_size: int = 8) -> Dict[str, Any]:
    with open(input_path, encoding="utf-8") as handle:
        session_data = json.load(handle)
    candidates = select_diverse_candidates(session_data["sessions"], candidate_limit)
    source_map = {item["session_id"]: item for item in candidates}
    extractor = TopicExtractor(load_config())
    raw_topics = []
    for number, batch in enumerate(batched(candidates, batch_size), 1):
        print(f"DeepSeek 提炼批次 {number}，共 {len(batch)} 个片段")
        raw_topics.extend(extractor.call(batch))
        time.sleep(0.5)
    topics = normalize_and_deduplicate(raw_topics, source_map)
    result = {
        "version": "interaction_topics_v2",
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "source": session_data["source"],
        "session_candidate_count": session_data["total_candidates"],
        "candidate_count": len(candidates),
        "topic_count": len(topics),
        "categories": CATEGORIES,
        "topics": topics,
    }
    with open(json_output, "w", encoding="utf-8") as handle:
        json.dump(result, handle, ensure_ascii=False, indent=2)
    write_markdown(md_output, topics, session_data["source"])
    print(f"生成完成：{json_output} / {md_output}")
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="用 DeepSeek 从真实互动片段轻度提炼聊点")
    parser.add_argument("--input", default=DEFAULT_INPUT)
    parser.add_argument("--json-output", default=DEFAULT_JSON_OUTPUT)
    parser.add_argument("--md-output", default=DEFAULT_MD_OUTPUT)
    parser.add_argument("--candidate-limit", type=int, default=80)
    parser.add_argument("--batch-size", type=int, default=8)
    args = parser.parse_args()
    run(args.input, args.json_output, args.md_output, args.candidate_limit, args.batch_size)
