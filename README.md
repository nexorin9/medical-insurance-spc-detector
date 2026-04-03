# MedicalInsuranceSPCDetector

用统计过程控制（SPC）检测医院医保结算异常行为。

## 项目简介

基于 X-bar/R 控制图，发现科室/医生级别的结算均值漂移、方差异常和趋势异常，输出 Ledger 式异常清单，贴近中式台账表达习惯。

## 功能特性

- **SPC 控制图分析**：X-bar 图和 R 图检测结算数据异常
- **三类异常检测**：均值漂移、方差增大、趋势异常
- **中式台账输出**：符合国内医院管理习惯的异常清单格式
- **多种数据源支持**：CSV 文件导入或内置模拟数据演示
- **可视化控制图**：PNG 格式控制图输出
- **CLI 和 Web 双入口**：命令行和浏览器均可使用

## 安装

```bash
pip install -r requirements.txt
```

## 使用方法

### CLI 使用

```bash
# 使用演示数据（生成台账CSV、控制图PNG、JSON报告）
python -m src.cli analyze --demo --output data/output/ --format all

# 分析 CSV 文件
python -m src.cli analyze --input data/sample_department_stats.csv --output data/output/ --format all

# 仅生成台账CSV
python -m src.cli analyze --demo --output data/output/ --format csv

# 仅生成控制图PNG
python -m src.cli analyze --demo --output data/output/ --format png
```

**CLI 参数说明：**

| 参数 | 说明 |
|------|------|
| --demo | 使用内置模拟数据演示 |
| --input | 输入 CSV 文件路径 |
| --output | 输出目录路径 |
| --format | 输出格式：png/csv/json/all |

### Web 界面

```bash
cd medical-insurance-spc-detector
uvicorn src.main:app --reload --host 0.0.0.0 --port 8000
```

然后访问 http://localhost:8000

**Web 操作流程：**

1. 首页上传 CSV 文件（或点击「演示模式」使用内置数据）
2. 点击「开始分析」按钮
3. 查看分析结果：台账表格、控制图
4. 可下载 CSV/PDF/JSON 格式报告

### Python API 调用

```python
from src.analyzer import run_spc_analysis
from src.data_loader import load_from_csv
from src.ledger_generator import generate_ledger

# 加载数据
dept_stats = load_from_csv("data/sample_department_stats.csv")

# 执行 SPC 分析
result = run_spc_analysis(dept_stats)

# 生成台账
ledger = generate_ledger(result.anomalies)
print(f"发现 {len(ledger)} 条异常")
```

## 截图展示

### 控制图示例

每个科室生成一张 X-bar/R 组合控制图：

![控制图示例](data/output/control_chart_心内科.png)

*上图：心内科结算控制图，红色点表示异常点*

### 台账导出示例

台账 CSV 文件采用 UTF-8-BOM 编码，直接用 Excel 打开无乱码：

| 科室/医生 | 异常类型 | 涉及月份 | 偏移程度 | 严重等级 | P值 |
|-----------|----------|----------|----------|----------|-----|
| 心内科 | 均值漂移 | 2024-07、2024-08 | +35% | 红 | 0.001 |
| 呼吸科 | 趋势异常 | 2024-01~2024-07 | +28% | 黄 | 0.023 |

### Web 界面示例

![Web界面](docs/screenshot_web.png)

*系统首页：拖拽上传 CSV 文件或使用演示模式*

## 项目结构

```
medical-insurance-spc-detector/
├── src/
│   ├── models.py          # 数据模型
│   ├── spc_engine.py      # SPC 控制限计算
│   ├── anomaly_detector.py # 异常检测
│   ├── analyzer.py        # SPC 分析主流程
│   ├── data_generator.py  # 模拟数据生成
│   ├── data_loader.py     # CSV 导入
│   ├── ledger_generator.py # 台账生成
│   ├── visualizer.py      # 控制图可视化
│   ├── report_exporter.py # 报告导出
│   ├── cli.py             # CLI 入口
│   ├── main.py            # FastAPI 主应用
│   └── api.py             # API 端点
├── templates/             # HTML 模板
├── static/                # 静态资源
├── data/                  # 示例数据
└── tests/                 # 单元测试
```

## API 接口

系统提供 RESTful API 接口，基础地址：`http://localhost:8000`

### 健康检查

```
GET /health
```

返回服务状态：

```json
{
  "status": "ok",
  "service": "MedicalInsuranceSPCDetector"
}
```

### 演示模式

```
GET /api/demo
```

使用内置模拟数据（10个科室×24个月，含预设异常）进行分析，返回完整分析结果：

```json
{
  "summary": { "total_anomalies": 5, ... },
  "ledger": [{ "name": "心内科", "type": "mean_shift", ... }],
  "charts": [{ "department": "心内科", "image": "base64..." }],
  "download_urls": { "ledger_csv": "/api/download/ledger?format=csv&source=demo", ... }
}
```

### 文件分析

```
POST /api/analyze
Content-Type: multipart/form-data
```

上传 CSV 文件进行分析：

| 参数 | 类型 | 说明 |
|------|------|------|
| file | File | CSV 文件（必需） |
| by_doctor | bool | 是否按医生维度分析（可选，默认 false） |

返回格式同 `/api/demo`。

### CSV 格式要求

上传的 CSV 文件需包含以下字段：

| 字段 | 说明 |
|------|------|
| hospital | 医院名称 |
| department | 科室名称 |
| doctor | 医生姓名（可选） |
| month | 月份（YYYY-MM 格式） |
| count | 结算笔数 |
| total_amount | 总金额 |

### 台账下载

```
GET /api/download/ledger?format={csv|json|pdf}&source={demo|upload}
```

下载分析台账：

| 参数 | 说明 |
|------|------|
| format | 文件格式：csv、json、pdf |
| source | 数据来源：demo（演示数据）、upload（上传文件） |

### 报告下载

```
GET /api/download/report?format={csv|json|pdf}&source={demo|upload}
```

下载完整分析报告（含原始数据、控制限、异常结果）：

## 异常检测说明

| 异常类型 | 说明 | 检测方法 |
|---------|------|---------|
| 均值漂移 | 结算均值超出控制限 | X-bar 图 UCL/LCL |
| 方差增大 | 结算波动超出正常范围 | R 图 UCL |
| 趋势异常 | 连续7点上升或下降 | 趋势检测算法 |

## 严重等级

- **红色**：超出控制限 30% 以上
- **黄色**：超出控制限 10%-30%
- **蓝色**：接近控制限 10% 以内

## 技术栈

- Python 3.8+
- FastAPI + Uvicorn
- NumPy + SciPy
- Matplotlib
- Bootstrap 5

---

## 支持作者

如果您觉得这个项目对您有帮助，欢迎打赏支持！
Wechat:gdgdmp
![Buy Me a Coffee](buymeacoffee.png)

**Buy me a coffee (crypto)**

| 币种 | 地址 |
|------|------|
| BTC | `bc1qc0f5tv577z7yt59tw8sqaq3tey98xehy32frzd` |
| ETH / USDT | `0x3b7b6c47491e4778157f0756102f134d05070704` |
| SOL | `6Xuk373zc6x6XWcAAuqvbWW92zabJdCmN3CSwpsVM6sd` |
