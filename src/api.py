"""
API端点 - 医院医保结算SPC异常检测系统
提供分析相关的API接口
"""

from pathlib import Path
from typing import Optional, List

from fastapi import APIRouter, File, Form, UploadFile, HTTPException
from fastapi.responses import JSONResponse

from src.analyzer import run_spc_analysis
from src.data_generator import generate_normal_department_data, inject_all
from src.data_loader import load_from_csv
from src.ledger_generator import generate_ledger
from src.visualizer import chart_to_base64
from src.report_exporter import export_ledger_csv, export_analysis_json

# 创建路由
router = APIRouter()

# 获取项目根目录（需要运行时设置）
BASE_DIR: Optional[Path] = None
DATA_OUTPUT_DIR: Optional[Path] = None


def set_base_dir(base_dir: Path):
    """设置基础目录"""
    global BASE_DIR, DATA_OUTPUT_DIR
    BASE_DIR = base_dir
    DATA_OUTPUT_DIR = BASE_DIR / "data" / "output"
    DATA_OUTPUT_DIR.mkdir(parents=True, exist_ok=True)


def _format_ledger_item(item: dict) -> dict:
    """
    格式化台账条目以适配前端

    前端期望的格式:
    {
        "name": "科室/医生名",
        "type": "mean_shift/variance_increase/trend",
        "months": "2024-01、2024-02",
        "shift_degree": 0.35,
        "severity": "red/yellow/blue",
        "p_value": 0.0012
    }
    """
    return {
        "name": item.get("科室/医生", ""),
        "type": _convert_type_to_english(item.get("异常类型", "")),
        "months": item.get("涉及月份", ""),
        "shift_degree": _parse_shift_degree(item.get("偏移程度", "0")),
        "severity": _convert_severity_to_english(item.get("严重等级", "蓝")),
        "p_value": _parse_p_value(item.get("P值", "—"))
    }


def _convert_type_to_english(type_name: str) -> str:
    """异常类型中文转英文"""
    mapping = {
        "均值漂移": "mean_shift",
        "方差增大": "variance_increase",
        "趋势异常": "trend"
    }
    return mapping.get(type_name, type_name)


def _convert_severity_to_english(severity_name: str) -> str:
    """严重等级中文转英文"""
    mapping = {
        "红": "red",
        "黄": "yellow",
        "蓝": "blue"
    }
    return mapping.get(severity_name, severity_name)


def _parse_shift_degree(shift_str) -> float:
    """解析偏移程度字符串为浮点数"""
    if isinstance(shift_str, (int, float)):
        return float(shift_str)
    # 移除 % 符号
    s = str(shift_str).replace('%', '').replace('+', '')
    try:
        return float(s) / 100  # 转为小数
    except (ValueError, TypeError):
        return 0.0


def _parse_p_value(p_str: str) -> Optional[float]:
    """解析P值字符串为浮点数"""
    if p_str == "—" or not p_str:
        return None
    try:
        return float(p_str)
    except (ValueError, TypeError):
        return None


def _generate_charts_for_departments(dept_stats, result) -> List[dict]:
    """
    为所有科室生成控制图Base64

    参数:
        dept_stats: 科室统计数据列表
        result: SPC分析结果

    返回:
        控制图Base64列表
    """
    charts = []
    for dept in dept_stats:
        if dept.department_name not in result.control_limits:
            continue
        if dept.get_n() < 2:
            continue

        limits = result.control_limits[dept.department_name]
        x_bar_limits = (limits.x_bar_ucl, limits.x_bar_cl, limits.x_bar_lcl)
        r_limits = (limits.r_ucl, limits.r_cl, limits.r_lcl)
        dept_anomalies = [a for a in result.anomalies if a.department_name == dept.department_name]

        try:
            chart_base64 = chart_to_base64(dept, x_bar_limits, r_limits, dept_anomalies)
            charts.append({
                "department": dept.department_name,
                "image": chart_base64
            })
        except Exception:
            continue

    return charts


