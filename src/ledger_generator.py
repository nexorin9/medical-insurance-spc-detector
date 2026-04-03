"""
台账生成器 - 医院医保结算异常检测系统
将 SPC 异常检测结果转换为中式台账格式
"""

from typing import List, Dict
from src.models import AnomalyResult, AnomalyType, SeverityLevel


# 严重等级阈值（基于偏移程度百分比）
SEVERITY_THRESHOLDS = {
    SeverityLevel.RED: 30.0,      # 超出控制限30%以上
    SeverityLevel.YELLOW: 10.0,   # 10-30%
    # 10%以内为蓝
}

# 异常类型中文名称映射
ANOMALY_TYPE_NAMES = {
    AnomalyType.MEAN_SHIFT: "均值漂移",
    AnomalyType.VARIANCE_INCREASE: "方差增大",
    AnomalyType.TREND: "趋势异常",
}

# 严重等级中文名称映射
SEVERITY_NAMES = {
    SeverityLevel.RED: "红",
    SeverityLevel.YELLOW: "黄",
    SeverityLevel.BLUE: "蓝",
}


def calculate_severity(anomaly_result: AnomalyResult) -> SeverityLevel:
    """
    根据偏移程度计算严重等级

    规则:
        - 超出控制限30%以上：红
        - 超出控制限10-30%：黄
        - 超出控制限10%以内：蓝

    参数:
        anomaly_result: 异常结果对象

    返回:
        SeverityLevel: 严重等级枚举值
    """
    shift_degree = abs(anomaly_result.shift_degree)

    if shift_degree >= SEVERITY_THRESHOLDS[SeverityLevel.RED]:
        return SeverityLevel.RED
    elif shift_degree >= SEVERITY_THRESHOLDS[SeverityLevel.YELLOW]:
        return SeverityLevel.YELLOW
    else:
        return SeverityLevel.BLUE


def format_ledger_row(result: AnomalyResult) -> Dict:
    """
    格式化单条台账记录

    台账列：
        - 科室/医生: department_name
        - 异常类型: anomaly_type（中文）
        - 涉及月份: involved_months（逗号分隔字符串）
        - 偏移程度: shift_degree（百分比格式）
        - 严重等级: severity（红/黄/蓝）
        - P值: p_value

    参数:
        result: 异常结果对象

    返回:
        Dict: 台账行数据字典
    """
    # 确保严重等级是最新的（基于当前偏移程度计算）
    severity = calculate_severity(result)

    # 格式化涉及月份
    months_str = "、".join(result.involved_months) if result.involved_months else "未知"

    # 格式化偏移程度
    shift_str = f"{result.shift_degree:+.1f}%" if result.shift_degree != 0 else "—"

    # 格式化P值
    p_value_str = f"{result.p_value:.4f}" if result.p_value > 0 else "—"

    # 异常类型中文名
    anomaly_type_name = ANOMALY_TYPE_NAMES.get(result.anomaly_type, str(result.anomaly_type))

    return {
        "科室/医生": result.department_name,
        "异常类型": anomaly_type_name,
        "涉及月份": months_str,
        "偏移程度": shift_str,
        "严重等级": SEVERITY_NAMES.get(severity, str(severity)),
        "P值": p_value_str,
    }


def generate_ledger(anomaly_results: List[AnomalyResult]) -> List[Dict]:
    """
    将异常结果列表转换为中式台账格式

    参数:
        anomaly_results: 异常结果列表

    返回:
        List[Dict]: 台账数据列表，每条记录为一个字典
    """
    if not anomaly_results:
        return []

    # 按科室名和异常类型排序，便于阅读
    sorted_results = sorted(
        anomaly_results,
        key=lambda x: (x.department_name, x.anomaly_type.value)
    )

    ledger = []
    for result in sorted_results:
        row = format_ledger_row(result)
        ledger.append(row)

    return ledger


def get_ledger_summary(ledger: List[Dict]) -> Dict:
    """
    生成台账汇总信息

    参数:
        ledger: 台账数据列表

    返回:
        Dict: 汇总信息字典
    """
    if not ledger:
        return {
            "total_count": 0,
            "by_severity": {"红": 0, "黄": 0, "蓝": 0},
            "by_type": {"均值漂移": 0, "方差增大": 0, "趋势异常": 0},
        }

    by_severity = {"红": 0, "黄": 0, "蓝": 0}
    by_type = {"均值漂移": 0, "方差增大": 0, "趋势异常": 0}

    for row in ledger:
        severity = row.get("严重等级", "蓝")
        anomaly_type = row.get("异常类型", "")

        if severity in by_severity:
            by_severity[severity] += 1
        if anomaly_type in by_type:
            by_type[anomaly_type] += 1

    return {
        "total_count": len(ledger),
        "by_severity": by_severity,
        "by_type": by_type,
    }
