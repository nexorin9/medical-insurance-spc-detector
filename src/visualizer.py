"""
控制图可视化 - 医院医保结算异常行为检测
绘制X-bar/R组合控制图，用于发现科室级别的结算异常
"""

import os
from typing import List, Tuple

import matplotlib
matplotlib.use('Agg')  # 非交互式后端，避免显示问题
import matplotlib.pyplot as plt
import matplotlib.font_manager as fm

from src.models import (
    DepartmentStats,
    AnomalyResult,
    AnomalyType
)

# 配置中文字体
_FONTS = None


def _get_chinese_font():
    """获取支持中文的字体"""
    global _FONTS
    if _FONTS is not None:
        return _FONTS
    # 尝试常见的中文字体
    font_names = ['SimHei', 'Microsoft YaHei', 'PingFang SC', 'Noto Sans CJK SC', 'WenQuanYi Micro Hei']
    for name in font_names:
        for f in fm.fontManager.ttflist:
            if name.lower() in f.name.lower():
                _FONTS = f.name
                return _FONTS
    _FONTS = fm.FontProperties(family='sans-serif').get_name()
    return _FONTS


def _apply_chinese_font():
    """应用中文字体配置到matplotlib"""
    chinese_font = _get_chinese_font()
    plt.rcParams['font.sans-serif'] = [chinese_font] + plt.rcParams['font.sans-serif']
    plt.rcParams['axes.unicode_minus'] = False


