#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
数据提取模块
从订单表、聊天记录表、员工表提取分析数据
"""

import duckdb
import pandas as pd
from datetime import datetime, timedelta
from typing import Dict, List, Any
import logging
from utils import ExcludedRecordLogger

class DataExtractor:
    """数据提取器"""
    
    def __init__(self, config: Dict[str, Any], logger: logging.Logger):
        self.config = config
        self.logger = logger
        self.conn = duckdb.connect()
        self.excluded_logger = ExcludedRecordLogger(
            f"{config['paths']['output_dir']}/{config['logging']['excluded_log']}"
        )
    
    def extract_all(self) -> Dict[str, Any]:
        """提取所有数据"""
        self.logger.info("="*60)
        self.logger.info("开始数据提取...")
        self.logger.info("="*60)
        
        # 步骤1：提取Top销售
        top_sales = self.extract_top_sales()
        if len(top_sales) == 0:
            self.logger.error("未找到符合条件的销售！")
            return {}
        
        # 步骤2：为每个销售提取Top客户及对话
        sales_data = []
        for idx, sale in top_sales.iterrows():
            self.logger.info(f"\n处理销售 {idx+1}/{len(top_sales)}: {sale['sales_name']} (ID:{sale['sales_id']})")
            sale_data = self.extract_sale_data(sale)
            if sale_data:
                sales_data.append(sale_data)
        
        # 保存排除日志
        self.excluded_logger.save()
        self.logger.info(f"\n✓ 排除日志已保存")
        
        result = {
            'month': self.config['analysis']['month'],
            'extract_time': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
            'sales_count': len(sales_data),
            'sales_data': sales_data
        }
        
        self.logger.info(f"\n数据提取完成！共提取 {len(sales_data)} 个销售的数据")
        return result
    
    def extract_top_sales(self) -> pd.DataFrame:
        """提取Top销售"""
        self.logger.info("\n>>> 步骤1：筛选优秀销售...")
        
        month = self.config['analysis']['month']
        top_count = self.config['analysis']['top_sales_count']
        min_amount = self.config['analysis']['min_order_amount']
        
        query = f"""
        SELECT 
            CAST(o.acc AS BIGINT) as sales_id,
            COUNT(DISTINCT o.order_sn) as order_count,
            COUNT(DISTINCT o.user_id) as customer_count,
            SUM(
                (CAST(o.total_price AS DOUBLE) + 
                 CAST(o.raise_price AS DOUBLE) - 
                 CAST(o.discount AS DOUBLE)) / 1000000.0
            ) as total_revenue
        FROM read_csv_auto('{self.config['paths']['order_csv']}', 
            header=true,
            all_varchar=1,
            ignore_errors=true
        ) o
        JOIN read_csv_auto('{self.config['paths']['wechat_phones_csv']}',
            header=true,
            all_varchar=1,
            ignore_errors=true
        ) wp ON CAST(o.user_id AS BIGINT) = TRY_CAST(wp.user AS BIGINT) AND CAST(o.acc AS BIGINT) = TRY_CAST(wp.UserId AS BIGINT)
        JOIN read_csv_auto('{self.config['paths']['contact_csv']}',
            header=true,
            all_varchar=1,
            ignore_errors=true
        ) c ON wp.UserName = c.UserName AND TRY_CAST(wp.UserId AS BIGINT) = TRY_CAST(c.UserId AS BIGINT)
        WHERE CAST(o.trash AS INTEGER) = 0 
            AND CAST(o.is_self_buy AS INTEGER) = 0
            AND CAST(o.check_time AS BIGINT) >= epoch(CAST('{month}-01 00:00:00' AS TIMESTAMP))
            AND CAST(o.check_time AS BIGINT) < epoch(CAST('{month}-01 00:00:00' AS TIMESTAMP) + INTERVAL 1 MONTH)
            AND TRY_CAST(c.AddTime AS BIGINT) >= epoch(CAST('{month}-01 00:00:00' AS TIMESTAMP))
            AND TRY_CAST(c.AddTime AS BIGINT) < epoch(CAST('{month}-01 00:00:00' AS TIMESTAMP) + INTERVAL 1 MONTH)
            AND c.AddTime IS NOT NULL AND c.AddTime != '' AND c.AddTime != '0'
        GROUP BY CAST(o.acc AS BIGINT)
        ORDER BY total_revenue DESC
        LIMIT {top_count}
        """
        
        try:
            self.logger.info("执行SQL查询...")
            top_sales = self.conn.execute(query).fetchdf()
            
            if len(top_sales) == 0:
                self.logger.warning("查询结果为空，请检查：")
                self.logger.warning(f"  1. 订单文件路径: {self.config['paths']['order_csv']}")
                self.logger.warning(f"  2. 分析月份: {month}")
                self.logger.warning(f"  3. 最低营业额: {min_amount}元")
                return pd.DataFrame()
            
            # 关联员工信息
            top_sales = self._enrich_employee_info(top_sales)
            
            self.logger.info(f"✓ 找到 {len(top_sales)} 位优秀销售")
            for idx, row in top_sales.iterrows():
                self.logger.info(
                    f"  {idx+1}. {row['sales_name']} (ID:{row['sales_id']}) - "
                    f"营业额: {row['total_revenue']:.0f}元, "
                    f"订单数: {row['order_count']}, "
                    f"客户数: {row['customer_count']}"
                )
            
            return top_sales
            
        except Exception as e:
            self.logger.error(f"提取Top销售失败: {e}")
            import traceback
            traceback.print_exc()
            return pd.DataFrame()
    
    def _enrich_employee_info(self, sales_df: pd.DataFrame) -> pd.DataFrame:
        """关联员工信息"""
        try:
            emp_query = f"""
            SELECT 
                CAST(id AS BIGINT) as emp_id,
                username as name,
                CAST(number AS INTEGER) as emp_number,
                departmentname as department,
                CAST(work_days AS INTEGER) as work_days
            FROM read_csv_auto('{self.config['paths']['employee_csv']}',
                header=true,
                all_varchar=1,
                ignore_errors=true
            )
            WHERE id IS NOT NULL AND id != ''
            """
            
            self.logger.info("关联员工信息...")
            employees = self.conn.execute(emp_query).fetchdf()
            
            # 关联
            sales_df = sales_df.merge(
                employees,
                left_on='sales_id',
                right_on='emp_id',
                how='left'
            )
            
            sales_df['sales_name'] = sales_df['name'].fillna('未知')
            sales_df['emp_number'] = sales_df['emp_number'].fillna(0).astype(int)
            sales_df['department'] = sales_df['department'].fillna('未知')
            sales_df['work_days'] = sales_df['work_days'].fillna(0).astype(int)
            
            self.logger.info("✓ 员工信息关联完成")
            return sales_df
            
        except Exception as e:
            self.logger.warning(f"关联员工信息失败: {e}，使用默认值")
            sales_df['sales_name'] = '未知'
            sales_df['emp_number'] = 0
            sales_df['department'] = '未知'
            sales_df['work_days'] = 0
            return sales_df
    
    def extract_sale_data(self, sale: pd.Series) -> Dict[str, Any]:
        """提取单个销售的数据"""
        sales_id = int(sale['sales_id'])
        
        # 获取该销售的Top客户
        top_customers = self._get_top_customers(sales_id)
        
        if len(top_customers) == 0:
            self.logger.warning(f"  销售 {sale['sales_name']} 没有符合条件的客户")
            self.excluded_logger.add(
                f"销售{sales_id}被排除",
                "无符合条件的客户"
            )
            return None
        
        self.logger.info(f"  找到 {len(top_customers)} 个Top客户")
        
        # 提取每个客户的对话
        customers_data = []
        for idx, customer in top_customers.iterrows():
            self.logger.info(f"    提取客户 {idx+1}/{len(top_customers)} 的对话...")
            customer_data = self._extract_customer_conversations(
                sales_id,
                customer
            )
            if customer_data:
                customers_data.append(customer_data)
        
        if len(customers_data) == 0:
            self.logger.warning(f"  销售 {sale['sales_name']} 的所有客户都无有效对话")
            self.excluded_logger.add(
                f"销售{sales_id}被排除",
                "所有客户无有效对话"
            )
            return None
        
        self.logger.info(f"  ✓ 有效客户数: {len(customers_data)}")
        
        return {
            'sales_id': sales_id,
            'sales_name': sale['sales_name'],
            'emp_number': int(sale['emp_number']),
            'department': sale['department'],
            'work_days': int(sale['work_days']),
            'total_revenue': float(sale['total_revenue']),
            'order_count': int(sale['order_count']),
            'customer_count': int(sale['customer_count']),
            'customers': customers_data
        }
        
        
    def _get_wechat_id(self, sales_id: int, user_id: int) -> str:
        """通过user_id获取微信ID（从e_vdata_wechat_phones表）"""
        try:
            # 从wechat_phones表查询
            query = f"""
            SELECT UserName as wechat_id
            FROM read_csv_auto('{self.config['paths']['wechat_phones_csv']}',
                header=true,
                all_varchar=1,
                ignore_errors=true
            )
            WHERE CAST(UserId AS BIGINT) = {sales_id}
                AND user IS NOT NULL
                AND user != ''
                AND user != '0'
                AND TRY_CAST(user AS BIGINT) IS NOT NULL
                AND TRY_CAST(user AS BIGINT) = {user_id}
            LIMIT 1
            """
            
            result = self.conn.execute(query).fetchdf()
            if len(result) > 0:
                wechat_id = str(result['wechat_id'].iloc[0]).strip()
                if wechat_id and wechat_id != '' and wechat_id != '0':
                    return wechat_id
            
            # 如果没找到，尝试不限制销售ID（可能客户在其他销售的记录中）
            query_fallback = f"""
            SELECT UserName as wechat_id, CAST(UserId AS BIGINT) as found_sales_id
            FROM read_csv_auto('{self.config['paths']['wechat_phones_csv']}',
                header=true,
                all_varchar=1,
                ignore_errors=true
            )
            WHERE user IS NOT NULL
                AND user != ''
                AND user != '0'
                AND TRY_CAST(user AS BIGINT) IS NOT NULL
                AND TRY_CAST(user AS BIGINT) = {user_id}
            LIMIT 1
            """
            
            result = self.conn.execute(query_fallback).fetchdf()
            if len(result) > 0:
                wechat_id = str(result['wechat_id'].iloc[0]).strip()
                found_sales = result['found_sales_id'].iloc[0]
                if wechat_id and wechat_id != '' and wechat_id != '0':
                    self.logger.info(f"        通过fallback找到微信ID（原属销售{found_sales}）")
                    return wechat_id
            
            return None
            
        except Exception as e:
            self.logger.error(f"获取微信ID失败: {e}")
            import traceback
            traceback.print_exc()
            return None


    
    def _get_top_customers(self, sales_id: int) -> pd.DataFrame:
        """获取销售的Top客户（根据任务类型筛选和排序）"""
        month = self.config['analysis']['month']
        top_count = self.config['analysis']['top_customers_per_sales']
        min_amount = self.config['analysis'].get('min_order_amount', 0) # 用于 hunting 模式
        min_interaction_for_farming = self.config['analysis'].get('min_interaction_for_farming', 0) # 用于 farming 模式
        
        active_task = self.config['active_task']

        query = ""
        if active_task == 'hunting':
            query = f"""
            WITH daily_orders AS (
                SELECT 
                    CAST(o.user_id AS BIGINT) as customer_id,
                    DATE_TRUNC('day', to_timestamp(CAST(o.check_time AS BIGINT))) as order_date,
                    MIN(CAST(o.check_time AS BIGINT)) as check_time_unix,
                    SUM(
                        (CAST(o.total_price AS DOUBLE) + 
                         CAST(o.raise_price AS DOUBLE) - 
                         CAST(o.discount AS DOUBLE)) / 1000000.0
                    ) as daily_amount,
                    TRY_CAST(c.AddTime AS BIGINT) as add_time_unix
                FROM read_csv_auto('{self.config['paths']['order_csv']}',
                    header=true,
                    all_varchar=1,
                    ignore_errors=true
                ) o
                JOIN read_csv_auto('{self.config['paths']['wechat_phones_csv']}',
                    header=true,
                    all_varchar=1,
                    ignore_errors=true
                ) wp ON CAST(o.user_id AS BIGINT) = TRY_CAST(wp.user AS BIGINT) AND CAST(o.acc AS BIGINT) = TRY_CAST(wp.UserId AS BIGINT)
                JOIN read_csv_auto('{self.config['paths']['contact_csv']}',
                    header=true,
                    all_varchar=1,
                    ignore_errors=true
                ) c ON wp.UserName = c.UserName AND TRY_CAST(wp.UserId AS BIGINT) = TRY_CAST(c.UserId AS BIGINT)
                WHERE CAST(o.acc AS BIGINT) = {sales_id}
                    AND CAST(o.trash AS INTEGER) = 0
                    AND CAST(o.is_self_buy AS INTEGER) = 0
                    AND CAST(o.check_time AS BIGINT) >= epoch(CAST('{month}-01 00:00:00' AS TIMESTAMP))
                    AND CAST(o.check_time AS BIGINT) < epoch(CAST('{month}-01 00:00:00' AS TIMESTAMP) + INTERVAL 1 MONTH)
                    AND TRY_CAST(c.AddTime AS BIGINT) >= epoch(CAST('{month}-01 00:00:00' AS TIMESTAMP))
                    AND TRY_CAST(c.AddTime AS BIGINT) < epoch(CAST('{month}-01 00:00:00' AS TIMESTAMP) + INTERVAL 1 MONTH)
                    AND c.AddTime IS NOT NULL AND c.AddTime != '' AND c.AddTime != '0'
                GROUP BY 
                    CAST(o.user_id AS BIGINT), 
                    DATE_TRUNC('day', to_timestamp(CAST(o.check_time AS BIGINT))),
                    TRY_CAST(c.AddTime AS BIGINT)
            ),
            customer_order_summary AS (
                SELECT
                    customer_id,
                    MIN(order_date) as first_order_date_actual,
                    MAX(order_date) as last_order_date,
                    ANY_VALUE(add_time_unix) as add_time_unix,
                    SUM(daily_amount) as total_amount,
                    COUNT(DISTINCT order_date) as order_days_count,
                    MIN(check_time_unix) as first_order_time_unix
                FROM daily_orders
                GROUP BY customer_id
            )
            SELECT 
                cos.customer_id,
                cos.first_order_time_unix as first_order_time,
                (SELECT daily_amount FROM daily_orders WHERE customer_id = cos.customer_id AND order_date = cos.first_order_date_actual LIMIT 1) as first_order_amount,
                cos.total_amount,
                cos.order_days_count as order_days,
                cos.add_time_unix as add_time,
                DATE_DIFF('day', cos.first_order_date_actual, cos.last_order_date) as repurchase_days,
                0 as message_count_for_farming -- Placeholder for hunting mode
            FROM customer_order_summary cos
            WHERE cos.total_amount >= {min_amount}
            ORDER BY repurchase_days DESC, total_amount DESC
            LIMIT {top_count}
            """
        elif active_task == 'farming':
            query = f"""
            WITH customer_interactions AS (
                SELECT
                    CAST(m.Talker AS VARCHAR) as wechat_id,
                    CAST(m.UserId AS BIGINT) as sales_id_from_message,
                    COUNT(m.id) as message_count,
                    MIN(CAST(m.Time AS BIGINT)) as first_message_time,
                    MAX(CAST(m.Time AS BIGINT)) as last_message_time,
                    SUM(CASE WHEN CAST(m.IsSender AS INTEGER) = 1 THEN 1 ELSE 0 END) as sales_message_count,
                    SUM(CASE WHEN CAST(m.IsSender AS INTEGER) = 0 THEN 1 ELSE 0 END) as customer_message_count
                FROM read_csv_auto('{self.config['paths']['message_csv']}',
                    header=true,
                    all_varchar=1,
                    ignore_errors=true
                ) m
                WHERE CAST(m.UserId AS BIGINT) = {sales_id}
                    AND CAST(m.Type AS INTEGER) = 1 -- Only text messages
                    AND CAST(m.Time AS BIGINT) >= epoch(CAST('{month}-01 00:00:00' AS TIMESTAMP))
                    AND CAST(m.Time AS BIGINT) < epoch(CAST('{month}-01 00:00:00' AS TIMESTAMP) + INTERVAL 1 MONTH)
                GROUP BY CAST(m.Talker AS VARCHAR), CAST(m.UserId AS BIGINT)
                HAVING message_count >= {min_interaction_for_farming} -- Minimum messages for farming
                    AND sales_message_count >= 1 AND customer_message_count >= 1 -- Ensure actual interaction
            ),
            customer_contact_info AS (
                SELECT
                    CAST(c.UserName AS VARCHAR) as wechat_id,
                    TRY_CAST(c.UserId AS BIGINT) as sales_id_from_contact,
                    TRY_CAST(c.AddTime AS BIGINT) as add_time_unix,
                    CAST(wp.user AS BIGINT) as customer_id
                FROM read_csv_auto('{self.config['paths']['contact_csv']}',
                    header=true,
                    all_varchar=1,
                    ignore_errors=true
                ) c
                JOIN read_csv_auto('{self.config['paths']['wechat_phones_csv']}',
                    header=true,
                    all_varchar=1,
                    ignore_errors=true
                ) wp ON c.UserName = wp.UserName AND TRY_CAST(c.UserId AS BIGINT) = TRY_CAST(wp.UserId AS BIGINT)
                WHERE TRY_CAST(c.AddTime AS BIGINT) >= epoch(CAST('{month}-01 00:00:00' AS TIMESTAMP))
                    AND TRY_CAST(c.AddTime AS BIGINT) < epoch(CAST('{month}-01 00:00:00' AS TIMESTAMP) + INTERVAL 1 MONTH)
                    AND c.AddTime IS NOT NULL AND c.AddTime != '' AND c.AddTime != '0'
                    AND TRY_CAST(c.UserId AS BIGINT) = {sales_id}
            )
            SELECT
                ci.customer_id,
                ci.add_time_unix as add_time,
                inter.first_message_time as first_order_time, -- Using first message time as 'first_order_time' for consistency
                0.0 as first_order_amount, -- No order in farming
                0.0 as total_amount,       -- No order in farming
                0 as order_days,           -- No order in farming
                0 as repurchase_days,      -- No order in farming
                inter.message_count as message_count_for_farming
            FROM customer_contact_info ci
            JOIN customer_interactions inter ON ci.wechat_id = inter.wechat_id AND ci.sales_id_from_contact = inter.sales_id_from_message
            ORDER BY message_count_for_farming DESC
            LIMIT {top_count}
            """
        else:
            raise ValueError(f"Unknown active_task: {active_task}")

        # ... (rest of the function remains the same)
        
        """
        
        try:
            customers = self.conn.execute(query).fetchdf()
            
            if len(customers) > 0:
                self.logger.info(f"    查询到 {len(customers)} 个符合条件的客户")
                for idx, cust in customers.head(3).iterrows():
                    self.logger.info(
                        f"      客户{idx+1}: 总额{cust['total_amount']:.0f}元, "
                        f"首单{cust['first_order_amount']:.0f}元"
                    )
            else:
                self.logger.warning(f"    销售{sales_id}没有符合条件的客户（首单≥{min_amount}元）")
            
            return customers
            
        except Exception as e:
            self.logger.error(f"获取Top客户失败: {e}")
            import traceback
            traceback.print_exc()
            return pd.DataFrame()
    
    def _extract_customer_conversations(
        self,
        sales_id: int,
        customer: pd.Series
    ) -> Dict[str, Any]:
        """提取单个客户的对话记录"""
        customer_id = int(customer['customer_id'])
        first_order_time = int(customer['first_order_time'])
        add_time = int(customer['add_time']) # 获取 add_time
        
        wechat_id = self._get_wechat_id(sales_id, customer_id)
    
        if not wechat_id:
            self.logger.warning(f"      找不到客户{customer_id}的微信ID，跳过")
            self.excluded_logger.add(
                f"客户{customer_id}被排除",
                f"销售{sales_id}：在contact表中找不到微信ID"
            )
            return None
        
        self.logger.info(f"      客户微信ID: {wechat_id}")
        
        # 对话时间范围：从加好友时间开始，到首单当天结束
        add_dt = datetime.fromtimestamp(add_time)
        order_dt = datetime.fromtimestamp(first_order_time)
        
        start_dt = add_dt.replace(hour=0, minute=0, second=0) # 从加好友当天开始
        end_dt = order_dt.replace(hour=23, minute=59, second=59) # 到首单当天结束
        
        start_ts = int(start_dt.timestamp())
        end_ts = int(end_dt.timestamp())
        
        self.logger.info(f"      查询时间范围: {start_dt.strftime('%Y-%m-%d %H:%M')} 到 {end_dt.strftime('%Y-%m-%d %H:%M')} (从加好友到首单)")
        
        # 先查询该销售的所有对话，看看有没有这个客户
        query = f"""
        SELECT 
            CAST(Time AS BIGINT) as msg_time,
            CAST(IsSender AS INTEGER) as is_sender,
            Content as content
        FROM read_csv_auto('{self.config['paths']['message_csv']}',
            header=true,
            all_varchar=1,
            ignore_errors=true
        )
        WHERE CAST(UserId AS BIGINT) = {sales_id}
            AND Talker = '{wechat_id}'
            AND CAST(Type AS INTEGER) = 1
            AND CAST(Time AS BIGINT) >= {start_ts}
            AND CAST(Time AS BIGINT) <= {end_ts}
            AND Content IS NOT NULL
            AND Content != ''
        ORDER BY msg_time
        """
        
        try:
            messages = self.conn.execute(query).fetchdf()
            
            if len(messages) == 0:
                # 尝试扩大时间范围（前7天到当天）-- 这个逻辑在新客场景下暂时不需要，因为我们已经从 AddTime 开始了。
                # 如果从 AddTime 到首单时间都没对话，那很可能就是没有。
                self.excluded_logger.add(
                    f"客户{customer_id}(微信:{wechat_id})被排除",
                    f"销售{sales_id}：从加好友到首单时间无对话记录"
                )
                return None
            
            self.logger.info(f"      找到 {len(messages)} 条原始消息")
            
            # 检查是否有互动
            has_sales_msg = (messages['is_sender'] == 1).any()
            has_customer_msg = (messages['is_sender'] == 0).any()
            
            if not (has_sales_msg and has_customer_msg):
                self.excluded_logger.add(
                    f"客户{customer_id}被排除",
                    f"销售{sales_id}：无互动（单向消息）"
                )
                return None
            
            # 过滤异常消息
            messages = messages[
                (messages['msg_time'] > 0) &
                (messages['content'].notna()) &
                (messages['content'].astype(str).str.strip() != '')
            ]
            
            if len(messages) < self.config['analysis']['min_interaction']:
                self.excluded_logger.add(
                    f"客户{customer_id}被排除",
                    f"销售{sales_id}：消息数不足（仅{len(messages)}条）"
                )
                return None
            
            
            
            # 构造对话数据
            conversations = []
            for _, msg in messages.iterrows():
                conversations.append({
                    'time': int(msg['msg_time']),
                    'sender': 'sales' if msg['is_sender'] == 1 else "customer",
                    'content': str(msg['content']).strip()
                })
            
            # 计算转化天数 (从加好友时间到首单时间)
            # 在 farming 模式下，first_order_time 实际上是 first_message_time，不计算转化天数
            conversion_days = 0
            if active_task == 'hunting':
                conversion_days = max(0, (first_order_time - add_time) // 86400)
            
            self.logger.info(f"      ✓ 提取到 {len(messages)} 条消息，转化周期 {conversion_days} 天")
            
            customer_data = {
                'customer_id': customer_id,
                'wechat_id': wechat_id,
                'first_order_time': first_order_time,
                'add_time': add_time,
                'conversation_start': add_time,
                'conversation_end': int(messages['msg_time'].max()),
                'message_count': len(messages),
                'sales_message_count': int((messages['is_sender'] == 1).sum()),
                'customer_message_count': int((messages['is_sender'] == 0).sum()),
                'conversion_days': int(conversion_days),
                'messages': conversations
            }

            if active_task == 'hunting':
                customer_data['first_order_amount'] = float(customer['first_order_amount'])
                customer_data['total_amount'] = float(customer['total_amount'])
                customer_data['order_days'] = int(customer['order_days'])
                customer_data['repurchase_days'] = int(customer['repurchase_days'])
            elif active_task == 'farming':
                customer_data['first_order_amount'] = 0.0
                customer_data['total_amount'] = 0.0
                customer_data['order_days'] = 0
                customer_data['repurchase_days'] = 0
                customer_data['message_count_for_farming'] = int(customer['message_count_for_farming']) # Farming 模式特有
            
            return customer_data
            
        except Exception as e:
            self.logger.error(f"提取客户{customer_id}对话失败: {e}")
            import traceback
            traceback.print_exc()
            self.excluded_logger.add(
                f"客户{customer_id}被排除",
                f"销售{sales_id}：提取失败 - {str(e)}"
            )
            return None

    def close(self):
        """关闭连接"""
        self.conn.close()
