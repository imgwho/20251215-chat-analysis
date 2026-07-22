# 真实互动聊点发现系统

> 只使用一张聊天消息表，从真实客户回复和持续交流中发现值得复用的生活话题。

[打开新版 Dashboard](./index.html) · [查看旧版 Dashboard](./archive/dashboard_v1/index.html) · [新版聊点报告](./output_202511/v2/topics.md)

## 展示亮点

- **单表分析**：新版只依赖 `e_vdata_message_202511.csv`，无需订单或客户画像。
- **互动片段**：按 `UserName + Talker` 排序，以 6 小时无消息作为 Session 边界。
- **客观评分**：使用客户回复数、互动轮次、文字长度和首次回复速度计算互动分。
- **轻度提炼**：DeepSeek 只输出八类分类、`topic_key`、一个主话术和一个追问。
- **真实证据**：每条聊点保留客户真实回复、原始片段与互动指标。
- **版本保留**：旧脚本、旧输出和旧 Dashboard 均保存在 `archive/` 或原输出目录中。

线上 Dashboard 为纯静态 GitHub Pages，不依赖 Python 服务器。互动分衡量回复与持续交流，不代表成交概率。

## 推荐运行方式

```bash
python scripts/run_interaction_pipeline.py
```

只重新生成 Session 或聊点：

```bash
python scripts/generate_sessions.py --limit 120
python scripts/generate_topics.py --candidate-limit 80 --batch-size 8
```

核心实现位于 `src/chat_analysis/`；根目录旧脚本为兼容包装器。新版输出位于 `output_202511/v2/`，旧版脚本和 Dashboard 位于 `archive/`。

---

# 完整技术文档

 ## 📋 项目概述

### 项目目标

从历史销售对话数据中，提取优秀销售的成交对话，使用DeepSeek AI分析并生成可复用的话术库，用于培训新员工。

### 核心功能

1. **数据提取**：从订单表、聊天记录表、员工表中提取Top销售和Top客户的对话
2. **对话生成**：将原始数据转换为结构化的对话流
3. **AI分析**：使用DeepSeek API分析对话，提取话术片段
4. **话术库生成**：汇总、去重、评分，生成可用的话术库

### 技术栈

- **Python 3.8+**
- **DuckDB**：内存数据库，处理CSV文件
- **DeepSeek API**：AI对话分析
- **Pandas**：数据处理
- **YAML**：配置管理

***

## 🏗️ 系统架构

### 整体流程

```
CSV数据文件
    ↓
[步骤1] 数据提取 (extract_data.py)
    - 筛选Top销售
    - 提取Top客户
    - 关联微信ID
    - 提取对话记录
    ↓
[步骤2] 对话生成 (generate_conversations.py)
    - 格式化对话文本
    - 添加元数据
    - 生成对话流JSON
    ↓
[步骤3] AI分析 (analyze_with_ai.py)
    - 整体风格分析
    - 单次对话分析
    - 提取话术片段
    ↓
[步骤4] 话术库生成 (generate_library.py)
    - 话术评分
    - 去重排序
    - 导出多种格式
    ↓
输出文件：
- JSON格式（原始数据）
- Excel格式（便于筛选）
- Markdown格式（便于阅读）
```


### 核心数据映射关系

**关键！这是最重要的部分：**

```
订单表 (e_product_order_list.csv)
├─ acc (销售ID) → 员工表.id
├─ user_id (会员ID) → wechat_phones表.user
├─ check_time (下单时间)
└─ total_price/raise_price/discount (订单金额)

员工表 (bi_e_admin.csv)
├─ id (销售ID)
├─ username (销售姓名)
├─ number (工号)
└─ work_days (入职天数)

微信ID桥接表 (e_vdata_wechat_phones.csv) ★核心★
├─ UserId (销售ID) ← 关联订单表.acc
├─ user (会员ID) ← 关联订单表.user_id
└─ UserName (客户微信ID) → 聊天记录表.Talker

聊天记录表 (e_vdata_message_202511.csv)
├─ UserId (销售ID)
├─ Talker (客户微信ID) ← 关联wechat_phones表.UserName
├─ Time (消息时间戳)
├─ IsSender (1=销售发送，0=客户发送)
├─ Type (1=文本消息)
└─ Content (消息内容)
```

