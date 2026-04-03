"""
数据加载器 - 医院医保结算异常检测系统
支持从CSV文件导入结算数据，按科室或医生维度聚合
"""

import csv
from typing import List, Dict, Optional, Tuple
from pathlib import Path
from collections import defaultdict

from .models import SettlementRecord, DepartmentStats


class DataLoaderError(Exception):
    """数据加载异常"""
    pass


class ValidationError(Exception):
    """数据验证异常"""
    pass


def validate_data(data: List[SettlementRecord]) -> Tuple[bool, List[str]]:
    """
    验证结算记录数据的完整性

    参数:
        data: 结算记录列表

    返回:
        (是否通过验证, 错误信息列表)
    """
    errors = []

    if not data:
        errors.append("数据为空")
        return False, errors

    # 检查必填字段
    required_fields = ['hospital_id', 'department_name', 'month']
    for i, record in enumerate(data):
        for field in required_fields:
            if not getattr(record, field, None):
                errors.append(f"第{i+1}条记录缺少{field}")

    # 检查月份格式
    for i, record in enumerate(data):
        if record.month and not _is_valid_month(record.month):
            errors.append(f"第{i+1}条记录月份格式错误: {record.month}，期望YYYY-MM")

    # 检查数值字段
    for i, record in enumerate(data):
        if record.total_amount < 0:
            errors.append(f"第{i+1}条记录总金额为负数: {record.total_amount}")
        if record.settlement_count < 0:
            errors.append(f"第{i+1}条记录结算笔数为负数: {record.settlement_count}")
        if record.avg_per_settlement < 0:
            errors.append(f"第{i+1}条记录均次费用为负数: {record.avg_per_settlement}")

    # 检查同一科室同一月份是否有重复记录
    seen = defaultdict(list)
    for i, record in enumerate(data):
        key = (record.department_name, record.month)
        seen[key].append(i)

    for key, indices in seen.items():
        if len(indices) > 1:
            errors.append(f"科室'{key[0]}'在{key[1]}月份有{len(indices)}条重复记录")

    return len(errors) == 0, errors


def _is_valid_month(month: str) -> bool:
    """检查月份格式是否有效"""
    if not month or len(month) != 7:
        return False
    if month[4] != '-':
        return False
    try:
        year = int(month[:4])
        mon = int(month[5:])
        return 2020 <= year <= 2030 and 1 <= mon <= 12
    except ValueError:
        return False


def _parse_row(row: dict) -> Optional[SettlementRecord]:
    """
    解析CSV行为SettlementRecord

    支持的字段映射:
        hospital_id: 医院ID
        hospital: 医院（作为医院ID使用）
        department_id: 科室ID
        department: 科室（作为科室ID使用）
        department_name: 科室名称
        doctor_id: 医生ID
        doctor: 医生（作为医生ID使用）
        doctor_name: 医生姓名
        month: 月份
        count/settlement_count/笔数: 结算笔数
        total_amount/总金额/amount: 总金额
        avg_per_settlement/均次费用: 均次费用
        variance/方差: 方差
    """
    try:
        # 医院ID
        hospital_id = row.get('hospital_id') or row.get('hospital') or 'UNKNOWN_HOSPITAL'

        # 科室信息
        department_id = row.get('department_id') or row.get('department') or ''
        department_name = row.get('department_name') or row.get('department') or 'UNKNOWN_DEPT'

        # 医生信息
        doctor_id = row.get('doctor_id') or row.get('doctor') or None
        doctor_name = row.get('doctor_name') or None

        # 月份
        month = row.get('month', '').strip()

        # 结算笔数
        count_str = row.get('count') or row.get('settlement_count') or row.get('笔数', '0')
        try:
            settlement_count = max(0, int(count_str))
        except ValueError:
            settlement_count = 0

        # 总金额
        amount_str = row.get('total_amount') or row.get('总金额') or row.get('amount', '0')
        try:
            total_amount = float(amount_str)
        except ValueError:
            total_amount = 0.0

        # 均次费用
        avg_str = row.get('avg_per_settlement') or row.get('均次费用', '')
        if avg_str:
            try:
                avg_per_settlement = float(avg_str)
            except ValueError:
                # 如果均次费用未提供，从总金额和笔数计算
                avg_per_settlement = total_amount / settlement_count if settlement_count > 0 else 0.0
        else:
            avg_per_settlement = total_amount / settlement_count if settlement_count > 0 else 0.0

        # 方差
        variance_str = row.get('variance') or row.get('方差', '0')
        try:
            variance = float(variance_str)
        except ValueError:
            variance = 0.0

        return SettlementRecord(
            hospital_id=str(hospital_id),
            department_id=str(department_id),
            department_name=str(department_name),
            doctor_id=str(doctor_id) if doctor_id else None,
            doctor_name=str(doctor_name) if doctor_name else None,
            month=str(month),
            settlement_count=settlement_count,
            total_amount=total_amount,
            avg_per_settlement=avg_per_settlement,
            variance=variance
        )
    except Exception:
        return None


