"""
analyzer.py — Cloud cost analysis engine.

Reads the monthly AWS cost workbook (one row per service per month) and builds
the report consumed by the dashboard, the API and the n8n email workflow.

Important: the workbook covers several months. Totals over the whole period
are labelled as period totals; monthly and annual figures are derived from
the average month, never from the period total.

Run directly to regenerate data/report.json once:
    python analyzer.py
"""

import json
import math
from pathlib import Path

import pandas as pd

from config import CLOUD_SHEET, CLOUD_XLSX_PATH, REPORT_PATH

REQUIRED_COLUMNS = {
    "month", "service", "category", "team", "cost_usd",
    "is_optimizable", "waste_pct", "potential_saving_usd", "notes",
}


# ══════════════════════════════════════════════
#  LOADING
# ══════════════════════════════════════════════

def _to_pct(value) -> float:
    """Accepts 35, 35.0, '35%', ' 35 % ' or 0.35-style blanks and returns 35.0."""
    if value is None or (isinstance(value, float) and math.isnan(value)):
        return 0.0
    text = str(value).replace("%", "").strip()
    return float(text) if text else 0.0


def load_cloud_costs(path: Path = CLOUD_XLSX_PATH, sheet: str = CLOUD_SHEET) -> pd.DataFrame:
    df = pd.read_excel(path, sheet_name=sheet)

    missing = REQUIRED_COLUMNS - set(df.columns)
    if missing:
        raise ValueError(f"{path.name}: sheet '{sheet}' is missing columns {sorted(missing)}")

    df = df.dropna(subset=["service", "month"]).copy()
    df["month"] = df["month"].astype(str).str.slice(0, 7)          # '2025-01'
    df["waste_pct"] = df["waste_pct"].map(_to_pct)
    df["cost_usd"] = pd.to_numeric(df["cost_usd"], errors="coerce").fillna(0.0)
    df["potential_saving_usd"] = pd.to_numeric(df["potential_saving_usd"], errors="coerce").fillna(0.0)
    df["is_optimizable"] = df["is_optimizable"].astype(str).str.strip().str.capitalize()
    df["notes"] = df["notes"].fillna("")
    return df


# ══════════════════════════════════════════════
#  KPIs
# ══════════════════════════════════════════════

def _pct(part: float, whole: float) -> float:
    return round(part / whole * 100, 1) if whole else 0.0


def monthly_summary(df: pd.DataFrame) -> list:
    m = df.groupby("month").agg(spend=("cost_usd", "sum"),
                                savings=("potential_saving_usd", "sum")).reset_index()
    m["waste_pct"] = [_pct(s, c) for s, c in zip(m["savings"], m["spend"])]
    m["change_vs_prev_pct"] = (m["spend"].pct_change() * 100).round(1)
    return m.sort_values("month").to_dict(orient="records")


def category_breakdown(df: pd.DataFrame) -> list:
    g = df.groupby("category").agg(cost=("cost_usd", "sum"),
                                   savings=("potential_saving_usd", "sum")).reset_index()
    g["waste_pct"] = [_pct(s, c) for s, c in zip(g["savings"], g["cost"])]
    return g.sort_values("cost", ascending=False).to_dict(orient="records")


def team_breakdown(df: pd.DataFrame) -> list:
    g = df.groupby("team").agg(cost=("cost_usd", "sum"),
                               savings=("potential_saving_usd", "sum")).reset_index()
    g["waste_pct"] = [_pct(s, c) for s, c in zip(g["savings"], g["cost"])]
    return g.sort_values("cost", ascending=False).to_dict(orient="records")


def savings_opportunities(df: pd.DataFrame) -> list:
    """One line per service (and team) with its average monthly saving — the action list."""
    n_months = df["month"].nunique()
    latest = df["month"].max()

    rows = []
    for (service, team), grp in df.groupby(["service", "team"]):
        saving_total = grp["potential_saving_usd"].sum()
        if saving_total <= 0:
            continue
        avg_saving = saving_total / n_months
        latest_rows = grp[grp["month"] == latest]
        rec_row = latest_rows.iloc[0] if len(latest_rows) else grp.iloc[-1]
        rows.append({
            "service": service,
            "team": team,
            "category": rec_row["category"],
            "avg_monthly_cost_usd": round(grp["cost_usd"].sum() / n_months, 2),
            "avg_monthly_saving_usd": round(avg_saving, 2),
            "annual_saving_usd": round(avg_saving * 12, 2),
            "waste_pct": _pct(saving_total, grp["cost_usd"].sum()),
            "recommendation": rec_row["notes"],
        })
    return sorted(rows, key=lambda r: r["avg_monthly_saving_usd"], reverse=True)


