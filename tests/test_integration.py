"""集成测试：完整借用流程"""
import pytest
import sys
import os

project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, project_root)

from src.data_loader import load_config, load_equipment_status, load_borrowing_history, compute_avg_wait_times
from src.graph_model import GraphModel
from src.path_solver import BorrowingPathSolver
from src.cli_output import BorrowingPlanRenderer


@pytest.fixture
def loaded_system():
    """加载完整的借用系统"""
    from src.data_loader import DataLoadError

    config = load_config('data/config.yaml')
    equipment_status = load_equipment_status('data/equipment_status.csv')

    # 尝试加载历史记录，若格式有问题则使用默认等待时间
    try:
        history_records = load_borrowing_history('data/borrowing_history.csv')
        avg_wait_times = compute_avg_wait_times(history_records, config)
    except DataLoadError as e:
        # 使用配置默认等待时间
        avg_wait_times = config.get('default_wait_times', {})

    graph_model = GraphModel(config, avg_wait_times)
    solver = BorrowingPathSolver(graph_model)
    renderer = BorrowingPlanRenderer(solver, equipment_status)
    return {
        'config': config,
        'equipment_status': equipment_status,
        'solver': solver,
        'renderer': renderer
    }


def test_borrow_available_equipment(loaded_system):
    """测试：借用一台 available 的 ECMO，从 ICU 到手术室，urgency=urgent"""
    renderer = loaded_system['renderer']
    success = renderer.render_plan('E001', 'ICU', 'OR', 'urgent')
    assert success is True


def test_borrow_on_loan_equipment(loaded_system):
    """测试：借用一台 on_loan 的设备，验证返回设备不可用提示"""
    renderer = loaded_system['renderer']
    # E002 是 on_loan 状态的设备
    success = renderer.render_plan('E002', '手术室', 'ICU', 'urgent')
    assert success is False


def test_borrow_maintenance_equipment(loaded_system):
    """测试：借用一台 maintenance 的设备，验证返回维护状态提示"""
    renderer = loaded_system['renderer']
    # E006 是 maintenance 状态的设备
    success = renderer.render_plan('E006', '急诊科', 'ICU', 'urgent')
    assert success is False


def test_list_equipment(loaded_system):
    """测试：--list-equipment 参数正常输出"""
    renderer = loaded_system['renderer']
    # 不应抛出异常
    renderer.render_equipment_list()


def test_list_equipment_with_filter(loaded_system):
    """测试：--list-equipment 带科室过滤"""
    renderer = loaded_system['renderer']
    # 不应抛出异常
    renderer.render_equipment_list('ICU')


def test_all_paths(loaded_system):
    """测试：--all-paths 参数正常输出所有路径"""
    renderer = loaded_system['renderer']
    success = renderer.render_all_paths('E001', 'ICU', 'OR')
    assert success is True


def test_export_csv(loaded_system):
    """测试：CSV导出功能"""
    renderer = loaded_system['renderer']
    solver = loaded_system['solver']

    # 获取路径结果
    result = solver.find_optimal_path('ICU', 'OR', urgency='normal')

    # 导出 CSV
    output_path = renderer.export_csv(
        None, 'E001', 'ICU', 'OR', 'normal', result
    )

    # 验证文件存在
    assert os.path.exists(output_path)


if __name__ == '__main__':
    pytest.main([__file__, '-v'])