# MedicalInsuranceSPCDetector

Statistical Process Control (SPC) based detection of abnormal medical insurance settlement behaviors in hospitals.

## Project Overview

Based on X-bar/R control charts, detects settlement average drift, variance anomalies, and trend anomalies at the department/doctor level, outputting ledger-style anomaly lists that align with domestic hospital management conventions.

## Features

- **SPC Control Chart Analysis**: X-bar and R charts for detecting anomalies in settlement data
- **Three Types of Anomaly Detection**: Mean shift, variance increase, trend anomaly
- **Chinese-style Ledger Output**: Anomaly list format conforming to domestic hospital management practices
- **Multiple Data Source Support**: CSV file import or built-in simulated data for demo
- **Visualized Control Charts**: PNG format control chart output
- **CLI and Web Dual Entry Points**: Available via both command line and browser

## Installation

```bash
pip install -r requirements.txt
```

## Usage

### CLI Usage

```bash
# Use demo data (generate ledger CSV, control chart PNG, JSON report)
python -m src.cli analyze --demo --output data/output/ --format all

# Analyze CSV file
python -m src.cli analyze --input data/sample_department_stats.csv --output data/output/ --format all

# Generate ledger CSV only
python -m src.cli analyze --demo --output data/output/ --format csv

# Generate control chart PNG only
python -m src.cli analyze --demo --output data/output/ --format png
```

**CLI Parameters:**

| Parameter | Description |
|-----------|-------------|
| --demo | Use built-in simulated data demo |
| --input | Input CSV file path |
| --output | Output directory path |
| --format | Output format: png/csv/json/all |

### Web Interface

```bash
cd medical-insurance-spc-detector
uvicorn src.main:app --reload --host 0.0.0.0 --port 8000
```

Then visit http://localhost:8000

**Web Operation Flow:**

1. Upload CSV file on homepage (or click "Demo Mode" to use built-in data)
2. Click "Start Analysis" button
3. View analysis results: ledger table, control charts
4. Download reports in CSV/PDF/JSON format

### Python API

```python
from src.analyzer import run_spc_analysis
from src.data_loader import load_from_csv
from src.ledger_generator import generate_ledger

# Load data
dept_stats = load_from_csv("data/sample_department_stats.csv")

# Execute SPC analysis
result = run_spc_analysis(dept_stats)

# Generate ledger
ledger = generate_ledger(result.anomalies)
print(f"Found {len(ledger)} anomalies")
```

## Screenshots

### Control Chart Example

Generates one X-bar/R combined control chart per department:

![Control Chart Example](data/output/control_chart_心内科.png)

*Above: Cardiology department settlement control chart, red dots indicate anomalies*

### Ledger Export Example

Ledger CSV uses UTF-8-BOM encoding, opens in Excel without garbled characters:

| Department/Doctor | Anomaly Type | Months Involved | Deviation Degree | Severity Level | P-value |
|-----------|----------|----------|----------|----------|-----|
| Cardiology | Mean Shift | 2024-07, 2024-08 | +35% | Red | 0.001 |
| Respiratory | Trend Anomaly | 2024-01~2024-07 | +28% | Yellow | 0.023 |

### Web Interface Example

![Web Interface](docs/screenshot_web.png)

*System homepage: drag and drop CSV file or use demo mode*

## Project Structure

```
medical-insurance-spc-detector/
├── src/
│   ├── models.py          # Data models
│   ├── spc_engine.py      # SPC control limit calculation
│   ├── anomaly_detector.py # Anomaly detection
│   ├── analyzer.py        # SPC analysis main flow
│   ├── data_generator.py  # Simulated data generation
│   ├── data_loader.py     # CSV import
│   ├── ledger_generator.py # Ledger generation
│   ├── visualizer.py      # Control chart visualization
│   ├── report_exporter.py # Report export
│   ├── cli.py             # CLI entry point
│   ├── main.py            # FastAPI main application
│   └── api.py             # API endpoints
├── templates/             # HTML templates
├── static/                # Static resources
├── data/                  # Sample data
└── tests/                 # Unit tests
```

## API Endpoints

System provides RESTful API, base address: `http://localhost:8000`

### Health Check

```
GET /health
```

Returns service status:

```json
{
  "status": "ok",
  "service": "MedicalInsuranceSPCDetector"
}
```

### Demo Mode

```
GET /api/demo
```

Uses built-in simulated data (10 departments × 24 months, with preset anomalies) for analysis, returns complete analysis results:

```json
{
  "summary": { "total_anomalies": 5, ... },
  "ledger": [{ "name": "Cardiology", "type": "mean_shift", ... }],
  "charts": [{ "department": "Cardiology", "image": "base64..." }],
  "download_urls": { "ledger_csv": "/api/download/ledger?format=csv&source=demo", ... }
}
```

### File Analysis

```
POST /api/analyze
Content-Type: multipart/form-data
```

Upload CSV file for analysis:

| Parameter | Type | Description |
|-----------|------|-------------|
| file | File | CSV file (required) |
| by_doctor | bool | Whether to analyze by doctor dimension (optional, default false) |

Returns same format as `/api/demo`.

### CSV Format Requirements

Uploaded CSV file must contain the following fields:

| Field | Description |
|-------|-------------|
| hospital | Hospital name |
| department | Department name |
| doctor | Doctor name (optional) |
| month | Month (YYYY-MM format) |
| count | Settlement count |
| total_amount | Total amount |

### Ledger Download

```
GET /api/download/ledger?format={csv|json|pdf}&source={demo|upload}
```

Download analysis ledger:

| Parameter | Description |
|-----------|-------------|
| format | File format: csv, json, pdf |
| source | Data source: demo (demo data), upload (uploaded file) |

### Report Download

```
GET /api/download/report?format={csv|json|pdf}&source={demo|upload}
```

Download complete analysis report (includes raw data, control limits, anomaly results):

## Anomaly Detection Description

| Anomaly Type | Description | Detection Method |
|---------|------|---------|
| Mean Shift | Settlement average exceeds control limit | X-bar chart UCL/LCL |
| Variance Increase | Settlement fluctuation exceeds normal range | R chart UCL |
| Trend Anomaly | 7 consecutive points rising or falling | Trend detection algorithm |

## Severity Levels

- **Red**: Exceeds control limit by more than 30%
- **Yellow**: Exceeds control limit by 10%-30%
- **Blue**: Within 10% of control limit

## Tech Stack

- Python 3.8+
- FastAPI + Uvicorn
- NumPy + SciPy
- Matplotlib
- Bootstrap 5

---

## Support the Author

If you find this project helpful, feel free to buy me a coffee! ☕

![Buy Me a Coffee](buymeacoffee.png)

**Buy me a coffee (crypto)**

| Chain | Address |
|-------|---------|
| BTC | `bc1qc0f5tv577z7yt59tw8sqaq3tey98xehy32frzd` |
| ETH / USDT | `0x3b7b6c47491e4778157f0756102f134d05070704` |
| SOL | `6Xuk373zc6x6XWcAAuqvbWW92zabJdCmN3CSwpsVM6sd` |
