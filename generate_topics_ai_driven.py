
import json
import logging
import time
import requests
import yaml
from typing import Dict, List, Any
from tqdm import tqdm

# 配置
INPUT_FILE = 'output_202511/script_library_farming.json'
OUTPUT_FILE = 'output_202511/final_topics_ai.md'
CONFIG_FILE = 'config.yaml'

BLOCKLIST = [
    '送', '免费', '发货', '地址', '单号', '钱', '买', '卖', '定金', '转账', 
    '品鉴', '快递', '收货', '核对', '电话', '链接', '下单', '库存', '活动'
]

# 读取文档作为 Context
DESIGN_DOC_PATH = '聊点设计方案.md'
EVAL_DOC_PATH = '聊点评估.md'

# 读取配置
def load_config():
    with open(CONFIG_FILE, 'r', encoding='utf-8') as f:
        return yaml.safe_load(f)

CONFIG = load_config()
API_KEY = CONFIG['api']['deepseek_key']
BASE_URL = CONFIG['api']['base_url']
MODEL = CONFIG['api']['model']

def read_file_content(path):
    # 这里我们只是模拟读取，因为实际上这两个文件是用户提供的上下文，不一定在本地文件系统里
    # 既然用户之前提供了 @聊点设计方案.md 的内容，我们将直接把那部分内容硬编码进 prompt 中，或者假设文件存在。
    # 为了脚本独立性，这里我将直接使用核心 Prompt，不依赖外部 markdown 文件读取，
    # 而是把方法论精简为 System Prompt。
    pass

# 精简后的方法论 Prompt
SYSTEM_PROMPT_GENERATE = """
你是资深私域运营专家。你的任务是基于真实的高互动素材，重构出高质量的AI聊点。

**核心方法论：SEED+P 模型**
1. **P (Persona)**: 植入"年轻女性晚辈/学生"人设（称呼X哥/X叔，谦逊请教，示弱）。
2. **S (Scene)**: 场景描写要细腻、女性视角（关注老人、情感、细节）。
3. **E (Emotion)**: 激发共鸣，展现年轻人的困惑/不懂。
4. **E (Ego)**: 满足客户身份认同（请教"过来人"、"老行家"）。
5. **D (Drive)**: 必须包含互动追问。

**输出要求**：
重写后的聊点必须包含：
- **话术正文**：严格遵守 SEED+P 结构。
- **3个追问**：分别对应[共情/承接]、[赞美/请教]、[转化/过渡]。
- **标签**：情感/时段/地域/适用客户。

**注意**：
- 严禁出现送礼、交易、转账等内容。
- 语气要自然，适当使用 [捂脸][抱拳][偷笑] 等表情。
- 称呼使用 "李哥" 或 "王叔" 作为占位符。
"""

SYSTEM_PROMPT_EVALUATE = """
你是严厉的内容质检员。请根据以下标准对聊点打分（0-100分）：

**评分维度**：
1. **P-人设植入 (20分)**: 是否像年轻小姑娘？是否有代际对比（我们年轻人vs您那时候）？
2. **S-场景锚定 (15分)**: 场景是否具体、有画面感？
3. **E-情感触点 (15分)**: 是否自然流露情感？
4. **E-身份认同 (20分)**: 是否明确请教前辈？
5. **D-互动驱动 (15分)**: 追问是否有效？
6. **语言规范 (10分)**: 表情包/语气词是否恰当？
7. **风险控制 (5分)**: 是否无风险？

**输出格式**：
JSON格式，包含 total_score, details(简评), status(优秀/合格/需优化)。
"""

