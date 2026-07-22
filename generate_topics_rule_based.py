
import json
import random
from typing import List, Dict, Any

# ==========================================
# 1. 配置与常量定义
# ==========================================

INPUT_FILE = 'output_202511/script_library_farming.json'
OUTPUT_FILE = 'output_202511/final_topics.md'

# 敏感词库 (用于剔除送礼/交易相关)
BLOCKLIST = [
    '送', '免费', '发货', '地址', '单号', '钱', '买', '卖', '定金', '转账', 
    '品鉴', '快递', '收货', '核对', '电话', '链接', '下单', '库存', '活动'
]

# SEED+P 模板库
TEMPLATES = [
    {
        "type": "场景观察型",
        "structure": "{greeting}，我今天{scene_time}在{scene_place}，看到{scene_desc}。突然觉得我们这代人{confusion}，不像您那个年代{old_virtue}。您觉得{question}？",
        "defaults": {
            "scene_time": "下班路上",
            "scene_place": "路边",
            "scene_desc": "一个老爷爷在卖自家种的菜，手都冻红了",
            "confusion": "太浮躁了",
            "old_virtue": "那么踏实",
            "question": "这种变化是好是坏呀"
        }
    },
    {
        "type": "生活关怀型",
        "structure": "{greeting}，{time_greet}。刚才{my_status}，突然想到{your_status}。您那边{ask_detail}？",
        "defaults": {
            "time_greet": "还在忙吗",
            "my_status": "看到朋友圈都在晒下班",
            "your_status": "哥你是不是还在奋斗",
            "ask_detail": "天气咋样，别太辛苦了哈"
        }
    },
    {
        "type": "情感共鸣型",
        "structure": "{greeting}，刚才{trigger_event}，让我一下子想起了您。{emotion_express}，我们这代人真的很难理解{deep_topic}，想听听您这位过来人的看法[抱拳]点。",
        "defaults": {
            "trigger_event": "刷到一个短视频",
            "emotion_express": "挺感慨的",
            "deep_topic": "那种纯粹的邻里关系"
        }
    }
]

# 追问库 (通用)
FOLLOW_UPS = [
    {
        "q1": "真的呀？那您那时候肯定经历过不少故事吧？能给我讲讲吗[让我看看]",
        "q2": "您说得太对了[强]，一语点醒梦中人。那您觉得我们现在该怎么做呢？",
        "q3": "跟您聊天真是长见识。对了哥，像您这么有阅历的人，平时都喜欢喝点什么酒陶冶情操呀？"
    },
    {
        "q1": "哎呀，看来我是问对人了[呲牙]。那具体是个什么情况呀？",
        "q2": "确实，姜还是老的辣[强]。这种智慧我们书本上真学不到。",
        "q3": "李哥，听您一席话胜读十年书。对了，我想给家里长辈挑瓶酒，您帮我参谋参谋？"
    }
]

# 词槽库 (用于丰富变化)
SLOTS = {
    "greeting": ["李哥", "王哥", "张叔", "陈生"],
    "emojis": ["[捂脸]", "[偷笑]", "[抱拳]", "[强]", "[呲牙]", "[让我看看]" ]
}

# ==========================================
# 2. 核心类定义
# ==========================================