def _aggregate_by_department(records: List[SettlementRecord]) -> List[DepartmentStats]:
    """
    按科室维度聚合数据

    将同一科室同一月份的多条记录合并，计算总金额和总笔数
    """
    # 按 (科室, 月份) 分组
    grouped: Dict[Tuple[str, str], Dict] = defaultdict(lambda: {
        'amounts': [],
        'counts': [],
        'avgs': []
    })

    for record in records:
        key = (record.department_name, record.month)
        grouped[key]['amounts'].append(record.total_amount)
        grouped[key]['counts'].append(record.settlement_count)
        if record.avg_per_settlement > 0:
            grouped[key]['avgs'].append(record.avg_per_settlement)

    # 转换为 DepartmentStats 列表
    result: List[DepartmentStats] = []
    for (dept_name, month), data in sorted(grouped.items()):
        # 计算该科室该月的汇总数据
        total_amount = sum(data['amounts'])
        total_count = sum(data['counts'])
        avg_per_settlement = total_amount / total_count if total_count > 0 else 0.0

        # 查找或创建 DepartmentStats
        dept_stats = None
        for ds in result:
            if ds.department_name == dept_name:
                dept_stats = ds
                break

        if dept_stats is None:
            dept_stats = DepartmentStats(department_name=dept_name)
            result.append(dept_stats)

        dept_stats.add_month(month, total_amount, avg_per_settlement, total_count)

    return result


def _aggregate_by_doctor(records: List[SettlementRecord]) -> List[DepartmentStats]:
    """
    按医生维度聚合数据

    将同一医生同一月份的多条记录合并
    """
    # 按 (医生, 月份) 分组
    grouped: Dict[Tuple[str, str], Dict] = defaultdict(lambda: {
        'amounts': [],
        'counts': [],
        'avgs': []
    })

    for record in records:
        # 使用医生名作为部门名称（以便与 DepartmentStats 兼容）
        key = (record.doctor_name or record.doctor_id or 'UNKNOWN_DOCTOR', record.month)
        grouped[key]['amounts'].append(record.total_amount)
        grouped[key]['counts'].append(record.settlement_count)
        if record.avg_per_settlement > 0:
            grouped[key]['avgs'].append(record.avg_per_settlement)

    # 转换为 DepartmentStats 列表
    result: List[DepartmentStats] = []
    for (doctor_name, month), data in sorted(grouped.items()):
        total_amount = sum(data['amounts'])
        total_count = sum(data['counts'])
        avg_per_settlement = total_amount / total_count if total_count > 0 else 0.0

        # 查找或创建 DepartmentStats
        dept_stats = None
        for ds in result:
            if ds.department_name == doctor_name:
                dept_stats = ds
                break

        if dept_stats is None:
            dept_stats = DepartmentStats(department_name=doctor_name)
            result.append(dept_stats)

        dept_stats.add_month(month, total_amount, avg_per_settlement, total_count)

    return result