@router.post("/analyze", response_class=JSONResponse)
async def analyze(
    file: UploadFile = File(...),
    by_doctor: bool = Form(False)
):
    """
    分析上传的CSV文件

    参数:
        file: 上传的CSV文件
        by_doctor: 是否按医生维度分析

    返回:
        JSON: {
            summary: 分析摘要,
            ledger: 台账列表,
            charts: 控制图Base64列表,
            download_urls: 下载链接
        }
    """
    if DATA_OUTPUT_DIR is None:
        raise HTTPException(status_code=500, detail="系统未正确初始化")

    # 检查文件类型
    if not file.filename.endswith('.csv'):
        raise HTTPException(status_code=400, detail="只支持CSV文件")

    # 保存上传文件
    temp_csv_path = DATA_OUTPUT_DIR / "temp_upload.csv"
    try:
        content = await file.read()
        # 检测编码
        try:
            text = content.decode('utf-8')
        except UnicodeDecodeError:
            text = content.decode('gbk')

        with open(temp_csv_path, 'w', encoding='utf-8') as f:
            f.write(text)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"文件保存失败: {str(e)}")

    # 加载数据
    try:
        dept_stats = load_from_csv(str(temp_csv_path), by_doctor=by_doctor)
        if not dept_stats:
            raise HTTPException(status_code=400, detail="未能解析到任何科室/医生数据")
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"数据加载失败: {str(e)}")
    finally:
        # 清理临时文件
        if temp_csv_path.exists():
            temp_csv_path.unlink()

    # 执行SPC分析
    result = run_spc_analysis(dept_stats)

    # 生成台账
    ledger = generate_ledger(result.anomalies)

    # 生成控制图Base64
    charts = _generate_charts_for_departments(dept_stats, result)

    # 导出文件
    ledger_csv_path = DATA_OUTPUT_DIR / "upload_ledger.csv"
    export_ledger_csv(ledger, str(ledger_csv_path))

    report_json_path = DATA_OUTPUT_DIR / "upload_report.json"
    export_analysis_json(result, str(report_json_path))

    return {
        "summary": result.summary,
        "ledger": [_format_ledger_item(item) for item in ledger],
        "charts": charts,
        "download_urls": {
            "ledger_csv": "/api/download/ledger?format=csv&source=upload",
            "report_json": "/api/download/report?format=json&source=upload",
            "ledger_pdf": "/api/download/ledger?format=pdf&source=upload",
            "report_pdf": "/api/download/report?format=pdf&source=upload"
        }
    }


@router.get("/demo", response_class=JSONResponse)
async def demo_analysis():
    """
    演示模式：使用内置模拟数据进行分析

    返回:
        JSON: 完整的分析结果（含台账、控制图、摘要）
    """
    if DATA_OUTPUT_DIR is None:
        raise HTTPException(status_code=500, detail="系统未正确初始化")

    # 生成模拟数据
    dept_stats = generate_normal_department_data(n_departments=10, n_months=24, seed=42)
    dept_stats = inject_all(dept_stats, seed=42)

    # 执行SPC分析
    result = run_spc_analysis(dept_stats)

    # 生成台账
    ledger = generate_ledger(result.anomalies)

    # 生成控制图Base64
    charts = _generate_charts_for_departments(dept_stats, result)

    # 导出文件
    ledger_csv_path = DATA_OUTPUT_DIR / "demo_ledger.csv"
    export_ledger_csv(ledger, str(ledger_csv_path))

    report_json_path = DATA_OUTPUT_DIR / "demo_report.json"
    export_analysis_json(result, str(report_json_path))

    return {
        "summary": result.summary,
        "ledger": [_format_ledger_item(item) for item in ledger],
        "charts": charts,
        "download_urls": {
            "ledger_csv": "/api/download/ledger?format=csv&source=demo",
            "report_json": "/api/download/report?format=json&source=demo",
            "ledger_pdf": "/api/download/ledger?format=pdf&source=demo",
            "report_pdf": "/api/download/report?format=pdf&source=demo"
        }
    }


