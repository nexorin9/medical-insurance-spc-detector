"""
FastAPI主应用 - 医院医保结算SPC异常检测系统
提供Web界面和API接口
"""

from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from starlette.requests import Request

from src.api import router, set_base_dir

# 获取项目根目录
BASE_DIR = Path(__file__).resolve().parent.parent
TEMPLATES_DIR = BASE_DIR / "templates"
STATIC_DIR = BASE_DIR / "static"

# 设置API基础目录
set_base_dir(BASE_DIR)

# 创建FastAPI应用
app = FastAPI(
    title="医保结算SPC异常检测系统",
    description="基于X-bar/R控制图的医院医保结算异常行为检测",
    version="1.0.0"
)

# 注册API路由
app.include_router(router, prefix="/api")

# 配置静态文件
if STATIC_DIR.exists():
    app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

# 配置Jinja2模板
templates = Jinja2Templates(directory=str(TEMPLATES_DIR))


@app.get("/health")
async def health_check():
    """健康检查端点"""
    return {"status": "ok", "service": "MedicalInsuranceSPCDetector"}


@app.get("/", response_class=HTMLResponse)
async def index_page(request: Request):
    """返回首页"""
    return templates.TemplateResponse("index.html", {"request": request})


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
