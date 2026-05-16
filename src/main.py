"""主入口模块 - 整合所有模块"""

import sys
from typing import Dict, Any

from .data_loader import load_config, load_equipment_status, load_borrowing_history, compute_avg_wait_times, DataLoadError
from .graph_model import GraphModel, CycleDetectedError, NodeNotFoundError
from .path_solver import BorrowingPathSolver, NoPathFoundError, SameNodeError
from .cli_output import BorrowingPlanRenderer, EquipmentNotAvailableError


class ExitCode:
    """退出码定义"""
    SUCCESS = 0
    ARGUMENT_ERROR = 1
    DATA_ERROR = 2
    NO_PATH = 3
    EQUIPMENT_NOT_AVAILABLE = 4


def main(args: list = None) -> int:
    """
    主函数

    Args:
        args: 命令行参数列表，None 则使用 sys.argv

    Returns:
        退出码
    """
    if args is None:
        args = sys.argv[1:]

    # 如果没有参数，显示帮助
    if not args:
        from .cli_output import run
        run()
        return ExitCode.SUCCESS

    # 解析参数
    import argparse
    parser = argparse.ArgumentParser(
        description="生命支持设备紧急借用路径优化器",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
  python run.py --list-equipment
  python run.py --list-equipment ICU
  python run.py --equipment-id E001 --requestor ICU --target OR --urgency urgent
  python run.py --equipment-id E001 --requestor ICU --target OR --all-paths
  python run.py --equipment-id E001 --requestor ICU --target OR --export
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

    parsed_args = parser.parse_args(args)

    try:
        # 列出设备
        if parsed_args.list_equipment is not None:
            equipment_status = load_equipment_status('data/equipment_status.csv')
            renderer = BorrowingPlanRenderer(None, equipment_status)
            filter_dept = None if parsed_args.list_equipment == 'ALL' else parsed_args.list_equipment
            renderer.render_equipment_list(filter_dept)
            return ExitCode.SUCCESS

        # 验证必需参数
        if not parsed_args.equipment_id or not parsed_args.requestor or not parsed_args.target:
            parser.error("--equipment-id, --requestor, --target 必须同时指定")

        # 加载数据
        config = load_config('data/config.yaml')
        equipment_status = load_equipment_status('data/equipment_status.csv')

        # 尝试加载历史记录，若格式有问题则使用默认等待时间
        try:
            history_records = load_borrowing_history('data/borrowing_history.csv')
            avg_wait_times = compute_avg_wait_times(history_records, config)
        except DataLoadError as e:
            print(f"[yellow]警告: 历史记录加载失败 ({e})，使用配置默认等待时间[/yellow]")
            avg_wait_times = config.get('default_wait_times', {})

        # 构建图模型
        graph_model = GraphModel(config, avg_wait_times)

        # 创建求解器
        solver = BorrowingPathSolver(graph_model)

        # 创建渲染器
        renderer = BorrowingPlanRenderer(solver, equipment_status)

        # 显示借用计划
        if parsed_args.all_paths:
            success = renderer.render_all_paths(parsed_args.equipment_id, parsed_args.requestor, parsed_args.target)
        else:
            success = renderer.render_plan(parsed_args.equipment_id, parsed_args.requestor, parsed_args.target, parsed_args.urgency)

        if not success:
            return ExitCode.EQUIPMENT_NOT_AVAILABLE

        # 导出CSV
        if parsed_args.export and not parsed_args.all_paths:
            result = solver.find_optimal_path(
                parsed_args.requestor, parsed_args.target, urgency=parsed_args.urgency
            )
            output_path = renderer.export_csv(
                None, parsed_args.equipment_id, parsed_args.requestor, parsed_args.target,
                parsed_args.urgency, result
            )
            print(f"[green]借用计划已导出到: {output_path}[/green]")

        return ExitCode.SUCCESS

    except FileNotFoundError as e:
        print(f"[red]错误: 文件不存在 {e}[/red]")
        return ExitCode.DATA_ERROR
    except DataLoadError as e:
        print(f"[red]错误: 数据加载失败 {e}[/red]")
        return ExitCode.DATA_ERROR
    except CycleDetectedError as e:
        print(f"[red]错误: {e}[/red]")
        return ExitCode.DATA_ERROR
    except NodeNotFoundError as e:
        print(f"[red]错误: {e}[/red]")
        return ExitCode.DATA_ERROR
    except NoPathFoundError as e:
        print(f"[red]错误: {e}[/red]")
        return ExitCode.NO_PATH
    except SameNodeError as e:
        print(f"[red]错误: {e}[/red]")
        return ExitCode.ARGUMENT_ERROR
    except EquipmentNotAvailableError as e:
        print(f"[red]错误: {e}[/red]")
        return ExitCode.EQUIPMENT_NOT_AVAILABLE
    except Exception as e:
        print(f"[red]未知错误: {e}[/red]")
        import traceback
        traceback.print_exc()
        return ExitCode.DATA_ERROR


if __name__ == '__main__':
    sys.exit(main())