**数据流转路径**：

```
订单表.user_id (数字ID: 3358251)
    ↓ 通过wechat_phones表桥接
wechat_phones.UserName (微信ID: wxid_xxx)
    ↓ 匹配聊天记录
聊天记录表.Talker (微信ID: wxid_xxx)
```


***

## 📁 文件结构

```
项目根目录/
├── config.yaml                    # 配置文件
├── main.py                        # 主控脚本
├── utils.py                       # 工具函数
├── extract_data.py                # 数据提取模块
├── generate_conversations.py      # 对话生成模块
├── analyze_with_ai.py             # AI分析模块
├── generate_library.py            # 话术库生成模块
├── requirements.txt               # 依赖包
│
├── 数据文件/ (放项目根目录)
│   ├── e_product_order_list.csv
│   ├── e_vdata_message_202511.csv
│   ├── bi_e_admin.csv
│   └── e_vdata_wechat_phones.csv
│
└── output_202511/                 # 输出目录（自动创建）
    ├── 01_extracted_data.json
    ├── 02_conversations.json
    ├── 03_analysis_results.json
    ├── script_library.json
    ├── script_library.xlsx
    ├── script_library.md
    ├── excluded_records.log
    └── analysis.log
```


***

## ⚙️ 配置说明 (config.yaml)

```yaml
# API配置
api:
  deepseek_key: "sk-xxxxxxxxxxxxxxxx"  # DeepSeek API密钥
  base_url: "https://api.deepseek.com"
  model: "deepseek-chat"
  temperature: 0.3                      # 控制AI创造性（0-1）
  max_tokens: 4096
  retry_times: 3                        # 失败重试次数
  retry_delay: 5                        # 重试延迟（秒）

# 分析参数
analysis:
  month: "2025-11"                      # 分析月份 YYYY-MM
  top_sales_count: 3                    # 选取Top N销售
  top_customers_per_sales: 5            # 每个销售选Top N客户
  min_order_amount: 99                  # 最低订单金额（元）
  min_interaction: 2                    # 最少互动消息数

# 文件路径
paths:
  order_csv: "e_product_order_list.csv"
  message_csv: "e_vdata_message_202511.csv"
  employee_csv: "bi_e_admin.csv"
  wechat_phones_csv: "e_vdata_wechat_phones.csv"  # 必须！
  output_dir: "output_202511"

# 输出选项
output:
  save_conversations: true
  save_analysis: true
  save_library: true
  formats: ["json", "excel", "markdown"]

# 日志配置
logging:
  level: "INFO"
  save_log: true
  log_file: "analysis.log"
  excluded_log: "excluded_records.log"
```


***

## 🚀 运行步骤

### 1. 环境准备

```bash
# 安装依赖
pip install -r requirements.txt

# requirements.txt 内容：
duckdb>=0.9.0
pandas>=2.0.0
pyyaml>=6.0
requests>=2.31.0
openpyxl>=3.1.0
tqdm>=4.66.0
```


### 2. 准备数据文件

将以下CSV文件放在项目根目录：

- `e_product_order_list.csv` - 订单表
- `e_vdata_message_202511.csv` - 聊天记录表（按月）
- `bi_e_admin.csv` - 员工表
- `e_vdata_wechat_phones.csv` - 微信ID映射表


### 3. 配置文件

编辑 `config.yaml`：

- 设置DeepSeek API Key
- 设置分析月份
- 确认CSV文件路径


### 4. 运行

```bash
python main.py
```


### 5. 查看结果

- **Excel格式**：`output_202511/script_library.xlsx` - 可筛选、排序
- **Markdown格式**：`output_202511/script_library.md` - 可阅读
- **日志文件**：`output_202511/analysis.log` - 运行详情

***

## 🔍 数据提取逻辑详解

### Top销售筛选