def load_from_csv(
    filepath: str,
    by_doctor: bool = False,
    encoding: str = 'utf-8'
) -> List[DepartmentStats]:
    """
    从CSV文件加载结算数据并转换为科室统计数据

    参数:
        filepath: CSV文件路径
        by_doctor: 是否按医生维度聚合（False则按科室维度）
        encoding: 文件编码，默认utf-8

    返回:
        DepartmentStats 列表

    CSV格式要求:
        支持以下列名（大小写不敏感）：
        - hospital, hospital_id: 医院ID
        - department, department_id, department_name: 科室
        - doctor, doctor_id, doctor_name: 医生
        - month: 月份（YYYY-MM格式）
        - count, settlement_count, 笔数: 结算笔数
        - total_amount, 总金额, amount: 总金额
        - avg_per_settlement, 均次费用: 均次费用（可选）
        - variance, 方差: 方差（可选）
    """
    path = Path(filepath)

    if not path.exists():
        raise DataLoaderError(f"文件不存在: {filepath}")

    if not path.is_file():
        raise DataLoaderError(f"路径不是文件: {filepath}")

    # 尝试不同编码
    records: List[SettlementRecord] = []

    for enc in [encoding, 'utf-8-sig', 'gbk', 'gb2312']:
        try:
            with open(path, 'r', encoding=enc) as f:
                reader = csv.DictReader(f)

                # 检查是否为空文件
                rows = list(reader)
                if not rows:
                    raise DataLoaderError(f"CSV文件为空: {filepath}")

                # 重新打开文件进行实际读取
                f.seek(0)
                reader = csv.DictReader(f)

                for row in reader:
                    # 标准化字段名（小写）
                    normalized_row = {}
                    for key, value in row.items():
                        if key:
                            normalized_row[key.lower().strip()] = value.strip()

                    record = _parse_row(normalized_row)
                    if record is not None:
                        records.append(record)

                break
        except UnicodeDecodeError:
            continue
        except Exception as e:
            if 'gbk' in [encoding, 'utf-8-sig'] or enc != 'gbk':
                continue
            raise DataLoaderError(f"读取文件失败: {filepath}, 错误: {str(e)}")

    if not records:
        raise DataLoaderError(f"未能解析任何有效记录: {filepath}")

    # 按维度聚合
    if by_doctor:
        return _aggregate_by_doctor(records)
    else:
        return _aggregate_by_department(records)


def load_and_validate_csv(
    filepath: str,
    by_doctor: bool = False,
    encoding: str = 'utf-8'
) -> Tuple[List[DepartmentStats], List[SettlementRecord], Tuple[bool, List[str]]]:
    """
    加载CSV并返回原始记录和验证结果

    参数:
        filepath: CSV文件路径
        by_doctor: 是否按医生维度聚合
        encoding: 文件编码

    返回:
        (DepartmentStats列表, 原始SettlementRecord列表, 验证结果)
    """
    # 重新实现以返回原始记录
    path = Path(filepath)

    if not path.exists():
        raise DataLoaderError(f"文件不存在: {filepath}")

    records: List[SettlementRecord] = []

    for enc in [encoding, 'utf-8-sig', 'gbk', 'gb2312']:
        try:
            with open(path, 'r', encoding=enc) as f:
                reader = csv.DictReader(f)
                rows = list(reader)

                if not rows:
                    raise DataLoaderError(f"CSV文件为空: {filepath}")

                f.seek(0)
                reader = csv.DictReader(f)

                for row in reader:
                    normalized_row = {}
                    for key, value in row.items():
                        if key:
                            normalized_row[key.lower().strip()] = value.strip()

                    record = _parse_row(normalized_row)
                    if record is not None:
                        records.append(record)

                break
        except UnicodeDecodeError:
            continue
        except Exception as e:
            if enc != 'gbk':
                continue
            raise DataLoaderError(f"读取文件失败: {filepath}, 错误: {str(e)}")

    if not records:
        raise DataLoaderError(f"未能解析任何有效记录: {filepath}")

    # 验证
    validation_result = validate_data(records)

    # 聚合
    if by_doctor:
        dept_stats = _aggregate_by_doctor(records)
    else:
        dept_stats = _aggregate_by_department(records)

    return dept_stats, records, validation_result
