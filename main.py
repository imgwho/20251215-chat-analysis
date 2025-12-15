#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
主控脚本 - 销售话术分析系统
一键运行完整流程
"""

import os
import sys
from datetime import datetime
from utils import load_config, setup_logging, save_json
from extract_data import DataExtractor
from generate_conversations import ConversationGenerator
from analyze_with_ai import AIAnalyzer
from generate_library import LibraryGenerator
import pandas as pd

def export_to_excel(library_data: dict, output_path: str, logger):
    """导出Excel格式话术库"""
    logger.info("\n生成Excel文件...")
    
    # 话术库表
    scripts_df = pd.DataFrame(library_data['scripts'])
    
    # 选择和重命名列
    excel_columns = {
        'rank': '排名',
        'stage': '对话阶段',
        'content': '话术内容',
        'trigger': '触发条件',
        'conversion_rate': '转化率',
        'avg_customer_value': '平均客单价',
        'usage_count': '使用次数',
        'sales_name': '来源销售',
        'conversation_id': '示例对话ID'
    }
    
    scripts_df = scripts_df[[col for col in excel_columns.keys() if col in scripts_df.columns]]
    scripts_df.columns = [excel_columns.get(col, col) for col in scripts_df.columns]
    
    # 格式化数值
    if '转化率' in scripts_df.columns:
        scripts_df['转化率'] = scripts_df['转化率'].apply(lambda x: f"{x*100:.1f}%")
    if '平均客单价' in scripts_df.columns:
        scripts_df['平均客单价'] = scripts_df['平均客单价'].apply(lambda x: f"{x:.0f}元")
    
    # 销售总结表
    summaries = []
    for summary in library_data['sales_summaries']:
        info = summary['sales_info']
        analysis = summary['overall_analysis']
        summaries.append({
            '销售姓名': info['sales_name'],
            '工号': info['emp_number'],
            '部门': info['department'],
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
    lines.append("# 销售话术库")
    lines.append(f"\n**生成时间**: {library_data['generate_time']}")
    lines.append(f"**分析月份**: {library_data['month']}")
    lines.append(f"**话术总数**: {library_data['total_scripts']}")
    
    lines.append("\n## Top 10 高转化话术\n")
    
    top_scripts = sorted(
        library_data['scripts'],
        key=lambda x: x['conversion_rate'],
        reverse=True
    )[:10]
    
    for idx, script in enumerate(top_scripts, 1):
        medal = "🥇" if idx == 1 else "🥈" if idx == 2 else "🥉" if idx == 3 else f"**{idx}.**"
        
        lines.append(f"\n### {medal} 话术{idx}（转化率{script['conversion_rate']*100:.0f}%）\n")
        lines.append(f"**对话阶段**: {script['stage']}\n")
        lines.append(f"**话术内容**:\n```\n{script['content']}\n```\n")
        lines.append(f"**触发条件**: {script['trigger']}\n")
        lines.append(f"**平均客单价**: {script['avg_customer_value']:.0f}元\n")
        lines.append(f"**使用次数**: {script['usage_count']}次\n")
        lines.append(f"**来源销售**: {script['sales_name']}\n")
    
    # 按阶段分类的话术
    lines.append("\n## 分阶段话术库\n")
    
    stages = ['破冰期', '需求挖掘', '产品介绍', '异议处理', '促成交易']
    for stage in stages:
        stage_scripts = [s for s in library_data['scripts'] if s['stage'] == stage]
        if not stage_scripts:
            continue
        
        lines.append(f"\n### {stage}\n")
        
        # 只显示前5条
        for script in stage_scripts[:5]:
            lines.append(f"\n#### 话术（转化率{script['conversion_rate']*100:.0f}%）\n")
            lines.append(f"```\n{script['content']}\n```\n")
            lines.append(f"- **触发条件**: {script['trigger']}")
            lines.append(f"- **平均客单价**: {script['avg_customer_value']:.0f}元")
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
        
        if analysis.get('signature_scripts'):
            lines.append(f"\n**特色话术**:")
            for script in analysis['signature_scripts']:
                lines.append(f"- {script}")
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
    except Exception as e:
        print(f"✗ 配置文件加载失败: {e}")
        sys.exit(1)
    
    # 创建输出目录
    output_dir = config['paths']['output_dir']
    os.makedirs(output_dir, exist_ok=True)
    
    # 设置日志
    logger = setup_logging(config)
    
    logger.info("配置加载成功")
    logger.info(f"分析月份: {config['analysis']['month']}")
    logger.info(f"Top销售数: {config['analysis']['top_sales_count']}")
    logger.info(f"每人Top客户数: {config['analysis']['top_customers_per_sales']}")
    
    try:
        # 步骤1：数据提取
        extractor = DataExtractor(config, logger)
        extracted_data = extractor.extract_all()
        extractor.close()
        
        if not extracted_data or len(extracted_data.get('sales_data', [])) == 0:
            logger.error("数据提取失败或无有效数据！")
            return
        
        # 保存提取的数据
        save_json(
            extracted_data,
            f"{output_dir}/01_extracted_data.json",
            logger
        )
        
        # 步骤2：生成对话流
        conv_generator = ConversationGenerator(config, logger)
        conversations_data = conv_generator.generate_all(extracted_data)
        
        save_json(
            conversations_data,
            f"{output_dir}/02_conversations.json",
            logger
        )
        
        # 步骤3：AI分析
        analyzer = AIAnalyzer(config, logger)
        analysis_data = analyzer.analyze_all(conversations_data)
        
        save_json(
            analysis_data,
            f"{output_dir}/03_analysis_results.json",
            logger
        )
        
        # 步骤4：生成话术库
        lib_generator = LibraryGenerator(config, logger)
        library_data = lib_generator.generate_all(analysis_data)
        
        # 保存话术库（多种格式）
        logger.info("\n" + "="*60)
        logger.info("导出话术库...")
        logger.info("="*60)
        
        # JSON格式
        save_json(
            library_data,
            f"{output_dir}/script_library.json",
            logger
        )
        
        # Excel格式
        if 'excel' in config['output']['formats']:
            export_to_excel(
                library_data,
                f"{output_dir}/script_library.xlsx",
                logger
            )
        
        # Markdown格式
        if 'markdown' in config['output']['formats']:
            export_to_markdown(
                library_data,
                f"{output_dir}/script_library.md",
                logger
            )
        
        # 完成
        logger.info("\n" + "="*60)
        logger.info("✓ 全部完成！")
        logger.info("="*60)
        logger.info(f"\n生成文件:")
        logger.info(f"  1. {output_dir}/01_extracted_data.json")
        logger.info(f"  2. {output_dir}/02_conversations.json")
        logger.info(f"  3. {output_dir}/03_analysis_results.json")
        logger.info(f"  4. {output_dir}/script_library.json")
        logger.info(f"  5. {output_dir}/script_library.xlsx")
        logger.info(f"  6. {output_dir}/script_library.md")
        logger.info(f"  7. {output_dir}/excluded_records.log")
        logger.info(f"  8. {output_dir}/analysis.log")
        
        logger.info(f"\n下一步:")
        logger.info(f"  1. 查看 script_library.xlsx 人工筛选话术")
        logger.info(f"  2. 查看 script_library.md 了解优秀销售风格")
        logger.info(f"  3. 查看 excluded_records.log 了解数据清洗情况")
        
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