```sql
SELECT 
    销售ID,
    订单数,
    客户数,
    总营业额
FROM 订单表
WHERE 
    trash = 0 (非作废)
    AND is_self_buy = 0 (非自购)
    AND 下单时间 IN 指定月份
GROUP BY 销售ID
HAVING 总营业额 >= 99元
ORDER BY 总营业额 DESC
LIMIT 3
```


### Top客户筛选

```sql
WITH daily_orders AS (
    按自然日汇总订单金额
),
valid_orders AS (
    筛选 >= 99元的订单，并按时间编号
),
first_orders AS (
    找出每个客户的首单
)
SELECT 客户ID, 首单时间, 首单金额, 累计消费
ORDER BY 累计消费 DESC
LIMIT 5
```


### 微信ID查询

```sql
SELECT UserName as 微信ID
FROM e_vdata_wechat_phones
WHERE 
    UserId = 销售ID
    AND user = 会员ID (订单表的user_id)
```


### 对话记录提取

```sql
SELECT Time, IsSender, Content
FROM 聊天记录表
WHERE 
    UserId = 销售ID
    AND Talker = 微信ID (从wechat_phones表查到)
    AND Type = 1 (文本消息)
    AND Time BETWEEN 首单前1天 AND 首单当天
ORDER BY Time
```

**时间范围策略**：

1. 先查询：首单前1天00:00 ~ 首单当天23:59
2. 如未找到，扩展为：首单前7天 ~ 首单当天

***

## 🤖 AI分析逻辑

### 整体风格分析

**输入**：销售的所有对话记录
**输出**：

```json
{
  "overall_rating": "整体评价",
  "communication_style": ["专业", "亲和"],
  "core_strengths": ["优势1", "优势2"],
  "signature_scripts": ["话术1", "话术2"],
  "improvement_suggestions": ["建议1", "建议2"]
}
```


### 单次对话分析

**输入**：单个客户对话
**输出**：

```json
{
  "conversation_id": "Sales_xxx_Customer_xxx",
  "customer_value": 订单金额,
  "script_segments": [
    {
      "stage": "破冰期/需求挖掘/产品介绍/异议处理/促成交易",
      "trigger_condition": "触发条件",
      "script_content": "话术内容",
      "customer_reaction": "客户反应",
      "effectiveness": "成功/一般/失败"
    }
  ]
}
```


### 话术评分公式

```
综合得分 = 转化率 × 0.4 + 客单价权重 × 0.4 + 使用频次权重 × 0.2

其中：
- 转化率 = 成功次数 / 总使用次数
- 客单价权重 = min(平均客单价 / 20000, 1.0)
- 使用频次权重 = min(使用次数 / 10, 1.0)
```


***

## ⚠️ 常见问题排查

### 问题1：找不到对话记录

**症状**：所有客户都显示"无对话记录"

**原因**：

1. 缺少 `e_vdata_wechat_phones.csv` 文件
2. wechat_phones表中没有该销售的数据
3. 时间范围内确实没有对话

**解决**：

```python
# 检查wechat_phones表
SELECT COUNT(*) FROM wechat_phones WHERE UserId = 销售ID;

# 检查是否能找到微信ID
SELECT * FROM wechat_phones 
WHERE UserId = 销售ID AND user = 会员ID;
```


### 问题2：GROUP BY错误

**症状**：`column must appear in GROUP BY clause`

**原因**：DuckDB要求GROUP BY使用完整表达式，不能用别名

**解决**：

```sql
-- 错误
GROUP BY customer_id, order_date

-- 正确
GROUP BY CAST(user_id AS BIGINT), DATE_TRUNC('day', ...)
```


### 问题3：类型转换错误

**症状**：`Could not convert string to INT64`

**原因**：CSV字段包含非数字值（使用all_varchar=1后）

**解决**：

```sql
-- 使用TRY_CAST过滤
WHERE TRY_CAST(user AS BIGINT) IS NOT NULL
  AND TRY_CAST(user AS BIGINT) = 目标值
```


