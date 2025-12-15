#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
销售话术分析完整流程 - 修复版 v1.2
解决CSV类型推断问题
"""

import duckdb
import pandas as pd
import jieba
import jieba.analyse
from collections import Counter
import re
from datetime import datetime

# ==================== 配置参数 ====================
CONFIG = {
    '订单表路径': 'e_product_order_list.csv',
    '聊天记录路径': 'e_vdata_message_202511.csv',
    '分析月份': '2025-11',
    'Top销售数量': 20,
    '业绩阈值': 50,  # 万元
    '最低订单数': 5,
}

# ==================== 步骤1：筛选优秀销售 ====================
def identify_top_sales(conn, config):
    """
    从订单表识别优秀销售
    """
    print("=" * 60)
    print("步骤1：从订单表筛选优秀销售...")
    
    # DuckDB时间戳转换
    month = config['分析月份']
    start_time = f"epoch(CAST('{month}-01 00:00:00' AS TIMESTAMP))"
    end_time = f"epoch(CAST('{month}-01 00:00:00' AS TIMESTAMP) + INTERVAL 1 MONTH)"
    
    query = f"""
    SELECT 
        acc as sales_id,
        COUNT(DISTINCT order_sn) as order_count,
        COUNT(DISTINCT user_id) as customer_count,
        SUM((total_price + raise_price - discount)/1000000.0) as total_revenue,
        AVG((total_price + raise_price - discount)/1000000.0) as avg_order_value,
        COUNT(DISTINCT user_id) * 1.0 as conversion_base
    FROM read_csv_auto('{config['订单表路径']}', 
        header=true,
        all_varchar=0,
        ignore_errors=true,
        sample_size=20000
    )
    WHERE trash = 0 
        AND is_self_buy = 0
        AND check_time >= {start_time}
        AND check_time < {end_time}
    GROUP BY acc
    HAVING total_revenue >= {config['业绩阈值']}
        AND order_count >= {config['最低订单数']}
    ORDER BY total_revenue DESC
    LIMIT {config['Top销售数量']}
    """
    
    top_sales = conn.execute(query).fetchdf()
    
    print(f"✓ 找到 {len(top_sales)} 位优秀销售")
    if len(top_sales) > 0:
        print(f"\n业绩Top 5:")
        print(top_sales[['sales_id', 'order_count', 'total_revenue', 'avg_order_value']].head())
    
    return top_sales

# ==================== 步骤2：提取聊天记录 ====================
def extract_sales_chats(conn, top_sales, config):
    """
    提取优秀销售的聊天记录
    """
    print("\n" + "=" * 60)
    print("步骤2：提取优秀销售的聊天记录...")
    
    sales_ids = ','.join(map(str, top_sales['sales_id'].tolist()))
    
    # 先探测CSV文件的列名 - 使用all_varchar避免类型问题
    print(">>> 正在检测CSV文件结构...")
    sample_query = f"""
    SELECT * FROM read_csv_auto('{config['聊天记录路径']}',
        header=true,
        all_varchar=1,
        sample_size=100
    )
    LIMIT 1
    """
    
    try:
        sample = conn.execute(sample_query).fetchdf()
        columns = sample.columns.tolist()
        print(f">>> CSV包含 {len(columns)} 个字段")
        
        # 检查关键字段
        required_fields = ['UserId', 'Talker', 'Time', 'Type', 'IsSender']
        missing_fields = [f for f in required_fields if f not in columns]
        if missing_fields:
            print(f"⚠️  缺少必需字段: {missing_fields}")
            print(f">>> 可用字段: {columns[:10]}...")
        
        # 检查是否有Content字段或类似字段
        content_col = None
        content_candidates = ['Content', 'content', 'Msg', 'Message', 'Text', 'Xml']
        for col in content_candidates:
            if col in columns:
                content_col = col
                print(f">>> 找到内容字段: {content_col}")
                break
        
        if content_col is None:
            print("⚠️  警告：未找到明确的消息内容字段")
            print(f">>> 前10个字段: {columns[:10]}")
            # 尝试使用第一个包含长文本的字段
            content_col = columns[-1] if len(columns) > 10 else 'Xml'
            print(f">>> 将尝试使用字段: {content_col}")
        
    except Exception as e:
        print(f"✗ 读取CSV样本失败: {e}")
        return pd.DataFrame()
    
    # 提取聊天记录 - 关键修改：使用all_varchar=1避免类型推断问题
    print(">>> 正在提取聊天记录（这可能需要几分钟）...")
    
    query = f"""
    SELECT 
        CAST(UserId AS BIGINT) as sales_id,
        Talker as customer_id,
        CAST(Time AS BIGINT) as msg_time,
        CAST(Type AS INTEGER) as msg_type,
        CAST(IsSender AS INTEGER) as is_sender,
        "{content_col}" as content
    FROM read_csv_auto('{config['聊天记录路径']}',
        header=true,
        all_varchar=1,
        ignore_errors=true,
        sample_size=-1
    )
    WHERE CAST(UserId AS BIGINT) IN ({sales_ids})
        AND CAST(Type AS INTEGER) = 1
        AND CAST(Time AS BIGINT) > 0
    ORDER BY sales_id, customer_id, msg_time
    """
    
    try:
        chats = conn.execute(query).fetchdf()
    except Exception as e:
        print(f"✗ 提取聊天记录失败: {e}")
        print(">>> 尝试简化查询...")
        # 简化版查询
        query = f"""
        SELECT *
        FROM read_csv_auto('{config['聊天记录路径']}',
            header=true,
            all_varchar=1,
            ignore_errors=true
        )
        WHERE CAST(UserId AS BIGINT) IN ({sales_ids})
            AND CAST(Type AS INTEGER) = 1
        LIMIT 100000
        """
        chats = conn.execute(query).fetchdf()
        
        # 重命名列
        if 'UserId' in chats.columns:
            chats['sales_id'] = pd.to_numeric(chats['UserId'], errors='coerce')
            chats['customer_id'] = chats['Talker']
            chats['msg_time'] = pd.to_numeric(chats['Time'], errors='coerce')
            chats['msg_type'] = pd.to_numeric(chats['Type'], errors='coerce')
            chats['is_sender'] = pd.to_numeric(chats['IsSender'], errors='coerce')
            if content_col in chats.columns:
                chats['content'] = chats[content_col]
            else:
                chats['content'] = ''
    
    print(f"✓ 提取到 {len(chats):,} 条对话记录")
    if len(chats) > 0:
        print(f"✓ 涉及 {chats['customer_id'].nunique()} 个客户")
        
        # 转换时间戳
        chats['msg_time'] = pd.to_datetime(chats['msg_time'], unit='s', errors='coerce')
        
        # 导出精简文件
        output_file = f"优秀销售对话记录_{config['分析月份']}.csv"
        chats.to_csv(output_file, index=False, encoding='utf-8-sig')
        print(f"✓ 已导出到: {output_file}")
        
        # 检查内容完整性
        empty_count = chats['content'].isna().sum() + (chats['content'] == '').sum()
        if empty_count > 0:
            print(f"⚠️  发现 {empty_count} 条空内容记录 ({empty_count/len(chats)*100:.1f}%)")
            print(f">>> 有效内容记录: {len(chats) - empty_count}")
    
    return chats

# ==================== 步骤3：对话重构与分段 ====================
def reconstruct_conversations(chats):
    """
    重构完整对话流程
    """
    print("\n" + "=" * 60)
    print("步骤3：重构对话流程...")
    
    # 过滤掉空内容
    chats = chats[chats['content'].notna() & (chats['content'].astype(str).str.strip() != '')]
    
    if len(chats) == 0:
        print("✗ 错误：没有有效的对话内容！")
        return pd.DataFrame()
    
    print(f">>> 处理 {len(chats)} 条有效消息...")
    
    conversations = []
    
    # 按销售-客户分组
    grouped = chats.groupby(['sales_id', 'customer_id'])
    
    for (sales_id, customer_id), group in grouped:
        sales_msgs = group[group['is_sender'] == 1]
        customer_msgs = group[group['is_sender'] == 0]
        
        conv = {
            'sales_id': sales_id,
            'customer_id': customer_id,
            'start_time': group['msg_time'].min(),
            'end_time': group['msg_time'].max(),
            'duration_hours': (group['msg_time'].max() - group['msg_time'].min()).total_seconds() / 3600,
            'total_messages': len(group),
            'sales_messages': len(sales_msgs),
            'customer_messages': len(customer_msgs),
            'sales_texts': ' '.join(sales_msgs['content'].astype(str).tolist()),
            'customer_texts': ' '.join(customer_msgs['content'].astype(str).tolist()),
        }
        conversations.append(conv)
    
    conv_df = pd.DataFrame(conversations)
    
    print(f"✓ 重构了 {len(conv_df)} 组完整对话")
    if len(conv_df) > 0:
        print(f"✓ 平均对话时长: {conv_df['duration_hours'].mean():.1f} 小时")
        print(f"✓ 平均消息数: {conv_df['total_messages'].mean():.0f} 条")
        print(f"✓ 销售平均发送: {conv_df['sales_messages'].mean():.0f} 条")
        print(f"✓ 客户平均回复: {conv_df['customer_messages'].mean():.0f} 条")
    
    return conv_df

# ==================== 步骤4：话术特征分析 ====================
def analyze_sales_scripts(conv_df):
    """
    分析销售话术特征
    """
    print("\n" + "=" * 60)
    print("步骤4：分析话术特征...")
    
    if len(conv_df) == 0:
        print("✗ 没有对话数据可分析")
        return None
    
    # 合并所有销售话术文本
    all_sales_texts = ' '.join(conv_df['sales_texts'].tolist())
    
    if len(all_sales_texts.strip()) < 10:
        print("✗ 销售话术文本过短")
        return None
    
    print(f">>> 话术文本总长度: {len(all_sales_texts)} 字符")
    
    # 4.1 分词
    print("\n>>> 正在分词...")
    words = jieba.lcut(all_sales_texts)
    # 过滤停用词和短词
    stopwords = {'的', '了', '是', '我', '你', '在', '有', '和', '就', '不', '人', '都', '一', '一个', '上', '也', '很', '到', '说', '要', '去', '你们', '得', '着', '那', '这', '来', '看', '时候', '还', '但', '个', '好', '可以', '没有', '为', '能', '他', '会', '吗', '这个'}
    words = [w for w in words if len(w) > 1 and w.strip() not in stopwords and w.strip() not in ['', ' ', '\n', '\t', '\r']]
    
    if len(words) == 0:
        print("✗ 分词结果为空")
        return None
    
    print(f">>> 有效词汇数: {len(words)}")
    
    # 4.2 高频词统计
    print("\n>>> 高频词Top 30:")
    word_freq = Counter(words)
    for word, count in word_freq.most_common(30):
        print(f"  {word}: {count}次")
    
    # 4.3 TF-IDF关键词提取
    print("\n>>> TF-IDF关键词Top 20:")
    try:
        keywords = jieba.analyse.extract_tags(all_sales_texts, topK=20, withWeight=True)
        for word, weight in keywords:
            print(f"  {word}: {weight:.4f}")
    except Exception as e:
        print(f"  关键词提取失败: {e}")
        keywords = []
    
    # 4.4 提取常用问句
    print("\n>>> 常用问句模式:")
    questions = extract_questions(all_sales_texts)
    question_counter = Counter(questions)
    shown = 0
    for q, count in question_counter.most_common(30):
        if len(q) > 5 and shown < 15:
            print(f"  {q[:60]}{'...' if len(q) > 60 else ''} ({count}次)")
            shown += 1
    
    # 4.5 对话节奏分析
    print("\n>>> 对话节奏分析:")
    print(f"  平均销售消息数: {conv_df['sales_messages'].mean():.1f}")
    print(f"  平均客户消息数: {conv_df['customer_messages'].mean():.1f}")
    total_sales = conv_df['sales_messages'].sum()
    total_customer = conv_df['customer_messages'].sum()
    if total_customer > 0:
        print(f"  销售/客户消息比: {total_sales / total_customer:.2f}")
    
    return {
        'word_freq': word_freq,
        'keywords': keywords,
        'questions': questions
    }

def extract_questions(text):
    """
    提取问句
    """
    question_patterns = [
        r'[^。！\n]*[吗呢啊][？\?]',
        r'[^。！\n]*[什么怎么哪里为什么如何多少][^。！\n]*[？\?]?',
        r'[^。！\n]*[是否可以能不能要不要][^。！\n]*[？\?]?',
    ]
    
    questions = []
    for pattern in question_patterns:
        try:
            matches = re.findall(pattern, text)
            questions.extend([m.strip() for m in matches if 5 < len(m.strip()) < 100])
        except:
            continue
    
    return questions

# ==================== 步骤5：提取话术套路 ====================
def extract_script_patterns(conv_df, analysis_result):
    """
    提取可复用的话术套路
    """
    print("\n" + "=" * 60)
    print("步骤5：提取话术套路...")
    
    if analysis_result is None or len(conv_df) == 0:
        print("✗ 无法提取话术套路")
        return {}
    
    patterns = {
        '开场话术': [],
        '需求挖掘': [],
        '产品介绍': [],
        '促成交易': [],
    }
    
    for idx, row in conv_df.iterrows():
        sales_text = str(row['sales_texts'])
        
        # 提取开场（前3句）
        sentences = [s.strip() for s in re.split('[。！\n]', sales_text) if len(s.strip()) > 5]
        if len(sentences) >= 3:
            opening = '。'.join(sentences[:3])
            if len(opening) > 10:
                patterns['开场话术'].append(opening)
        
        # 提取包含产品关键词的句子
        for sentence in sentences:
            if any(kw in sentence for kw in ['产品', '酒', '价格', '优惠', '套餐', '活动', '折扣']):
                if len(sentence) > 10:
                    patterns['产品介绍'].append(sentence.strip())
            
            if any(kw in sentence for kw in ['下单', '购买', '支付', '地址', '收货', '订单', '付款']):
                if len(sentence) > 10:
                    patterns['促成交易'].append(sentence.strip())
            
            if any(kw in sentence for kw in ['需要', '想要', '喜欢', '了解', '考虑', '打算']):
                if len(sentence) > 10:
                    patterns['需求挖掘'].append(sentence.strip())
    
    # 输出话术库示例
    print("\n>>> 话术库统计：")
    for category, scripts in patterns.items():
        unique_scripts = list(set(scripts))
        print(f"\n【{category}】（共{len(unique_scripts)}条独特话术）")
        for i, script in enumerate(unique_scripts[:5], 1):
            preview = script[:50] + "..." if len(script) > 50 else script
            print(f"  {i}. {preview}")
    
    # 导出话术库
    output_file = f"销售话术库_{datetime.now().strftime('%Y%m%d_%H%M')}.txt"
    with open(output_file, 'w', encoding='utf-8') as f:
        f.write("="*60 + "\n")
        f.write("优秀销售话术库\n")
        f.write(f"生成时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
        f.write("="*60 + "\n\n")
        
        for category, scripts in patterns.items():
            f.write(f"\n{'='*60}\n")
            f.write(f"{category}\n")
            f.write(f"{'='*60}\n")
            unique_scripts = list(set(scripts))
            for i, script in enumerate(unique_scripts, 1):
                f.write(f"\n{i}. {script}\n")
    
    print(f"\n✓ 话术库已导出到: {output_file}")
    
    return patterns

# ==================== 主流程 ====================
def main():
    """
    主流程执行
    """
    print("\n" + "=" * 60)
    print("销售话术分析系统 v1.2 (修复CSV类型问题)")
    print("=" * 60)
    
    # 初始化DuckDB连接
    conn = duckdb.connect()
    
    try:
        # 步骤1：筛选优秀销售
        top_sales = identify_top_sales(conn, CONFIG)
        
        if len(top_sales) == 0:
            print("\n✗ 未找到符合条件的优秀销售！")
            print("   请降低业绩阈值或检查数据")
            return
        
        # 步骤2：提取聊天记录
        chats = extract_sales_chats(conn, top_sales, CONFIG)
        
        if len(chats) == 0:
            print("\n✗ 未提取到聊天记录！")
            return
        
        # 步骤3：重构对话
        conv_df = reconstruct_conversations(chats)
        
        if len(conv_df) == 0:
            print("\n✗ 无法重构对话！")
            return
        
        # 步骤4：话术分析
        analysis_result = analyze_sales_scripts(conv_df)
        
        # 步骤5：提取套路
        patterns = extract_script_patterns(conv_df, analysis_result)
        
        print("\n" + "=" * 60)
        print("✓ 分析完成！")
        print("=" * 60)
        print(f"\n生成文件:")
        print(f"  1. 优秀销售对话记录_{CONFIG['分析月份']}.csv")
        print(f"  2. 销售话术库_{datetime.now().strftime('%Y%m%d_%H%M')}.txt")
        print(f"\n下一步建议:")
        print(f"  - 查看导出的对话记录CSV，确认内容是否完整")
        print(f"  - 查看话术库文本文件，提炼可复用的话术模板")
        print(f"  - 根据实际业务调整关键词和分类逻辑")
        
    except Exception as e:
        print(f"\n✗ 错误: {str(e)}")
        import traceback
        traceback.print_exc()
    
    finally:
        conn.close()

if __name__ == "__main__":
    main()
