#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
对话流生成模块
将提取的数据转换为适合AI分析的对话流格式
"""

import argparse
import json
import logging
import os
from typing import Dict, List, Any, Optional
from datetime import datetime
from utils import format_timestamp, calculate_duration

import duckdb

class ConversationGenerator:
    """对话流生成器"""
    
    def __init__(self, config: Dict[str, Any], logger: logging.Logger):
        self.config = config
        self.logger = logger
    
    def generate_all(self, extracted_data: Dict[str, Any]) -> Dict[str, Any]:
        """生成所有对话流"""
        self.logger.info("\n" + "="*60)
        self.logger.info("开始生成对话流...")
        self.logger.info("="*60)
        
        conversations = []
        total_conversations = 0
        
        for sale_data in extracted_data['sales_data']:
            self.logger.info(f"\n生成销售 {sale_data['sales_name']} 的对话流...")
            
            sale_conversations = self._generate_sale_conversations(sale_data)
            conversations.extend(sale_conversations)
            total_conversations += len(sale_conversations)
            
            self.logger.info(f"  生成了 {len(sale_conversations)} 个对话")
        
        result = {
            'month': extracted_data['month'],
            'generate_time': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
            'total_conversations': total_conversations,
            'conversations': conversations
        }
        
        self.logger.info(f"\n✓ 对话流生成完成！共 {total_conversations} 个对话")
        return result
    
    def _generate_sale_conversations(self, sale_data: Dict[str, Any]) -> List[Dict[str, Any]]:
        """生成单个销售的所有对话流"""
        conversations = []
        
        for customer in sale_data['customers']:
            conv = self._generate_single_conversation(sale_data, customer)
            conversations.append(conv)
        
        return conversations
    
    def _generate_single_conversation(
        self,
        sale_data: Dict[str, Any],
        customer: Dict[str, Any]
    ) -> Dict[str, Any]:
        """生成单个对话流"""
        
        active_task = self.config['active_task']

        # 对话ID
        conv_id = f"Sales_{sale_data['sales_id']}_Customer_{customer['customer_id']}"
        
        # 构建对话文本
        conversation_text = self._build_conversation_text(
            sale_data,
            customer,
            active_task
        )
        
        # 构建 customer_info
        customer_info = {
            'customer_id': customer['customer_id'],
            'add_time': customer['add_time'],
            'conversion_days': customer['conversion_days']
        }
        if active_task == 'hunting':
            customer_info['first_order_time'] = customer['first_order_time']
            customer_info['first_order_amount'] = customer['first_order_amount']
            customer_info['total_amount'] = customer['total_amount']
            customer_info['order_days'] = customer['order_days']
            customer_info['repurchase_days'] = customer['repurchase_days']
        elif active_task == 'farming':
            customer_info['first_message_time'] = customer['first_order_time'] # farming 模式下 first_order_time 实际是第一条消息时间
            customer_info['message_count_for_farming'] = customer['message_count_for_farming']

        # 构建 conversation_stats
        conversation_stats = {
            'message_count': customer['message_count'],
            'sales_message_count': customer['sales_message_count'],
            'customer_message_count': customer['customer_message_count'],
            'conversation_start': customer['conversation_start'],
            'conversation_end': customer['conversation_end'],
            'duration': calculate_duration(
                customer['conversation_start'],
                customer['conversation_end']
            )
        }
        if active_task == 'hunting':
            conversation_stats['conversion_status'] = '成功' # Hunting 模式都是成功转化
        elif active_task == 'farming':
            conversation_stats['conversation_status'] = '高互动' # Farming 模式是高互动


        # 返回结构化数据
        return {
            'conversation_id': conv_id,
            'sales_info': {
                'sales_id': sale_data['sales_id'],
                'sales_name': sale_data['sales_name'],
                'emp_number': sale_data['emp_number'],
                'department': sale_data['department'],
                'work_days': sale_data['work_days']
            },
            'customer_info': customer_info,
            'conversation_stats': conversation_stats,
            'messages': customer['messages'],
            'conversation_text': conversation_text
        }
    
    def _build_conversation_text(
        self,
        sale_data: Dict[str, Any],
        customer: Dict[str, Any],
        active_task: str # Added active_task parameter
    ) -> str:
        """构建对话文本（适合AI分析的格式）"""
        
        lines = []
        lines.append("="*60)
        lines.append(f"【对话ID】Sales_{sale_data['sales_id']}_Customer_{customer['customer_id']}")
        lines.append(f"【任务类型】{active_task.upper()}") # Add task type
        lines.append("="*60)
        
        # 销售信息
        lines.append(f"\n【销售信息】")
        lines.append(f"  工号: {sale_data['emp_number']}")
        lines.append(f"  姓名: {sale_data['sales_name']}")
        lines.append(f"  部门: {sale_data['department']}")
        lines.append(f"  入职天数: {sale_data['work_days']}天")
        
        # 客户信息
        lines.append(f"\n【客户信息】")
        lines.append(f"  客户ID: {customer['customer_id']}")
        lines.append(f"  加好友时间: {format_timestamp(customer['add_time'])}")
        
        if active_task == 'hunting':
            lines.append(f"  首单时间: {format_timestamp(customer['first_order_time'])}")
            lines.append(f"  首单金额: {customer['first_order_amount']:.0f}元")
            lines.append(f"  累计消费: {customer['total_amount']:.0f}元")
            lines.append(f"  转化天数: {customer['conversion_days']}天")
        elif active_task == 'farming':
            lines.append(f"  首次消息时间: {format_timestamp(customer['first_order_time'])}") # farming 模式下 first_order_time 实际是第一条消息时间
            lines.append(f"  互动消息数: {customer['message_count_for_farming']}条")

        # 对话统计
        lines.append(f"\n【对话统计】")
        lines.append(f"  总消息数: {customer['message_count']}条")
        lines.append(f"  销售发送: {customer['sales_message_count']}条")
        lines.append(f"  客户回复: {customer['customer_message_count']}条")
        duration = calculate_duration(
            customer['conversation_start'],
            customer['conversation_end']
        )
        lines.append(f"  对话时长: {duration}")
        
        # 对话内容
        lines.append(f"\n{'='*60}")
        lines.append("【对话内容】")
        lines.append('='*60 + "\n")
        
        for msg in customer['messages']:
            timestamp = format_timestamp(msg['time'])
            sender = "销售" if msg['sender'] == 'sales' else "客户"
            content = msg['content']
            lines.append(f"[{timestamp}] {sender}: {content}")
        
        lines.append("\n" + '='*60)
        lines.append("【成交结果】")
        lines.append('='*60)
        
        if active_task == 'hunting':
            lines.append(f"  转化状态: 成功")
            lines.append(f"  客单价: {customer['first_order_amount']:.0f}元")
            lines.append(f"  转化周期: {customer['conversion_days']}天")
        elif active_task == 'farming':
            lines.append(f"  互动状态: 高互动")
            lines.append(f"  总消息数: {customer['message_count_for_farming']}条")
        
        lines.append("="*60)
        
        return "\n".join(lines)


class SingleTableSessionGenerator:
    """仅基于消息表生成可解释的互动片段，不依赖订单或客户画像。"""

    SESSION_GAP_SECONDS = 6 * 60 * 60
    SHORT_REPLIES = {"嗯", "哦", "好", "好的", "行", "哈哈", "呵呵", "知道", "收到", "嗯嗯", "是"}

    def __init__(self, csv_path: str, logger: Optional[logging.Logger] = None):
        self.csv_path = csv_path
        self.logger = logger or logging.getLogger(__name__)

    def generate(self, limit: int = 120) -> Dict[str, Any]:
        """在 DuckDB 中完成切段和初筛，只把高互动候选加载到 Python。"""
        con = duckdb.connect()
        con.execute("PRAGMA threads=4")
        con.execute("PRAGMA memory_limit='4GB'")
        escaped_path = self.csv_path.replace("'", "''")
        self.logger.info("读取单表消息并按 6 小时切分 Session...")
        con.execute(f"""
            CREATE TEMP TABLE valid_messages AS
            SELECT
                CAST(UserName AS VARCHAR) AS sales_id,
                CAST(Talker AS VARCHAR) AS customer_id,
                TRY_CAST(Time AS BIGINT) AS message_time,
                TRY_CAST(IsSender AS INTEGER) AS is_sender,
                TRY_CAST(Type AS INTEGER) AS message_type,
                TRY_CAST(Status AS INTEGER) AS status,
                TRY_CAST(Direct AS INTEGER) AS direct,
                CAST(Content AS VARCHAR) AS content
            FROM read_csv_auto('{escaped_path}', header=true, all_varchar=true,
                ignore_errors=true, sample_size=200000)
            WHERE TRY_CAST(Status AS INTEGER) = 0
              AND UserName IS NOT NULL AND Talker IS NOT NULL
              AND TRY_CAST(Time AS BIGINT) > 0
              AND (TRY_CAST(IsSender AS INTEGER) = 0 OR COALESCE(TRY_CAST(Direct AS INTEGER), 0) NOT IN (2, 3))
        """)
        con.execute(f"""
            CREATE TEMP TABLE sessionized AS
            WITH marked AS (
                SELECT *,
                    CASE WHEN LAG(message_time) OVER (
                        PARTITION BY sales_id, customer_id ORDER BY message_time
                    ) IS NULL OR message_time - LAG(message_time) OVER (
                        PARTITION BY sales_id, customer_id ORDER BY message_time
                    ) > {self.SESSION_GAP_SECONDS} THEN 1 ELSE 0 END AS new_session
                FROM valid_messages
            )
            SELECT *, SUM(new_session) OVER (
                PARTITION BY sales_id, customer_id ORDER BY message_time
                ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
            ) AS session_no
            FROM marked
        """)
        rows = con.execute(f"""
            WITH with_turns AS (
                SELECT *, CASE WHEN LAG(is_sender) OVER (
                    PARTITION BY sales_id, customer_id, session_no ORDER BY message_time
                ) IS NULL OR is_sender <> LAG(is_sender) OVER (
                    PARTITION BY sales_id, customer_id, session_no ORDER BY message_time
                ) THEN 1 ELSE 0 END AS new_turn
                FROM sessionized
            ), metrics AS (
                SELECT sales_id, customer_id, session_no,
                    MIN(message_time) AS start_time,
                    MAX(message_time) AS end_time,
                    SUM(CASE WHEN is_sender=1 AND message_type=1 AND LENGTH(TRIM(content))>0 THEN 1 ELSE 0 END) AS sales_message_count,
                    SUM(CASE WHEN is_sender=0 AND message_type=1 AND LENGTH(TRIM(content))>0 THEN 1 ELSE 0 END) AS customer_message_count,
                    SUM(new_turn) AS turn_block_count,
                    SUM(CASE WHEN is_sender=0 AND message_type=1 THEN LENGTH(COALESCE(content,'')) ELSE 0 END) AS customer_text_length,
                    SUM(CASE WHEN is_sender=0 AND message_type<>1 THEN 1 ELSE 0 END) AS customer_aux_count,
                    MIN(CASE WHEN is_sender=1 AND message_type=1 THEN message_time END) AS first_sales_time,
                    MIN(CASE WHEN is_sender=0 AND message_type=1 THEN message_time END) AS first_customer_time
                FROM with_turns
                GROUP BY sales_id, customer_id, session_no
            )
            SELECT *, FLOOR(turn_block_count / 2.0) AS round_count
            FROM metrics
            WHERE sales_message_count >= 1 AND customer_message_count >= 1
              AND FLOOR(turn_block_count / 2.0) >= 2
              AND first_customer_time > first_sales_time
            ORDER BY (customer_message_count*2 + FLOOR(turn_block_count/2.0)*3
                + LEAST(customer_text_length/20.0,5)
                + CASE WHEN first_customer_time-first_sales_time<=3600 THEN 3 ELSE 0 END) DESC
            LIMIT {int(limit * 3)}
        """).fetchall()
        columns = [item[0] for item in con.description]
        candidates = []
        for row in rows:
            metric = dict(zip(columns, row))
            messages = self._load_messages(con, metric)
            candidate = self._build_candidate(metric, messages)
            if candidate and candidate["interaction_score"] > 0:
                candidates.append(candidate)
        con.close()
        candidates.sort(key=lambda item: item["interaction_score"], reverse=True)
        candidates = candidates[:limit]
        return {
            "source": os.path.basename(self.csv_path),
            "generated_at": datetime.now().isoformat(timespec="seconds"),
            "session_gap_hours": 6,
            "scoring_version": "interaction_v1",
            "total_candidates": len(candidates),
            "sessions": candidates,
        }

    def _load_messages(self, con: duckdb.DuckDBPyConnection, metric: Dict[str, Any]) -> List[Dict[str, Any]]:
        rows = con.execute("""
            SELECT message_time, is_sender, message_type, direct, content
            FROM sessionized
            WHERE sales_id=? AND customer_id=? AND session_no=?
            ORDER BY message_time
        """, [metric["sales_id"], metric["customer_id"], metric["session_no"]]).fetchall()
        return [{"time": r[0], "sender": "sales" if r[1] == 1 else "customer",
                 "type": r[2], "direct": r[3], "content": r[4] or ""} for r in rows]

    def _build_candidate(self, metric: Dict[str, Any], messages: List[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
        text_messages = [m for m in messages if m["type"] == 1 and m["content"].strip()]
        first_customer_index = next((i for i, m in enumerate(text_messages) if m["sender"] == "customer"), None)
        if first_customer_index is None:
            return None
        sales_before_reply = [m for m in text_messages[:first_customer_index] if m["sender"] == "sales"]
        if not sales_before_reply:
            return None
        opening = sales_before_reply[-1]
        first_reply = text_messages[first_customer_index]
        reply_minutes = max(0, round((first_reply["time"] - opening["time"]) / 60, 1))
        customer_texts = [m["content"].strip() for m in text_messages if m["sender"] == "customer"]
        short_count = sum(text in self.SHORT_REPLIES or len(text) <= 2 for text in customer_texts)
        sales_count = int(metric["sales_message_count"])
        customer_count = int(metric["customer_message_count"])
        round_count = int(metric["round_count"])
        base_score = customer_count * 2 + round_count * 3 + min(int(metric["customer_text_length"]) / 20, 5)
        base_score += 3 if reply_minutes <= 60 else 0
        base_score += min(int(metric["customer_aux_count"]), 3) * 0.5
        low_value_ratio = short_count / max(customer_count, 1)
        if low_value_ratio >= 0.7:
            base_score *= 0.55
        if sales_count >= customer_count * 4:
            base_score *= 0.65
        excerpt_messages = text_messages[max(0, first_customer_index - 2):first_customer_index + 7]
        excerpt = "\n".join(f"{'销售' if m['sender']=='sales' else '客户'}：{m['content']}" for m in excerpt_messages)
        session_id = f"{metric['sales_id']}__{metric['customer_id']}__{int(metric['start_time'])}"
        return {
            "session_id": session_id,
            "sales_id": metric["sales_id"],
            "customer_id": metric["customer_id"],
            "start_time": int(metric["start_time"]),
            "end_time": int(metric["end_time"]),
            "opening_message": opening["content"].strip(),
            "customer_reply": first_reply["content"].strip(),
            "conversation_excerpt": excerpt,
            "reply_minutes": reply_minutes,
            "sales_message_count": sales_count,
            "customer_message_count": customer_count,
            "round_count": round_count,
            "customer_text_length": int(metric["customer_text_length"]),
            "customer_aux_count": int(metric["customer_aux_count"]),
            "low_value_reply_ratio": round(low_value_ratio, 3),
            "interaction_score": round(base_score, 2),
        }


def generate_single_table_sessions(csv_path: str, output_path: str, limit: int = 120) -> Dict[str, Any]:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    result = SingleTableSessionGenerator(csv_path).generate(limit=limit)
    os.makedirs(os.path.dirname(output_path) or ".", exist_ok=True)
    with open(output_path, "w", encoding="utf-8") as handle:
        json.dump(result, handle, ensure_ascii=False, indent=2)
    logging.info("已生成 %s 个互动候选：%s", result["total_candidates"], output_path)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="从单张消息表生成高互动 Session")
    parser.add_argument("--single-table", action="store_true", help="运行单表 Session 流水线")
    parser.add_argument("--input", default="e_vdata_message_202511.csv")
    parser.add_argument("--output", default="output_202511/interaction_sessions_v2.json")
    parser.add_argument("--limit", type=int, default=120)
    args = parser.parse_args()
    if args.single_table:
        generate_single_table_sessions(args.input, args.output, args.limit)
