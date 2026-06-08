"""
api.py — Flask REST API for Ops Analyzer
Run with: python api.py
"""

from flask import Flask, jsonify
from flask_cors import CORS
import pyodbc

app = Flask(__name__)
CORS(app)

CONN_STR = (
    "DRIVER={SQL Server};"
    "SERVER=localhost\\SQLEXPRESS01;"
    "DATABASE=OpsAnalyzer;"
    "Trusted_Connection=yes"
)


@app.route("/api/health")
def health():
    return jsonify({"status": "ok"})


@app.route("/api/history")
def history():
    conn = pyodbc.connect(CONN_STR, timeout=10)
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM daily_metrics ORDER BY snapshot_date DESC")
    columns = [col[0] for col in cursor.description]
    rows = []
    for row in cursor.fetchall():
        record = {}
        for col, val in zip(columns, row):
            if hasattr(val, "isoformat"):
                record[col] = val.isoformat()
            else:
                record[col] = val
        rows.append(record)
    cursor.close()
    conn.close()
    return jsonify(rows)


if __name__ == "__main__":
    app.run(port=5001, debug=True)
