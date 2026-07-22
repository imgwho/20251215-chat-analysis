# 辅助生成脚本

项目根目录中的三个 `generate_*topics*.py` 是话题生成实验的不同版本。为保持现有运行方式和历史结果不变，本轮没有移动文件：

- `generate_topics_rule_based.py`：规则驱动版本
- `generate_topics_ai_driven.py`：AI 驱动版本
- `generate_divergent_topics.py`：发散式聊点生成与评测版本

主分析流程仍由根目录 `main.py` 启动。后续如需产品化，再统一为命令行子命令。
