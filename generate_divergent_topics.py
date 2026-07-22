
import json
import logging
import time
import requests
import yaml
from typing import Dict, List, Any

# 配置
INPUT_FILE = 'output_202511/script_library_farming.json'
OUTPUT_FILE = 'output_202511/final_divergent_topics.md'
CONFIG_FILE = 'config.yaml'

BLOCKLIST = [
    '送', '免费', '发货', '地址', '单号', '钱', '买', '卖', '定金', '转账', 
    '品鉴', '快递', '收货', '核对', '电话', '链接', '下单', '库存', '活动',
    '业绩', '帮忙', '支持'
]

# 读取配置
def load_config():
    with open(CONFIG_FILE, 'r', encoding='utf-8') as f:
        return yaml.safe_load(f)

CONFIG = load_config()
API_KEY = CONFIG['api']['deepseek_key']
BASE_URL = CONFIG['api']['base_url']
MODEL = CONFIG['api']['model']

class DivergentTopicGenerator:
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
            "temperature": 0.8 # 提高创造性，鼓励发散
        }
        try:
            print(f"调用 AI: {user_prompt[:50]}...")
            response = requests.post(f"{BASE_URL}/chat/completions", headers=headers, json=data, timeout=120)
            if response.status_code == 200:
                return response.json()['choices'][0]['message']['content']
            else:
                print(f"API Error: {response.text}")
                return None
        except Exception as e:
            print(f"Request Error: {e}")
            return None

    def process(self):
        # 1. Load & Filter Data
        with open(INPUT_FILE, 'r', encoding='utf-8') as f:
            data = json.load(f)
        
        raw_materials = []
        for script in data.get('scripts', []):
            content = script['content']
            if any(w in content for w in BLOCKLIST): continue
            if len(content) < 10: continue
            raw_materials.append(content)
        
        # 截取前 50 条作为灵感矿石 (去重)
        unique_materials = list(set(raw_materials))[:50]
        materials_text = "\n".join([f"- {m}" for m in unique_materials])
        
        print(f"提取到 {len(unique_materials)} 条纯净素材作为灵感来源。")

        # 2. Abstract Topics (提炼核心话题)
        system_prompt_1 = "你是洞察力极强的对话分析师。你的任务是从杂乱的聊天记录中提炼出核心话题方向。"
        user_prompt_1 = f"""
        以下是一批销售与客户的高互动闲聊素材（已剔除交易内容）：
        
        {materials_text}
        
        请分析这些对话，提炼出 **5-8 个** 最能引发中老年男性客户互动的**核心话题标签**。
        例如：[健康养生]、[子女教育]、[职场回忆]...
        
        **要求**：
        1. 标签要具体，不要太宽泛（如"生活"太宽泛，"加班/忙碌"更好）。
        2. 忽略具体的"胖"、"拉链"等细节，将其抽象为"身材管理"或"中年焦虑"。
        3. 只输出标签列表，用逗号分隔，不要其他废话。
        """
        
        topics_str = self._call_ai(system_prompt_1, user_prompt_1)
        if not topics_str: return
        
        print(f"AI 提炼的话题标签: {topics_str}")

        topics_list = [t.strip() for t in topics_str.split(',')]
        
        # 3. Diverge & Generate (裂变生成)
        system_prompt_2 = """
        你是资深私域文案专家。你的任务是基于话题标签，设计高质量的**主动破冰话题**。
        
        **方法论：SEED+P 模型**
        - **P (Persona)**: 年轻女性晚辈/学生人设（称呼李哥/王叔，谦逊请教，示弱）。
        - **S (Scene)**: 场景描写要细腻、女性视角。
        - **E (Emotion/Ego)**: 激发共鸣，满足客户"过来人"的优越感。
        - **D (Drive)**: 必须包含互动追问。
        
        **生成原则**：
        1. **主动发起**：假设你是第一次发消息给沉睡客户，不要依赖前文。
        2. **角度发散**：针对同一个标签，设计不同切入点（如自嘲、求助、分享）。
        """
        
        final_output = []
        
        for i, topic in enumerate(topics_list, 1):
            # 简单的关键词匹配，找几个原始素材撑场面
            related_materials = []
            keywords = topic.replace('与', '').replace('及', '').replace('类', '').split(' ') # 简单分词
            # 实际上 topic 是短语，直接用 topic 里的字去匹配
            topic_chars = set(topic)
            
            for m in unique_materials:
                # 如果素材和标题有2个以上共同字符（简单的模糊匹配）
                common_chars = set(m) & topic_chars
                if len(common_chars) >= 2:
                    related_materials.append(m)
            
            sample_materials = related_materials[:3] if related_materials else ["(AI归纳话题，未匹配到强相关原文)"]
            samples_text = "\n".join([f"> \"{s}\"" for s in sample_materials])

            user_prompt_2 = f"""
            当前话题标签：**{topic}**
            
            请设计 **2 个** 截然不同的主动破冰话题。
            
            **输出格式要求 (Markdown)**：
            
            ### 聊点 {i}.1 ([切入角度 A])
            **话术内容**：
            ```
            (符合 SEED+P 的话术)
            ```
            **追问策略**：
            1. (共情/承接): ...
            2. (赞美/请教): ...
            3. (转化/过渡): ...
            **适用标签**：(情感/时段/地域/客户)
            **AI模拟评测**：
            - **总分**：(0-100)
            - **维度得分**：
              - P (人设): (xx/20)
              - S (场景): (xx/15)
              - E (情感): (xx/15)
              - E (认同): (xx/20)
              - D (驱动): (xx/15)
              - 语言规范: (xx/10)
              - 风险控制: (xx/5)
            - **点评**：(简短评价)
            
            ### 聊点 {i}.2 ([切入角度 B])
            (同上结构)
            """
            
            content = self._call_ai(system_prompt_2, user_prompt_2)
            if content:
                section = f"## 话题 {i}: {topic}\n\n### 🌰 灵感来源 (原始素材样本)\n{samples_text}\n\n{content}\n\n---\n\n"
                final_output.append(section)
                
            time.sleep(1) # Rate limit
        
        # 4. Save Output
        with open(OUTPUT_FILE, 'w', encoding='utf-8') as f:
            f.write("# AI 驱动：话题裂变与发散报告 (完整版)\n\n")
            f.write("> 本报告基于真实数据提炼核心标签，再由 AI 进行发散性创作。包含完整的话术结构和评测。\n\n")
            f.write(f"**核心话题源**：{topics_str}\n\n")
            f.write("---\n\n")
            f.write("".join(final_output))
            
        print(f"生成完成: {OUTPUT_FILE}")

if __name__ == "__main__":
    generator = DivergentTopicGenerator()
    generator.process()
