"""
数据模型 - 医院医保结算异常检测系统
定义结算记录、科室统计、异常结果等核心数据结构
"""

from dataclasses import dataclass, field
from typing import List, Optional
from datetime import datetime
from enum import Enum


class AnomalyType(Enum):
    """异常类型枚举"""
    MEAN_SHIFT = "mean_shift"           # 均值漂移
    VARIANCE_INCREASE = "variance_increase"  # 方差增大
    TREND = "trend"                     # 趋势异常


class SeverityLevel(Enum):
    """严重等级枚举（红/黄/蓝）"""
    RED = "red"     # 超出控制限30%以上
    YELLOW = "yellow"  # 超出控制限10-30%
    BLUE = "blue"   # 超出控制限10%以内


@dataclass
class SettlementRecord:
    """
    结算记录 - 单笔医保结算明细

    属性:
        hospital_id: 医院ID
        department_id: 科室ID
        department_name: 科室名称
        doctor_id: 医生ID
        doctor_name: 医生姓名
        month: 结算月份（YYYY-MM格式）
        settlement_count: 结算笔数
        total_amount: 总金额（元）
        avg_per_settlement: 均次费用（元）
        variance: 费用方差
    """
    hospital_id: str
    department_id: str
    department_name: str
    doctor_id: Optional[str] = None
    doctor_name: Optional[str] = None
    month: str = ""  # YYYY-MM格式
    settlement_count: int = 0
    total_amount: float = 0.0
    avg_per_settlement: float = 0.0
    variance: float = 0.0

    def __post_init__(self):
        """计算均次费用（如果未提供）"""
        if self.avg_per_settlement == 0.0 and self.settlement_count > 0:
            self.avg_per_settlement = self.total_amount / self.settlement_count


@dataclass
class DepartmentStats:
    """
    科室统计 - 按科室聚合的统计数据

    属性:
        department_name: 科室名称
        months: 月份序列（有序）
        settlement_amounts: 结算金额序列（与months对应）
        avg_per_settlements: 均次费用序列（与months对应）
        settlement_counts: 结算笔数序列（与months对应）
    """
    department_name: str
    months: List[str] = field(default_factory=list)
    settlement_amounts: List[float] = field(default_factory=list)
    avg_per_settlements: List[float] = field(default_factory=list)
    settlement_counts: List[int] = field(default_factory=list)

    def add_month(self, month: str, amount: float, avg_per_settlement: float, count: int):
        """添加一个月的数据"""
        self.months.append(month)
        self.settlement_amounts.append(amount)
        self.avg_per_settlements.append(avg_per_settlement)
        self.settlement_counts.append(count)

    def get_n(self) -> int:
        """返回样本数量（月数）"""
        return len(self.months)

    def get_mean_amount(self) -> float:
        """计算平均结算金额"""
        if not self.settlement_amounts:
            return 0.0
        return sum(self.settlement_amounts) / len(self.settlement_amounts)

    def get_mean_avg_per_settlement(self) -> float:
        """计算平均均次费用"""
        if not self.avg_per_settlements:
            return 0.0
        return sum(self.avg_per_settlements) / len(self.avg_per_settlements)

    def get_r_values(self) -> List[float]:
        """计算R值序列（每组内的极差）"""
        # R图需要子组内的极差，这里用连续值的差分近似
        r_values = []
        for i in range(1, len(self.settlement_amounts)):
            r = abs(self.settlement_amounts[i] - self.settlement_amounts[i-1])
            r_values.append(r)
        return r_values


@dataclass
class AnomalyResult:
    """
    异常结果 - SPC检测出的单条异常

    属性:
        department_name: 科室/医生名称
        anomaly_type: 异常类型（mean_shift/variance_increase/trend）
        shift_degree: 偏移程度（偏离控制限的百分比）
        involved_months: 涉及的具体月份列表
        p_value: P值（统计显著性）
        severity: 严重等级（red/yellow/blue）
        description: 异常描述
    """
    department_name: str
    anomaly_type: AnomalyType
    shift_degree: float = 0.0  # 偏离控制限百分比
    involved_months: List[str] = field(default_factory=list)
    p_value: float = 0.0
    severity: SeverityLevel = SeverityLevel.BLUE
    description: str = ""

    def __str__(self) -> str:
        """返回可读字符串表示"""
        type_names = {
            AnomalyType.MEAN_SHIFT: "均值漂移",
            AnomalyType.VARIANCE_INCREASE: "方差增大",
            AnomalyType.TREND: "趋势异常"
        }
        severity_names = {
            SeverityLevel.RED: "红",
            SeverityLevel.YELLOW: "黄",
            SeverityLevel.BLUE: "蓝"
        }
        type_name = type_names.get(self.anomaly_type, str(self.anomaly_type))
        severity_name = severity_names.get(self.severity, str(self.severity))
        months_str = ", ".join(self.involved_months) if self.involved_months else "未知"
        return f"[{severity_name}] {self.department_name} - {type_name}，涉及月份：{months_str}，偏移：{self.shift_degree:.1f}%"


@dataclass
class ControlLimits:
    """
    控制限结构 - X-bar图和R图的控制限

    属性:
        x_bar_ucl: X-bar图上限
        x_bar_cl: X-bar图中心线
        x_bar_lcl: X-bar图下限
        r_ucl: R图上限
        r_cl: R图中心线
        r_lcl: R图下限
    """
    x_bar_ucl: float
    x_bar_cl: float
    x_bar_lcl: float
    r_ucl: float
    r_cl: float
    r_lcl: float

    def to_dict(self) -> dict:
        """转换为字典"""
        return {
            "x_bar": {"UCL": self.x_bar_ucl, "CL": self.x_bar_cl, "LCL": self.x_bar_lcl},
            "r": {"UCL": self.r_ucl, "CL": self.r_cl, "LCL": self.r_lcl}
        }


@dataclass
class AnalysisResult:
    """
    完整分析结果 - 包含所有分析数据

    属性:
        department_stats: 科室统计列表
        control_limits: 控制限（按科室）
        anomalies: 异常结果列表
        summary: 摘要信息
        generated_at: 生成时间
    """
    department_stats: List[DepartmentStats] = field(default_factory=list)
    control_limits: dict = field(default_factory=dict)  # {科室名: ControlLimits}
    anomalies: List[AnomalyResult] = field(default_factory=list)
    summary: dict = field(default_factory=dict)
    generated_at: str = ""

    def __post_init__(self):
        if not self.generated_at:
            self.generated_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    def get_anomaly_count_by_type(self) -> dict:
        """按类型统计异常数量"""
        counts = {t.value: 0 for t in AnomalyType}
        for a in self.anomalies:
            counts[a.anomaly_type.value] += 1
        return counts

    def get_anomaly_count_by_severity(self) -> dict:
        """按严重等级统计异常数量"""
        counts = {s.value: 0 for s in SeverityLevel}
        for a in self.anomalies:
            counts[a.severity.value] += 1
        return counts
