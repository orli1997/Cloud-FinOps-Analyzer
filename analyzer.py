"""
Investment Operations Analyzer — Analysis Engine
Computes KPIs, anomaly patterns, reconciliation gaps,
and automation opportunity scores from synthetic ops data.
"""

import pandas as pd
import numpy as np
import json
from pathlib import Path

DATA_DIR = Path(__file__).parent / "data"

# ── Hourly cost of a junior ops analyst (ILS) ──────────────────────────
ANALYST_HOURLY_RATE_ILS = 80
WORKING_DAYS_PER_YEAR = 250


def load_data():
    yields = pd.read_csv(DATA_DIR / "yield_checks.csv", parse_dates=["date"])
    recon = pd.read_csv(DATA_DIR / "reconciliation_log.csv",
                        parse_dates=["date"])
    return yields, recon


# ══════════════════════════════════════════════
#  YIELD ANALYSIS
# ══════════════════════════════════════════════

def yield_kpis(df: pd.DataFrame) -> dict:
    total_checks = len(df)
    anomalies = df[df["status"] == "DISCREPANCY"]
    n_anomalies = len(anomalies)

    total_manual_min = df["check_duration_min"].sum()
    anomaly_resolution_min = anomalies["check_duration_min"].sum()

    # Time that would be saved if routine checks were automated
    routine_checks = df[df["status"] == "OK"]
    automatable_min = routine_checks["check_duration_min"].sum()
    automatable_cost_ils = (automatable_min / 60) * ANALYST_HOURLY_RATE_ILS

    # Annualized projection
    days_in_sample = (df["date"].max() - df["date"].min()).days
    annualization_factor = WORKING_DAYS_PER_YEAR / max(days_in_sample * 5/7, 1)

    return {
        "total_checks": int(total_checks),
        "anomaly_count": int(n_anomalies),
        "anomaly_rate_pct": round(n_anomalies / total_checks * 100, 1),
        "total_manual_hours": round(total_manual_min / 60, 1),
        "automatable_hours": round(automatable_min / 60, 1),
        "automation_savings_ils_annual": int(automatable_cost_ils * annualization_factor),
        "avg_check_duration_min": round(df["check_duration_min"].mean(), 1),
        "avg_anomaly_resolution_min": round(anomalies["check_duration_min"].mean(), 1) if n_anomalies else 0,
    }


def yield_by_asset(df: pd.DataFrame) -> list:
    grouped = df.groupby(["asset_id", "asset_name", "asset_type"]).agg(
        checks=("status", "count"),
        anomalies=("status", lambda x: (x == "DISCREPANCY").sum()),
        avg_gap_bps=("yield_gap_bps", "mean"),
        max_gap_bps=("yield_gap_bps", lambda x: x.abs().max()),
        total_min=("check_duration_min", "sum"),
    ).reset_index()

    grouped["anomaly_rate_pct"] = round(
        grouped["anomalies"] / grouped["checks"] * 100, 1)
    grouped["avg_gap_bps"] = round(grouped["avg_gap_bps"], 2)
    grouped["max_gap_bps"] = round(grouped["max_gap_bps"], 2)

    return grouped.sort_values("anomaly_rate_pct", ascending=False).to_dict(orient="records")


def yield_trend(df: pd.DataFrame) -> list:
    daily = df.groupby("date").agg(
        checks=("status", "count"),
        anomalies=("status", lambda x: (x == "DISCREPANCY").sum()),
        avg_gap_bps=("yield_gap_bps", lambda x: x.abs().mean()),
        total_min=("check_duration_min", "sum"),
    ).reset_index()

    daily["anomaly_rate_pct"] = round(
        daily["anomalies"] / daily["checks"] * 100, 1)
    daily["date"] = daily["date"].dt.strftime("%Y-%m-%d")
    daily["avg_gap_bps"] = round(daily["avg_gap_bps"], 2)
    return daily.to_dict(orient="records")


