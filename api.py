"""
api.py — Flask REST API for the Cloud FinOps Analyzer.

Endpoints
  GET /api/health    service status, report age, database reachability
  GET /api/report    latest analysis (data/report.json)
  GET /api/history   daily snapshots from SQL Server (newest first)
  GET /              the dashboard itself, so one command serves everything

Run with:  python api.py   →  http://localhost:5001
"""

import json

from flask import Flask, jsonify, send_from_directory
from flask_cors import CORS

from config import API_DEBUG, API_PORT, BASE_DIR, DATA_DIR, REPORT_PATH, SQL_CONN_STR, SQL_TIMEOUT

try:
    import pyodbc
except ImportError:
    pyodbc = None

app = Flask(__name__)
CORS(app)

HISTORY_SQL = """
SELECT snapshot_date, snapshot_time, cloud_spend_usd, cloud_savings_usd,
       cloud_waste_pct, most_expensive_svc, data_source
  FROM daily_metrics
 ORDER BY snapshot_date DESC, snapshot_time DESC
"""


def _db_error(exc: Exception):
    text = str(exc)
    if "08001" in text or "does not exist or access denied" in text:
        detail = "SQL Server is not reachable — start the SQLEXPRESS01 service (snapshots are optional)"
    elif "42S02" in text:
        detail = "table daily_metrics not found — run sql/schema.sql"
    else:
        detail = text.splitlines()[0][:200] if text else exc.__class__.__name__
    app.logger.warning("history query failed: %s", text.splitlines()[0] if text else exc)
    return jsonify({"error": "database unavailable", "detail": detail}), 503


def _serialize(value):
    return value.isoformat() if hasattr(value, "isoformat") else value


@app.route("/api/health")
def health():
    status = {"status": "ok", "report_exists": REPORT_PATH.exists(), "database": "unknown"}
    if REPORT_PATH.exists():
        with open(REPORT_PATH, encoding="utf-8") as f:
            status["report_generated_at"] = json.load(f).get("generated_at")
    if pyodbc is None:
        status["database"] = "pyodbc not installed"
    else:
        try:
            pyodbc.connect(SQL_CONN_STR, timeout=3).close()
            status["database"] = "ok"
        except Exception:
            status["database"] = "unreachable"
    return jsonify(status)


@app.route("/api/report")
def report():
    if not REPORT_PATH.exists():
        return jsonify({"error": "report not generated yet — run python watch.py"}), 404
    return send_from_directory(DATA_DIR, REPORT_PATH.name, mimetype="application/json", max_age=0)


@app.route("/api/history")
def history():
    if pyodbc is None:
        return jsonify({"error": "pyodbc not installed"}), 503
    try:
        with pyodbc.connect(SQL_CONN_STR, timeout=SQL_TIMEOUT) as conn:
            cur = conn.cursor()
            cur.execute(HISTORY_SQL)
            columns = [c[0] for c in cur.description]
            rows = [{c: _serialize(v) for c, v in zip(columns, r)} for r in cur.fetchall()]
    except Exception as exc:
        return _db_error(exc)
    return jsonify(rows)


@app.route("/")
def dashboard():
    return send_from_directory(BASE_DIR, "dashboard.html")


@app.route("/data/<path:filename>")
def data_files(filename):
    # Lets the dashboard's relative "data/report.json" fetch work when served from here
    if not filename.endswith(".json"):
        return jsonify({"error": "not found"}), 404
    return send_from_directory(DATA_DIR, filename, max_age=0)


if __name__ == "__main__":
    print(f"Dashboard: http://localhost:{API_PORT}/")
    app.run(port=API_PORT, debug=API_DEBUG)
