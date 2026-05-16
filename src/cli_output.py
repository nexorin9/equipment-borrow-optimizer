"""CLI 输出模块 - 用 Rich 库渲染 ASCII 甘特图和调度流"""

import sys
import argparse
from datetime import datetime, timedelta
from typing import List, Dict, Any, Optional, Tuple

from rich.console import Console
from rich.table import Table
from rich.tree import Tree
from rich.panel import Panel
from rich.text import Text

from .path_solver import BorrowingPathSolver, NoPathFoundError, SameNodeError, NodeNotFoundError
from .graph_model import GraphModel


class EquipmentNotAvailableError(Exception):
    """设备不可用错误"""
    pass


class BorrowingPlanRenderer:
    """
    借用计划渲染器

    用 Rich 库渲染 ASCII 甘特图和调度流
    """

    # 急迫程度颜色映射
    URGENCY_COLORS = {
        'critical': 'red',
        'urgent': 'yellow',
        'normal': 'green',
        'low': 'blue'
    }

    # 节点类型颜色映射
    NODE_TYPE_COLORS = {
        'dept': 'cyan',
        'approval': 'magenta',
        'virtual': 'dim'
    }

    def __init__(self, solver: BorrowingPathSolver, equipment_status: List[Dict[str, Any]]):
        """
        初始化渲染器

        Args:
            solver: 路径求解器实例
            equipment_status: 设备状态列表
        """
        self.solver = solver
        self.equipment_status = {eq['equipment_id']: eq for eq in equipment_status}
        self.console = Console()
        self._node_name_to_id_cache: Dict[str, str] = {}

    def _resolve_node_id(self, node_identifier: str) -> str:
        """
        将节点名称或ID解析为节点ID

        配置文件中的workflows使用节点名称而非ID，此方法用于兼容两种引用方式

        Args:
            node_identifier: 节点名称或ID

        Returns:
            节点ID

        Raises:
            NodeNotFoundError: 节点不存在
        """
        # 先检查缓存
        if node_identifier in self._node_name_to_id_cache:
            return self._node_name_to_id_cache[node_identifier]

        graph_model: GraphModel = self.solver.graph

        # 先尝试直接作为ID查找
        if graph_model.get_node_info(node_identifier):
            self._node_name_to_id_cache[node_identifier] = node_identifier
            return node_identifier

        # 再尝试作为名称查找（遍历所有节点）
        for node_id in graph_model.get_all_nodes():
            node_info = graph_model.get_node_info(node_id)
            if node_info and node_info.get('name') == node_identifier:
                self._node_name_to_id_cache[node_identifier] = node_id
                return node_id

        # 都找不到，抛出错误
        raise NodeNotFoundError(f"节点不存在: {node_identifier}（尝试作为ID和名称均未找到）")

    def get_equipment_info(self, equipment_id: str) -> Optional[Dict[str, Any]]:
        """获取设备信息"""
        return self.equipment_status.get(equipment_id)

    def check_equipment_availability(self, equipment_id: str) -> Tuple[bool, str]:
        """
        检查设备是否可用

        Returns:
            (可用标志, 状态描述)
        """
        equipment = self.get_equipment_info(equipment_id)
        if not equipment:
            return False, f"设备 {equipment_id} 不存在"

        status = equipment['status']
        if status == 'available':
            return True, f"设备可用，当前位于 {equipment['current_location']}"
        elif status == 'on_loan':
            return False, f"设备已被借用，位于 {equipment['current_location']}，最近归还时间: {equipment['last_return_time']}"
        elif status == 'maintenance':
            return False, f"设备正在维护，位于 {equipment['current_location']}，维护开始时间: {equipment['last_return_time']}"
        else:
            return False, f"设备状态未知: {status}"

    def render_plan(self, equipment_id: str, requestor_dept: str,
                   target_dept: str, urgency: str = 'normal') -> bool:
        """
        渲染借用计划

        Args:
            equipment_id: 设备ID
            requestor_dept: 申请科室
            target_dept: 目标科室
            urgency: 急迫程度

        Returns:
            是否成功渲染
        """
        # 检查设备可用性
        available, status_msg = self.check_equipment_availability(equipment_id)
        equipment = self.get_equipment_info(equipment_id)

        if not available:
            self.console.print(f"[bold red]错误:[/bold red] {status_msg}")
            return False

        # 显示设备信息
        self._render_equipment_info(equipment)

        # 构建起点和终点节点ID（支持名称或ID）
        try:
            start_node = self._resolve_node_id(requestor_dept)
            end_node = self._resolve_node_id(target_dept)
        except NodeNotFoundError as e:
            self.console.print(f"[bold red]错误:[/bold red] {e}")
            return False

        try:
            # 求最优路径
            result = self.solver.find_optimal_path(
                start_node, end_node, urgency=urgency,
                equipment_status=equipment
            )

            path = result['path']
            wait_times = result['wait_times']
            total_wait_hours = result['total_wait_hours']
            total_steps = result['total_steps']

            # 渲染借用计划
            self._render_header(equipment_id, requestor_dept, target_dept, urgency)
            self._render_gantt(path, wait_times)
            self._render_summary(path, total_wait_hours, total_steps)
            self._render_path_details(path, wait_times)

            return True

        except SameNodeError as e:
            self.console.print(f"[bold red]错误:[/bold red] {e}")
            return False
        except NoPathFoundError as e:
            self.console.print(f"[bold red]错误:[/bold red] {e}")
            return False
        except NodeNotFoundError as e:
            self.console.print(f"[bold red]错误:[/bold red] {e}")
            return False

    def _render_equipment_info(self, equipment: Dict[str, Any]) -> None:
        """渲染设备信息"""
        table = Table(title="设备信息", show_header=False)
        table.add_column(style="cyan")
        table.add_column()

        table.add_row("设备ID", equipment['equipment_id'])
        table.add_row("设备名称", equipment['equipment_name'])
        table.add_row("设备类型", equipment['equipment_type'])
        table.add_row("当前位置", equipment['current_location'])
        table.add_row("状态", equipment['status'])

        self.console.print(table)
        self.console.print()

    def _render_header(self, equipment_id: str, requestor_dept: str,
                      target_dept: str, urgency: str) -> None:
        """渲染计划头部"""
        urgency_color = self.URGENCY_COLORS.get(urgency, 'white')
        urgency_desc = {
            'critical': '极急（生命垂危）',
            'urgent': '紧急（手术急需）',
            'normal': '正常（常规借用）',
            'low': '非紧急（计划借用）'
        }.get(urgency, urgency)

        header_text = Text()
        header_text.append("生命支持设备紧急借用计划\n", style="bold cyan")
        header_text.append(f"设备ID: {equipment_id} | ", style="white")
        header_text.append(f"申请科室: {requestor_dept} → 目标科室: {target_dept}\n", style="white")
        header_text.append(f"急迫程度: ", style="white")
        header_text.append(f"[{urgency_color}]{urgency_desc}[/{urgency_color}]", style=urgency_color)

        self.console.print(Panel(header_text))
        self.console.print()

    def _render_gantt(self, path: List[str], wait_times: List[float]) -> None:
        """
        用 Rich Table 渲染 ASCII 甘特图

        Args:
            path: 路径节点列表
            wait_times: 每段等待时间列表
        """
        # 计算时间线
        current_time = datetime.now()
        enter_times = [current_time]
        leave_times = [current_time]

        cumulative_time = current_time
        for wait_hours in wait_times:
            cumulative_time = cumulative_time + timedelta(hours=wait_hours)
            enter_times.append(cumulative_time)
            leave_times.append(cumulative_time + timedelta(hours=0.1))  # 节点处理时间

        # 创建甘特图表格
        table = Table(title="借用流程甘特图", show_header=True, header_style="bold magenta")
        table.add_column("序号", justify="center", style="cyan")
        table.add_column("节点", style="cyan")
        table.add_column("节点类型", style="white")
        table.add_column("进入时间", style="green")
        table.add_column("预计等待", style="yellow")
        table.add_column("离开时间", style="green")

        graph_model: GraphModel = self.solver.graph

        for i, node_id in enumerate(path):
            node_info = graph_model.get_node_info(node_id)
            node_name = node_info['name'] if node_info else node_id
            node_type = node_info['type'] if node_info else 'unknown'

            type_display = {
                'dept': '科室',
                'approval': '审批',
                'virtual': '虚拟'
            }.get(node_type, node_type)

            # 节点类型颜色
            type_color = self.NODE_TYPE_COLORS.get(node_type, 'white')

            if i < len(wait_times):
                wait_str = f"{wait_times[i]:.2f}h"
            else:
                wait_str = "-"

            if i < len(enter_times):
                enter_str = enter_times[i].strftime("%H:%M")
                if i < len(leave_times):
                    leave_str = leave_times[i].strftime("%H:%M")
                else:
                    leave_str = "-"
            else:
                enter_str = "-"
                leave_str = "-"

            # 构建节点显示（带箭头）
            node_display = node_name
            if i > 0:
                node_display = f"→ {node_name}"

            row_style = type_color
            table.add_row(
                str(i + 1),
                f"[{type_color}]{node_display}[/{type_color}]",
                f"[{type_color}]{type_display}[/{type_color}]",
                enter_str,
                wait_str,
                leave_str
            )

        self.console.print(table)
        self.console.print()

    def _render_summary(self, path: List[str], total_wait_hours: float,
                       total_steps: int) -> None:
        """
        渲染借用计划摘要

        Args:
            path: 路径节点列表
            total_wait_hours: 总等待时间
            total_steps: 总跳数
        """
        graph_model: GraphModel = self.solver.graph

        # 路径节点名称
        node_names = []
        for node_id in path:
            node_info = graph_model.get_node_info(node_id)
            node_names.append(node_info['name'] if node_info else node_id)

        summary_text = Text()
        summary_text.append("计划摘要\n", style="bold cyan")
        summary_text.append(f"  • 总会签步数: {total_steps} 步\n", style="white")
        summary_text.append(f"  • 预计总等待时间: {total_wait_hours:.2f} 小时\n", style="yellow")
        summary_text.append(f"  • 借用路径: ", style="white")
        summary_text.append(" → ".join(node_names), style="cyan")

        self.console.print(Panel(summary_text))
        self.console.print()

    def _render_path_details(self, path: List[str], wait_times: List[float]) -> None:
        """
        渲染路径详情

        Args:
            path: 路径节点列表
            wait_times: 每段等待时间列表
        """
        graph_model: GraphModel = self.solver.graph

        self.console.print("[bold]路径详情:[/bold]")
        for i in range(len(path)):
            node_id = path[i]
            node_info = graph_model.get_node_info(node_id)
            node_name = node_info['name'] if node_info else node_id
            node_type = node_info['type'] if node_info else 'unknown'
            timeout = node_info.get('timeout_hours', 0) if node_info else 0

            type_color = self.NODE_TYPE_COLORS.get(node_type, 'white')

            if i < len(wait_times):
                wait = wait_times[i]
                wait_info = f"等待时间: {wait:.2f}h"
                if wait > timeout and timeout > 0:
                    wait_info += f" [yellow](超时风险)[/yellow]"
            else:
                wait_info = "终点"

            self.console.print(f"  {i+1}. [{type_color}]{node_name}[/{type_color}] - {wait_info}")

        self.console.print()

    def render_all_paths(self, equipment_id: str, requestor_dept: str,
                         target_dept: str) -> bool:
        """
        渲染所有可行路径

        Args:
            equipment_id: 设备ID
            requestor_dept: 申请科室
            target_dept: 目标科室

        Returns:
            是否成功渲染
        """
        # 检查设备可用性
        available, status_msg = self.check_equipment_availability(equipment_id)
        if not available:
            self.console.print(f"[bold red]错误:[/bold red] {status_msg}")
            return False

        # 解析节点名称或ID
        try:
            start_node = self._resolve_node_id(requestor_dept)
            end_node = self._resolve_node_id(target_dept)
        except NodeNotFoundError as e:
            self.console.print(f"[bold red]错误:[/bold red] {e}")
            return False

        try:
            all_paths = self.solver.find_all_paths(start_node, end_node)

            if not all_paths:
                self.console.print(f"[bold yellow]警告:[/bold yellow] 没有找到可行路径")
                return False

            # 渲染所有路径
            self.console.print(f"\n[bold cyan]所有可行路径 (共 {len(all_paths)} 条):[/bold cyan]\n")

            table = Table(show_header=True)
            table.add_column("序号", justify="center", style="cyan")
            table.add_column("路径", style="white")
            table.add_column("总会签步数", justify="center", style="yellow")
            table.add_column("预计总等待", justify="center", style="yellow")
            table.add_column("最短跳数", justify="center", style="green")

            graph_model: GraphModel = self.solver.graph

            for i, path_info in enumerate(all_paths, 1):
                path = path_info['path']
                # 转换为节点名称
                node_names = []
                for node_id in path:
                    node_info = graph_model.get_node_info(node_id)
                    node_names.append(node_info['name'] if node_info else node_id)

                path_str = " → ".join(node_names)
                total_wait = path_info['total_wait_hours']
                total_steps = path_info['total_steps']
                is_min_hops = path_info['is_min_hops']

                min_hops_str = "✓ 是" if is_min_hops else "✗ 否"
                min_hops_style = "green" if is_min_hops else "red"

                table.add_row(
                    str(i),
                    path_str,
                    str(total_steps),
                    f"{total_wait:.2f}h",
                    f"[{min_hops_style}]{min_hops_str}[/{min_hops_style}]"
                )

            self.console.print(table)
            self.console.print()

            return True

        except SameNodeError as e:
            self.console.print(f"[bold red]错误:[/bold red] {e}")
            return False
        except NoPathFoundError as e:
            self.console.print(f"[bold red]错误:[/bold red] {e}")
            return False
        except NodeNotFoundError as e:
            self.console.print(f"[bold red]错误:[/bold red] {e}")
            return False

    def render_equipment_list(self, filter_dept: Optional[str] = None) -> None:
        """
        渲染设备列表

        Args:
            filter_dept: 可选的科室过滤
        """
        table = Table(title="设备列表", show_header=True, header_style="bold magenta")
        table.add_column("设备ID", style="cyan")
        table.add_column("设备名称", style="white")
        table.add_column("设备类型", style="yellow")
        table.add_column("当前位置", style="green")
        table.add_column("状态", style="red")

        for eq_id, eq in self.equipment_status.items():
            current_dept = eq['current_location']

            # 过滤
            if filter_dept and filter_dept.lower() not in current_dept.lower():
                continue

            # 状态颜色
            status = eq['status']
            if status == 'available':
                status_color = "green"
            elif status == 'on_loan':
                status_color = "yellow"
            else:
                status_color = "red"

            table.add_row(
                eq_id,
                eq['equipment_name'],
                eq['equipment_type'],
                current_dept,
                f"[{status_color}]{status}[/{status_color}]"
            )

        self.console.print(table)
        self.console.print()

    def export_csv(self, output_path: Optional[str], equipment_id: str,
                  requestor_dept: str, target_dept: str, urgency: str,
                  path_result: Dict[str, Any]) -> str:
        """
        导出借用计划到 CSV

        Args:
            output_path: 输出路径，None 则自动生成
            equipment_id: 设备ID
            requestor_dept: 申请科室
            target_dept: 目标科室
            urgency: 急迫程度
            path_result: 路径结果

        Returns:
            实际输出路径
        """
        import csv
        from pathlib import Path

        if output_path is None:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            output_path = f"data/borrowing_plan_{timestamp}.csv"

        # 计算节点进入时间
        current_time = datetime.now()
        enter_times = [current_time]
        cumulative_time = current_time
        for wait_hours in path_result['wait_times']:
            cumulative_time = cumulative_time + timedelta(hours=wait_hours)
            enter_times.append(cumulative_time)

        # 获取节点名称
        graph_model: GraphModel = self.solver.graph
        node_names = []
        for node_id in path_result['path']:
            node_info = graph_model.get_node_info(node_id)
            node_names.append(node_info['name'] if node_info else node_id)

        # 准备CSV数据
        node_sequence = ",".join(path_result['path'])
        node_names_str = ",".join(node_names)
        node_enter_times = ",".join([t.strftime("%Y-%m-%d %H:%M") for t in enter_times])
        node_wait_hours = ",".join([f"{w:.2f}" for w in path_result['wait_times']])

        with open(output_path, 'w', newline='', encoding='utf-8') as f:
            writer = csv.writer(f)
            writer.writerow([
                'equipment_id', 'requestor_dept', 'target_dept', 'urgency',
                'node_sequence', 'node_names', 'node_enter_times', 'node_wait_hours',
                'total_wait_hours', 'total_steps', 'generated_at'
            ])
            writer.writerow([
                equipment_id, requestor_dept, target_dept, urgency,
                node_sequence, node_names_str, node_enter_times, node_wait_hours,
                f"{path_result['total_wait_hours']:.2f}",
                path_result['total_steps'],
                datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            ])

        return output_path


