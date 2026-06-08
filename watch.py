"""
watch.py — File watcher for cloud_costs_Q1_2025.xlsx
Polls for changes and re-runs cloud cost analysis whenever the file is updated.
"""

import json
import math
import time
import traceback

try:
    import pyodbc
    _PYODBC_AVAILABLE = True
except ImportError:
    _PYODBC_AVAILABLE = False
from pathlib import Path

import pandas as pd

DATA_DIR = Path(__file__).parent / "data"
CLOUD_XLSX_PATH = DATA_DIR / "cloud_costs_Q1_2025.xlsx"
REPORT_PATH = DATA_DIR / "report.json"
POLL_INTERVAL = 2  # seconds


def load_cloud_costs():
    df = pd.read_excel(CLOUD_XLSX_PATH, sheet_name="cloud_costs")

    # Parse waste_pct — strip % sign if stored as string (e.g. "12.4%")
    if df["waste_pct"].dtype == object:
        df["waste_pct"] = df["waste_pct"].astype(str).str.replace("%", "", regex=False).astype(float)

    total_spend = round(df["cost_usd"].sum(), 2)
    potential_savings = round(df["potential_saving_usd"].sum(), 2)
    waste_pct = round(df["waste_pct"].mean(), 1)
    most_expensive_svc = df.loc[df["cost_usd"].idxmax(), "service"]
    cost_by_category = (
        df.groupby("category")["cost_usd"]
        .sum()
        .round(2)
        .to_dict()
    )
    services = df.to_dict(orient="records")

    return {
        "total_spend_usd": total_spend,
        "potential_savings_usd": potential_savings,
        "avg_waste_pct": waste_pct,
        "most_expensive_svc": most_expensive_svc,
        "cost_by_category": cost_by_category,
        "services": services,
    }


def sanitize_nans(obj):
    """Recursively replace NaN/Inf floats with 0 so json.dump never produces invalid JSON."""
    if isinstance(obj, float):
        if math.isnan(obj) or math.isinf(obj):
            return 0
    elif isinstance(obj, dict):
        return {k: sanitize_nans(v) for k, v in obj.items()}
    elif isinstance(obj, list):
        return [sanitize_nans(v) for v in obj]
    return obj


def run_analysis():
    report = load_cloud_costs()
    report["generated_at"] = pd.Timestamp.now().isoformat()

    with open(REPORT_PATH, "w") as f:
        json.dump(sanitize_nans(report), f, indent=2, default=str)

    print(f"  Analysis complete — report saved to {REPORT_PATH}")
    print(f"  Cloud spend: ${report['total_spend_usd']:,.2f} | Potential savings: ${report['potential_savings_usd']:,.2f}")

    save_to_sqlserver(report)


SQL_CONN_STR = (
    "DRIVER={SQL Server};"
    "SERVER=localhost\\SQLEXPRESS01;"
    "DATABASE=OpsAnalyzer;"
    "Trusted_Connection=yes"
)

INSERT_SQL = """
INSERT INTO daily_metrics (
    snapshot_date,
    cloud_spend_usd, cloud_savings_usd, cloud_waste_pct, most_expensive_svc
) VALUES (GETDATE(), ?, ?, ?, ?)
"""


def save_to_sqlserver(report):
    if not _PYODBC_AVAILABLE:
        print("  Warning: pyodbc not installed — skipping SQL Server insert")
        return

    params = (
        float(report["total_spend_usd"]),
        float(report["potential_savings_usd"]),
        float(report["avg_waste_pct"]),
        str(report["most_expensive_svc"]),
    )

    try:
        with pyodbc.connect(SQL_CONN_STR, timeout=10) as conn:
            with conn.cursor() as cur:
                cur.execute(INSERT_SQL, params)
            conn.commit()
        print("  SQL Server: row inserted into daily_metrics")
    except Exception:
        print("  Warning: SQL Server insert failed:")
        traceback.print_exc()


def watch():
    if not CLOUD_XLSX_PATH.exists():
        print(f"Waiting for {CLOUD_XLSX_PATH} to appear...")

    last_mtime = None

    print(f"Watching {CLOUD_XLSX_PATH} (polling every {POLL_INTERVAL}s) — press Ctrl+C to stop.\n")

    while True:
        try:
            if CLOUD_XLSX_PATH.exists():
                mtime = CLOUD_XLSX_PATH.stat().st_mtime
                if mtime != last_mtime:
                    if last_mtime is not None:
                        print(f"[{pd.Timestamp.now().strftime('%H:%M:%S')}] Change detected in {CLOUD_XLSX_PATH.name}")
                    last_mtime = mtime
                    try:
                        run_analysis()
                    except Exception:
                        print("  Error during analysis:")
                        traceback.print_exc()
            else:
                last_mtime = None

        except KeyboardInterrupt:
            print("\nWatcher stopped.")
            break

        time.sleep(POLL_INTERVAL)


if __name__ == "__main__":
    watch()
