"""
异常检测器 - 医院医保结算异常行为检测
实现三类异常检测：均值漂移、方差增大、趋势异常
"""

from typing import List, Tuple
from scipy import stats

from src.models import (
    DepartmentStats,
    AnomalyResult,
    AnomalyType,
    SeverityLevel
)


def detect_mean_shift(
    dept_stats: DepartmentStats,
    x_bar_limits: Tuple[float, float, float]
) -> List[AnomalyResult]:
    """
    检测均值漂移异常
    当检测点的均值超出X-bar图的控制限时触发

    参数:
        dept_stats: 科室统计数据
        x_bar_limits: X-bar图控制限 (UCL, CL, LCL)

    返回:
        均值漂移异常列表
    """
    ucl, cl, lcl = x_bar_limits
    anomalies = []

    x_bar_values = dept_stats.avg_per_settlements
    months = dept_stats.months

    for i, (value, month) in enumerate(zip(x_bar_values, months)):
        # 检测是否超出控制限
        if value > ucl:
            # 计算偏移程度（超出UCL的百分比）
            shift_degree = ((value - ucl) / ucl * 100) if ucl != 0 else 0
            severity = _calculate_severity(shift_degree)

            anomaly = AnomalyResult(
                department_name=dept_stats.department_name,
                anomaly_type=AnomalyType.MEAN_SHIFT,
                shift_degree=shift_degree,
                involved_months=[month],
                p_value=_calculate_p_value(value, cl, ucl - cl),
                severity=severity,
                description=f"均值向上漂移，超出UCL {shift_degree:.1f}%"
            )
            anomalies.append(anomaly)

        elif value < lcl:
            # 计算偏移程度（超出LCL的百分比）
            shift_degree = ((lcl - value) / abs(lcl) * 100) if lcl != 0 else 0
            severity = _calculate_severity(shift_degree)

            anomaly = AnomalyResult(
                department_name=dept_stats.department_name,
                anomaly_type=AnomalyType.MEAN_SHIFT,
                shift_degree=shift_degree,
                involved_months=[month],
                p_value=_calculate_p_value(value, cl, cl - lcl),
                severity=severity,
                description=f"均值向下漂移，低于LCL {shift_degree:.1f}%"
            )
            anomalies.append(anomaly)

    return anomalies


def detect_variance_increase(
    dept_stats: DepartmentStats,
    r_limits: Tuple[float, float, float]
) -> List[AnomalyResult]:
    """
    检测方差增大异常
    当R值超出R图的上限控制限时触发

    参数:
        dept_stats: 科室统计数据
        r_limits: R图控制限 (UCL, CL, LCL)

    返回:
        方差异常列表
    """
    ucl, cl, lcl = r_limits
    anomalies = []

    r_values = dept_stats.get_r_values()
    # R值序列比原始序列少一个元素（差分）
    months = dept_stats.months[1:] if len(dept_stats.months) > 1 else []

    for i, (r_value, month) in enumerate(zip(r_values, months)):
        if r_value > ucl:
            # 计算偏移程度
            shift_degree = ((r_value - ucl) / ucl * 100) if ucl != 0 else 0
            severity = _calculate_severity(shift_degree)

            anomaly = AnomalyResult(
                department_name=dept_stats.department_name,
                anomaly_type=AnomalyType.VARIANCE_INCREASE,
                shift_degree=shift_degree,
                involved_months=[month],
                p_value=_calculate_p_value(r_value, cl, ucl - cl),
                severity=severity,
                description=f"方差异常增大，R值 {r_value:.2f} 超出UCL {ucl:.2f}"
            )
            anomalies.append(anomaly)

    return anomalies


