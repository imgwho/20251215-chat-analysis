#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
主控脚本 - 销售话术分析系统
一键运行完整流程
"""

import os
import sys
from datetime import datetime
from ..utils import load_config, setup_logging, save_json
from .data_extractor import DataExtractor
from ..session_extractor import ConversationGenerator
from .ai_analyzer import AIAnalyzer
from .library_generator import LibraryGenerator
import pandas as pd

def export_to_excel(library_data: dict, output_path: str, logger):
    """导出Excel格式话术库"""
    logger.info("\n生成Excel文件...")
    
    active_task = library_data['task_type'] # Get active_task from library_data
    
    # 话术库表
    scripts_df = pd.DataFrame(library_data['scripts'])
    
    if active_task == 'hunting':
        excel_columns = {
            'rank': '排名',
            'stage': '对话阶段',
            'content': '话术内容',
            'trigger': '触发条件',
            'customer_reaction': '客户反应',
            'effectiveness': '有效性',
            'conversion_rate': '转化率',
            'avg_customer_value': '平均客单价',
            'usage_count': '使用次数',
            'sales_name': '来源销售',
            'conversation_id': '示例对话ID'
        }
        scripts_df = scripts_df[[col for col in excel_columns.keys() if col in scripts_df.columns]]
        scripts_df.columns = [excel_columns.get(col, col) for col in scripts_df.columns]
        
        if '转化率' in scripts_df.columns:
            scripts_df['转化率'] = scripts_df['转化率'].apply(lambda x: f"{x*100:.1f}%")
        if '平均客单价' in scripts_df.columns:
            scripts_df['平均客单价'] = scripts_df['平均客单价'].apply(lambda x: f"{x:.0f}元")
    
    elif active_task == 'farming':
        excel_columns = {
            'rank': '排名',
            'topic_category': '话题分类',
            'content': '话术内容',
            'trigger': '触发语境',
            'customer_response_type': '客户反应类型',
            'engagement_score': '互动评分',
            'avg_engagement_score': '平均互动分',
            'avg_total_messages': '平均对话消息数',
            'usage_count': '使用次数',
            'sales_name': '来源销售',
            'conversation_id': '示例对话ID'
        }
        scripts_df = scripts_df[[col for col in excel_columns.keys() if col in scripts_df.columns]]
        scripts_df.columns = [excel_columns.get(col, col) for col in scripts_df.columns]

        if '平均互动分' in scripts_df.columns:
            scripts_df['平均互动分'] = scripts_df['平均互动分'].apply(lambda x: f"{x*100:.1f}%") # If 0-1 score
        if '平均对话消息数' in scripts_df.columns:
            scripts_df['平均对话消息数'] = scripts_df['平均对话消息数'].apply(lambda x: f"{x:.1f}条")

    # 销售总结表 (Summaries are mostly common, but overall_rating and strengths will reflect the task)
    summaries = []
    for summary in library_data['sales_summaries']:
        info = summary['sales_info']
        analysis = summary['overall_analysis']
        summaries.append({
            '销售姓名': info['sales_name'],
            '工号': info['emp_number'],
            '部门': '未知' if pd.isna(info['department']) else info['department'], # Handle NaN department
            '入职天数': info['work_days'],
            '分析对话数': summary['conversation_count'],
            '整体评价': analysis.get('overall_rating', ''),
            '沟通风格': '、'.join(analysis.get('communication_style', [])),
            '核心优势': '\n'.join(analysis.get('core_strengths', []))
        })
    
    summaries_df = pd.DataFrame(summaries)
    
    # 写入Excel
    with pd.ExcelWriter(output_path, engine='openpyxl') as writer:
        scripts_df.to_excel(writer, sheet_name='话术库', index=False)
        summaries_df.to_excel(writer, sheet_name='销售总结', index=False)
    
    logger.info(f"✓ Excel文件已保存: {output_path}")

def export_to_markdown(library_data: dict, output_path: str, logger):
    """导出Markdown格式话术库"""
    logger.info("\n生成Markdown文件...")
    
    lines = []
    lines.append(f"# {library_data['task_type'].upper()} 话术库") # Dynamic title
    lines.append(f"\n**生成时间**: {library_data['generate_time']}")
    lines.append(f"**分析月份**: {library_data['month']}")
    lines.append(f"**任务类型**: {library_data['task_type'].upper()}")
    lines.append(f"**话术总数**: {library_data['total_scripts']}")
    
    lines.append("\n## Top 10 高效话术\n") # General title
    
    top_scripts = sorted(
        library_data['scripts'],
        key=lambda x: x['score'], # Sort by score
        reverse=True
    )[:10]
    
    for idx, script in enumerate(top_scripts, 1):
        medal = "🥇" if idx == 1 else "🥈" if idx == 2 else "🥉" if idx == 3 else f"**{idx}.**"
        
        if library_data['task_type'] == 'hunting':
            lines.append(f"\n### {medal} 话术{idx}（转化率{script['conversion_rate']*100:.0f}%）\n")
            lines.append(f"**对话阶段**: {script['stage']}\n")
            lines.append(f"**话术内容**:\n```\n{script['content']}\n```\n")
            lines.append(f"**触发条件**: {script['trigger']}\n")
            lines.append(f"**平均客单价**: {script['avg_customer_value']:.0f}元\n")
            lines.append(f"**使用次数**: {script['usage_count']}次\n")
            lines.append(f"**来源销售**: {script['sales_name']}\n")
        elif library_data['task_type'] == 'farming':
            lines.append(f"\n### {medal} 话术{idx}（得分: {script['score']:.2f}）\n")
            lines.append(f"**话题分类**: {script['topic_category']}\n")
            lines.append(f"**话术内容**:\n```\n{script['content']}\n```\n")
            lines.append(f"**触发语境**: {script['trigger']}\n")
            lines.append(f"**客户反应类型**: {script['customer_response_type']}\n")
            lines.append(f"**互动评分**: {script['engagement_score']}\n")
            lines.append(f"**平均互动分**: {script['avg_engagement_score']*100:.1f}%\n")
            lines.append(f"**平均对话消息数**: {script['avg_total_messages']:.1f}条\n")
            lines.append(f"**使用次数**: {script['usage_count']}次\n")
            lines.append(f"**来源销售**: {script['sales_name']}\n")
    
    # 分类话术
    lines.append(f"\n## 分类话术库 ({library_data['task_type'].upper()})\n")
    
    if library_data['task_type'] == 'hunting':
        stages = ['破冰期', '需求挖掘', '产品介绍', '异议处理', '促成交易']
        for stage in stages:
            stage_scripts = [s for s in library_data['scripts'] if s['stage'] == stage]
            if not stage_scripts:
                continue
            
            lines.append(f"\n### {stage}\n")
            
            for script in stage_scripts[:5]:
                lines.append(f"\n#### 话术（转化率{script['conversion_rate']*100:.0f}%）\n")
                lines.append(f"```\n{script['content']}\n```\n")
                lines.append(f"- **触发条件**: {script['trigger']}")
                lines.append(f"- **平均客单价**: {script['avg_customer_value']:.0f}元")
                lines.append(f"- **使用次数**: {script['usage_count']}次\n")
    elif library_data['task_type'] == 'farming':
        # Ensure 'topic_category' is a key in scripts and sort by score to get the best ones for each category
        categories = ['生活关怀', '情感共鸣', '兴趣爱好', '产品介绍', '疑难解答', '日常闲聊', '节日问候', '促销信息']
        for category in categories:
            cat_scripts = sorted([s for s in library_data['scripts'] if s.get('topic_category') == category], 
                                 key=lambda x: x['score'], reverse=True)
            if not cat_scripts:
                continue
            
            lines.append(f"\n### {category}\n")
            
            for script in cat_scripts[:5]:
                lines.append(f"\n#### 话术（互动得分: {script['score']:.2f}）\n")
                lines.append(f"```\n{script['content']}\n```\n")
                lines.append(f"- **触发语境**: {script['trigger']}")
                lines.append(f"- **客户反应类型**: {script['customer_response_type']}")
                lines.append(f"- **平均对话消息数**: {script['avg_total_messages']:.1f}条")
                lines.append(f"- **使用次数**: {script['usage_count']}次\n")
    
    # 销售风格总结
    lines.append("\n## 优秀销售风格总结\n")
    
    for summary in library_data['sales_summaries']:
        info = summary['sales_info']
        analysis = summary['overall_analysis']
        
        lines.append(f"\n### {info['sales_name']} ({info['department']})\n")
        lines.append(f"**整体评价**: {analysis.get('overall_rating', '')}\n")
        
        if analysis.get('communication_style'):
            lines.append(f"\n**沟通风格**: {', '.join(analysis['communication_style'])}\n")
        
        if analysis.get('core_strengths'):
            lines.append(f"\n**核心优势**:")
            for strength in analysis['core_strengths']:
                lines.append(f"- {strength}")
            lines.append("")
        
        # dynamic signature scripts/topics
        if library_data['task_type'] == 'hunting':
            if analysis.get('signature_scripts'):
                lines.append(f"\n**特色话术**:")
                for script in analysis['signature_scripts']:
                    lines.append(f"- {script}")
                lines.append("")
        elif library_data['task_type'] == 'farming':
            if analysis.get('signature_topics'): # Farming mode will have signature_topics
                lines.append(f"\n**特色话题**:")
                for topic in analysis['signature_topics']:
                    lines.append(f"- {topic}")
                lines.append("")
    
    # 写入文件
    with open(output_path, 'w', encoding='utf-8') as f:
        f.write('\n'.join(lines))
    
    logger.info(f"✓ Markdown文件已保存: {output_path}")

def main():
    """主流程"""
    print("\n" + "="*60)
    print("销售话术分析系统 v2.0")
    print("="*60 + "\n")
    
    # 加载配置
    try:
        config = load_config()
        active_task = config.get('active_task', 'hunting') # 默认 hunting
        task_config = config['tasks'][active_task]

        # 合并全局 analysis 配置和当前任务配置
        current_config = {**config, **{'analysis': {**config['analysis'], **task_config}}}

    except Exception as e:
        print(f"✗ 配置文件加载失败: {e}")
        sys.exit(1)
    
    # 创建输出目录
    output_dir = current_config['paths']['output_dir']
    os.makedirs(output_dir, exist_ok=True)
    
    # 设置日志
    logger = setup_logging(current_config)
    
    logger.info("配置加载成功")
    logger.info(f"当前任务: {active_task}")
    logger.info(f"分析月份: {current_config['analysis']['month']}")
    logger.info(f"Top销售数: {current_config['analysis']['top_sales_count']}")
    logger.info(f"每人Top客户数: {current_config['analysis']['top_customers_per_sales']}")
    
    try:
        # 步骤1：数据提取
        extractor = DataExtractor(current_config, logger)
        extracted_data = extractor.extract_all()
        extractor.close()
        
        if not extracted_data or len(extracted_data.get('sales_data', [])) == 0:
            logger.error("数据提取失败或无有效数据！")
            return
        
        # 保存提取的数据
        save_json(
            extracted_data,
            f"{output_dir}/01_extracted_data_{active_task}.json", # 动态文件名
            logger
        )
        
        # 步骤2：生成对话流
        conv_generator = ConversationGenerator(current_config, logger)
        conversations_data = conv_generator.generate_all(extracted_data)
        
        save_json(
            conversations_data,
            f"{output_dir}/02_conversations_{active_task}.json", # 动态文件名
            logger
        )
        
        # 步骤3：AI分析
        analyzer = AIAnalyzer(current_config, logger)
        analysis_data = analyzer.analyze_all(conversations_data)
        
        save_json(
            analysis_data,
            f"{output_dir}/03_analysis_results_{active_task}.json", # 动态文件名
            logger
        )
        
        # 步骤4：生成话术库
        lib_generator = LibraryGenerator(current_config, logger)
        library_data = lib_generator.generate_all(analysis_data)
        
        # 保存话术库（多种格式）
        logger.info("\n" + "="*60)
        logger.info("导出话术库...")
        logger.info("="*60)
        
        # JSON格式
        save_json(
            library_data,
            f"{output_dir}/script_library_{active_task}.json", # 动态文件名
            logger
        )
        
        # Excel格式
        if 'excel' in current_config['output']['formats']:
            export_to_excel(
                library_data,
                f"{output_dir}/script_library_{active_task}.xlsx", # 动态文件名
                logger
            )
        
        # Markdown格式
        if 'markdown' in current_config['output']['formats']:
            export_to_markdown(
                library_data,
                f"{output_dir}/script_library_{active_task}.md", # 动态文件名
                logger
            )
        
        # 完成
        logger.info("\n" + "="*60)
        logger.info("✓ 全部完成！")
        logger.info("="*60)
        logger.info(f"\n生成文件:")
        logger.info(f"  1. {output_dir}/01_extracted_data_{active_task}.json")
        logger.info(f"  2. {output_dir}/02_conversations_{active_task}.json")
        logger.info(f"  3. {output_dir}/03_analysis_results_{active_task}.json")
        logger.info(f"  4. {output_dir}/script_library_{active_task}.json")
        logger.info(f"  5. {output_dir}/script_library_{active_task}.xlsx")
        logger.info(f"  6. {output_dir}/script_library_{active_task}.md")
        logger.info(f"  7. {output_dir}/{current_config['logging']['excluded_log']}") # excluded_records.log 不需要按任务命名
        logger.info(f"  8. {output_dir}/{current_config['logging']['log_file']}") # analysis.log 不需要按任务命名
        
        logger.info(f"\n下一步:")
        logger.info(f"  1. 查看 script_library_{active_task}.xlsx 人工筛选话术")
        logger.info(f"  2. 查看 script_library_{active_task}.md 了解优秀销售风格")
        logger.info(f"  3. 查看 {current_config['logging']['excluded_log']} 了解数据清洗情况")
        
    except KeyboardInterrupt:
        logger.warning("\n用户中断执行")
        sys.exit(0)
    except Exception as e:
        logger.error(f"\n执行出错: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)

if __name__ == "__main__":
    main()
