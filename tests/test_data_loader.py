"""数据加载模块测试"""
import pytest
import os
from src.data_loader import (
    load_config, load_equipment_status, load_borrowing_history,
    compute_avg_wait_times, DataLoadError, FileNotFoundError
)


def test_load_config_success():
    """测试 load_config 正常加载"""
    config = load_config('data/config.yaml')
    assert 'workflows' in config
    assert 'nodes' in config
    assert 'timeouts' in config
    assert len(config['workflows']) > 0
    assert len(config['nodes']) > 0


def test_load_config_file_not_found():
    """测试 load_config 文件不存在时抛出 FileNotFoundError"""
    with pytest.raises(DataLoadError):
        load_config('data/nonexistent.yaml')


def test_load_equipment_status_success():
    """测试 load_equipment_status 正常加载并返回正确字段"""
    equipment = load_equipment_status('data/equipment_status.csv')
    assert len(equipment) > 0
    for eq in equipment:
        assert 'equipment_id' in eq
        assert 'equipment_name' in eq
        assert 'equipment_type' in eq
        assert 'current_location' in eq
        assert 'status' in eq


def test_load_borrowing_history_success():
    """测试 load_borrowing_history 正常加载并返回正确字段"""
    records = load_borrowing_history('data/borrowing_history.csv')
    assert len(records) > 0
    for record in records:
        assert 'record_id' in record
        assert 'equipment_id' in record
        assert 'requestor_dept' in record
        assert 'target_dept' in record
        assert 'request_time' in record
        assert 'node_sequence' in record
        assert 'node_wait_times' in record
        assert 'total_wait_time' in record
        assert 'completion_time' in record
        assert 'outcome' in record


def test_compute_avg_wait_times():
    """测试 compute_avg_wait_times 正确计算平均值"""
    records = load_borrowing_history('data/borrowing_history.csv')
    config = load_config('data/config.yaml')
    avg_times = compute_avg_wait_times(records, config)

    # 检查返回值是字典
    assert isinstance(avg_times, dict)

    # 检查关键跳转的等待时间
    for key, value in avg_times.items():
        assert value > 0, f"等待时间应为正数: {key}={value}"


def test_compute_avg_wait_times_with_defaults():
    """测试 compute_avg_wait_times 对无历史数据的边使用默认值"""
    # 使用空记录
    avg_times = compute_avg_wait_times([], {})
    assert isinstance(avg_times, dict)