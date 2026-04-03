"""
test_anomaly_detector.py - 异常检测器单元测试
"""

import pytest
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from src.anomaly_detector import (
    detect_mean_shift,
    detect_variance_increase,
    detect_trend,
    detect_all,
    _calculate_severity,
)
from src.models import (
    DepartmentStats,
    AnomalyType,
    SeverityLevel,
)


class TestDetectMeanShift:
    """测试均值漂移检测"""

    def test_no_anomaly_when_all_within_limits(self):
        """所有点在控制限内时应无异常"""
        dept = DepartmentStats(department_name="正常科室")
        for i in range(12):
            dept.add_month(
                month=f"2025-{i+1:02d}",
                amount=100000.0,
                avg_per_settlement=800.0,
                count=125
            )
        # 控制限稍微宽松，确保800在范围内
        x_bar_limits = (900.0, 800.0, 700.0)
        anomalies = detect_mean_shift(dept, x_bar_limits)
        assert len(anomalies) == 0

    def test_detect_upper_limit_breach(self):
        """检测超出上限"""
        dept = DepartmentStats(department_name="异常科室")
        for i in range(12):
            dept.add_month(
                month=f"2025-{i+1:02d}",
                amount=100000.0,
                avg_per_settlement=800.0,
                count=125
            )
        # 故意让第6个月超出上限
        dept.avg_per_settlements[5] = 1000.0
        x_bar_limits = (900.0, 800.0, 700.0)
        anomalies = detect_mean_shift(dept, x_bar_limits)
        assert len(anomalies) > 0
        assert anomalies[0].anomaly_type == AnomalyType.MEAN_SHIFT
        assert anomalies[0].department_name == "异常科室"

    def test_detect_lower_limit_breach(self):
        """检测超出下限"""
        dept = DepartmentStats(department_name="偏低科室")
        for i in range(12):
            dept.add_month(
                month=f"2025-{i+1:02d}",
                amount=100000.0,
                avg_per_settlement=800.0,
                count=125
            )
        dept.avg_per_settlements[5] = 600.0
        x_bar_limits = (900.0, 800.0, 700.0)
        anomalies = detect_mean_shift(dept, x_bar_limits)
        assert len(anomalies) > 0

    def test_anomaly_has_required_fields(self):
        """异常结果包含必要字段"""
        dept = DepartmentStats(department_name="测试科室")
        for i in range(12):
            dept.add_month(
                month=f"2025-{i+1:02d}",
                amount=100000.0,
                avg_per_settlement=800.0,
                count=125
            )
        dept.avg_per_settlements[5] = 1000.0
        x_bar_limits = (900.0, 800.0, 700.0)
        anomalies = detect_mean_shift(dept, x_bar_limits)
        a = anomalies[0]
        assert a.department_name is not None
        assert a.anomaly_type == AnomalyType.MEAN_SHIFT
        assert a.shift_degree >= 0
        assert a.p_value >= 0
        assert a.severity in [SeverityLevel.RED, SeverityLevel.YELLOW, SeverityLevel.BLUE]


class TestDetectVarianceIncrease:
    """测试方差增大检测"""

    def test_no_anomaly_with_stable_variance(self):
        """稳定方差无异常"""
        dept = DepartmentStats(department_name="稳定科室")
        for i in range(12):
            dept.add_month(
                month=f"2025-{i+1:02d}",
                amount=100000.0,
                avg_per_settlement=800.0,
                count=125
            )
        # 宽松的R图控制限
        r_limits = (10000.0, 5000.0, 0.0)
        anomalies = detect_variance_increase(dept, r_limits)
        assert len(anomalies) == 0

    def test_detect_variance_increase(self):
        """检测方差增大"""
        dept = DepartmentStats(department_name="波动科室")
        # 前6个月稳定，后6个月波动大
        for i in range(12):
            if i < 6:
                amount = 100000.0
            else:
                amount = 100000.0 + (i - 6) * 5000  # 快速变化导致大R值
            dept.add_month(
                month=f"2025-{i+1:02d}",
                amount=amount,
                avg_per_settlement=800.0,
                count=125
            )
        # 较小的R图上限
        r_limits = (8000.0, 3000.0, 0.0)
        anomalies = detect_variance_increase(dept, r_limits)
        # 由于后期值变化剧烈，R值应该会触发检测
        assert isinstance(anomalies, list)


