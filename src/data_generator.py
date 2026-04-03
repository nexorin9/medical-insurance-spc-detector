"""
模拟数据生成器 - 医院医保结算SPC异常检测系统
生成正常科室数据和异常注入功能
"""

import random
from typing import List
import numpy as np
from faker import Faker

from src.models import DepartmentStats


# 中文科室名称列表
DEPARTMENT_NAMES = [
    "心内科", "呼吸科", "消化科", "神经内科", "骨科",
    "普外科", "泌尿外科", "妇产科", "儿科", "急诊科",
    "眼科", "耳鼻喉科", "皮肤科", "内分泌科", "肾内科",
    "血液科", "肿瘤科", "感染科", "康复科", "麻醉科"
]


def generate_normal_department_data(n_departments: int = 10, n_months: int = 24,
                                     seed: int = 42) -> List[DepartmentStats]:
    """
    为每个科室生成n_months个月的正常结算数据

    参数:
        n_departments: 科室数量（默认10）
        n_months: 月份数量（默认24）
        seed: 随机种子（用于复现）

    返回:
        List[DepartmentStats]: 科室统计数据列表

    生成规则:
        - 结算笔数服从泊松分布(lambda随机，每个科室不同)
        - 均次费用服从正态分布(均值随机，方差稳定)
        - 各科室参数略有不同以模拟真实差异
    """
    random.seed(seed)
    np.random.seed(seed)

    # 使用faker随机选择科室名称
    fake = Faker(['zh_CN'])
    fake.seed_instance(seed)
    selected_depts = [fake.random_element(DEPARTMENT_NAMES) for _ in range(n_departments * 2)]
    # 去重并取前n_departments个
    seen = set()
    unique_depts = []
    for d in selected_depts:
        if d not in seen:
            seen.add(d)
            unique_depts.append(d)
        if len(unique_depts) >= n_departments:
            break
    selected_depts = unique_depts[:n_departments]

    # 生成月份序列（最近n_months个月）
    months = _generate_months(n_months)

    dept_stats_list = []

    for dept_name in selected_depts:
        # 每个科室独立的随机参数
        dept_seed = seed + hash(dept_name) % 1000
        random.seed(dept_seed)
        np.random.seed(dept_seed)

        # 结算笔数：泊松分布，lambda在50-200之间随机
        lambda_rate = random.uniform(50, 200)

        # 均次费用：正态分布，均值在300-1500元之间，方差稳定
        mean_cost = random.uniform(300, 1500)
        std_cost = random.uniform(50, 150)  # 标准差较小，保证相对稳定

        settlement_amounts = []
        avg_per_settlements = []
        settlement_counts = []

        for _ in range(n_months):
            # 结算笔数（泊松分布）
            count = max(10, int(np.random.poisson(lambda_rate)))

            # 均次费用（正态分布，带小幅波动）
            avg_cost = max(100, np.random.normal(mean_cost, std_cost))

            # 总金额
            total_amount = count * avg_cost

            settlement_counts.append(count)
            avg_per_settlements.append(round(avg_cost, 2))
            settlement_amounts.append(round(total_amount, 2))

        # 创建科室统计对象
        dept_stats = DepartmentStats(department_name=dept_name)
        for i in range(n_months):
            dept_stats.add_month(
                month=months[i],
                amount=settlement_amounts[i],
                avg_per_settlement=avg_per_settlements[i],
                count=settlement_counts[i]
            )

        dept_stats_list.append(dept_stats)

    return dept_stats_list


def _generate_months(n_months: int) -> List[str]:
    """生成最近n个月的月份序列（YYYY-MM格式）"""
    months = []
    current_year = 2025
    current_month = 3  # 假设当前是2025年3月

    for i in range(n_months):
        month = current_month - i
        year = current_year
        while month <= 0:
            month += 12
            year -= 1
        months.insert(0, f"{year}-{month:02d}")

    return months


def inject_mean_shift(dept_stats_list: List[DepartmentStats],
                      n_depts: int = 2,
                      seed: int = 99) -> List[DepartmentStats]:
    """
    注入均值漂移异常

    参数:
        dept_stats_list: 科室统计数据列表
        n_depts: 注入异常的科室数量（默认2）
        seed: 随机种子

    注入规则:
        - 随机选择n_depts个科室
        - 在连续3-6个月内将均值上移或下移20-40%
        - 上移或下移随机决定
    """
    if len(dept_stats_list) < n_depts:
        n_depts = len(dept_stats_list)

    random.seed(seed)
    selected_indices = random.sample(range(len(dept_stats_list)), n_depts)

    for idx in selected_indices:
        dept = dept_stats_list[idx]
        n = dept.get_n()

        # 随机选择连续异常段的起始位置（确保有足够的连续月份）
        segment_len = random.randint(3, min(6, n))
        start_idx = random.randint(0, n - segment_len)

        # 随机决定上移还是下移，以及偏移比例
        direction = random.choice([1, -1])
        shift_ratio = random.uniform(0.20, 0.40)

        # 计算当前均次费用的均值
        base_mean = dept.get_mean_avg_per_settlement()
        if base_mean <= 0:
            base_mean = 800  # 默认值

        shift_amount = base_mean * shift_ratio * direction

        # 应用偏移到选中的月份
        for i in range(start_idx, start_idx + segment_len):
            dept.avg_per_settlements[i] += shift_amount
            # 同时更新总金额
            dept.settlement_amounts[i] = (
                dept.avg_per_settlements[i] * dept.settlement_counts[i]
            )

    return dept_stats_list


