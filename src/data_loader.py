"""数据加载模块 - 从 YAML 配置文件和 CSV 文件读取数据"""

import os
import csv
from typing import List, Dict, Any, Optional
import yaml


class DataLoadError(Exception):
    """数据加载错误基类"""
    pass


class FileNotFoundError(DataLoadError):
    """文件不存在错误"""
    pass


class FileFormatError(DataLoadError):
    """文件格式错误"""
    pass


def load_config(yaml_path: str) -> Dict[str, Any]:
    """
    加载 YAML 配置文件

    Args:
        yaml_path: YAML 文件路径

    Returns:
        包含 workflows、nodes、timeouts 的配置字典

    Raises:
        FileNotFoundError: 文件不存在
        FileFormatError: YAML 格式错误
    """
    if not os.path.exists(yaml_path):
        raise FileNotFoundError(f"配置文件不存在: {yaml_path}")

    try:
        with open(yaml_path, 'r', encoding='utf-8') as f:
            config = yaml.safe_load(f)
    except yaml.YAMLError as e:
        raise FileFormatError(f"YAML 格式错误: {e}")

    # 验证必要字段
    required_fields = ['workflows', 'nodes', 'timeouts']
    for field in required_fields:
        if field not in config:
            raise FileFormatError(f"配置文件缺少必要字段: {field}")

    return config


def load_equipment_status(csv_path: str) -> List[Dict[str, Any]]:
    """
    加载设备状态 CSV 文件

    Args:
        csv_path: CSV 文件路径

    Returns:
        设备列表，每条记录包含:
        - equipment_id: 设备ID
        - equipment_name: 设备名称
        - equipment_type: 类型（ECMO/CRRT/呼吸机/其他）
        - current_location: 当前科室
        - status: 状态（available/on_loan/maintenance）
        - last_return_time: 最近归还时间

    Raises:
        FileNotFoundError: 文件不存在
        FileFormatError: CSV 格式错误
    """
    if not os.path.exists(csv_path):
        raise FileNotFoundError(f"设备状态文件不存在: {csv_path}")

    try:
        with open(csv_path, 'r', encoding='utf-8') as f:
            reader = csv.DictReader(f)
            rows = list(reader)
    except csv.Error as e:
        raise FileFormatError(f"CSV 格式错误: {e}")

    # 验证必要字段
    required_fields = ['equipment_id', 'equipment_name', 'equipment_type',
                       'current_location', 'status', 'last_return_time']
    if not rows:
        raise FileFormatError("设备状态文件为空")

    first_row = rows[0]
    for field in required_fields:
        if field not in first_row:
            raise FileFormatError(f"设备状态文件缺少必要字段: {field}")

    # 验证 status 值
    valid_statuses = {'available', 'on_loan', 'maintenance'}
    for row in rows:
        if row['status'] not in valid_statuses:
            raise FileFormatError(f"设备状态无效: {row['equipment_id']} - {row['status']}")

    return rows


def load_borrowing_history(csv_path: str) -> List[Dict[str, Any]]:
    """
    加载历史借用记录 CSV 文件

    Args:
        csv_path: CSV 文件路径

    Returns:
        历史借用记录列表，每条包含:
        - record_id: 记录ID
        - equipment_id: 设备ID
        - requestor_dept: 申请科室
        - target_dept: 目标科室
        - request_time: 申请时间
        - node_sequence: 节点序列（逗号分隔）
        - node_wait_times: 各节点等待时间（逗号分隔）
        - total_wait_time: 总等待时间
        - completion_time: 完成时间
        - outcome: 结果（success/rejected/timeout）

    Raises:
        FileNotFoundError: 文件不存在
        FileFormatError: CSV 格式错误
    """
    if not os.path.exists(csv_path):
        raise FileNotFoundError(f"历史记录文件不存在: {csv_path}")

    try:
        with open(csv_path, 'r', encoding='utf-8') as f:
            reader = csv.DictReader(f)
            rows = list(reader)
    except csv.Error as e:
        raise FileFormatError(f"CSV 格式错误: {e}")

    # 验证必要字段
    required_fields = ['record_id', 'equipment_id', 'requestor_dept', 'target_dept',
                       'request_time', 'node_sequence', 'node_wait_times',
                       'total_wait_time', 'completion_time', 'outcome']
    if not rows:
        raise FileFormatError("历史记录文件为空")

    first_row = rows[0]
    for field in required_fields:
        if field not in first_row:
            raise FileFormatError(f"历史记录文件缺少必要字段: {field}")

    # 验证 outcome 值
    valid_outcomes = {'success', 'rejected', 'timeout'}
    for row in rows:
        if row['outcome'] not in valid_outcomes:
            raise FileFormatError(f"借用结果无效: {row['record_id']} - {row['outcome']}")

    return rows


def compute_avg_wait_times(history_records: List[Dict[str, Any]],
                           config: Dict[str, Any]) -> Dict[str, float]:
    """
    基于历史记录计算各节点（科室间跳转）的历史平均等待时间

    Args:
        history_records: 历史借用记录列表
        config: 配置文件字典

    Returns:
        dict，key 为 'from_node->to_node'，value 为平均等待小时数
        若某跳转边无历史数据，使用 config.yaml 中的默认值
    """
    # 聚合各边的等待时间
    edge_times: Dict[str, List[float]] = {}

    for record in history_records:
        node_sequence = record['node_sequence']
        node_wait_times = record['node_wait_times']

        nodes = node_sequence.split('->')
        wait_times = [float(t) for t in node_wait_times.split(',')]

        # 确保节点数和等待时间数匹配
        if len(nodes) != len(wait_times) + 1:
            # 节点数 = 等待时间数 + 1（起点不算等待）
            continue

        # 统计每条边的等待时间
        for i in range(len(wait_times)):
            edge_key = f"{nodes[i]}->{nodes[i+1]}"
            if edge_key not in edge_times:
                edge_times[edge_key] = []
            edge_times[edge_key].append(wait_times[i])

    # 计算平均值
    avg_times = {}
    for edge_key, times in edge_times.items():
        avg_times[edge_key] = sum(times) / len(times)

    # 从配置中获取默认值，填充缺失的边
    default_wait = config.get('default_wait_times', {})
    for edge_key, default_value in default_wait.items():
        if edge_key not in avg_times:
            avg_times[edge_key] = default_value

    return avg_times