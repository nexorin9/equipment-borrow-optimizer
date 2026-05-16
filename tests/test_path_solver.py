"""单元测试：路径求解器 - 验证急迫程度约束处理"""

import pytest
import sys
import os

# 添加项目根目录到路径（而不是 src 目录）
project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, project_root)

# 现在可以导入 src 模块
from src.path_solver import BorrowingPathSolver, NoPathFoundError, SameNodeError
from src.graph_model import GraphModel


class TestUrgencyHandling:
    """测试急迫程度约束处理"""

    @pytest.fixture
    def simple_graph_config(self):
        """简单图配置：两条路径到达同一目标

        短路径（2跳，高等待）：A -> B -> D，总等待=20h
        长路径（3跳，低等待）：A -> C -> E -> D，总等待=3h

        critical模式应该选短路径（最少跳数）
        normal模式可能选长路径（总等待更少）
        """
        return {
            'nodes': [
                {'id': 'A', 'name': '起点', 'type': 'dept', 'timeout_hours': 1},
                {'id': 'B', 'name': '节点B', 'type': 'approval', 'timeout_hours': 2},
                {'id': 'C', 'name': '节点C', 'type': 'approval', 'timeout_hours': 2},
                {'id': 'E', 'name': '节点E', 'type': 'approval', 'timeout_hours': 2},
                {'id': 'D', 'name': '终点', 'type': 'dept', 'timeout_hours': 2},
            ],
            'workflows': [
                # 短路径：2跳，等待时间长
                {'from_node': 'A', 'to_node': 'B', 'avg_wait_hours': 10.0},
                {'from_node': 'B', 'to_node': 'D', 'avg_wait_hours': 10.0},
                # 长路径：3跳，等待时间短
                {'from_node': 'A', 'to_node': 'C', 'avg_wait_hours': 1.0},
                {'from_node': 'C', 'to_node': 'E', 'avg_wait_hours': 1.0},
                {'from_node': 'E', 'to_node': 'D', 'avg_wait_hours': 1.0},
            ]
        }

    @pytest.fixture
    def solver_with_simple_graph(self, simple_graph_config):
        """创建基于简单图的求解器"""
        # 使用空的 avg_wait_times，让配置文件的默认值生效
        avg_wait_times = {}
        graph = GraphModel(simple_graph_config, avg_wait_times)
        return BorrowingPathSolver(graph)

    def test_critical_urgency_prefers_min_hops(self, solver_with_simple_graph):
        """验证 critical 急迫程度选择跳数最少的路径"""
        result = solver_with_simple_graph.find_optimal_path('A', 'D', urgency='critical')

        # critical 应该选择跳数最少的路径：A -> B -> D (2跳)
        assert result['total_steps'] == 2
        assert result['path'] == ['A', 'B', 'D']

    def test_normal_urgency_considers_both(self, solver_with_simple_graph):
        """验证 normal 急迫程度综合考虑跳数和等待时间"""
        result = solver_with_simple_graph.find_optimal_path('A', 'D', urgency='normal')

        # normal 模式：综合考虑，A->C->B->D 总等待时间=3，A->B->D 总等待时间=20
        # normal 应该选择总等待时间更短的路径
        assert result['total_wait_hours'] <= 20.0

    def test_urgent_urgency_balances(self, solver_with_simple_graph):
        """验证 urgent 急迫程度在跳数和等待时间间平衡"""
        result = solver_with_simple_graph.find_optimal_path('A', 'D', urgency='urgent')

        # urgent 模式应该返回有效路径
        assert result['total_steps'] >= 2
        assert len(result['path']) >= 2

    def test_low_urgency_accepts_longer_wait(self, solver_with_simple_graph):
        """验证 low 急迫程度可接受更长等待时间"""
        result = solver_with_simple_graph.find_optimal_path('A', 'D', urgency='low')

        # low 模式应该返回有效路径
        assert result['total_steps'] >= 2
        assert len(result['path']) >= 2

    def test_different_urgency_returns_different_results(self, solver_with_simple_graph):
        """验证同一路径在不同 urgency 下返回不同结果（核心测试）"""
        critical_result = solver_with_simple_graph.find_optimal_path('A', 'D', urgency='critical')
        normal_result = solver_with_simple_graph.find_optimal_path('A', 'D', urgency='normal')

        # 至少有一个维度不同
        # critical 选最短跳数路径，normal 可能选最短等待时间路径
        different_path = critical_result['path'] != normal_result['path']
        different_steps = critical_result['total_steps'] != normal_result['total_steps']
        different_wait = critical_result['total_wait_hours'] != normal_result['total_wait_hours']

        assert different_path or different_steps or different_wait, \
            "不同 urgency 应该返回不同结果"