def run():
    """CLI 主入口"""
    parser = argparse.ArgumentParser(
        description="生命支持设备紧急借用路径优化器",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
  python -m src.cli_output --list-equipment
  python -m src.cli_output --list-equipment ICU
  python -m src.cli_output --equipment-id E001 --requestor 使用科室 --target OR --urgency urgent
  python -m src.cli_output --equipment-id E001 --requestor 使用科室 --target OR --all-paths
  python -m src.cli_output --equipment-id E001 --requestor 使用科室 --target OR --export
        """
    )

    parser.add_argument('--list-equipment', nargs='?', const='ALL',
                       metavar='DEPT', help='列出设备，可选按科室过滤')
    parser.add_argument('--equipment-id', '-e', help='设备ID')
    parser.add_argument('--requestor', '-r', help='申请科室（起点节点）')
    parser.add_argument('--target', '-t', help='目标科室（终点节点）')
    parser.add_argument('--urgency', '-u', default='normal',
                       choices=['critical', 'urgent', 'normal', 'low'],
                       help='急迫程度 (默认: normal)')
    parser.add_argument('--all-paths', '-a', action='store_true',
                       help='显示所有可行路径')
    parser.add_argument('--export', action='store_true',
                       help='导出借用计划到CSV')

    args = parser.parse_args()

    # 列出设备
    if args.list_equipment is not None:
        from .data_loader import load_equipment_status
        import os

        equipment_status = load_equipment_status('data/equipment_status.csv')

        console = Console()
        renderer = BorrowingPlanRenderer(None, equipment_status)

        filter_dept = None if args.list_equipment == 'ALL' else args.list_equipment
        renderer.render_equipment_list(filter_dept)
        return

    # 借用计划
    if not args.equipment_id or not args.requestor or not args.target:
        parser.error("--equipment-id, --requestor, --target 必须同时指定")

    from .data_loader import load_config, load_equipment_status, load_borrowing_history, compute_avg_wait_times, DataLoadError
    from .graph_model import GraphModel

    # 加载数据
    config = load_config('data/config.yaml')
    equipment_status = load_equipment_status('data/equipment_status.csv')

    # 尝试加载历史记录，若格式有问题则使用默认等待时间
    try:
        history_records = load_borrowing_history('data/borrowing_history.csv')
        avg_wait_times = compute_avg_wait_times(history_records, config)
    except DataLoadError as e:
        console = Console()
        console.print(f"[yellow]警告: 历史记录加载失败 ({e})，使用配置默认等待时间[/yellow]")
        avg_wait_times = config.get('default_wait_times', {})

    # 构建图模型
    graph_model = GraphModel(config, avg_wait_times)

    # 创建求解器
    solver = BorrowingPathSolver(graph_model)

    # 创建渲染器
    renderer = BorrowingPlanRenderer(solver, equipment_status)

    # 显示借用计划
    if args.all_paths:
        success = renderer.render_all_paths(args.equipment_id, args.requestor, args.target)
    else:
        success = renderer.render_plan(args.equipment_id, args.requestor, args.target, args.urgency)

    if not success:
        sys.exit(1)

    # 导出CSV
    if args.export and not args.all_paths:
        try:
            result = solver.find_optimal_path(
                args.requestor, args.target, urgency=args.urgency
            )
            output_path = renderer.export_csv(
                None, args.equipment_id, args.requestor, args.target,
                args.urgency, result
            )
            renderer.console.print(f"[green]借用计划已导出到: {output_path}[/green]")
        except Exception as e:
            renderer.console.print(f"[red]导出失败: {e}[/red]")
            sys.exit(1)


if __name__ == '__main__':
    run()