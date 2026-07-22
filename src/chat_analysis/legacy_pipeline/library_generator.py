#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
话术库生成模块
将AI分析结果转换为话术库
"""

import logging
from typing import Dict, List, Any
from datetime import datetime
import pandas as pd
from collections import Counter, defaultdict

class LibraryGenerator:
    """话术库生成器"""
    
    def __init__(self, config: Dict[str, Any], logger: logging.Logger):
        self.config = config
        self.logger = logger
        self.active_task = config.get('active_task', 'hunting')
    
    def generate_all(self, analysis_data: Dict[str, Any]) -> Dict[str, Any]:
        """生成话术库"""
        self.logger.info("\n" + "="*60)
        self.logger.info("开始生成话术库...")
        self.logger.info("="*60)
        
        # 收集所有话术片段
        all_scripts = self._collect_all_scripts(analysis_data)
        
        self.logger.info(f"\n收集到 {len(all_scripts)} 个话术片段")
        
        # 计算话术指标
        self.logger.info("计算话术指标...")
        scored_scripts = self._score_scripts(all_scripts)
        
        # 去重和排序
        self.logger.info("去重和排序...")
        final_scripts = self._deduplicate_and_rank(scored_scripts)
        
        self.logger.info(f"最终话术库包含 {len(final_scripts)} 条话术")
        
        result = {
            'month': analysis_data['month'],
            'generate_time': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
            'total_scripts': len(final_scripts),
            'scripts': final_scripts,
            'sales_summaries': self._generate_sales_summaries(analysis_data),
            'task_type': self.active_task # Add task_type here
        }
        
        self.logger.info("✓ 话术库生成完成！")
        return result
    
    def _collect_all_scripts(self, analysis_data: Dict[str, Any]) -> List[Dict[str, Any]]:
        """根据任务类型收集所有话术片段"""
        all_scripts = []
        
        for sales_result in analysis_data['analysis_results']:
            sales_info = sales_result['sales_info']
            
            for conv_analysis in sales_result['conversation_analyses']:
                if not conv_analysis:
                    continue
                
                base_script_info = {
                    'conversation_id': conv_analysis.get('conversation_id', ''),
                    'sales_id': sales_info['sales_id'],
                    'sales_name': sales_info['sales_name']
                }

                if self.active_task == 'hunting':
                    if 'script_segments' not in conv_analysis:
                        continue
                    
                    customer_value = conv_analysis.get('customer_value', 0)

                    for segment in conv_analysis['script_segments']:
                        script = {
                            'task_type': self.active_task,
                            'stage': segment.get('stage', '未分类'),
                            'content': segment.get('script_content', ''),
                            'trigger': segment.get('trigger_condition', ''),
                            'customer_reaction': segment.get('customer_reaction', ''),
                            'effectiveness': segment.get('effectiveness', '一般'),
                            'customer_value': customer_value,
                            **base_script_info
                        }
                        if script['content']:
                            all_scripts.append(script)

                elif self.active_task == 'farming':
                    if 'interaction_segments' not in conv_analysis:
                        continue
                    
                    total_messages = conv_analysis.get('total_messages', 0)

                    for segment in conv_analysis['interaction_segments']:
                        script = {
                            'task_type': self.active_task,
                            'topic_category': segment.get('topic_category', '未分类'),
                            'content': segment.get('interaction_content', ''),
                            'trigger': segment.get('trigger_context', ''),
                            'customer_response_type': segment.get('customer_response_type', '中立'),
                            'engagement_score': segment.get('engagement_score', '中'),
                            'total_messages': total_messages,
                            **base_script_info
                        }
                        if script['content']:
                            all_scripts.append(script)
        
        return all_scripts
    
    def _score_scripts(self, scripts: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """为话术打分"""
        
        if self.active_task == 'hunting':
            # 统计每个话术的使用情况
            script_stats = defaultdict(lambda: {
                'count': 0,
                'total_value': 0,
                'success_count': 0,
                'sources': []
            })
            
            for script in scripts:
                key = script['content']
                stats = script_stats[key]
                
                stats['count'] += 1
                stats['total_value'] += script['customer_value']
                if script['effectiveness'] == '成功':
                    stats['success_count'] += 1
                stats['sources'].append({
                    'sales_name': script['sales_name'],
                    'conversation_id': script['conversation_id']
                })
            
            # 为每个话术计算指标
            scored_scripts = []
            for script in scripts:
                key = script['content']
                stats = script_stats[key]
                
                script['usage_count'] = stats['count']
                script['avg_customer_value'] = stats['total_value'] / stats['count'] if stats['count'] > 0 else 0
                script['conversion_rate'] = stats['success_count'] / stats['count'] if stats['count'] > 0 else 0
                script['sources'] = stats['sources']
                
                # 综合得分 = 转化率 * 0.4 + 客单价权重 * 0.4 + 使用频次权重 * 0.2
                value_score = min(script['avg_customer_value'] / 20000, 1.0)  # 归一化到0-1
                freq_score = min(script['usage_count'] / 10, 1.0)  # 归一化到0-1
                script['score'] = (
                    script['conversion_rate'] * 0.4 +
                    value_score * 0.4 +
                    freq_score * 0.2
                )
                scored_scripts.append(script)
            
            return scored_scripts

        elif self.active_task == 'farming':
            # 统计每个话术的使用情况
            script_stats = defaultdict(lambda: {
                'count': 0,
                'total_engagement_score': 0, # Sum of numerical engagement scores
                'total_messages_sum': 0,     # Sum of total messages from conversations using this script
                'sources': []
            })

            engagement_mapping = {'高': 1.0, '中': 0.5, '低': 0.0}
            
            for script in scripts:
                key = script['content']
                stats = script_stats[key]
                
                stats['count'] += 1
                stats['total_engagement_score'] += engagement_mapping.get(script['engagement_score'], 0.0)
                stats['total_messages_sum'] += script['total_messages']
                stats['sources'].append({
                    'sales_name': script['sales_name'],
                    'conversation_id': script['conversation_id']
                })

            scored_scripts = []
            for script in scripts:
                key = script['content']
                stats = script_stats[key]

                script['usage_count'] = stats['count']
                script['avg_engagement_score'] = stats['total_engagement_score'] / stats['count'] if stats['count'] > 0 else 0
                script['avg_total_messages'] = stats['total_messages_sum'] / stats['count'] if stats['count'] > 0 else 0
                script['sources'] = stats['sources']

                # 评分公式：平均互动分 * 0.5 + 平均对话消息数权重 * 0.5
                avg_engagement_score_norm = script['avg_engagement_score'] # Already normalized 0-1
                
                # 对 avg_total_messages 进行归一化，假设 50 条消息是“高互动”的基准
                avg_total_messages_norm = min(script['avg_total_messages'] / 50.0, 1.0) 
                
                script['score'] = (
                    avg_engagement_score_norm * 0.5 +
                    avg_total_messages_norm * 0.5
                )
                scored_scripts.append(script)

            return scored_scripts
        else:
            raise ValueError(f"Unknown active_task for scoring: {self.active_task}")
    
    def _deduplicate_and_rank(self, scripts: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """去重和排序"""
        
        # 按内容去重（保留得分最高的）
        unique_scripts = {}
        for script in scripts:
            key = script['content']
            if key not in unique_scripts or script['score'] > unique_scripts[key]['score']:
                unique_scripts[key] = script
        
        # 转为列表并排序
        final_scripts = list(unique_scripts.values())
        final_scripts.sort(key=lambda x: x['score'], reverse=True)
        
        # 添加排名
        for idx, script in enumerate(final_scripts, 1):
            script['rank'] = idx
        
        return final_scripts
    
    def _generate_sales_summaries(self, analysis_data: Dict[str, Any]) -> List[Dict[str, Any]]:
        """生成销售总结"""
        summaries = []
        
        for sales_result in analysis_data['analysis_results']:
            summary = {
                'sales_info': sales_result['sales_info'],
                'overall_analysis': sales_result['overall_analysis'],
                'conversation_count': len(sales_result['conversation_analyses'])
            }
            # Rename keys in overall_analysis for consistency if active_task is farming
            if self.active_task == 'farming':
                oa = summary['overall_analysis']
                # Remap farming specific keys to hunting keys for consistent output structure
                oa['overall_rating'] = oa.pop('overall_rating', '分析失败') # Use itself if not renamed
                oa['communication_style'] = oa.pop('communication_style', [])
                oa['core_strengths'] = oa.pop('core_strengths', [])
                oa['signature_scripts'] = oa.pop('signature_topics', []) # Rename signature_topics to signature_scripts
                oa['improvement_suggestions'] = oa.pop('improvement_suggestions', [])
            summaries.append(summary)
        
        return summaries