def detect_trend(series: List[float]) -> List[Tuple[int, int, str]]:
    """
    检测趋势异常
    当连续7个或更多点呈现单调上升或下降趋势时触发

    参数:
        series: 数据序列

    返回:
        趋势异常列表，每项为 (起始索引, 结束索引, 趋势方向) 元组
    """
    if len(series) < 7:
        return []

    anomalies = []
    n = len(series)

    i = 0
    while i <= n - 7:
        # 检查从i开始的连续7点趋势
        increasing = True
        decreasing = True

        for j in range(i + 1, i + 7):
            if series[j] <= series[j - 1]:
                increasing = False
            if series[j] >= series[j - 1]:
                decreasing = False

        if increasing:
            # 找到连续上升趋势的结束位置
            end_idx = i + 6
            # 尝试扩展更多点
            while end_idx < n - 1 and series[end_idx + 1] > series[end_idx]:
                end_idx += 1
            anomalies.append((i, end_idx, "increasing"))
            i = end_idx + 1
        elif decreasing:
            # 找到连续下降趋势的结束位置
            end_idx = i + 6
            # 尝试扩展更多点
            while end_idx < n - 1 and series[end_idx + 1] < series[end_idx]:
                end_idx += 1
            anomalies.append((i, end_idx, "decreasing"))
            i = end_idx + 1
        else:
            i += 1

    return anomalies


def detect_all(
    dept_stats: DepartmentStats,
    x_bar_limits: Tuple[float, float, float],
    r_limits: Tuple[float, float, float]
) -> List[AnomalyResult]:
    """
    综合检测所有类型的异常

    参数:
        dept_stats: 科室统计数据
        x_bar_limits: X-bar图控制限
        r_limits: R图控制限

    返回:
        所有异常结果列表
    """
    all_anomalies = []

    # 1. 检测均值漂移
    mean_shift_anomalies = detect_mean_shift(dept_stats, x_bar_limits)
    all_anomalies.extend(mean_shift_anomalies)

    # 2. 检测方差增大
    variance_anomalies = detect_variance_increase(dept_stats, r_limits)
    all_anomalies.extend(variance_anomalies)

    # 3. 检测趋势异常
    trend_anomalies = detect_trend(dept_stats.avg_per_settlements)
    for start_idx, end_idx, direction in trend_anomalies:
        # 计算趋势的偏移程度（用起始到结束的相对变化）
        series = dept_stats.avg_per_settlements
        start_val = series[start_idx]
        end_val = series[end_idx]

        if direction == "increasing":
            shift_degree = ((end_val - start_val) / start_val * 100) if start_val != 0 else 0
            description = f"连续{end_idx - start_idx + 1}点上升趋势，从{start_val:.2f}增至{end_val:.2f}"
        else:
            shift_degree = ((start_val - end_val) / start_val * 100) if start_val != 0 else 0
            description = f"连续{end_idx - start_idx + 1}点下降趋势，从{start_val:.2f}降至{end_val:.2f}"

        # 趋势异常严重等级基于偏移程度
        severity = _calculate_severity(shift_degree)

        involved_months = dept_stats.months[start_idx:end_idx + 1]

        anomaly = AnomalyResult(
            department_name=dept_stats.department_name,
            anomaly_type=AnomalyType.TREND,
            shift_degree=shift_degree,
            involved_months=involved_months,
            p_value=0.01,  # 趋势异常P值简化处理
            severity=severity,
            description=description
        )
        all_anomalies.append(anomaly)

    return all_anomalies


def _calculate_severity(shift_degree: float) -> SeverityLevel:
    """
    根据偏移程度计算严重等级

    参数:
        shift_degree: 偏移程度（百分比）

    返回:
        严重等级
    """
    abs_shift = abs(shift_degree)
    if abs_shift >= 30:
        return SeverityLevel.RED
    elif abs_shift >= 10:
        return SeverityLevel.YELLOW
    else:
        return SeverityLevel.BLUE


def _calculate_p_value(value: float, mean: float, std_dev: float) -> float:
    """
    计算P值（统计显著性）

    参数:
        value: 检测值
        mean: 中心线（均值）
        std_dev: 标准差（控制限宽度的一半）

    返回:
        P值（0-1之间）
    """
    if std_dev == 0:
        return 1.0

    try:
        # 使用正态分布计算单尾P值
        z_score = abs(value - mean) / std_dev
        p_value = 2 * (1 - stats.norm.cdf(z_score))  # 双尾检验
        return round(p_value, 4)
    except Exception:
        return 1.0