def build_report(df: pd.DataFrame, source_name: str = "") -> dict:
    months = sorted(df["month"].unique())
    n_months = len(months)

    total_spend = float(df["cost_usd"].sum())
    total_savings = float(df["potential_saving_usd"].sum())
    avg_monthly_spend = total_spend / n_months
    avg_monthly_savings = total_savings / n_months

    by_service = df.groupby("service")["cost_usd"].sum().sort_values(ascending=False)
    monthly = monthly_summary(df)
    latest = monthly[-1]

    services = df.to_dict(orient="records")

    return {
        "generated_at": pd.Timestamp.now().isoformat(timespec="seconds"),
        "data_source": source_name,
        "period": {
            "start_month": months[0],
            "end_month": months[-1],
            "month_count": n_months,
        },

        # Period totals (whole workbook)
        "total_spend_usd": round(total_spend, 2),
        "potential_savings_usd": round(total_savings, 2),

        # Normalised figures — use these for "per month" / "per year" claims
        "avg_monthly_spend_usd": round(avg_monthly_spend, 2),
        "avg_monthly_savings_usd": round(avg_monthly_savings, 2),
        "annual_spend_usd": round(avg_monthly_spend * 12, 2),
        "annual_savings_usd": round(avg_monthly_savings * 12, 2),

        # Cost-weighted: potential savings / spend. A plain mean of the
        # per-row percentages would give a 0% Lambda row the same weight as EC2.
        "avg_waste_pct": _pct(total_savings, total_spend),

        "latest_month": latest,
        "most_expensive_svc": by_service.index[0],
        "most_expensive_svc_cost_usd": round(float(by_service.iloc[0]), 2),
        "services_tracked": int(df["service"].nunique()),
        "services_optimizable": int(df.loc[df["is_optimizable"] == "Yes", "service"].nunique()),

        "cost_by_category": {r["category"]: r["cost"] for r in category_breakdown(df)},
        "category_breakdown": category_breakdown(df),
        "team_breakdown": team_breakdown(df),
        "monthly": monthly,
        "savings_opportunities": savings_opportunities(df),
        "services": services,
    }


# ══════════════════════════════════════════════
#  OUTPUT
# ══════════════════════════════════════════════

def sanitize(obj):
    """Make the report JSON-safe: NaN/Inf -> None, numpy scalars -> Python numbers."""
    if isinstance(obj, dict):
        return {str(k): sanitize(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [sanitize(v) for v in obj]
    if hasattr(obj, "item") and not isinstance(obj, (str, bytes)):   # numpy scalar
        obj = obj.item()
    if isinstance(obj, float) and (math.isnan(obj) or math.isinf(obj)):
        return None
    return obj


def write_report(report: dict, path: Path = REPORT_PATH) -> None:
    tmp = path.with_suffix(".tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(sanitize(report), f, indent=2, ensure_ascii=False, default=str)
    tmp.replace(path)          # atomic: readers never see a half-written file


def run(path: Path = CLOUD_XLSX_PATH) -> dict:
    report = build_report(load_cloud_costs(path), source_name=path.name)
    write_report(report)
    return report


if __name__ == "__main__":
    r = run()
    p = r["period"]
    print(f"Report written to {REPORT_PATH}")
    print(f"Period: {p['start_month']} → {p['end_month']} ({p['month_count']} months)")
    print(f"Total spend (period): ${r['total_spend_usd']:,.0f}")
    print(f"Avg monthly spend:    ${r['avg_monthly_spend_usd']:,.0f}")
    print(f"Avg monthly savings:  ${r['avg_monthly_savings_usd']:,.0f}")
    print(f"Annual savings:       ${r['annual_savings_usd']:,.0f}")
    print(f"Waste (cost-weighted): {r['avg_waste_pct']}%")
