#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
AI分析模块
"""

import time
import logging
import requests
import json
from datetime import datetime
from typing import Dict, List, Any
from tqdm import tqdm


class AIAnalyzer:
    
    def __init__(self, config: Dict[str, Any], logger: logging.Logger):
        self.config = config
        self.logger = logger
        self.api_config = config['api']
    
    def analyze_all(self, conversations_data: Dict[str, Any]) -> Dict[str, Any]:
        self.logger.info("\n" + "="*60)
        self.logger.info("开始AI分析...")
        self.logger.info("="*60)
        
        conversations = conversations_data['conversations']
        
        sales_groups = {}
        for conv in conversations:
            sales_id = conv['sales_info']['sales_id']
            if sales_id not in sales_groups:
                sales_groups[sales_id] = {
                    'sales_info': conv['sales_info'],
                    'conversations': []
                }
            sales_groups[sales_id]['conversations'].append(conv)
        
        self.logger.info(f"共 {len(sales_groups)} 个销售，{len(conversations)} 个对话")
        
        analysis_results = []
        
        for idx, (sales_id, group_data) in enumerate(sales_groups.items(), 1):
            sales_name = group_data['sales_info']['sales_name']
            conv_count = len(group_data['conversations'])
            
            self.logger.info(f"\n分析销售 {idx}/{len(sales_groups)}: {sales_name} ({conv_count}个对话)")
            
            self.logger.info("  [1/2] 整体风格分析...")
            overall_analysis = self._analyze_sales_style(group_data)
            
            self.logger.info("  [2/2] 单次对话分析...")
            conversation_analyses = []
            
            for conv in tqdm(group_data['conversations'], desc=f"    {sales_name}", leave=False):
                conv_analysis = self._analyze_single_conversation(conv)
                if conv_analysis:
                    conversation_analyses.append(conv_analysis)
                time.sleep(1)
            
            analysis_results.append({
                'sales_info': group_data['sales_info'],
                'overall_analysis': overall_analysis,
                'conversation_analyses': conversation_analyses
            })
        
        result = {
            'month': conversations_data['month'],
            'analyze_time': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
            'sales_count': len(analysis_results),
            'analysis_results': analysis_results
        }
        
        self.logger.info(f"\n✓ AI分析完成！")
        return result
    
    def _analyze_sales_style(self, sales_data: Dict[str, Any]) -> Dict[str, Any]:
        conversations_text = "\n\n".join([
            conv['conversation_text']
            for conv in sales_data['conversations']
        ])
        
        if len(conversations_text) > 15000:
            conversations_text = conversations_text[:15000] + "\n...(省略)"
        
        sales_info = sales_data['sales_info']
        prompt = f"""你是销售培训专家。分析以下对话，总结风格特点。

销售：{sales_info['sales_name']}
部门：{sales_info['department']}
入职：{sales_info['work_days']}天
对话：{len(sales_data['conversations'])}个

{conversations_text}

输出JSON格式：
{{
  "overall_rating": "整体评价",
  "communication_style": ["风格1", "风格2"],
  "core_strengths": ["优势1", "优势2"],
  "signature_scripts": ["话术1", "话术2"],
  "improvement_suggestions": ["建议1", "建议2"]
}}

只输出JSON。"""
        
        response = self._call_deepseek_api(prompt, max_tokens=2048)
        
        if response:
            try:
                response = response.strip()
                if response.startswith('```json'):
                    response = response[7:]
                elif response.startswith('```'):
                    response = response[3:]
                if response.endswith('```'):
                    response = response[:-3]
                response = response.strip()
                
                result = json.loads(response)
                return result
            except Exception as e:
                self.logger.warning(f"    整体分析失败: {e}")
                return self._get_default_style_analysis()
        else:
            return self._get_default_style_analysis()
    
    def _analyze_single_conversation(self, conv: Dict[str, Any]) -> Dict[str, Any]:
        conv_text = conv['conversation_text']
        if len(conv_text) > 8000:
            conv_text = conv_text[:8000] + "\n...(省略)"
        
        conv_id = conv['conversation_id']
        customer_value = conv['customer_info']['first_order_amount']
        
        prompt = f"""你是销售话术专家。分析对话，提取话术片段。

{conv_text}

输出JSON格式：
{{
  "conversation_id": "{conv_id}",
  "customer_value": {customer_value},
  "script_segments": [
    {{
      "stage": "破冰期",
      "trigger_condition": "触发条件",
      "script_content": "话术内容",
      "customer_reaction": "客户反应",
      "effectiveness": "成功"
    }}
  ]
}}

stage可选：破冰期、需求挖掘、产品介绍、异议处理、促成交易
effectiveness可选：成功、一般、失败
只输出JSON。"""
        
        response = self._call_deepseek_api(prompt, max_tokens=3072)
        
        if response:
            try:
                response = response.strip()
                if response.startswith('```json'):
                    response = response[7:]
                elif response.startswith('```'):
                    response = response[3:]
                if response.endswith('```'):
                    response = response[:-3]
                response = response.strip()
                
                result = json.loads(response)
                return result
            except Exception as e:
                self.logger.warning(f"    对话 {conv_id} 分析失败: {e}")
                return None
        else:
            return None
    
    def _call_deepseek_api(self, prompt: str, max_tokens: int = 4096, retry_count: int = 0) -> str:
        url = f"{self.api_config['base_url']}/chat/completions"
        
        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {self.api_config['deepseek_key']}"
        }
        
        data = {
            "model": self.api_config['model'],
            "messages": [{"role": "user", "content": prompt}],
            "temperature": self.api_config['temperature'],
            "max_tokens": max_tokens
        }
        
        try:
            response = requests.post(url, headers=headers, json=data, timeout=60)
            response.raise_for_status()
            
            result = response.json()
            
            if 'choices' in result and len(result['choices']) > 0:
                content = result['choices'][0]['message']['content']
                return content.strip()
            else:
                self.logger.error(f"API响应格式异常")
                return None
        
        except Exception as e:
            self.logger.error(f"API调用失败: {e}")
            
            if retry_count < self.api_config['retry_times']:
                self.logger.info(f"    {self.api_config['retry_delay']}秒后重试...")
                time.sleep(self.api_config['retry_delay'])
                return self._call_deepseek_api(prompt, max_tokens, retry_count + 1)
            else:
                return None
    
    def _get_default_style_analysis(self) -> Dict[str, Any]:
        return {
            "overall_rating": "分析失败",
            "communication_style": [],
            "core_strengths": [],
            "signature_scripts": [],
            "improvement_suggestions": []
        }