@router.get("/download/ledger")
async def download_ledger(format: str = "csv", source: str = "upload"):
    """
    下载台账文件

    参数:
        format: 文件格式（csv/json/pdf）
        source: 数据来源（demo/upload）

    返回:
        CSV/JSON/PDF文件
    """
    if DATA_OUTPUT_DIR is None:
        raise HTTPException(status_code=500, detail="系统未正确初始化")

    if format == "csv":
        if source == "demo":
            file_path = DATA_OUTPUT_DIR / "demo_ledger.csv"
        else:
            file_path = DATA_OUTPUT_DIR / "upload_ledger.csv"

        if not file_path.exists():
            raise HTTPException(status_code=404, detail="文件不存在，请先运行分析")

        from fastapi.responses import FileResponse
        return FileResponse(
            path=file_path,
            filename="异常台账.csv",
            media_type="text/csv"
        )

    elif format == "json":
        if source == "demo":
            file_path = DATA_OUTPUT_DIR / "demo_report.json"
        else:
            file_path = DATA_OUTPUT_DIR / "upload_report.json"

        if not file_path.exists():
            raise HTTPException(status_code=404, detail="文件不存在，请先运行分析")

        from fastapi.responses import FileResponse
        return FileResponse(
            path=file_path,
            filename="分析报告.json",
            media_type="application/json"
        )

    elif format == "pdf":
        # 生成PDF格式的台账
        import json
        from datetime import datetime

        if source == "demo":
            ledger_csv_path = DATA_OUTPUT_DIR / "demo_ledger.csv"
            report_json_path = DATA_OUTPUT_DIR / "demo_report.json"
        else:
            ledger_csv_path = DATA_OUTPUT_DIR / "upload_ledger.csv"
            report_json_path = DATA_OUTPUT_DIR / "upload_report.json"

        if not ledger_csv_path.exists():
            raise HTTPException(status_code=404, detail="请先运行分析生成台账")

        # 读取台账CSV
        import csv
        ledger = []
        with open(ledger_csv_path, 'r', encoding='utf-8-sig') as f:
            reader = csv.DictReader(f)
            for row in reader:
                ledger.append(row)

        # 读取报告JSON获取摘要
        summary = {"total_departments": 0, "total_anomalies": len(ledger),
                   "anomaly_by_severity": {"red": 0, "yellow": 0, "blue": 0},
                   "anomaly_by_type": {"mean_shift": 0, "variance_increase": 0, "trend": 0}}
        if report_json_path.exists():
            with open(report_json_path, 'r', encoding='utf-8') as f:
                report = json.load(f)
                summary = report.get("summary", summary)
                # 转换英文key到中文
                if "anomaly_by_severity" in summary:
                    sev = summary["anomaly_by_severity"]
                    summary["anomaly_by_severity"] = {
                        "red": sev.get("red", 0),
                        "yellow": sev.get("yellow", 0),
                        "blue": sev.get("blue", 0)
                    }

        # 格式化台账数据用于PDF
        type_mapping = {"均值漂移": "均值漂移", "方差增大": "方差增大", "趋势异常": "趋势异常"}
        severity_mapping = {"红": "红牌", "黄": "黄牌", "蓝": "蓝牌"}

        formatted_ledger = []
        for item in ledger:
            item_type = item.get("异常类型", "")
            item_severity = item.get("严重等级", "")
            formatted_ledger.append({
                "name": item.get("科室/医生", ""),
                "type": _convert_type_to_english(item_type),
                "type_display": type_mapping.get(item_type, item_type),
                "months": item.get("涉及月份", ""),
                "shift_degree": _parse_shift_degree(item.get("偏移程度", "0")),
                "shift_degree_display": item.get("偏移程度", "0"),
                "severity": _convert_severity_to_english(item_severity),
                "severity_display": severity_mapping.get(item_severity, item_severity),
                "p_value": _parse_p_value(item.get("P值", "—")),
                "p_value_display": item.get("P值", "—")
            })

        # 渲染HTML模板
        from jinja2 import Environment, FileSystemLoader

        template_dir = BASE_DIR / "templates"
        env = Environment(loader=FileSystemLoader(str(template_dir)))
        template = env.get_template("ledger_pdf.html")

        html_content = template.render(
            ledger=formatted_ledger,
            summary=summary,
            generated_at=datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        )

        # 生成PDF
        pdf_path = DATA_OUTPUT_DIR / f"{source}_ledger.pdf"
        try:
            from weasyprint import HTML as WeasyHTML
            WeasyHTML(string=html_content).write_pdf(pdf_path)
        except Exception:
            # 如果weasyprint失败，返回HTML格式
            from fastapi.responses import HTMLResponse
            return HTMLResponse(content=html_content, media_type="text/html")

        from fastapi.responses import FileResponse
        return FileResponse(
            path=pdf_path,
            filename="异常台账.pdf",
            media_type="application/pdf"
        )

    else:
        raise HTTPException(status_code=400, detail="不支持的格式，支持：csv/json/pdf")


