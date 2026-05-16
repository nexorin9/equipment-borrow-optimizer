"""Dijkstra 路径求解器 - 求最优借用路径"""

import heapq
from typing import List, Dict, Tuple, Optional, Any
from .graph_model import GraphModel, NodeNotFoundError


class NoPathFoundError(Exception):
    """无可达路径错误"""
    pass


class SameNodeError(Exception):
    """起点终点相同错误"""
    pass


class BorrowingPathSolver:
    """
    借用路径求解器

    基于 Dijkstra 算法求最优借用路径
    """

    def __init__(self, graph_model: GraphModel):
        """
        初始化求解器

        Args:
            graph_model: 图模型实例
        """
        self.graph = graph_model

    def find_optimal_path(self, start_node: str, end_node: str,
                          urgency: str = 'normal',
                          equipment_status: Optional[Dict[str, str]] = None) -> Dict[str, Any]:
        """
        求最优借用路径

        Args:
            start_node: 起点节点ID（申请科室）
            end_node: 终点节点ID（目标科室）
            urgency: 急迫程度（critical/urgent/normal/low）
            equipment_status: 设备状态信息（可选）

        Returns:
            dict包含:
            - path: 路径节点列表
            - wait_times: 每段等待时间列表
            - total_wait_hours: 总等待时间
            - total_steps: 总跳数

        Raises:
            SameNodeError: 起点=终点
            NoPathFoundError: 无可达路径
        """
        if start_node == end_node:
            raise SameNodeError("起点和终点不能相同")

        # 检查节点是否存在
        if start_node not in self.graph.get_all_nodes():
            raise NodeNotFoundError(f"起点节点不存在: {start_node}")
        if end_node not in self.graph.get_all_nodes():
            raise NodeNotFoundError(f"终点节点不存在: {end_node}")

        # 根据 urgency 选择算法
        if urgency == 'critical':
            # 极急：只考虑跳数，不考虑等待时间
            path, wait_times = self._dijkstra_min_hops(start_node, end_node)
        elif urgency == 'urgent':
            # 紧急：跳数优先，少量等待时间可接受
            path, wait_times = self._dijkstra_balanced(start_node, end_node)
        elif urgency == 'low':
            # 非紧急：可接受更长等待，选择熟悉路径
            path, wait_times = self._dijkstra_weighted(start_node, end_node)
        else:
            # normal：综合考虑跳数和等待时间
            path, wait_times = self._dijkstra_weighted(start_node, end_node)

        if not path:
            raise NoPathFoundError(f"从 {start_node} 到 {end_node} 找不到可行路径")

        total_wait = sum(wait_times)

        return {
            'path': path,
            'wait_times': wait_times,
            'total_wait_hours': total_wait,
            'total_steps': len(path) - 1
        }

    def _dijkstra_min_hops(self, start: str, end: str) -> Tuple[List[str], List[float]]:
        """只考虑跳数的 Dijkstra（边权重=1）"""
        # 边权重设为1，只求最少跳数
        # 使用很大的 hop_weight (1000.0) 确保跳数是主要优化目标
        # 边权重最大约100，hop_weight=1000确保跳数多的路径总成本更高
        return self._dijkstra(start, end, hop_weight=1000.0)

    def _dijkstra_balanced(self, start: str, end: str) -> Tuple[List[str], List[float]]:
        """跳数优先，允许少量等待时间惩罚"""
        # 对于短路径给予更大权重惩罚
        return self._dijkstra(start, end, hop_penalty=2.0)

    def _dijkstra_weighted(self, start: str, end: str) -> Tuple[List[str], List[float]]:
        """综合考虑跳数和等待时间"""
        return self._dijkstra(start, end, hop_penalty=1.0)

    def _dijkstra(self, start: str, end: str,
                  hop_weight: float = 0.0,
                  hop_penalty: float = 0.0) -> Tuple[List[str], List[float]]:
        """
        Dijkstra 算法核心

        Args:
            start: 起点
            end: 终点
            hop_weight: 跳数权重（>0 时累加到边权重上）
            hop_penalty: 跳数惩罚因子

        Returns:
            (路径节点列表, 每段等待时间列表)
        """
        # 距离：[总权重, 跳数, path, wait_times]
        distances: Dict[str, Tuple[float, int, List[str], List[float]]] = {}

        # 优先队列：[总权重, 跳数, 当前节点, path, wait_times]
        pq: List[Tuple[float, int, str, List[str], List[float]]] = []
        heapq.heappush(pq, (0.0, 0, start, [start], []))

        while pq:
            dist, hops, current, path, wait_times = heapq.heappop(pq)

            if current in distances:
                continue

            distances[current] = (dist, hops, path, wait_times)

            if current == end:
                break

            for neighbor, edge_weight in self.graph.get_neighbors(current):
                if neighbor in distances:
                    continue

                # 新的总权重 = 距离 + 边权重 + 跳数惩罚
                new_dist = dist + edge_weight + (hop_penalty if hop_penalty > 0 else hop_weight)
                new_hops = hops + 1

                new_path = path + [neighbor]
                new_wait = wait_times + [edge_weight]

                heapq.heappush(pq, (new_dist, new_hops, neighbor, new_path, new_wait))

        if end not in distances:
            return [], []

        return distances[end][2], distances[end][3]

    def find_all_paths(self, start_node: str, end_node: str,
                       max_depth: int = 10) -> List[Dict[str, Any]]:
        """
        求所有可行路径

        Args:
            start_node: 起点节点ID
            end_node: 终点节点ID
            max_depth: 最大深度限制

        Returns:
            所有可行路径列表，每条包含:
            - path: 路径节点列表
            - wait_times: 每段等待时间
            - total_wait_hours: 总等待时间
            - total_steps: 总跳数
            - is_min_hops: 是否为最少跳数路径
        """
        if start_node == end_node:
            raise SameNodeError("起点和终点不能相同")

        all_paths = []
        min_hops = float('inf')

        # BFS 找所有路径
        stack: List[Tuple[str, List[str], List[float], int]] = [
            (start_node, [start_node], [], 0)
        ]

        while stack:
            current, path, wait_times, depth = stack.pop()

            if depth >= max_depth:
                continue

            if current == end_node:
                total_wait = sum(wait_times)
                all_paths.append({
                    'path': path,
                    'wait_times': wait_times,
                    'total_wait_hours': total_wait,
                    'total_steps': len(path) - 1,
                    'is_min_hops': False
                })
                min_hops = min(min_hops, len(path) - 1)
                continue

            for neighbor, edge_weight in self.graph.get_neighbors(current):
                if neighbor not in path:  # 避免回环
                    new_path = path + [neighbor]
                    new_wait = wait_times + [edge_weight]
                    stack.append((neighbor, new_path, new_wait, depth + 1))

        # 标记最少跳数路径
        for path_info in all_paths:
            path_info['is_min_hops'] = (path_info['total_steps'] == min_hops)

        # 按总等待时间排序
        all_paths.sort(key=lambda x: (x['total_wait_hours'], x['total_steps']))

        return all_paths