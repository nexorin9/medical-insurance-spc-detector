"""
报告导出器 - 医院医保结算异常检测系统
将分析结果导出为CSV、JSON等格式
"""

import csv
import json
from pathlib import Path
from typing import List, Dict, Any

from .models import AnalysisResult
from .ledger_generator import generate_ledger


class ExportError(Exception):
    """导出异常"""
    pass


def export_ledger_csv(ledger: List[Dict], output_path: str) -> None:
    """
    将台账数据导出为CSV文件（UTF-8-BOM编码，便于Excel打开）

    CSV列：
        - 科室/医生
        - 异常类型
        - 涉及月份
        - 偏移程度
        - 严重等级
        - P值

    参数:
        ledger: 台账数据列表（由 generate_ledger() 生成）
        output_path: 输出文件路径

    异常:
        ExportError: 导出失败时抛出
    """
    if not ledger:
        # 即使为空也创建文件，只写表头
        ledger = []

    output_path_obj = Path(output_path)

    # 确保输出目录存在
    output_path_obj.parent.mkdir(parents=True, exist_ok=True)

    try:
        # UTF-8-BOM 编码：Excel 打开 CSV 文件时能正确识别中文
        with open(output_path_obj, 'w', encoding='utf-8-sig', newline='') as f:
            fieldnames = ['科室/医生', '异常类型', '涉及月份', '偏移程度', '严重等级', 'P值']
            writer = csv.DictWriter(f, fieldnames=fieldnames)

            # 写入表头
            writer.writeheader()

            # 写入数据行
            for row in ledger:
                writer.writerow(row)
    except Exception as e:
        raise ExportError(f"导出CSV失败: {output_path}, 错误: {str(e)}")


def export_analysis_json(analysis_result: AnalysisResult, output_path: str) -> None:
    """
    将完整分析结果导出为JSON文件

    JSON结构：
        {
            "metadata": {
                "generated_at": 生成时间,
                "total_anomalies": 异常总数,
                "total_departments": 科室数量
            },
            "summary": 分析摘要,
            "departments": 科室统计数据列表,
            "control_limits": 控制限（按科室）,
            "anomalies": 异常结果列表
        }

    参数:
        analysis_result: 完整分析结果对象
        output_path: 输出文件路径

    异常:
        ExportError: 导出失败时抛出
    """
    output_path_obj = Path(output_path)

    # 确保输出目录存在
    output_path_obj.parent.mkdir(parents=True, exist_ok=True)

    try:
        # 构建 JSON 结构
        json_data: Dict[str, Any] = {
            "metadata": {
                "generated_at": analysis_result.generated_at,
                "total_anomalies": len(analysis_result.anomalies),
                "total_departments": len(analysis_result.department_stats)
            },
            "summary": analysis_result.summary,
            "departments": [
                {
                    "department_name": ds.department_name,
                    "months": ds.months,
                    "settlement_amounts": ds.settlement_amounts,
                    "avg_per_settlements": ds.avg_per_settlements,
                    "settlement_counts": ds.settlement_counts
                }
                for ds in analysis_result.department_stats
            ],
            "control_limits": {
                dept_name: limits.to_dict()
                for dept_name, limits in analysis_result.control_limits.items()
            },
            "anomalies": [
                {
                    "department_name": a.department_name,
                    "anomaly_type": a.anomaly_type.value,
                    "shift_degree": a.shift_degree,
                    "involved_months": a.involved_months,
                    "p_value": a.p_value,
                    "severity": a.severity.value,
                    "description": a.description
                }
                for a in analysis_result.anomalies
            ]
        }

        # 写入 JSON 文件（UTF-8 编码）
        with open(output_path_obj, 'w', encoding='utf-8') as f:
            json.dump(json_data, f, ensure_ascii=False, indent=2)

    except Exception as e:
        raise ExportError(f"导出JSON失败: {output_path}, 错误: {str(e)}")


def export_ledger_with_analysis(
    analysis_result: AnalysisResult,
    csv_output_path: str,
    json_output_path: str
) -> None:
    """
    同时导出台账CSV和分析结果JSON

    参数:
        analysis_result: 完整分析结果对象
        csv_output_path: CSV输出路径
        json_output_path: JSON输出路径

    异常:
        ExportError: 导出失败时抛出
    """
    # 生成台账
    ledger = generate_ledger(analysis_result.anomalies)

    # 导出CSV
    export_ledger_csv(ledger, csv_output_path)

    # 导出JSON
    export_analysis_json(analysis_result, json_output_path)