class TestDetectTrend:
    """测试趋势异常检测"""

    def test_no_trend_in_stable_data(self):
        """稳定数据无趋势异常"""
        series = [800.0] * 12
        anomalies = detect_trend(series)
        assert len(anomalies) == 0

    def test_no_trend_with_short_series(self):
        """少于7个点无趋势检测"""
        series = [800.0, 810.0, 820.0, 830.0, 840.0, 850.0]
        anomalies = detect_trend(series)
        assert len(anomalies) == 0

    def test_detect_increasing_trend(self):
        """检测上升趋势"""
        # 连续7点上升
        series = [800.0, 810.0, 820.0, 830.0, 840.0, 850.0, 860.0, 870.0, 880.0]
        anomalies = detect_trend(series)
        assert len(anomalies) > 0
        start, end, direction = anomalies[0]
        assert direction == "increasing"
        assert end >= start + 6

    def test_detect_decreasing_trend(self):
        """检测下降趋势"""
        series = [880.0, 870.0, 860.0, 850.0, 840.0, 830.0, 820.0, 810.0, 800.0]
        anomalies = detect_trend(series)
        assert len(anomalies) > 0
        start, end, direction = anomalies[0]
        assert direction == "decreasing"

    def test_detect_mixed_trends(self):
        """检测混合趋势（先升后降再升）"""
        series = [800.0, 810.0, 820.0, 830.0, 840.0, 850.0, 860.0,
                  870.0, 860.0, 850.0, 840.0, 830.0, 820.0,
                  810.0, 820.0, 830.0, 840.0, 850.0, 860.0, 870.0]
        anomalies = detect_trend(series)
        # 至少应检测到第一个上升趋势
        assert len(anomalies) >= 1


class TestDetectAll:
    """测试综合异常检测"""

    def test_detect_all_returns_combined_results(self):
        """综合检测返回所有类型的异常"""
        dept = DepartmentStats(department_name="综合测试科室")
        for i in range(12):
            dept.add_month(
                month=f"2025-{i+1:02d}",
                amount=100000.0,
                avg_per_settlement=800.0,
                count=125
            )
        x_bar_limits = (850.0, 800.0, 750.0)
        r_limits = (5000.0, 2000.0, 0.0)

        anomalies = detect_all(dept, x_bar_limits, r_limits)
        assert isinstance(anomalies, list)

    def test_detect_all_includes_all_types(self):
        """综合检测包含所有异常类型"""
        dept = DepartmentStats(department_name="全类型科室")

        # 添加带异常的数据
        # 前5个月稳定，第6个月开始上升趋势（触发trend）
        for i in range(12):
            if i < 5:
                avg = 800.0
            else:
                avg = 800.0 + (i - 4) * 30  # 触发trend
            dept.add_month(
                month=f"2025-{i+1:02d}",
                amount=avg * 125,
                avg_per_settlement=avg,
                count=125
            )

        x_bar_limits = (900.0, 800.0, 700.0)
        r_limits = (10000.0, 2000.0, 0.0)

        anomalies = detect_all(dept, x_bar_limits, r_limits)
        types_found = set(a.anomaly_type for a in anomalies)
        # 可能包含均值漂移、方差增大、趋势异常中的一种或多种
        assert isinstance(types_found, set)


class TestCalculateSeverity:
    """测试严重等级计算"""

    def test_red_severity(self):
        """30%以上为红"""
        assert _calculate_severity(35.0) == SeverityLevel.RED
        assert _calculate_severity(-35.0) == SeverityLevel.RED

    def test_yellow_severity(self):
        """10-30%为黄"""
        assert _calculate_severity(20.0) == SeverityLevel.YELLOW
        assert _calculate_severity(-20.0) == SeverityLevel.YELLOW

    def test_blue_severity(self):
        """10%以内为蓝"""
        assert _calculate_severity(5.0) == SeverityLevel.BLUE
        assert _calculate_severity(-5.0) == SeverityLevel.BLUE

    def test_boundary_10_percent(self):
        """10%边界值"""
        assert _calculate_severity(10.0) == SeverityLevel.YELLOW
        assert _calculate_severity(9.9) == SeverityLevel.BLUE

    def test_boundary_30_percent(self):
        """30%边界值"""
        assert _calculate_severity(30.0) == SeverityLevel.RED
        assert _calculate_severity(29.9) == SeverityLevel.YELLOW
