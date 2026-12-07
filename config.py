"""
config.py — Shared settings for the Cloud FinOps Analyzer.

Every value can be overridden with an environment variable, so the same code
runs on a laptop with SQL Server Express and on any other machine.
"""

import os
from pathlib import Path

BASE_DIR = Path(__file__).parent
DATA_DIR = BASE_DIR / "data"

# Input workbook and the sheet that holds one row per service per month
CLOUD_XLSX_PATH = Path(os.getenv("FINOPS_XLSX", DATA_DIR / "cloud_costs_Q1_2025.xlsx"))
CLOUD_SHEET = os.getenv("FINOPS_SHEET", "cloud_costs")

# Generated analysis output (read by the dashboard, the API and n8n)
REPORT_PATH = Path(os.getenv("FINOPS_REPORT", DATA_DIR / "report.json"))

# Watcher polling interval in seconds
POLL_INTERVAL = float(os.getenv("FINOPS_POLL_SECONDS", "2"))

# SQL Server connection (Windows auth against a local SQL Express instance by default)
SQL_CONN_STR = os.getenv(
    "FINOPS_SQL_CONN",
    "DRIVER={SQL Server};"
    "SERVER=localhost\\SQLEXPRESS01;"
    "DATABASE=OpsAnalyzer;"
    "Trusted_Connection=yes",
)
SQL_TIMEOUT = int(os.getenv("FINOPS_SQL_TIMEOUT", "10"))

# Flask API
API_PORT = int(os.getenv("FINOPS_API_PORT", "5001"))
API_DEBUG = os.getenv("FINOPS_API_DEBUG", "0") == "1"