class AIContentGenerator:
    def __init__(self):
        pass

    def _call_ai(self, system_prompt, user_prompt):
        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {API_KEY}"
        }
        data = {
            "model": MODEL,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt}
            ],
            "temperature": 0.7 # 稍微高一点，增加创造性
        }
        try:
            response = requests.post(f"{BASE_URL}/chat/completions", headers=headers, json=data, timeout=60)
            if response.status_code == 200:
                return response.json()['choices'][0]['message']['content']
            else:
                print(f"API Error: {response.text}")
                return None
        except Exception as e:
            print(f"Request Error: {e}")
            return None

    def process(self):
        # 1. Load Data
        with open(INPUT_FILE, 'r', encoding='utf-8') as f:
            data = json.load(f)
        
        # 2. Filter & Cluster & Deduplicate
        candidates = []
        seen_content_hashes = set()
        
        for script in data.get('scripts', []):
            content = script['content']
            
            # A. 关键词过滤
            if any(w in content for w in BLOCKLIST): continue
            if len(content) < 8: continue
            
            # B. 内容去重 (取前20个字符作为指纹)
            content_fingerprint = content[:20]
            if content_fingerprint in seen_content_hashes:
                continue
            seen_content_hashes.add(content_fingerprint)
            
            # Simple clustering by category
            category = script.get('topic_category', '未分类')
            candidates.append({'content': content, 'category': category, 'score': script.get('score', 0)})
        
        # 按分数排序
        candidates.sort(key=lambda x: x['score'], reverse=True)
        
        selected_candidates = []
        
        # Jaccard Similarity Helper
        def get_jaccard_sim(str1, str2): 
            a = set(str1) 
            b = set(str2)
            c = a.intersection(b)
            return float(len(c)) / (len(a) + len(b) - len(c))

        print("正在进行语义级去重筛选...")
        
        for c in candidates:
            is_duplicate = False
            
            # 检查与已选素材的相似度
            for selected in selected_candidates:
                sim = get_jaccard_sim(c['content'], selected['content'])
                if sim > 0.2: # 阈值设低一点，稍微有点像就杀掉，宁缺毋滥
                    is_duplicate = True
                    break
            
            if not is_duplicate:
                selected_candidates.append(c)
            
            if len(selected_candidates) >= 10:
                break
        
        print(f"筛选出 {len(selected_candidates)} 个优质素材（已强力去重）进行重构...")

        # 3. Generate & Evaluate
        results = []
        for item in tqdm(selected_candidates, desc="AI重构中"):
            # A. Generate
            gen_prompt = f"""
            原始素材（灵感来源）："{item['content']}"
            核心话题：{item['category']}
            
            **任务目标**：
            请基于上述素材的话题内核（例如：身材焦虑/加班/天气/怀旧/忙碌），**重新设计一个全新的、主动发起的破冰话题**。
            用于激活很久没联系的沉睡客户。
            
            **关键约束（必须遵守）**：
            1. **去上下文**：假设客户**没有**先说话，这是你主动发的第一条消息。**严禁**出现"看到您说"、"接刚才的话"、"刚才提到"等回应式表述。
            2. **自我暴露**：先分享自己的状态（如"我最近胖了"、"我还在加班"），再引出对客户的关心或请教。
            3. **SEED+P结构**：人设(小姑娘) + 场景(生活化细节) + 情感(困惑/自嘲) + 请教(求指点)。
            4. **语气**：谦逊、自然、拉家常，多用 [捂脸][抱拳][偷笑]。
            
            输出格式要求：
            ### 重构聊点 (主动发起版)
            [话术内容]
            ### 追问策略
            1. [追问1]
            2. [追问2]
            3. [追问3]
            ### 适用标签
            [标签内容]
            """
            rewritten = self._call_ai(SYSTEM_PROMPT_GENERATE, gen_prompt)
            if not rewritten: continue

            # B. Evaluate
            eval_prompt = f"""
            待评测聊点内容：
            {rewritten}
            
            请打分并给出简评。只输出JSON：{{ "total_score": 85, "details": "...", "status": "优秀" }}
            """
            evaluation_json = self._call_ai(SYSTEM_PROMPT_EVALUATE, eval_prompt)
            
            # Parse Evaluation
            try:
                # Clean markdown code blocks if any
                clean_json = evaluation_json.replace('```json', '').replace('```', '').strip()
                eval_data = json.loads(clean_json)
            except:
                eval_data = {"total_score": 0, "details": "评测解析失败", "status": "未知"}

            results.append({
                "original": item['content'],
                "category": item['category'],
                "rewritten": rewritten,
                "evaluation": eval_data
            })
            
            time.sleep(1) # Rate limit protection

        # 4. Save Output
        with open(OUTPUT_FILE, 'w', encoding='utf-8') as f:
            f.write("# AI 驱动：高质量聊点生成报告\n\n")
            f.write("> 本报告由 DeepSeek 依据 SEED+P 模型，对真实高互动素材进行重构与评测后生成。\n\n")
            
            for i, res in enumerate(results, 1):
                f.write(f"## 聊点 {i} [{res['category']}]\n\n")
                f.write(f"### 🌰 原始素材\n> \"{res['original']}\"\n\n")
                f.write(f"{res['rewritten']}\n\n")
                f.write(f"### ⚖️ AI 模拟评测\n")
                f.write(f"- **得分**：{res['evaluation']['total_score']}\n")
                f.write(f"- **等级**：{res['evaluation']['status']}\n")
                f.write(f"- **点评**：{res['evaluation']['details']}\n\n")
                f.write("---\n\n")
        
        print(f"生成完成: {OUTPUT_FILE}")

if __name__ == "__main__":
    generator = AIContentGenerator()
    generator.process()
