"""
Synthetic data generator for Investment Operations Analyzer.
Generates realistic yield check logs and reconciliation data
based on typical Investment House operations workflows.
"""

import pandas as pd
import numpy as np
import json
from datetime import datetime, timedelta
import random

random.seed(42)
np.random.seed(42)

ASSETS = [
    {"id": "IL-GOV-0324", "name": "Israeli Gov Bond 3.25%", "type": "Government Bond", "nominal": 5_000_000},
    {"id": "IL-GOV-0418", "name": "Israeli Gov Bond 4.18%", "type": "Government Bond", "nominal": 3_200_000},
    {"id": "CORP-HAPO-05", "name": "Hapoalim Corp Bond 5%", "type": "Corporate Bond", "nominal": 2_800_000},
    {"id": "CORP-LEUMI-04", "name": "Leumi Corp Bond 4.2%", "type": "Corporate Bond", "nominal": 1_900_000},
    {"id": "MUNI-TLV-03", "name": "Tel Aviv Municipal 3.1%", "type": "Municipal Bond", "nominal": 4_100_000},
    {"id": "IL-GOV-0550", "name": "Israeli Gov Bond 5.5%", "type": "Government Bond", "nominal": 6_500_000},
    {"id": "CORP-BEZQ-045", "name": "Bezeq Corp Bond 4.5%", "type": "Corporate Bond", "nominal": 2_100_000},
    {"id": "MUNI-HFA-028", "name": "Haifa Municipal 2.8%", "type": "Municipal Bond", "nominal": 3_300_000},
]

SYSTEMS = ["SAP", "Bloomberg", "BankSystem", "InternalLedger"]
OPERATORS = ["Orli B.", "Yael K.", "Moshe L.", "Dana R.", "Avi S."]


def generate_yield_checks(days=90):
    """
    Simulates daily manual yield verification logs.
    Each bond is checked daily — duration logged in minutes.
    Some days have anomalies (discrepancies requiring investigation).
    """
    records = []
    base_date = datetime.today() - timedelta(days=days)

    for day_offset in range(days):
        date = base_date + timedelta(days=day_offset)
        if date.weekday() >= 5:  # skip weekends
            continue

        for asset in ASSETS:
            coupon_rate = float(asset["id"].split("-")[-1]) / 100
            # Expected yield with slight daily drift
            expected_yield = round(coupon_rate + np.random.normal(0, 0.0015), 4)
            
            # 12% chance of anomaly (discrepancy)
            has_anomaly = random.random() < 0.12
            if has_anomaly:
                actual_yield = round(expected_yield + np.random.choice([-1, 1]) * random.uniform(0.003, 0.015), 4)
                status = "DISCREPANCY"
                resolution_time_min = random.randint(25, 90)
            else:
                actual_yield = round(expected_yield + np.random.normal(0, 0.0003), 4)
                status = "OK"
                resolution_time_min = 0

            # Manual check duration: 4–12 min normally, more if anomaly
            check_duration_min = random.randint(4, 12) + resolution_time_min

            records.append({
                "date": date.strftime("%Y-%m-%d"),
                "asset_id": asset["id"],
                "asset_name": asset["name"],
                "asset_type": asset["type"],
                "nominal_value": asset["nominal"],
                "expected_yield": expected_yield,
                "actual_yield": actual_yield,
                "yield_gap_bps": round((actual_yield - expected_yield) * 10000, 2),
                "status": status,
                "check_duration_min": check_duration_min,
                "operator": random.choice(OPERATORS),
                "system_source": "Bloomberg",
            })

    return pd.DataFrame(records)


def generate_reconciliation_logs(days=90):
    """
    Simulates cross-system reconciliation between SAP, Bloomberg,
    BankSystem and InternalLedger. Each record = one reconciliation
    run between two systems for one asset on one date.
    """
    records = []
    base_date = datetime.today() - timedelta(days=days)
    system_pairs = [
        ("SAP", "Bloomberg"),
        ("SAP", "BankSystem"),
        ("Bloomberg", "InternalLedger"),
        ("BankSystem", "InternalLedger"),
    ]

    for day_offset in range(days):
        date = base_date + timedelta(days=day_offset)
        if date.weekday() >= 5:
            continue

        for asset in ASSETS:
            for sys_a, sys_b in system_pairs:
                base_value = asset["nominal"] * random.uniform(0.98, 1.02)

                # 9% chance of mismatch
                has_mismatch = random.random() < 0.09
                if has_mismatch:
                    delta = random.uniform(500, 25000) * random.choice([-1, 1])
                    value_a = round(base_value, 2)
                    value_b = round(base_value + delta, 2)
                    status = "MISMATCH"
                    manual_fix_min = random.randint(20, 75)
                    root_cause = random.choice([
                        "Timing difference",
                        "FX rounding",
                        "Missing transaction",
                        "Data entry error",
                        "System sync delay",
                    ])
                else:
                    value_a = round(base_value, 2)
                    value_b = round(base_value + np.random.normal(0, 10), 2)
                    status = "MATCHED"
                    manual_fix_min = 0
                    root_cause = None

                recon_duration_min = random.randint(3, 8) + manual_fix_min

                records.append({
                    "date": date.strftime("%Y-%m-%d"),
                    "asset_id": asset["id"],
                    "asset_name": asset["name"],
                    "asset_type": asset["type"],
                    "system_a": sys_a,
                    "system_b": sys_b,
                    "value_system_a": value_a,
                    "value_system_b": value_b,
                    "delta": round(value_b - value_a, 2),
                    "status": status,
                    "root_cause": root_cause,
                    "recon_duration_min": recon_duration_min,
                    "manual_fix_min": manual_fix_min,
                    "operator": random.choice(OPERATORS),
                })

    return pd.DataFrame(records)


def generate_all():
    print("Generating yield check data...")
    yields = generate_yield_checks(90)
    yields.to_csv("yield_checks.csv", index=False)
    print(f"  → {len(yields)} yield check records")

    print("Generating reconciliation data...")
    recon = generate_reconciliation_logs(90)
    recon.to_csv("reconciliation_log.csv", index=False)
    print(f"  → {len(recon)} reconciliation records")

    print("Done. Files saved: yield_checks.csv, reconciliation_log.csv")
    return yields, recon


if __name__ == "__main__":
    generate_all()
