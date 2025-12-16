#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
对话流生成模块
将提取的数据转换为适合AI分析的对话流格式
"""

import logging
from typing import Dict, List, Any
from datetime import datetime
from utils import format_timestamp, calculate_duration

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