### 问题4：AI分析失败

**症状**：所有对话分析都返回"分析失败"

**原因**：

1. API Key无效
2. 网络问题
3. 返回的JSON格式不正确

**解决**：

```python
# 检查API响应
response = self._call_deepseek_api(prompt)
print(f"原始响应: {response[:500]}")

# 添加JSON清理
response = response.strip()
if response.startswith('```
    response = response[7:]
```


### 问题5：内存不足

**症状**：处理大量对话时崩溃

**解决**：

- 减少 `top_sales_count` 和 `top_customers_per_sales`
- 分批处理，修改main.py循环逻辑
- 限制对话文本长度（已在代码中实现）

---

## 📊 输出文件说明

### script_library.xlsx

**话术库表**：

- 排名、对话阶段、话术内容、触发条件
- 转化率、平均客单价、使用次数
- 来源销售、示例对话ID

**销售总结表**：

- 销售姓名、工号、部门、入职天数
- 分析对话数、整体评价
- 沟通风格、核心优势


### script_library.md

- Top 10 高转化话术
- 分阶段话术库（破冰、挖掘、介绍、处理、促成）
- 优秀销售风格总结


### excluded_records.log

记录被排除的数据及原因：

- 无符合条件的客户
- 找不到微信ID
- 无对话记录
- 消息数不足

---

## 🔧 关键代码说明

### extract_data.py 核心方法

```
extract_top_sales()          # 提取Top销售
_enrich_employee_info()      # 关联员工信息
_get_top_customers()         # 获取Top客户
_get_wechat_id()            # 查询微信ID（关键！）
_extract_customer_conversations()  # 提取对话
```


### generate_conversations.py

```
generate_all()              # 生成所有对话流
_build_conversation_text()  # 构建对话文本（AI分析用）
```


### analyze_with_ai.py

```
analyze_all()               # 批量分析
_analyze_sales_style()      # 整体风格
_analyze_single_conversation()  # 单次对话
_call_deepseek_api()       # API调用
```


### generate_library.py

```
_collect_all_scripts()      # 收集话术
_score_scripts()           # 评分
_deduplicate_and_rank()    # 去重排序
```


---

## 🎯 扩展建议

### 1. 支持多月份分析

修改 `config.yaml`：

```
analysis:
  months: ["2025-10", "2025-11", "2025-12"]  # 多月份
```

修改 `main.py` 添加循环。

### 2. 自定义评分权重

在 `generate_library.py` 中修改：

```
script['score'] = (
    script['conversion_rate'] * 0.5 +  # 转化率权重
    value_score * 0.3 +                # 客单价权重
    freq_score * 0.2                   # 频次权重
)
```


### 3. 添加话术分类标签

扩展AI prompt，要求输出：

```
{
  "tags": ["促销活动", "产品卖点", "价格谈判"],
  "applicable_scenarios": ["新客户", "老客户复购"]
}
```


### 4. 可视化Dashboard

使用Streamlit创建Web界面：

```
import streamlit as st
st.title("销售话术分析系统")
st.dataframe(scripts_df)
```


---

## 📝 维护清单

### 定期检查

1. **每月更新**：
    - 更新聊天记录CSV文件
    - 修改config.yaml中的月份
    - 运行分析
2. **数据质量**：
    - 检查excluded_records.log
    - 确认排除率是否合理（<30%）
3. **API用量**：
    - 监控DeepSeek API费用
    - 调整retry_times避免过度重试

### 故障恢复

如果中途失败：

1. 检查已生成的JSON文件（01, 02, 03）
2. 从对应步骤重新开始（修改main.py）
3. 查看analysis.log定位问题

---

## 支持

**技术栈文档**：

- DuckDB: https://duckdb.org/docs/
- DeepSeek API: https://platform.deepseek.com/
- Pandas: https://pandas.pydata.org/

**本项目核心特点**：

- 无需数据库：直接处理CSV
- 增量分析：可按月更新
- 灵活配置：YAML配置文件
- 完整日志：便于问题排查

**最后更新**：2025-12-15

---