@router.get("/download/report")
async def download_report(format: str = "json", source: str = "upload"):
    """
    下载完整分析报告

    参数:
        format: 文件格式（csv/json/pdf）
        source: 数据来源（demo/upload）

    返回:
        CSV/JSON/PDF文件
    """
    if DATA_OUTPUT_DIR is None:
        raise HTTPException(status_code=500, detail="系统未正确初始化")

    if format == "csv":
        if source == "demo":
            file_path = DATA_OUTPUT_DIR / "demo_ledger.csv"
        else:
            file_path = DATA_OUTPUT_DIR / "upload_ledger.csv"

        if not file_path.exists():
            raise HTTPException(status_code=404, detail="文件不存在，请先运行分析")

        from fastapi.responses import FileResponse
        return FileResponse(
            path=file_path,
            filename="异常台账.csv",
            media_type="text/csv"
        )

    elif format == "json":
        if source == "demo":
            file_path = DATA_OUTPUT_DIR / "demo_report.json"
        else:
            file_path = DATA_OUTPUT_DIR / "upload_report.json"

        if not file_path.exists():
            raise HTTPException(status_code=404, detail="文件不存在，请先运行分析")

        from fastapi.responses import FileResponse
        return FileResponse(
            path=file_path,
            filename="分析报告.json",
            media_type="application/json"
        )

    elif format == "pdf":
        # 生成PDF格式的完整报告（台账+图表说明）
        import json
        from datetime import datetime

        if source == "demo":
            ledger_csv_path = DATA_OUTPUT_DIR / "demo_ledger.csv"
            report_json_path = DATA_OUTPUT_DIR / "demo_report.json"
        else:
            ledger_csv_path = DATA_OUTPUT_DIR / "upload_ledger.csv"
            report_json_path = DATA_OUTPUT_DIR / "upload_report.json"

        if not report_json_path.exists():
            raise HTTPException(status_code=404, detail="请先运行分析生成报告")

        # 读取报告JSON
        with open(report_json_path, 'r', encoding='utf-8') as f:
            report = json.load(f)

        # 读取台账CSV
        import csv
        ledger = []
        if ledger_csv_path.exists():
            with open(ledger_csv_path, 'r', encoding='utf-8-sig') as f:
                reader = csv.DictReader(f)
                for row in reader:
                    ledger.append(row)

        summary = report.get("summary", {})

        # 格式化台账数据用于PDF
        type_mapping = {"均值漂移": "均值漂移", "方差增大": "方差增大", "趋势异常": "趋势异常"}
        severity_mapping = {"红": "红牌", "黄": "黄牌", "蓝": "蓝牌"}

        formatted_ledger = []
        for item in ledger:
            item_type = item.get("异常类型", "")
            item_severity = item.get("严重等级", "")
            formatted_ledger.append({
                "name": item.get("科室/医生", ""),
                "type": _convert_type_to_english(item_type),
                "type_display": type_mapping.get(item_type, item_type),
                "months": item.get("涉及月份", ""),
                "shift_degree": _parse_shift_degree(item.get("偏移程度", "0")),
                "shift_degree_display": item.get("偏移程度", "0"),
                "severity": _convert_severity_to_english(item_severity),
                "severity_display": severity_mapping.get(item_severity, item_severity),
                "p_value": _parse_p_value(item.get("P值", "—")),
                "p_value_display": item.get("P值", "—")
            })

        # 渲染HTML模板
        from jinja2 import Environment, FileSystemLoader

        template_dir = BASE_DIR / "templates"
        env = Environment(loader=FileSystemLoader(str(template_dir)))
        template = env.get_template("ledger_pdf.html")

        html_content = template.render(
            ledger=formatted_ledger,
            summary=summary,
            generated_at=datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        )

        # 生成PDF
        pdf_path = DATA_OUTPUT_DIR / f"{source}_report.pdf"
        try:
            from weasyprint import HTML as WeasyHTML
            WeasyHTML(string=html_content).write_pdf(pdf_path)
        except Exception:
            # 如果weasyprint失败，返回HTML格式
            from fastapi.responses import HTMLResponse
            return HTMLResponse(content=html_content, media_type="text/html")

        from fastapi.responses import FileResponse
        return FileResponse(
            path=pdf_path,
            filename="分析报告.pdf",
            media_type="application/pdf"
        )

    else:
        raise HTTPException(status_code=400, detail="不支持的格式，支持：csv/json/pdf")
