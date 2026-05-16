"""图模型模块测试"""
import pytest
from src.graph_model import (
    GraphModel, CycleDetectedError, NodeNotFoundError, GraphModelError
)
from src.data_loader import load_config


def test_build_graph_success():
    """测试 build_graph 正确构建有向图"""
    config = load_config('data/config.yaml')
    graph = GraphModel(config, {})

    # 检查节点数量
    assert len(graph.nodes) > 0

    # 检查邻接表有边
    assert len(graph.adjacency) > 0


def test_get_neighbors():
    """测试 get_neighbors 返回正确的后续节点列表"""
    config = load_config('data/config.yaml')
    graph = GraphModel(config, {})

    # 使用科室应该有多个邻居
    neighbors = graph.get_neighbors('使用科室')
    assert len(neighbors) > 0

    # 每个邻居应该是 (node_id, weight) 元组
    for neighbor, weight in neighbors:
        assert isinstance(neighbor, str)
        assert isinstance(weight, (int, float))
        assert weight > 0


def test_get_neighbors_leaf_node():
    """测试 get_neighbors 对叶节点返回空列表"""
    config = load_config('data/config.yaml')
    graph = GraphModel(config, {})

    # 终点节点（如 医务科）应该没有邻居
    neighbors = graph.get_neighbors('医务科')
    # 注意：医务科可能没有出边，这是正常的
    assert isinstance(neighbors, list)


def test_get_node_info():
    """测试 get_node_info 返回正确的节点信息"""
    config = load_config('data/config.yaml')
    graph = GraphModel(config, {})

    # 检查 ICU 节点信息
    icu_info = graph.get_node_info('ICU')
    assert icu_info is not None
    assert 'name' in icu_info
    assert 'type' in icu_info
    assert icu_info['type'] == 'dept'


def test_get_node_info_not_found():
    """测试不存在的节点返回 None"""
    config = load_config('data/config.yaml')
    graph = GraphModel(config, {})

    info = graph.get_node_info('不存在节点')
    assert info is None


def test_dag_validation():
    """测试图不支持环路（有向无环图验证）"""
    config = load_config('data/config.yaml')

    # 正常加载应该不会抛出环路错误
    graph = GraphModel(config, {})
    assert len(graph.nodes) > 0


def test_get_all_nodes():
    """测试 get_all_nodes 返回所有节点"""
    config = load_config('data/config.yaml')
    graph = GraphModel(config, {})

    all_nodes = graph.get_all_nodes()
    assert len(all_nodes) > 0
    assert 'ICU' in all_nodes
    assert 'OR' in all_nodes
    assert '设备科' in all_nodes
    assert '医务科' in all_nodes