def draw_control_chart(
    dept_stats: DepartmentStats,
    x_bar_limits: Tuple[float, float, float],
    r_limits: Tuple[float, float, float],
    anomalies: List[AnomalyResult],
    output_path: str
) -> None:
    """
    绘制X-bar/R组合控制图

    参数:
        dept_stats: 科室统计数据
        x_bar_limits: X-bar图控制限 (UCL, CL, LCL)
        r_limits: R图控制限 (UCL, CL, LCL)
        anomalies: 该科室的异常列表
        output_path: PNG输出路径
    """
    _apply_chinese_font()
    # 确保输出目录存在
    os.makedirs(os.path.dirname(output_path) or ".", exist_ok=True)

    # 准备数据
    months = dept_stats.months
    x_bar_values = dept_stats.avg_per_settlements
    r_values = dept_stats.get_r_values()
    # R值的月份（比原始月份少一个）
    r_months = months[1:] if len(months) > 1 else []

    # X-bar图控制限
    x_ucl, x_cl, x_lcl = x_bar_limits
    # R图控制限
    r_ucl, r_cl, r_lcl = r_limits

    # 分离异常类型
    mean_shift_anomalies = [a for a in anomalies if a.anomaly_type == AnomalyType.MEAN_SHIFT]
    variance_anomalies = [a for a in anomalies if a.anomaly_type == AnomalyType.VARIANCE_INCREASE]

    # 构建X-bar图异常月份集合
    x_bar_anomaly_months = set()
    for a in mean_shift_anomalies:
        x_bar_anomaly_months.update(a.involved_months)

    # 构建R图异常月份集合
    r_anomaly_months = set()
    for a in variance_anomalies:
        r_anomaly_months.update(a.involved_months)

    # 创建图形：上下布局
    fig, (ax_xbar, ax_r) = plt.subplots(
        2, 1,
        figsize=(14, 8),
        gridspec_kw={'height_ratios': [1.2, 1]},
        sharex=False
    )
    fig.suptitle(
        f"【{dept_stats.department_name}】SPC控制图",
        fontsize=14,
        fontweight='bold',
        y=0.98
    )

    # =====================
    # X-bar 图
    # =====================
    ax_xbar.plot(
        range(len(months)), x_bar_values,
        color='#1a73e8', linewidth=1.5,
        marker='o', markersize=4,
        label='均次费用'
    )

    # 控制线
    ax_xbar.axhline(y=x_cl, color='#2e7d32', linestyle='-', linewidth=1.2, label=f'CL={x_cl:.2f}')
    ax_xbar.axhline(y=x_ucl, color='#e53935', linestyle='--', linewidth=1.2, label=f'UCL={x_ucl:.2f}')
    ax_xbar.axhline(y=x_lcl, color='#e53935', linestyle='--', linewidth=1.2, label=f'LCL={x_lcl:.2f}')

    # 填充 UCL-LCL 区域
    ax_xbar.fill_between(
        range(len(months)), x_lcl, x_ucl,
        alpha=0.05, color='gray', label='控制区间'
    )

    # 标注异常点（红色）
    for i, month in enumerate(months):
        if month in x_bar_anomaly_months:
            ax_xbar.plot(
                i, x_bar_values[i],
                color='#e53935', marker='o',
                markersize=8, zorder=5
            )

    # X轴标签
    tick_positions = list(range(0, len(months), max(1, len(months) // 8)))
    ax_xbar.set_xticks(tick_positions)
    ax_xbar.set_xticklabels(
        [months[i] for i in tick_positions],
        rotation=45, ha='right', fontsize=8
    )
    ax_xbar.set_ylabel('均次费用（元）', fontsize=10)
    ax_xbar.set_title('X-bar 控制图', fontsize=11, loc='left')
    ax_xbar.legend(loc='upper right', fontsize=7, ncol=2)
    ax_xbar.grid(True, alpha=0.3, linestyle=':')

    # =====================
    # R 图
    # =====================
    if len(r_values) > 0:
        r_x_positions = list(range(1, len(months)))  # R值索引从1开始
        ax_r.plot(
            r_x_positions, r_values,
            color='#1a73e8', linewidth=1.5,
            marker='o', markersize=4,
            label='R值（极差）'
        )

        # R图控制线
        ax_r.axhline(y=r_cl, color='#2e7d32', linestyle='-', linewidth=1.2, label=f'CL={r_cl:.2f}')
        ax_r.axhline(y=r_ucl, color='#e53935', linestyle='--', linewidth=1.2, label=f'UCL={r_ucl:.2f}')
        if r_lcl > 0:
            ax_r.axhline(y=r_lcl, color='#e53935', linestyle='--', linewidth=1.2, label=f'LCL={r_lcl:.2f}')

        # 填充区域
        if r_lcl > 0:
            ax_r.fill_between(
                r_x_positions, r_lcl, r_ucl,
                alpha=0.05, color='gray'
            )

        # 标注R图异常点（红色）
        for i, month in enumerate(r_months):
            if month in r_anomaly_months:
                ax_r.plot(
                    i + 1, r_values[i],
                    color='#e53935', marker='o',
                    markersize=8, zorder=5
                )

    # R图标签
    r_tick_positions = list(range(1, len(months), max(1, len(months) // 8)))
    ax_r.set_xticks(r_tick_positions)
    ax_r.set_xticklabels(
        [months[i] for i in r_tick_positions],
        rotation=45, ha='right', fontsize=8
    )
    ax_r.set_ylabel('R值', fontsize=10)
    ax_r.set_xlabel('月份', fontsize=10)
    ax_r.set_title('R 控制图', fontsize=11, loc='left')
    ax_r.legend(loc='upper right', fontsize=7, ncol=2)
    ax_r.grid(True, alpha=0.3, linestyle=':')

    # 调整布局
    plt.tight_layout(rect=[0, 0, 1, 0.96])

    # 保存
    fig.savefig(output_path, dpi=150, bbox_inches='tight')
    plt.close(fig)


def chart_to_base64(dept_stats: DepartmentStats, x_bar_limits: Tuple[float, float, float],
                     r_limits: Tuple[float, float, float], anomalies: List[AnomalyResult]) -> str:
    """
    将控制图转换为Base64编码（用于API响应）

    参数:
        dept_stats: 科室统计数据
        x_bar_limits: X-bar图控制限 (UCL, CL, LCL)
        r_limits: R图控制限 (UCL, CL, LCL)
        anomalies: 该科室的异常列表

    返回:
        Base64编码的PNG字符串
    """
    import io
    import base64

    _apply_chinese_font()

    # 准备数据
    months = dept_stats.months
    x_bar_values = dept_stats.avg_per_settlements
    r_values = dept_stats.get_r_values()
    r_months = months[1:] if len(months) > 1 else []

    x_ucl, x_cl, x_lcl = x_bar_limits
    r_ucl, r_cl, r_lcl = r_limits

    mean_shift_anomalies = [a for a in anomalies if a.anomaly_type == AnomalyType.MEAN_SHIFT]
    variance_anomalies = [a for a in anomalies if a.anomaly_type == AnomalyType.VARIANCE_INCREASE]

    x_bar_anomaly_months = set()
    for a in mean_shift_anomalies:
        x_bar_anomaly_months.update(a.involved_months)

    r_anomaly_months = set()
    for a in variance_anomalies:
        r_anomaly_months.update(a.involved_months)

    fig, (ax_xbar, ax_r) = plt.subplots(
        2, 1,
        figsize=(14, 8),
        gridspec_kw={'height_ratios': [1.2, 1]}
    )
    fig.suptitle(
        f"【{dept_stats.department_name}】SPC控制图",
        fontsize=14, fontweight='bold', y=0.98
    )

    # X-bar图
    ax_xbar.plot(range(len(months)), x_bar_values,
                 color='#1a73e8', linewidth=1.5, marker='o', markersize=4, label='均次费用')
    ax_xbar.axhline(y=x_cl, color='#2e7d32', linestyle='-', linewidth=1.2, label=f'CL={x_cl:.2f}')
    ax_xbar.axhline(y=x_ucl, color='#e53935', linestyle='--', linewidth=1.2, label=f'UCL={x_ucl:.2f}')
    ax_xbar.axhline(y=x_lcl, color='#e53935', linestyle='--', linewidth=1.2, label=f'LCL={x_lcl:.2f}')
    ax_xbar.fill_between(range(len(months)), x_lcl, x_ucl, alpha=0.05, color='gray')
    for i, month in enumerate(months):
        if month in x_bar_anomaly_months:
            ax_xbar.plot(i, x_bar_values[i], color='#e53935', marker='o', markersize=8, zorder=5)

    tick_positions = list(range(0, len(months), max(1, len(months) // 8)))
    ax_xbar.set_xticks(tick_positions)
    ax_xbar.set_xticklabels([months[i] for i in tick_positions], rotation=45, ha='right', fontsize=8)
    ax_xbar.set_ylabel('均次费用（元）', fontsize=10)
    ax_xbar.set_title('X-bar 控制图', fontsize=11, loc='left')
    ax_xbar.legend(loc='upper right', fontsize=7, ncol=2)
    ax_xbar.grid(True, alpha=0.3, linestyle=':')

    # R图
    if len(r_values) > 0:
        r_x_positions = list(range(1, len(months)))
        ax_r.plot(r_x_positions, r_values,
                  color='#1a73e8', linewidth=1.5, marker='o', markersize=4, label='R值（极差）')
        ax_r.axhline(y=r_cl, color='#2e7d32', linestyle='-', linewidth=1.2, label=f'CL={r_cl:.2f}')
        ax_r.axhline(y=r_ucl, color='#e53935', linestyle='--', linewidth=1.2, label=f'UCL={r_ucl:.2f}')
        if r_lcl > 0:
            ax_r.axhline(y=r_lcl, color='#e53935', linestyle='--', linewidth=1.2, label=f'LCL={r_lcl:.2f}')
        if r_lcl > 0:
            ax_r.fill_between(r_x_positions, r_lcl, r_ucl, alpha=0.05, color='gray')
        for i, month in enumerate(r_months):
            if month in r_anomaly_months:
                ax_r.plot(i + 1, r_values[i], color='#e53935', marker='o', markersize=8, zorder=5)

    r_tick_positions = list(range(1, len(months), max(1, len(months) // 8)))
    ax_r.set_xticks(r_tick_positions)
    ax_r.set_xticklabels([months[i] for i in r_tick_positions], rotation=45, ha='right', fontsize=8)
    ax_r.set_ylabel('R值', fontsize=10)
    ax_r.set_xlabel('月份', fontsize=10)
    ax_r.set_title('R 控制图', fontsize=11, loc='left')
    ax_r.legend(loc='upper right', fontsize=7, ncol=2)
    ax_r.grid(True, alpha=0.3, linestyle=':')

    plt.tight_layout(rect=[0, 0, 1, 0.96])

    buf = io.BytesIO()
    fig.savefig(buf, format='png', dpi=100, bbox_inches='tight')
    buf.seek(0)
    img_base64 = base64.b64encode(buf.read()).decode('utf-8')
    plt.close(fig)
    buf.close()

    return img_base64