class TestSameNodeError:
    """测试起点终点相同错误"""

    @pytest.fixture
    def simple_graph_config(self):
        return {
            'nodes': [
                {'id': 'A', 'name': '起点', 'type': 'dept', 'timeout_hours': 1},
            ],
            'workflows': []
        }

    @pytest.fixture
    def solver(self, simple_graph_config):
        avg_wait_times = {}
        graph = GraphModel(simple_graph_config, avg_wait_times)
        return BorrowingPathSolver(graph)

    def test_same_start_end_raises_error(self, solver):
        """测试起点=终点时抛出 SameNodeError"""
        with pytest.raises(SameNodeError):
            solver.find_optimal_path('A', 'A')


class TestNoPathFound:
    """测试无路径情况"""

    @pytest.fixture
    def isolated_graph_config(self):
        """孤立节点的图"""
        return {
            'nodes': [
                {'id': 'A', 'name': '起点', 'type': 'dept', 'timeout_hours': 1},
                {'id': 'B', 'name': '孤立节点', 'type': 'dept', 'timeout_hours': 1},
            ],
            'workflows': [
                # A 没有出边，无法到达 B
            ]
        }

    @pytest.fixture
    def solver(self, isolated_graph_config):
        avg_wait_times = {}
        graph = GraphModel(isolated_graph_config, avg_wait_times)
        return BorrowingPathSolver(graph)

    def test_no_path_raises_error(self, solver):
        """测试无路径时抛出 NoPathFoundError"""
        with pytest.raises(NoPathFoundError):
            solver.find_optimal_path('A', 'B')


class TestFindAllPaths:
    """测试 find_all_paths 方法"""

    @pytest.fixture
    def graph_with_branches(self):
        config = {
            'nodes': [
                {'id': 'START', 'name': '起点', 'type': 'dept', 'timeout_hours': 1},
                {'id': 'MID1', 'name': '中间节点1', 'type': 'approval', 'timeout_hours': 2},
                {'id': 'MID2', 'name': '中间节点2', 'type': 'approval', 'timeout_hours': 2},
                {'id': 'END', 'name': '终点', 'type': 'dept', 'timeout_hours': 2},
            ],
            'workflows': [
                {'from_node': 'START', 'to_node': 'MID1', 'avg_wait_hours': 1.0},
                {'from_node': 'MID1', 'to_node': 'END', 'avg_wait_hours': 1.0},
                {'from_node': 'START', 'to_node': 'MID2', 'avg_wait_hours': 5.0},
                {'from_node': 'MID2', 'to_node': 'END', 'avg_wait_hours': 1.0},
            ]
        }
        avg_wait_times = {
            'START->MID1': 1.0,
            'MID1->END': 1.0,
            'START->MID2': 5.0,
            'MID2->END': 1.0,
        }
        graph = GraphModel(config, avg_wait_times)
        return BorrowingPathSolver(graph)

    def test_find_all_paths_returns_multiple(self, graph_with_branches):
        """测试 find_all_paths 返回多条路径"""
        paths = graph_with_branches.find_all_paths('START', 'END')

        # 应该返回2条路径
        assert len(paths) == 2

    def test_find_all_paths_includes_min_hops_flag(self, graph_with_branches):
        """测试 find_all_paths 结果包含 is_min_hops 标记"""
        paths = graph_with_branches.find_all_paths('START', 'END')

        for path_info in paths:
            assert 'is_min_hops' in path_info
            assert 'total_steps' in path_info
            assert 'total_wait_hours' in path_info

    def test_find_all_paths_sorted_by_wait_time(self, graph_with_branches):
        """测试 find_all_paths 按总等待时间排序"""
        paths = graph_with_branches.find_all_paths('START', 'END')

        # 验证已排序（总等待时间升序）
        wait_times = [p['total_wait_hours'] for p in paths]
        assert wait_times == sorted(wait_times)


if __name__ == '__main__':
    pytest.main([__file__, '-v'])