def inject_variance_increase(dept_stats_list: List[DepartmentStats],
                              n_depts: int = 1,
                              seed: int = 199) -> List[DepartmentStats]:
    """
    注入方差增大异常

    参数:
        dept_stats_list: 科室统计数据列表
        n_depts: 注入异常的科室数量（默认1）
        seed: 随机种子

    注入规则:
        - 随机选择n_depts个科室
        - 将方差增大2-3倍（通过在原有值基础上叠加随机波动）
    """
    if len(dept_stats_list) < n_depts:
        n_depts = len(dept_stats_list)

    random.seed(seed)
    selected_indices = random.sample(range(len(dept_stats_list)), n_depts)

    for idx in selected_indices:
        dept = dept_stats_list[idx]

        # 计算当前均次费用的标准差
        mean_val = dept.get_mean_avg_per_settlement()
        if mean_val <= 0:
            mean_val = 800

        # 方差增大倍数
        variance_multiplier = random.uniform(2.0, 3.0)

        # 在每个均次费用上叠加额外随机波动
        for i in range(dept.get_n()):
            # 额外波动的标准差约为原始标准差的(variance_multiplier-1)倍
            extra_std = (mean_val * 0.1) * (variance_multiplier - 1)
            extra_noise = random.gauss(0, extra_std)
            dept.avg_per_settlements[i] += extra_noise
            # 更新总金额
            dept.settlement_amounts[i] = (
                dept.avg_per_settlements[i] * dept.settlement_counts[i]
            )

    return dept_stats_list


def inject_trend(dept_stats_list: List[DepartmentStats],
                  n_depts: int = 1,
                  seed: int = 299) -> List[DepartmentStats]:
    """
    注入趋势异常（连续7点上升或下降）

    参数:
        dept_stats_list: 科室统计数据列表
        n_depts: 注入异常的科室数量（默认1）
        seed: 随机种子

    注入规则:
        - 随机选择n_depts个科室
        - 注入连续7点上升或下降趋势
        - 每月变化幅度为前一个月的2-5%
    """
    if len(dept_stats_list) < n_depts:
        n_depts = len(dept_stats_list)

    random.seed(seed)
    selected_indices = random.sample(range(len(dept_stats_list)), n_depts)

    for idx in selected_indices:
        dept = dept_stats_list[idx]
        n = dept.get_n()

        if n < 7:
            continue

        # 随机决定是上升还是下降趋势
        direction = random.choice([1, -1])  # 1=上升，-1=下降

        # 随机选择连续7个点的起始位置
        start_idx = random.randint(0, n - 7)

        # 获取起始点的均次费用
        base_value = dept.avg_per_settlements[start_idx]
        if base_value <= 0:
            base_value = 800

        # 从起始点开始注入趋势
        current_value = base_value
        for i in range(start_idx, start_idx + 7):
            if i == start_idx:
                continue  # 起始点不变
            # 每月变化2-5%
            change_ratio = random.uniform(0.02, 0.05)
            current_value = current_value * (1 + direction * change_ratio)
            dept.avg_per_settlements[i] = current_value
            # 更新总金额
            dept.settlement_amounts[i] = (
                dept.avg_per_settlements[i] * dept.settlement_counts[i]
            )

    return dept_stats_list


def inject_all(dept_stats_list: List[DepartmentStats],
               n_mean_shift: int = 2,
               n_variance: int = 1,
               n_trend: int = 1,
               seed: int = 42) -> List[DepartmentStats]:
    """
    混合注入所有类型的异常

    参数:
        dept_stats_list: 科室统计数据列表
        n_mean_shift: 均值漂移注入科室数（默认2）
        n_variance: 方差增大注入科室数（默认1）
        n_trend: 趋势异常注入科室数（默认1）
        seed: 随机种子

    返回:
        注入异常后的科室统计数据列表
    """
    random.seed(seed)

    # 确保注入的科室不重复
    total_injections = n_mean_shift + n_variance + n_trend
    if total_injections > len(dept_stats_list):
        total_injections = len(dept_stats_list)

    # 随机打乱索引后分配
    indices = list(range(len(dept_stats_list)))
    random.shuffle(indices)

    mean_shift_indices = indices[:n_mean_shift]
    variance_indices = indices[n_mean_shift:n_mean_shift + n_variance]
    trend_indices = indices[n_mean_shift + n_variance:n_mean_shift + n_variance + n_trend]

    # 执行注入
    for idx in mean_shift_indices:
        inject_mean_shift([dept_stats_list[idx]], n_depts=1, seed=seed + idx)

    for idx in variance_indices:
        inject_variance_increase([dept_stats_list[idx]], n_depts=1, seed=seed + idx + 100)

    for idx in trend_indices:
        inject_trend([dept_stats_list[idx]], n_depts=1, seed=seed + idx + 200)

    return dept_stats_list
