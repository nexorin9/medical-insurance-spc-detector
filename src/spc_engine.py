"""
SPC控制限计算引擎
实现X-bar图和R图的控制限计算

X-bar图控制限公式：
  UCL = X_double_bar + A2 * R_bar
  CL  = X_double_bar (总体均值)
  LCL = X_double_bar - A2 * R_bar

R图控制限公式：
  UCL = D4 * R_bar
  CL  = R_bar (平均极差)
  LCL = D3 * R_bar
"""

from typing import Tuple, Dict
import numpy as np
from src.models import DepartmentStats, ControlLimits


# SPC常数查表（子组大小 n -> A2, D3, D4）
# 来源：统计过程控制标准表
SPC_CONSTANTS: Dict[int, Tuple[float, float, float]] = {
    2: (1.880, 0.000, 3.267),
    3: (1.023, 0.000, 2.574),
    4: (0.729, 0.000, 2.282),
    5: (0.577, 0.000, 2.114),
    6: (0.483, 0.000, 2.004),
    7: (0.419, 0.076, 1.924),
    8: (0.373, 0.136, 1.864),
    9: (0.337, 0.184, 1.816),
    10: (0.308, 0.223, 1.777),
    11: (0.285, 0.256, 1.744),
    12: (0.266, 0.283, 1.717),
    13: (0.249, 0.307, 1.693),
    14: (0.235, 0.328, 1.672),
    15: (0.223, 0.347, 1.653),
    16: (0.212, 0.363, 1.637),
    17: (0.203, 0.378, 1.622),
    18: (0.194, 0.391, 1.608),
    19: (0.187, 0.403, 1.596),
    20: (0.180, 0.415, 1.585),
    21: (0.173, 0.425, 1.575),
    22: (0.167, 0.434, 1.566),
    23: (0.162, 0.443, 1.557),
    24: (0.157, 0.451, 1.548),
    25: (0.153, 0.459, 1.540),
}


def get_spc_constants(n: int) -> Tuple[float, float, float]:
    """
    获取SPC常数

    参数:
        n: 子组大小（月数）

    返回:
        (A2, D3, D4) 元组
    """
    if n < 2:
        n = 2
    elif n > 25:
        n = 25
    return SPC_CONSTANTS[n]


def calc_x_bar_limits(dept_stats: DepartmentStats) -> Tuple[float, float, float]:
    """
    计算X-bar图的控制限

    X-bar图用于监控过程均值
    UCL = X_double_bar + A2 * R_bar
    CL  = X_double_bar (总体均值)
    LCL = X_double_bar - A2 * R_bar

    参数:
        dept_stats: 科室统计数据

    返回:
        (UCL, CL, LCL) 控制限元组
    """
    n = dept_stats.get_n()
    if n < 2:
        # 数据不足，返回零附近的值
        return (0.0, 0.0, 0.0)

    # 计算每月的均值（使用结算笔数作为子组大小近似）
    # 但这里我们用均次费用序列的均值作为X-bar图的基础
    x_bar_values = dept_stats.avg_per_settlements

    # 计算总体均值 X_double_bar
    x_double_bar = np.mean(x_bar_values)

    # 计算R值（相邻两点的差分的绝对值）
    r_values = dept_stats.get_r_values()

    if len(r_values) == 0:
        # 只有一个数据点，无法计算R
        return (x_double_bar, x_double_bar, x_double_bar)

    # 计算平均极差 R_bar
    r_bar = np.mean(r_values)

    # 获取A2常数
    a2, _, _ = get_spc_constants(n)

    # 计算控制限
    ucl = x_double_bar + a2 * r_bar
    cl = x_double_bar
    lcl = x_double_bar - a2 * r_bar

    return (ucl, cl, lcl)


def calc_r_limits(dept_stats: DepartmentStats) -> Tuple[float, float, float]:
    """
    计算R图的控制限

    R图用于监控过程变异度
    UCL = D4 * R_bar
    CL  = R_bar (平均极差)
    LCL = D3 * R_bar

    参数:
        dept_stats: 科室统计数据

    返回:
        (UCL, CL, LCL) 控制限元组
    """
    n = dept_stats.get_n()
    if n < 2:
        # 数据不足，返回零附近的值
        return (0.0, 0.0, 0.0)

    # 计算R值（相邻两点的差分的绝对值）
    r_values = dept_stats.get_r_values()

    if len(r_values) == 0:
        # 只有一个数据点，无法计算R
        return (0.0, 0.0, 0.0)

    # 计算平均极差 R_bar
    r_bar = np.mean(r_values)

    # 获取D3, D4常数
    _, d3, d4 = get_spc_constants(n)

    # 计算控制限
    ucl = d4 * r_bar
    cl = r_bar
    lcl = d3 * r_bar

    return (ucl, cl, lcl)


def calculate_control_limits(dept_stats: DepartmentStats) -> ControlLimits:
    """
    计算完整的控制限（X-bar图 + R图）

    参数:
        dept_stats: 科室统计数据

    返回:
        ControlLimits 对象
    """
    x_ucl, x_cl, x_lcl = calc_x_bar_limits(dept_stats)
    r_ucl, r_cl, r_lcl = calc_r_limits(dept_stats)

    return ControlLimits(
        x_bar_ucl=x_ucl,
        x_bar_cl=x_cl,
        x_bar_lcl=x_lcl,
        r_ucl=r_ucl,
        r_cl=r_cl,
        r_lcl=r_lcl
    )
