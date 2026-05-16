"""图建模模块 - 将借用流程建模为加权有向图"""

from typing import Dict, List, Optional, Tuple, Any


class GraphModelError(Exception):
    """图模型错误基类"""
    pass


class CycleDetectedError(GraphModelError):
    """环路检测错误"""
    pass


class NodeNotFoundError(GraphModelError):
    """节点不存在错误"""
    pass


class GraphModel:
    """
    借用流程加权有向图模型

    节点：科室节点和审批节点
    边：会签步骤，权重：历史平均等待时间
    """

    def __init__(self, config: Dict[str, Any], avg_wait_times: Dict[str, float]):
        """
        初始化图模型

        Args:
            config: 配置文件字典（包含 workflows 和 nodes）
            avg_wait_times: 各边平均等待时间 dict，key='from_node->to_node'
        """
        self.config = config
        self.avg_wait_times = avg_wait_times

        # 节点信息：node_id -> {name, type, timeout_hours}
        self.nodes: Dict[str, Dict[str, Any]] = {}

        # 邻接表：node_id -> [(neighbor_node_id, edge_weight), ...]
        self.adjacency: Dict[str, List[Tuple[str, float]]] = {}

        # 构建图
        self._build_graph()

    def _build_graph(self) -> None:
        """从配置构建图结构"""
        # 构建节点信息
        for node in self.config.get('nodes', []):
            node_id = node['id']
            self.nodes[node_id] = {
                'name': node.get('name', node_id),
                'type': node.get('type', 'dept'),
                'timeout_hours': node.get('timeout_hours', 24)
            }

        # 构建邻接表
        for workflow in self.config.get('workflows', []):
            from_node = workflow['from_node']
            to_node = workflow['to_node']

            # 跳过不存在的节点
            if from_node not in self.nodes or to_node not in self.nodes:
                continue

            # 获取边权重
            edge_key = f"{from_node}->{to_node}"
            weight = self.avg_wait_times.get(edge_key, workflow.get('avg_wait_hours', 1.0))

            # 添加边到邻接表
            if from_node not in self.adjacency:
                self.adjacency[from_node] = []
            self.adjacency[from_node].append((to_node, weight))

        # 验证 DAG（非递归检测）
        self._validate_dag()

    def _validate_dag(self) -> None:
        """验证图是有向无环图 (DAG)"""
        # 使用 Kahn 算法检测环路
        in_degree: Dict[str, int] = {node: 0 for node in self.nodes}
        for node in self.nodes:
            if node in self.adjacency:
                for neighbor, _ in self.adjacency[node]:
                    if neighbor in in_degree:
                        in_degree[neighbor] += 1

        # 从入度为0的节点开始
        queue = [node for node, degree in in_degree.items() if degree == 0]
        visited_count = 0

        while queue:
            node = queue.pop(0)
            visited_count += 1
            if node in self.adjacency:
                for neighbor, _ in self.adjacency[node]:
                    if neighbor in in_degree:
                        in_degree[neighbor] -= 1
                        if in_degree[neighbor] == 0:
                            queue.append(neighbor)

        if visited_count != len(self.nodes):
            raise CycleDetectedError("图中检测到环路，借用流程应为 DAG")

    def get_neighbors(self, node: str) -> List[Tuple[str, float]]:
        """
        获取某节点的所有后续节点及对应边权重

        Args:
            node: 节点ID

        Returns:
            List of (neighbor_node_id, edge_weight)
        """
        if node not in self.adjacency:
            return []
        return self.adjacency[node]

    def get_node_info(self, node_id: str) -> Optional[Dict[str, Any]]:
        """
        获取节点信息

        Args:
            node_id: 节点ID

        Returns:
            节点信息字典，包含 name、type、timeout_hours
            若节点不存在返回 None
        """
        return self.nodes.get(node_id)

    def get_all_nodes(self) -> List[str]:
        """获取所有节点ID列表"""
        return list(self.nodes.keys())

    def get_edges(self) -> List[Tuple[str, str, float]]:
        """
        获取所有边

        Returns:
            List of (from_node, to_node, weight)
        """
        edges = []
        for from_node, neighbors in self.adjacency.items():
            for to_node, weight in neighbors:
                edges.append((from_node, to_node, weight))
        return edges

    def debug_print(self) -> str:
        """
        打印图结构用于调试

        Returns:
            图结构的字符串表示
        """
        lines = ["=== 图结构 ==="]
        lines.append(f"节点数: {len(self.nodes)}")
        lines.append("节点详情:")
        for node_id, info in self.nodes.items():
            lines.append(f"  {node_id}: {info['name']} (type={info['type']}, timeout={info['timeout_hours']}h)")

        lines.append("\n边详情:")
        for from_node, neighbors in self.adjacency.items():
            for to_node, weight in neighbors:
                lines.append(f"  {from_node} -> {to_node} (weight={weight}h)")

        return "\n".join(lines)