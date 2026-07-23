# 真实互动聊点发现系统

从历史聊天中发现真正引发过客户回复和持续交流的生活话题，并将真实互动证据整理为可检索、可解释的聊点库。

[在线 Dashboard](https://imgwho.github.io/20251215-chat-analysis/) · [旧版 Dashboard](https://imgwho.github.io/20251215-chat-analysis/archive/dashboard_v1/index.html) · [新版聊点报告](output_202511/v2/topics.md) · [v2 方法说明](docs/interaction-topics-v2.md)

## 项目定位

当前主流程只使用一张聊天表：

```text
e_vdata_message_202511.csv
```

系统不预测成交，也不依赖订单、客户画像或 AI 主观效果分。它只回答一个问题：

> 哪些话题曾经引发客户真实回复，并推动了持续交流？

旧版 Hunting/Farming 多表分析仍作为兼容能力保留在 `src/chat_analysis/legacy_pipeline/`，但不再是当前推荐流程。

## 当前成果

- 从约 4.5GB 的 2025 年 11 月消息表中提取互动片段。
- 按 6 小时无消息边界切分 Session。
- 生成 120 个高互动候选片段，覆盖 64 个销售账号。
- DeepSeek 分批提炼 70 个多样化候选。
- 最终生成 42 条聊点，覆盖 8 个一级分类。
- 每条聊点均保留客户真实回复、原始互动片段、互动分、轮次和回复时间。

八个固定分类为：

```text
家庭生活  工作事业  健康习惯  饮食生活
地域天气  兴趣爱好  节日时令  人生经历
```

## 处理流程

```text
e_vdata_message_202511.csv
        ↓
过滤无效、群发和自动消息
        ↓
按 UserName + Talker + 6小时间隔切分 Session
        ↓
保留双方真实互动且至少两个轮次的片段
        ↓
根据回复、轮次、文字长度和回复速度计算互动分
        ↓
DeepSeek 提取 category、topic 和 topic_key
        ↓
按 category + topic_key 聚合去重
        ↓
生成“推荐开场 + 一个追问 + 真实互动证据”
        ↓
JSON / Markdown / GitHub Pages Dashboard
```

互动分的基础公式为：

```text
客户回复次数 × 2
+ 互动轮次数 × 3
+ 客户文字长度得分（最多 5 分）
+ 60 分钟内首次回复奖励（3 分）
+ 非文字互动辅助分
```

客户大量使用“嗯、哦、好、哈哈”等短回复，或销售连续发送大量消息而客户很少回复时，系统会进行降权。

## AI 的职责边界

DeepSeek 只负责：

1. 判断真实片段讨论的生活话题。
2. 从八类中选择一级分类。
3. 生成稳定的 `topic_key`。
4. 在不虚构经历的前提下轻度整理主动开场。
5. 生成一个自然的后续追问。

AI 不负责互动效果评分，也不再强制使用“小姑娘请教前辈”、固定称呼、三个追问或大量表情。

## 快速开始

### 1. 安装依赖

建议使用 Python 3.8 或更高版本：

```bash
pip install -r requirements.txt
```

### 2. 准备消息表

将 `e_vdata_message_202511.csv` 放在项目根目录。新版使用以下字段：

| 字段 | 用途 |
|---|---|
| `UserName` | 销售账号 |
| `Talker` | 客户账号 |
| `Time` | 消息时间戳 |
| `IsSender` | 区分销售和客户 |
| `Direct` | 识别人工、群发和自动消息 |
| `Type` | 区分文字与辅助互动信号 |
| `Status` | 过滤无效消息 |
| `Content` | 消息正文 |

### 3. 配置 DeepSeek

公开配置位于 `config.yaml`。API Key 不应写入该文件，可选择以下任一方式。

环境变量：

```powershell
$env:DEEPSEEK_API_KEY="你的Key"
```

或者创建不会被 Git 跟踪的 `config.local.yaml`：

```yaml
api:
  deepseek_key: "你的Key"
```

可参考 [config.example.yaml](config.example.yaml)。

### 4. 运行完整新版流程

```bash
python scripts/run_interaction_pipeline.py
```

也可以分步执行：

```bash
# 只生成 Session 和互动分
python scripts/generate_sessions.py --limit 120

# 只调用 DeepSeek 生成聊点
python scripts/generate_topics.py --candidate-limit 80 --batch-size 8
```

## 输出文件

新版结果统一位于 `output_202511/v2/`：

| 文件 | 说明 |
|---|---|
| `interaction_sessions.json` | 高互动 Session、评分和真实证据 |
| `topics.json` | Dashboard 使用的结构化聊点 |
| `topics.md` | 便于人工审阅的聊点报告 |

互动分只衡量回复和持续交流，不代表成交概率或因果效果。

## Dashboard

根目录 `index.html` 是纯静态 GitHub Pages 入口，不依赖 Python、后端服务或数据库。

Dashboard 支持：

- 按八类话题筛选；
- 按风险等级筛选；
- 搜索话题、推荐开场和客户回复；
- 查看互动分、轮次和回复速度；
- 展开真实客户回复与原始互动片段；
- 跳转到旧版 Dashboard 对比方法演进。

推送到 `main` 后，[Pages 工作流](.github/workflows/pages.yml) 会自动发布站点。

## 目录结构

```text
.
├─ index.html                         # GitHub Pages 新版入口
├─ config.yaml                        # 可提交配置
├─ config.example.yaml                # 配置示例
├─ requirements.txt
│
├─ src/chat_analysis/                 # 正式实现
│  ├─ config.py                       # 配置加载与本地覆盖
│  ├─ session_extractor.py            # Session 切分与证据提取
│  ├─ interaction_scoring.py          # 客观互动评分
│  ├─ topic_extractor.py              # DeepSeek 提炼与话题聚合
│  ├─ utils.py
│  └─ legacy_pipeline/                # 旧版 Hunting/Farming 流程
│
├─ scripts/                           # 推荐命令入口
│  ├─ run_interaction_pipeline.py
│  ├─ generate_sessions.py
│  ├─ generate_topics.py
│  └─ run_legacy_pipeline.py
│
├─ dashboard/assets/                  # 新版静态资源
├─ output_202511/v2/                  # 新版结构化输出
├─ docs/                              # 当前与历史文档真源
├─ tests/                             # Session、评分和聚合测试
└─ archive/
   ├─ dashboard_v1/                   # 自包含旧版 Dashboard
   ├─ experimental/                   # 规则和发散生成实验
   └─ v1/                             # 旧版 AI 生成脚本
```

根目录的 `main.py`、`generate_conversations.py`、`generate_topics_ai_driven.py`、`extract_data.py`、`analyze_with_ai.py`、`generate_library.py` 和 `utils.py` 是兼容包装器，真实实现均位于 `src/chat_analysis/`。

## 配置项

新版主要配置：

```yaml
interaction_pipeline:
  session_gap_hours: 6
  candidate_limit: 120
  ai_candidate_limit: 80
  batch_size: 8
  max_per_topic: 2
  max_per_category: 8
  excluded_direct: [2, 3]
```

当前部分参数仍由模块默认值承接；`config.yaml` 是统一配置入口，后续扩展时应避免重新在脚本中散落常量。

## 旧版兼容流程

如需运行历史 Hunting/Farming 多表分析：

```bash
python scripts/run_legacy_pipeline.py
```

该流程需要订单、员工、联系人和微信映射等额外 CSV。详细说明见：

- [旧版系统说明](docs/legacy-system.md)
- [历史业务规则](docs/business-rules.md)
- [数据库字段说明](docs/database-schema.md)
- [旧版聊点设计](docs/topic-design.md)
- [旧版评测体系](docs/evaluation.md)

## 测试

```bash
python -m unittest discover -s tests -p "test_*.py" -v
```

当前测试覆盖：

- 6 小时 Session 切分；
- 双向互动和证据提取；
- 短回复降权；
- `category + topic_key` 聚合；
- 同一话题保留互动分最高的两个表达版本。

## 数据与安全

- `config.local.yaml`、原始 CSV、压缩备份和临时输出均由 `.gitignore` 管理。
- 不要将 DeepSeek Key、数据库密码或其他凭据提交到 Git。
- `output_202511/` 中包含历史聊天证据；公开或共享仓库前应根据实际用途完成授权和脱敏检查。
- 图片、语音和表情可作为参与度辅助信号，但不会作为 AI 生成正文。

## 技术栈

- Python
- DuckDB
- Requests
- PyYAML
- DeepSeek API
- 原生 HTML / CSS / JavaScript
- GitHub Actions / GitHub Pages

## 文档

- [单表真实互动聊点流水线 v2](docs/interaction-topics-v2.md)
- [脚本入口说明](scripts/README.md)
- [历史版本归档说明](archive/README.md)

最后更新：2026-07-23