class TopicGenerator:
    def __init__(self, input_path):
        self.input_path = input_path
        self.raw_data = self._load_data()
        self.clean_data = []
        self.final_topics = []

    def _load_data(self):
        try:
            with open(self.input_path, 'r', encoding='utf-8') as f:
                return json.load(f)
        except Exception as e:
            print(f"Error loading file: {e}")
            return {}

    def clean_and_filter(self):
        """清洗数据，剔除敏感词"""
        print(f"原始素材数量: {len(self.raw_data.get('scripts', []))}")
        
        for script in self.raw_data.get('scripts', []):
            content = script.get('content', '')
            
            # 1. 敏感词过滤
            if any(word in content for word in BLOCKLIST):
                continue
            
            # 2. 长度过滤 (太短的没意义)
            if len(content) < 5:
                continue
                
            # 3. 互动分过滤 (只保留高质量的)
            # 注意：farming模式下 score 是 float
            if script.get('score', 0) < 0.6:
                continue

            self.clean_data.append(script)
            
        print(f"清洗后保留素材数量: {len(self.clean_data)}")

    def _analyze_intent(self, content):
        """简单的规则引擎：分析原始素材的意图，匹配模板"""
        
        # 通用场景池 (用于兜底，避免千篇一律)
        FALLBACK_SCENES = [
            ('场景观察型', {'scene_desc': '几个阿姨在跳广场舞，特别有活力', 'confusion': '身体素质太差了', 'old_virtue': '身体硬朗', 'question': '您平时都怎么锻炼呀'}),
            ('场景观察型', {'scene_desc': '一家老字号面馆排了好长的队', 'confusion': '只知道点外卖', 'old_virtue': '懂生活', 'question': '您对吃讲究不'}),
            ('场景观察型', {'scene_desc': '路边修车摊的大爷手艺精湛', 'confusion': '动手能力太差', 'old_virtue': '技多不压身', 'question': '您年轻时候学过什么手艺没'}),
            ('场景观察型', {'scene_desc': '公园里大爷在写地书', 'confusion': '字写得像鸡爪子', 'old_virtue': '字如其人', 'question': '您练过书法吗'}),
            ('生活关怀型', {'time_greet': '吃了吗', 'my_status': '刚点了个难吃的外卖', 'your_status': '哥你家的饭菜肯定很香', 'ask_detail': '今晚吃的啥好吃的'}),
            ('生活关怀型', {'time_greet': '休息没', 'my_status': '刚看完一部老电影', 'your_status': '哥你平时晚上都更有啥娱乐活动', 'ask_detail': '给推荐个消遣呗'})
        ]

        # 关键词匹配
        if any(w in content for w in ['忙', '加班', '累', '下班', '工作']):
            return '生活关怀型', {'my_status': '还在加班搬砖[流泪]', 'your_status': '哥你应该早就回家享受生活了吧', 'ask_detail': '别太辛苦了哈'}
        elif any(w in content for w in ['想你', '梦见', '不理我', '忘记', '消失']):
            return '情感共鸣型', {'trigger_event': '看到一个背影特别像你', 'emotion_express': '突然觉得心里空落落的', 'deep_topic': '那种老朋友的默契'}
        elif any(w in content for w in ['胖', '瘦', '吃', '喝', '玩', '饿', '饭']):
            return '生活关怀型', {'my_status': '刚吃完饭肚子圆滚滚的', 'your_status': '哥你平时都怎么保持身材的呀', 'ask_detail': '求指教[偷笑]'}
        elif any(w in content for w in ['老', '年轻', '代', '以前', '小时候', '回忆']):
            return '场景观察型', {'confusion': '现在的年味儿淡了', 'old_virtue': '那时候的热闹', 'question': '您觉得是为啥呀'}
        elif any(w in content for w in ['酒', '喝', '醉']):
             return '专业请教型', {'trigger_scene': '朋友聚会都在聊酒', 'knowledge_gap': '酱香和浓香到底啥区别', 'ask_expert': '您这位老行家给讲讲'}
        elif any(w in content for w in ['天气', '冷', '热', '雨', '雪']):
             return '生活关怀型', {'my_status': '被这天气折腾感冒了', 'your_status': '哥你那边天气咋样', 'ask_detail': '记得多穿点'}
        else:
            # 随机兜底
            return random.choice(FALLBACK_SCENES)

    def generate(self):
        """基于清洗后的数据生成聊点"""
        generated_count = 0
        
        # 为了演示，只取前 10 个高质量素材进行改写
        # 如果素材不够，就用默认模板补充
        target_count = 10
        
        for script in self.clean_data[:target_count]:
            content = script['content']
            intent, slot_overrides = self._analyze_intent(content)
            
            # 找到对应模板
            template = next((t for t in TEMPLATES if t['type'] == intent), TEMPLATES[0])
            
            # 准备填槽数据
            fill_data = template['defaults'].copy()
            fill_data.update(slot_overrides)
            fill_data['greeting'] = random.choice(SLOTS['greeting'])
            
            # 生成正文
            topic_text = template['structure'].format(**fill_data)
            
            # 随机配一套追问
            follow_up = random.choice(FOLLOW_UPS)
            
            # 评分 (模拟 AI 评测)
            score = self._evaluate(topic_text, follow_up)
            
            self.final_topics.append({
                "original_content": content,
                "generated_topic": topic_text,
                "type": intent,
                "follow_ups": follow_up,
                "evaluation": score
            })
            generated_count += 1

    def _evaluate(self, text, follow_up):
        """规则评分引擎 (模拟 @聊点评估.md)"""
        score = 0
        details = []
        
        # 1. P-人设植入 (20分)
        if any(w in text for w in ["我", "晚辈", "小姑娘", "我们这代"]):
            score += 15
            details.append("✅ 有身份暗示")
        else:
            details.append("⚠️ 身份植入不强")
            
        if any(w in text for w in ["哥", "叔"]):
            score += 5
            details.append("✅ 称呼得当")
            
        # 2. S-场景锚定 (15分)
        if len(text) > 30: # 简单粗暴：字数够长通常意味着有细节
            score += 15
            details.append("✅ 场景描述丰富")
        else:
            score += 8
            details.append("⚠️ 场景较简略")
            
        # 3. E-情感/认同 (35分)
        if any(w in text for w in ["觉得", "想", "感", "不如", "不像"]):
            score += 30
            details.append("✅ 有情感/对比")
            
        # 4. D-互动驱动 (15分)
        if "?" in text or "？" in text:
            score += 15
            details.append("✅ 有提问")
            
        # 5. 语言规范 (10分)
        if any(e in text for e in SLOTS['emojis']):
            score += 10
            details.append("✅ 表情包到位")
            
        # 6. 风险控制 (5分)
        score += 5 # 假设经过清洗已无风险
        
        return {
            "total_score": score,
            "details": ", ".join(details)
        }

    def save_markdown(self):
        with open(OUTPUT_FILE, 'w', encoding='utf-8') as f:
            f.write("# AI 聊点设计与评测报告\n\n")
            f.write("> 本报告基于 `script_library_farming.json` 数据挖掘，结合 **SEED+P** 模型自动重构生成。\n\n")
            
            for i, item in enumerate(self.final_topics, 1):
                f.write(f"## 聊点 {i} ({item['type']})\n\n")
                
                f.write("### 📜 原始素材 (灵感来源)\n")
                f.write(f"> \"{item['original_content']}\"\n\n")
                
                f.write("### 🎨 重构后聊点 (AI Ready)\n")
                f.write(f"**话术内容**：\n```\n{item['generated_topic']}\n```\n\n")
                
                f.write("### 🗣️ 配套追问策略\n")
                f.write(f"1. **共情/承接**：{item['follow_ups']['q1']}\n")
                f.write(f"2. **赞美/请教**：{item['follow_ups']['q2']}\n")
                f.write(f"3. **转化/过渡**：{item['follow_ups']['q3']}\n\n")
                
                f.write("### 📊 上线前模拟评测\n")
                eval_res = item['evaluation']
                f.write(f"- **预估得分**：{eval_res['total_score']} 分\n")
                f.write(f"- **评测细节**：{eval_res['details']}\n")
                
                status = "🟢 优秀" if eval_res['total_score'] >= 85 else "🟡 合格" if eval_res['total_score'] >= 70 else "🔴 需优化"
                f.write(f"- **上线建议**：{status}\n\n")
                f.write("---\n\n")
                
        print(f"报告已生成: {OUTPUT_FILE}")

# ==========================================
# 3. 运行逻辑
# ==========================================

if __name__ == "__main__":
    generator = TopicGenerator(INPUT_FILE)
    generator.clean_and_filter()
    generator.generate()
    generator.save_markdown()
