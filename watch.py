"""
watch.py — File watcher for the cloud cost workbook.

Polls the workbook and, whenever it changes:
  1. re-runs the analysis (analyzer.py) and rewrites data/report.json
  2. saves today's snapshot to SQL Server — one row per day (updated in place
     if the file changes again the same day)

SQL Server is optional: if it is unreachable the report is still written.

Run with:  python watch.py          (keep watching)
           python watch.py --once   (analyse once and exit — useful for schedulers)
"""

import sys
import time
import traceback

import pandas as pd

import analyzer
from config import CLOUD_XLSX_PATH, POLL_INTERVAL, REPORT_PATH, SQL_CONN_STR, SQL_TIMEOUT

try:
    import pyodbc
except ImportError:
    pyodbc = None


def log(msg: str) -> None:
    print(f"[{pd.Timestamp.now():%H:%M:%S}] {msg}", flush=True)


# ══════════════════════════════════════════════
#  SQL SERVER SNAPSHOT
# ══════════════════════════════════════════════

UPDATE_SQL = """
UPDATE daily_metrics
   SET snapshot_time = GETDATE(),
       cloud_spend_usd = ?, cloud_savings_usd = ?, cloud_waste_pct = ?,
       most_expensive_svc = ?, data_source = ?{extra_set}
 WHERE snapshot_date = CAST(GETDATE() AS DATE)
"""

INSERT_SQL = """
INSERT INTO daily_metrics (
    snapshot_date, cloud_spend_usd, cloud_savings_usd, cloud_waste_pct,
    most_expensive_svc, data_source{extra_cols}
) VALUES (CAST(GETDATE() AS DATE), ?, ?, ?, ?, ?{extra_vals})
"""

NEW_COLUMNS = ("monthly_spend_usd", "annual_savings_usd")


def _has_new_columns(cur) -> bool:
    """True once sql/schema.sql has added the newer columns."""
    cur.execute("SELECT COL_LENGTH('daily_metrics', ?), COL_LENGTH('daily_metrics', ?)", *NEW_COLUMNS)
    return all(v is not None for v in cur.fetchone())


def save_snapshot(report: dict) -> None:
    if pyodbc is None:
        log("SQL Server: pyodbc not installed — snapshot skipped")
        return

    base = [
        float(report["total_spend_usd"]),
        float(report["potential_savings_usd"]),
        float(report["avg_waste_pct"]),
        str(report["most_expensive_svc"])[:100],
        str(report.get("data_source", ""))[:50],
    ]

    try:
        with pyodbc.connect(SQL_CONN_STR, timeout=SQL_TIMEOUT) as conn:
            cur = conn.cursor()
            if _has_new_columns(cur):
                extra = [float(report["avg_monthly_spend_usd"]), float(report["annual_savings_usd"])]
                upd = UPDATE_SQL.format(extra_set="".join(f", {c} = ?" for c in NEW_COLUMNS))
                ins = INSERT_SQL.format(extra_cols="".join(f", {c}" for c in NEW_COLUMNS),
                                        extra_vals=", ?" * len(NEW_COLUMNS))
            else:
                extra = []
                upd = UPDATE_SQL.format(extra_set="")
                ins = INSERT_SQL.format(extra_cols="", extra_vals="")

            cur.execute(upd, *base, *extra)
            if cur.rowcount == 0:
                cur.execute(ins, *base, *extra)
                action = "inserted"
            else:
                action = "updated"
            conn.commit()
        log(f"SQL Server: today's snapshot {action}")
    except Exception as exc:  # connection, permissions, missing table…
        log(f"SQL Server: snapshot skipped ({exc.__class__.__name__}: {str(exc).splitlines()[0][:160]})")


# ══════════════════════════════════════════════
#  ANALYSIS + WATCH LOOP
# ══════════════════════════════════════════════

def run_analysis() -> None:
    # Excel keeps the file locked for a moment while saving — retry briefly
    for attempt in range(5):
        try:
            report = analyzer.run(CLOUD_XLSX_PATH)
            break
        except PermissionError:
            time.sleep(1 + attempt)
    else:
        log(f"Could not read {CLOUD_XLSX_PATH.name} (file locked) — will retry on next change")
        return

    log(f"Report saved to {REPORT_PATH.name}")
    log(f"  Avg monthly spend ${report['avg_monthly_spend_usd']:,.0f} | "
        f"savings ${report['avg_monthly_savings_usd']:,.0f}/mo "
        f"(${report['annual_savings_usd']:,.0f}/yr) | waste {report['avg_waste_pct']}%")
    save_snapshot(report)


def watch() -> None:
    log(f"Watching {CLOUD_XLSX_PATH} (every {POLL_INTERVAL:g}s) — Ctrl+C to stop")
    last_mtime = None
    try:
        while True:
            if CLOUD_XLSX_PATH.exists():
                mtime = CLOUD_XLSX_PATH.stat().st_mtime
                if mtime != last_mtime:
                    if last_mtime is not None:
                        log(f"Change detected in {CLOUD_XLSX_PATH.name}")
                    last_mtime = mtime
                    try:
                        run_analysis()
                    except Exception:
                        log("Error during analysis:")
                        traceback.print_exc()
            elif last_mtime is not None:
                log(f"{CLOUD_XLSX_PATH.name} disappeared — waiting for it to return")
                last_mtime = None
            time.sleep(POLL_INTERVAL)
    except KeyboardInterrupt:
        log("Watcher stopped.")


if __name__ == "__main__":
    if "--once" in sys.argv:
        run_analysis()
    else:
        watch()
