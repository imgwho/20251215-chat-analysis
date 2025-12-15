#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
工具函数模块
"""

import os
import json
import yaml
import logging
from datetime import datetime
from typing import Dict, Any

def load_config(config_path: str = "config.yaml") -> Dict[str, Any]:
    """加载配置文件"""
    with open(config_path, 'r', encoding='utf-8') as f:
        config = yaml.safe_load(f)
    return config

def setup_logging(config: Dict[str, Any]) -> logging.Logger:
    """设置日志"""
    log_config = config['logging']
    
    # 创建logger
    logger = logging.getLogger('SalesAnalysis')
    logger.setLevel(getattr(logging, log_config['level']))
    
    # 控制台handler
    console_handler = logging.StreamHandler()
    console_handler.setLevel(logging.INFO)
    console_formatter = logging.Formatter(
        '%(asctime)s [%(levelname)s] %(message)s',
        datefmt='%H:%M:%S'
    )
    console_handler.setFormatter(console_formatter)
    logger.addHandler(console_handler)
    
    # 文件handler
    if log_config['save_log']:
        output_dir = config['paths']['output_dir']
        os.makedirs(output_dir, exist_ok=True)
        
        file_handler = logging.FileHandler(
            os.path.join(output_dir, log_config['log_file']),
            encoding='utf-8'
        )
        file_handler.setLevel(logging.DEBUG)
        file_formatter = logging.Formatter(
            '%(asctime)s [%(levelname)s] %(message)s',
            datefmt='%Y-%m-%d %H:%M:%S'
        )
        file_handler.setFormatter(file_formatter)
        logger.addHandler(file_handler)
    
    return logger

def save_json(data: Any, filepath: str, logger: logging.Logger = None):
    """保存JSON文件"""
    with open(filepath, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    if logger:
        logger.info(f"✓ 已保存: {filepath}")

def load_json(filepath: str) -> Any:
    """加载JSON文件"""
    with open(filepath, 'r', encoding='utf-8') as f:
        return json.load(f)

def format_timestamp(ts: int) -> str:
    """格式化时间戳"""
    if ts == 0:
        return ""
    return datetime.fromtimestamp(ts).strftime('%Y-%m-%d %H:%M:%S')

def calculate_duration(start_ts: int, end_ts: int) -> str:
    """计算时长"""
    if start_ts == 0 or end_ts == 0:
        return "0小时"
    
    hours = (end_ts - start_ts) / 3600
    if hours < 1:
        minutes = int((end_ts - start_ts) / 60)
        return f"{minutes}分钟"
    elif hours < 24:
        return f"{hours:.1f}小时"
    else:
        days = int(hours / 24)
        remaining_hours = hours % 24
        return f"{days}天{remaining_hours:.0f}小时"

class ExcludedRecordLogger:
    """排除记录日志器"""
    
    def __init__(self, filepath: str):
        self.filepath = filepath
        self.records = []
        
    def add(self, reason: str, detail: str = ""):
        """添加排除记录"""
        timestamp = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        record = f"[{timestamp}] {reason}"
        if detail:
            record += f" - {detail}"
        self.records.append(record)
        
    def save(self):
        """保存日志文件"""
        with open(self.filepath, 'w', encoding='utf-8') as f:
            f.write("="*60 + "\n")
            f.write("排除记录日志\n")
            f.write("="*60 + "\n\n")
            for record in self.records:
                f.write(record + "\n")
            f.write("\n" + "="*60 + "\n")
            f.write(f"总计排除：{len(self.records)} 条记录\n")
            f.write("="*60 + "\n")
