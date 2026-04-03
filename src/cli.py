"""
CLI入口 - 医院医保结算SPC异常检测系统
提供命令行界面进行分析和数据导出
"""

import argparse
import sys
from pathlib import Path
from typing import List

from src.models import DepartmentStats, AnalysisResult
from src.analyzer import run_spc_analysis
from src.data_generator import generate_normal_department_data, inject_all
from src.data_loader import load_from_csv
from src.ledger_generator import generate_ledger
from src.report_exporter import export_ledger_csv, export_analysis_json
from src.visualizer import draw_control_chart


def setup_args() -> argparse.ArgumentParser:
    """设置命令行参数解析器"""
    parser = argparse.ArgumentParser(
        description="医院医保结算SPC异常检测系统 - CLI工具",
        formatter_class=argparse.RawDescriptionHelpFormatter
    )

    subparsers = parser.add_subparsers(dest='command', help='子命令')

    # analyze 子命令
    analyze_parser = subparsers.add_parser('analyze', help='分析医保结算数据')
    analyze_parser.add_argument(
        '--input', '-i',
        type=str,
        help='输入CSV文件路径'
    )
    analyze_parser.add_argument(
        '--output', '-o',
        type=str,
        default='data/output',
        help='输出目录路径（默认：data/output）'
    )
    analyze_parser.add_argument(
        '--format', '-f',
        type=str,
        nargs='+',
        choices=['csv', 'json', 'png', 'all'],
        default=['all'],
        help='输出格式：csv（台账）、json（完整报告）、png（控制图）、all（全部，默认）'
    )
    analyze_parser.add_argument(
        '--demo',
        action='store_true',
        help='使用内置模拟数据演示（无需输入文件）'
    )
    analyze_parser.add_argument(
        '--by-doctor',
        action='store_true',
        help='按医生维度分析（默认按科室）'
    )

    return parser


def run_analysis(
    department_stats_list: List[DepartmentStats],
    output_dir: str,
    formats: List[str],
    show_summary: bool = True
) -> AnalysisResult:
    """
    执行SPC分析并导出结果

    参数:
        department_stats_list: 科室统计数据列表
        output_dir: 输出目录
        formats: 输出格式列表
        show_summary: 是否打印摘要信息

    返回:
        AnalysisResult: 分析结果
    """
    # 执行SPC分析
    print("正在执行SPC分析...")
    result = run_spc_analysis(department_stats_list)

    # 确保输出目录存在
    output_path = Path(output_dir)
    output_path.mkdir(parents=True, exist_ok=True)

    # 生成台账
    ledger = generate_ledger(result.anomalies)

    # 打印摘要
    if show_summary:
        print("\n" + "=" * 60)
        print("SPC异常检测分析报告")
        print("=" * 60)
        print(f"分析科室数：{result.summary.get('total_departments', 0)}")
        print(f"发现异常数：{result.summary.get('total_anomalies', 0)}")
        print(f"涉及异常科室：{result.summary.get('affected_departments', 0)}")
        print("\n按类型统计：")
        for t, count in result.summary.get('anomaly_by_type', {}).items():
            type_name = {"mean_shift": "均值漂移", "variance_increase": "方差增大", "trend": "趋势异常"}.get(t, t)
            print(f"  {type_name}：{count}")
        print("\n按严重等级统计：")
        for s, count in result.summary.get('anomaly_by_severity', {}).items():
            severity_name = {"red": "红", "yellow": "黄", "blue": "蓝"}.get(s, s)
            print(f"  {severity_name}：{count}")

    # 导出CSV台账
    if 'csv' in formats or 'all' in formats:
        csv_path = output_path / "anomaly_ledger.csv"
        export_ledger_csv(ledger, str(csv_path))
        print(f"\n台账已导出：{csv_path}")

    # 导出JSON报告
    if 'json' in formats or 'all' in formats:
        json_path = output_path / "analysis_report.json"
        export_analysis_json(result, str(json_path))
        print(f"分析报告已导出：{json_path}")

    # 导出控制图
    if 'png' in formats or 'all' in formats:
        print("\n正在生成控制图...")
        for dept_stats in department_stats_list:
            dept_name = dept_stats.department_name
            # 跳过没有数据的科室
            if dept_stats.get_n() < 2:
                continue

            # 获取该科室的控制限
            if dept_name not in result.control_limits:
                continue

            limits = result.control_limits[dept_name]
            x_bar_limits = (limits.x_bar_ucl, limits.x_bar_cl, limits.x_bar_lcl)
            r_limits = (limits.r_ucl, limits.r_cl, limits.r_lcl)

            # 获取该科室的异常
            dept_anomalies = [a for a in result.anomalies if a.department_name == dept_name]

            # 生成控制图
            chart_filename = f"control_chart_{dept_name}.png"
            chart_path = output_path / chart_filename

            try:
                draw_control_chart(
                    dept_stats,
                    x_bar_limits,
                    r_limits,
                    dept_anomalies,
                    str(chart_path)
                )
                print(f"  控制图已生成：{chart_filename}")
            except Exception as e:
                print(f"  控制图生成失败 {dept_name}：{e}")

    print("\n分析完成！")
    return result


def main():
    """CLI主入口"""
    parser = setup_args()
    args = parser.parse_args()

    # 默认显示帮助
    if not args.command:
        parser.print_help()
        sys.exit(0)

    if args.command == 'analyze':
        # 检查参数
        if not args.demo and not args.input:
            print("错误：缺少输入文件，请指定 --input <csv> 或使用 --demo")
            sys.exit(1)

        # 生成或加载数据
        if args.demo:
            print("使用内置模拟数据...")
            dept_stats = generate_normal_department_data(n_departments=10, n_months=24, seed=42)
            dept_stats = inject_all(dept_stats, seed=42)
        else:
            print(f"正在加载数据：{args.input}")
            try:
                dept_stats = load_from_csv(args.input, by_doctor=args.by_doctor)
                if not dept_stats:
                    print("错误：未能加载任何科室数据")
                    sys.exit(1)
                print(f"已加载 {len(dept_stats)} 个科室/医生的数据")
            except Exception as e:
                print(f"错误：数据加载失败 - {e}")
                sys.exit(1)

        # 执行分析
        run_analysis(dept_stats, args.output, args.format)

    else:
        parser.print_help()
        sys.exit(1)


if __name__ == '__main__':
    main()