# ══════════════════════════════════════════════
#  RECONCILIATION ANALYSIS
# ══════════════════════════════════════════════

def recon_kpis(df: pd.DataFrame) -> dict:
    total_runs = len(df)
    mismatches = df[df["status"] == "MISMATCH"]
    n_mismatches = len(mismatches)

    total_manual_fix_min = df["manual_fix_min"].sum()
    automatable_cost_ils = (total_manual_fix_min / 60) * \
        ANALYST_HOURLY_RATE_ILS

    days_in_sample = (df["date"].max() - df["date"].min()).days
    annualization_factor = WORKING_DAYS_PER_YEAR / max(days_in_sample * 5/7, 1)

    top_cause = (
        mismatches["root_cause"].value_counts().idxmax()
        if n_mismatches else "N/A"
    )

    return {
        "total_runs": int(total_runs),
        "mismatch_count": int(n_mismatches),
        "mismatch_rate_pct": round(n_mismatches / total_runs * 100, 1),
        "total_fix_hours": round(total_manual_fix_min / 60, 1),
        "automation_savings_ils_annual": int(automatable_cost_ils * annualization_factor),
        "avg_delta_ils": round(mismatches["delta"].abs().mean(), 0) if n_mismatches else 0,
        "max_delta_ils": round(mismatches["delta"].abs().max(), 0) if n_mismatches else 0,
        "top_root_cause": top_cause,
    }


def recon_by_system_pair(df: pd.DataFrame) -> list:
    grouped = df.groupby(["system_a", "system_b"]).agg(
        runs=("status", "count"),
        mismatches=("status", lambda x: (x == "MISMATCH").sum()),
        avg_delta=("delta", lambda x: x.abs().mean()),
        total_fix_min=("manual_fix_min", "sum"),
    ).reset_index()

    grouped["mismatch_rate_pct"] = round(
        grouped["mismatches"] / grouped["runs"] * 100, 1)
    grouped["avg_delta"] = round(grouped["avg_delta"], 0)
    grouped["pair"] = grouped["system_a"] + " ↔ " + grouped["system_b"]
    return grouped.sort_values("mismatch_rate_pct", ascending=False).to_dict(orient="records")


def recon_root_causes(df: pd.DataFrame) -> list:
    causes = (
        df[df["status"] == "MISMATCH"]["root_cause"]
        .value_counts()
        .reset_index()
    )
    causes.columns = ["cause", "count"]
    causes["pct"] = round(causes["count"] / causes["count"].sum() * 100, 1)
    return causes.to_dict(orient="records")


def recon_heatmap(df: pd.DataFrame) -> list:
    """Returns mismatch rate per asset × system pair — used for heatmap."""
    grouped = df.groupby(["asset_id", "system_a", "system_b"]).agg(
        runs=("status", "count"),
        mismatches=("status", lambda x: (x == "MISMATCH").sum()),
    ).reset_index()
    grouped["mismatch_rate_pct"] = round(
        grouped["mismatches"] / grouped["runs"] * 100, 1)
    grouped["pair"] = grouped["system_a"] + " ↔ " + grouped["system_b"]
    return grouped[["asset_id", "pair", "mismatch_rate_pct"]].to_dict(orient="records")


# ══════════════════════════════════════════════
#  AUTOMATION OPPORTUNITY SCORE
# ══════════════════════════════════════════════

