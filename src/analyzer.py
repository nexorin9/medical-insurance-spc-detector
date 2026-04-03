"""
SPC分析主流程 - 医院医保结算异常行为检测
对每个科室分别计算X-bar和R图控制限，调用异常检测器，汇总所有异常结果
"""

from typing import List
from datetime import datetime

from src.models import (
    DepartmentStats,
    AnomalyResult,
    AnalysisResult,
    AnomalyType,
    SeverityLevel
)
from src.spc_engine import calculate_control_limits
from src.anomaly_detector import detect_all


def run_spc_analysis(department_stats_list: List[DepartmentStats]) -> AnalysisResult:
    """
    对科室统计数据列表进行SPC分析

    对每个科室：
    1. 计算X-bar图和R图控制限
    2. 调用异常检测器检测三类异常（均值漂移、方差增大、趋势异常）
    3. 汇总所有科室的异常结果

    参数:
        department_stats_list: 科室统计数据列表

    返回:
        AnalysisResult: 包含所有分析结果的完整分析报告
    """
    all_anomalies: List[AnomalyResult] = []
    control_limits_dict: dict = {}

    # 遍历每个科室进行独立分析
    for dept_stats in department_stats_list:
        # 跳过数据不足的科室
        if dept_stats.get_n() < 2:
            continue

        # 计算控制限
        limits = calculate_control_limits(dept_stats)
        control_limits_dict[dept_stats.department_name] = limits

        # 获取X-bar图和R图控制限元组
        x_bar_limits = (limits.x_bar_ucl, limits.x_bar_cl, limits.x_bar_lcl)
        r_limits = (limits.r_ucl, limits.r_cl, limits.r_lcl)

        # 检测异常
        dept_anomalies = detect_all(dept_stats, x_bar_limits, r_limits)
        all_anomalies.extend(dept_anomalies)

    # 生成摘要信息
    summary = _generate_summary(all_anomalies, department_stats_list, control_limits_dict)

    # 构建完整分析结果
    result = AnalysisResult(
        department_stats=department_stats_list,
        control_limits=control_limits_dict,
        anomalies=all_anomalies,
        summary=summary,
        generated_at=datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    )

    return result


def _generate_summary(
    anomalies: List[AnomalyResult],
    department_stats_list: List[DepartmentStats],
    control_limits_dict: dict
) -> dict:
    """
    生成分析摘要信息

    参数:
        anomalies: 异常结果列表
        department_stats_list: 科室统计列表
        control_limits_dict: 控制限字典

    返回:
        摘要字典
    """
    # 按类型统计
    type_counts = {
        "mean_shift": 0,
        "variance_increase": 0,
        "trend": 0
    }
    for a in anomalies:
        if a.anomaly_type == AnomalyType.MEAN_SHIFT:
            type_counts["mean_shift"] += 1
        elif a.anomaly_type == AnomalyType.VARIANCE_INCREASE:
            type_counts["variance_increase"] += 1
        elif a.anomaly_type == AnomalyType.TREND:
            type_counts["trend"] += 1

    # 按严重等级统计
    severity_counts = {
        "red": 0,
        "yellow": 0,
        "blue": 0
    }
    for a in anomalies:
        if a.severity == SeverityLevel.RED:
            severity_counts["red"] += 1
        elif a.severity == SeverityLevel.YELLOW:
            severity_counts["yellow"] += 1
        elif a.severity == SeverityLevel.BLUE:
            severity_counts["blue"] += 1

    # 涉及异常科室列表
    departments_with_anomalies = set(a.department_name for a in anomalies)

    # 计算涉及科室数和总科室数
    total_departments = len(department_stats_list)
    affected_departments = len(departments_with_anomalies)

    summary = {
        "total_anomalies": len(anomalies),
        "total_departments": total_departments,
        "affected_departments": affected_departments,
        "anomaly_by_type": type_counts,
        "anomaly_by_severity": severity_counts,
        "departments_with_anomalies": list(departments_with_anomalies),
        "control_limits_computed": len(control_limits_dict)
    }

    return summary
