"""
test_spc_engine.py - SPC控制限计算引擎单元测试
"""

import pytest
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from src.spc_engine import (
    get_spc_constants,
    calc_x_bar_limits,
    calc_r_limits,
    calculate_control_limits,
    SPC_CONSTANTS,
)
from src.models import DepartmentStats, ControlLimits


class TestGetSPCConstants:
    """测试SPC常数查询"""

    def test_constants_for_n2(self):
        a2, d3, d4 = get_spc_constants(2)
        assert a2 == 1.880
        assert d3 == 0.000
        assert d4 == 3.267

    def test_constants_for_n5(self):
        a2, d3, d4 = get_spc_constants(5)
        assert a2 == 0.577
        assert d3 == 0.000
        assert d4 == 2.114

    def test_constants_for_n10(self):
        a2, d3, d4 = get_spc_constants(10)
        assert a2 == 0.308
        assert d3 == 0.223
        assert d4 == 1.777

    def test_constants_for_n25(self):
        a2, d3, d4 = get_spc_constants(25)
        assert a2 == 0.153
        assert d3 == 0.459
        assert d4 == 1.540

    def test_constants_below_min(self):
        """n < 2 时应返回 n=2 的常数"""
        a2, d3, d4 = get_spc_constants(1)
        a2_ref, d3_ref, d4_ref = get_spc_constants(2)
        assert a2 == a2_ref
        assert d3 == d3_ref
        assert d4 == d4_ref

    def test_constants_above_max(self):
        """n > 25 时应返回 n=25 的常数"""
        a2, d3, d4 = get_spc_constants(30)
        a2_ref, d3_ref, d4_ref = get_spc_constants(25)
        assert a2 == a2_ref
        assert d3 == d3_ref
        assert d4 == d4_ref


class TestCalcXBarLimits:
    """测试X-bar图控制限计算"""

    def test_x_bar_limits_basic(self):
        """测试基本的控制限计算"""
        dept = DepartmentStats(department_name="测试科室")
        # 添加12个月的稳定数据（无异常），数据有小幅变化以产生非零R值
        for i in range(12):
            dept.add_month(
                month=f"2025-{i+1:02d}",
                amount=100000.0 + i * 1000,
                avg_per_settlement=800.0 + i * 5,
                count=125
            )
        ucl, cl, lcl = calc_x_bar_limits(dept)
        # 稳定数据下，UCL > CL > LCL
        assert ucl > cl
        assert cl > lcl
        # CL应为均值附近
        assert 800 < cl < 900

    def test_x_bar_limits_insufficient_data(self):
        """数据不足时返回特殊值"""
        dept = DepartmentStats(department_name="测试科室")
        dept.add_month("2025-01", 1000.0, 800.0, 1)
        ucl, cl, lcl = calc_x_bar_limits(dept)
        # 单数据点应返回相等值
        assert ucl == cl == lcl

    def test_x_bar_limits_single_data_point(self):
        """仅有一个数据点时返回零附近的值（数据不足）"""
        dept = DepartmentStats(department_name="测试科室")
        dept.add_month("2025-01", 1000.0, 800.0, 1)
        ucl, cl, lcl = calc_x_bar_limits(dept)
        # n<2时返回(0,0,0)
        assert ucl == 0.0
        assert cl == 0.0
        assert lcl == 0.0


class TestCalcRLimits:
    """测试R图控制限计算"""

    def test_r_limits_basic(self):
        """测试R图控制限基本计算"""
        dept = DepartmentStats(department_name="测试科室")
        for i in range(12):
            dept.add_month(
                month=f"2025-{i+1:02d}",
                amount=100000.0 + (i * 1000),  # 线性增长
                avg_per_settlement=800.0,
                count=125
            )
        ucl, cl, lcl = calc_r_limits(dept)
        # R图：UCL > CL >= 0
        assert ucl >= cl
        assert cl >= 0
        assert lcl >= 0

    def test_r_limits_insufficient_data(self):
        """数据不足时"""
        dept = DepartmentStats(department_name="测试科室")
        dept.add_month("2025-01", 1000.0, 800.0, 1)
        ucl, cl, lcl = calc_r_limits(dept)
        # 无法计算R时返回0
        assert ucl == 0.0


class TestCalculateControlLimits:
    """测试完整控制限计算"""

    def test_control_limits_structure(self):
        """测试返回ControlLimits结构"""
        dept = DepartmentStats(department_name="测试科室")
        for i in range(12):
            dept.add_month(
                month=f"2025-{i+1:02d}",
                amount=100000.0 + i * 1000,
                avg_per_settlement=800.0 + i * 5,
                count=125
            )
        limits = calculate_control_limits(dept)
        assert isinstance(limits, ControlLimits)
        assert limits.x_bar_ucl > limits.x_bar_cl > limits.x_bar_lcl
        assert limits.r_ucl >= limits.r_cl >= limits.r_lcl

    def test_control_limits_to_dict(self):
        """测试ControlLimits转换为字典"""
        dept = DepartmentStats(department_name="测试科室")
        for i in range(12):
            dept.add_month(
                month=f"2025-{i+1:02d}",
                amount=100000.0 + i * 1000,
                avg_per_settlement=800.0 + i * 5,
                count=125
            )
        limits = calculate_control_limits(dept)
        d = limits.to_dict()
        assert "x_bar" in d
        assert "r" in d
        assert "UCL" in d["x_bar"]
        assert "CL" in d["x_bar"]
        assert "LCL" in d["x_bar"]


class TestSPCConstantsTable:
    """测试SPC常数表完整性"""

    def test_all_n_from_2_to_25_exist(self):
        """验证n=2到n=25的常数都存在"""
        for n in range(2, 26):
            assert n in SPC_CONSTANTS, f"Missing constants for n={n}"
            constants = SPC_CONSTANTS[n]
            assert len(constants) == 3
            a2, d3, d4 = constants
            assert 0 < a2 < 2.0  # A2应在0-2之间
            assert 0 <= d3 < 1.0  # D3应在0-1之间
            assert 1.5 < d4 < 4.0  # D4应在1.5-4之间