def automation_score(yields: pd.DataFrame, recon: pd.DataFrame) -> list:
    """
    Scores each process type on a 0–100 automation opportunity index.
    Formula: (frequency_score × 0.35) + (time_cost_score × 0.35) + (error_risk_score × 0.30)
    Higher = more urgent to automate.
    """
    processes = []

    # Yield routine checks
    routine_yield = yields[yields["status"] == "OK"]
    yield_freq = len(routine_yield)
    yield_time = routine_yield["check_duration_min"].sum()
    processes.append({
        "process": "Daily yield verification (routine)",
        "category": "Yield",
        "frequency_per_quarter": int(yield_freq),
        "total_manual_hours": round(yield_time / 60, 1),
        "error_rate_pct": 0.0,
        "automatable": True,
        "complexity": "Low",
    })

    # Yield anomaly investigation
    anomaly_yield = yields[yields["status"] == "DISCREPANCY"]
    processes.append({
        "process": "Yield anomaly investigation",
        "category": "Yield",
        "frequency_per_quarter": int(len(anomaly_yield)),
        "total_manual_hours": round(anomaly_yield["check_duration_min"].sum() / 60, 1),
        "error_rate_pct": 0.0,
        "automatable": False,
        "complexity": "High",
    })

    # Recon per system pair
    for (sys_a, sys_b), grp in recon.groupby(["system_a", "system_b"]):
        matched = grp[grp["status"] == "MATCHED"]
        mismatched = grp[grp["status"] == "MISMATCH"]
        processes.append({
            "process": f"Reconciliation {sys_a} ↔ {sys_b}",
            "category": "Reconciliation",
            "frequency_per_quarter": int(len(grp)),
            "total_manual_hours": round(grp["recon_duration_min"].sum() / 60, 1),
            "error_rate_pct": round(len(mismatched) / len(grp) * 100, 1),
            "automatable": True,
            "complexity": "Medium",
        })

    df = pd.DataFrame(processes)

    # Normalize scores 0–100
    def norm(series):
        mn, mx = series.min(), series.max()
        if mx == mn:
            return pd.Series([50] * len(series))
        return (series - mn) / (mx - mn) * 100

    df["freq_score"] = norm(df["frequency_per_quarter"])
    df["time_score"] = norm(df["total_manual_hours"])
    df["error_score"] = norm(df["error_rate_pct"])

    df["automation_score"] = (
        df["freq_score"] * 0.35 +
        df["time_score"] * 0.35 +
        df["error_score"] * 0.30
    ).round(1)

    df["annual_cost_ils"] = (
        df["total_manual_hours"] * 4 * ANALYST_HOURLY_RATE_ILS
    ).astype(int)

    cols = [
        "process", "category", "frequency_per_quarter",
        "total_manual_hours", "error_rate_pct",
        "automatable", "complexity",
        "automation_score", "annual_cost_ils"
    ]
    return df[cols].sort_values("automation_score", ascending=False).to_dict(orient="records")


# ══════════════════════════════════════════════
#  MASTER SUMMARY — used by API endpoint
# ══════════════════════════════════════════════

def build_full_report() -> dict:
    yields, recon = load_data()

    y_kpis = yield_kpis(yields)
    r_kpis = recon_kpis(recon)

    total_annual_savings = (
        y_kpis["automation_savings_ils_annual"] +
        r_kpis["automation_savings_ils_annual"]
    )

    return {
        "generated_at": pd.Timestamp.now().isoformat(),
        "summary": {
            "total_annual_savings_ils": total_annual_savings,
            "total_manual_hours_quarter": round(
                y_kpis["total_manual_hours"] + r_kpis["total_fix_hours"], 1
            ),
            "processes_analyzed": 6,
            "data_period_days": 90,
        },
        "yield": {
            "kpis": y_kpis,
            "by_asset": yield_by_asset(yields),
            "trend": yield_trend(yields),
        },
        "reconciliation": {
            "kpis": r_kpis,
            "by_system_pair": recon_by_system_pair(recon),
            "root_causes": recon_root_causes(recon),
            "heatmap": recon_heatmap(recon),
        },
        "automation_opportunities": automation_score(yields, recon),
    }


if __name__ == "__main__":
    report = build_full_report()
    out = Path(__file__).parent / "data" / "report.json"
    with open(out, "w") as f:
        json.dump(report, f, indent=2, default=str)
    print(f"Report written to {out}")
    print(
        f"Total annual savings: ₪{report['summary']['total_annual_savings_ils']:,}")
