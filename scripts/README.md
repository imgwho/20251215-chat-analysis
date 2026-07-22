# 辅助生成脚本

项目根目录中的三个 `generate_*topics*.py` 是话题生成实验的不同版本。为保持现有运行方式和历史结果不变，本轮没有移动文件：

- `generate_topics_rule_based.py`：规则驱动版本
- `generate_topics_ai_driven.py`：AI 驱动版本
- `generate_divergent_topics.py`：发散式聊点生成与评测版本

主分析流程仍由根目录 `main.py` 启动。后续如需产品化，再统一为命令行子命令。

## 单表互动聊点 v2

新版保留原入口，同时新增：

```bash
python scripts/run_interaction_pipeline.py
python scripts/generate_sessions.py --limit 120
python scripts/generate_topics.py --candidate-limit 80 --batch-size 8
python scripts/run_legacy_pipeline.py
```

第一步只使用消息表按 6 小时切分 Session 并计算互动分；第二步调用 DeepSeek 做八类分类、`topic_key` 提炼和轻度整理。API Key 使用环境变量 `DEEPSEEK_API_KEY` 或被忽略的 `config.local.yaml`。

根目录的 `generate_conversations.py`、`generate_topics_ai_driven.py`、`main.py` 继续作为兼容入口，真实实现位于 `src/chat_analysis/`。
