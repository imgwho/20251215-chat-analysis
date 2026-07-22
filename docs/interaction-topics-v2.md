# 单表真实互动聊点流水线 v2

## 定位

只回答一个问题：哪些生活话题曾经引发客户真实回复和持续交流？

## 数据边界

唯一输入为 `e_vdata_message_202511.csv`。真实文件已确认包含 `Content` 字段，以及 `UserName`、`Talker`、`Time`、`IsSender`、`Direct`、`Type`、`Status`。

## 处理流程

1. 保留有效消息，排除 `Direct=2/3` 的销售侧自动或群发消息。
2. 按 `UserName + Talker` 分组，以 6 小时间隔切分 Session。
3. 要求销售和客户均有文字消息，且至少形成两个互动轮次。
4. 根据客户回复、互动轮次、客户文字长度和首次回复速度计算互动分；低价值短回复和销售单向轰炸会降权。
5. DeepSeek 只做八类分类、话题键提取、轻度开场整理和一个追问。
6. 按 `category + topic_key` 聚合，每个话题最多保留两个真实表达版本。

## 输出

- `output_202511/interaction_sessions_v2.json`：120 个高互动候选片段。
- `output_202511/topics_interaction_v2.json`：Dashboard 使用的结构化聊点。
- `output_202511/topics_interaction_v2.md`：便于人工审阅的聊点报告。

互动分不是成交分，也不应解释为因果效果。
