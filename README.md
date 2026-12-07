# Cloud FinOps Analyzer

A full-stack AWS cloud cost analysis tool that identifies waste, calculates potential savings, and delivers automated daily reports.

---

## Overview

Cloud costs are one of the fastest-growing budget items in modern organizations. Without proper visibility, teams overspend on idle resources without realizing it. This tool provides a complete FinOps pipeline — from raw cost data to a ranked action list, automated reporting and historical tracking.

**The tool answers three questions:**
- Where is money being wasted right now?
- How much can we save, and what should we fix first?
- How are cloud costs trending over time?

---

## Key Results

Analysis of Q1 2025 (January–March, 3 months of AWS billing data):

| Metric | Value |
|---|---|
| Average Monthly AWS Spend | $4,852 |
| Total Q1 Spend (3 months) | $14,555 |
| Potential Monthly Savings | $1,394 |
| **Annual Savings Potential** | **$16,728** |
| Waste (savings ÷ spend, cost-weighted) | 28.7% |
| AWS Services Tracked | 10 |
| Optimizable Services | 7 out of 10 |

> Monthly and annual figures are derived from the **average month**, not from the quarter total.
> Waste is cost-weighted (total potential savings ÷ total spend), so a $1,840 EC2 instance counts more than a $95 Lambda.

---

## Architecture

```
Excel Cost Data  (data/cloud_costs_Q1_2025.xlsx — one row per service per month)
        |
        v
Analysis Engine  (analyzer.py, triggered by watch.py on every file change)
  - Normalises the data (percent strings, Yes/No flags)
  - Monthly, category and team breakdowns
  - Average monthly / annual spend and savings, cost-weighted waste %
  - Ranked savings opportunities with recommendations
  - Writes data/report.json (atomic write)
        |
        +--> SQL Server  (OpsAnalyzer.daily_metrics — one snapshot per day, optional)
        |
        v
Flask API  (api.py, port 5001)
  - GET /             the dashboard
  - GET /api/report   latest analysis
  - GET /api/history  daily snapshots from SQL Server
  - GET /api/health   report age + database status
        |
        +--> n8n Workflow  (daily 8:00 AM — reads report.json, sends HTML email via Gmail SMTP)
        |
        v
HTML Dashboard  (dashboard.html — reads the live report, refreshes every 30 s)
  - Overview: KPIs, spend by category & month, ranked savings opportunities
  - Cost by Service: month / team filters, totals, spend by team
  - Trends: month-over-month change and SQL Server snapshot history
```

---

## Tech Stack

| Layer | Technology |
|---|---|
| Data Analysis | Python, Pandas |
| Database | SQL Server, pyodbc |
| REST API | Flask, Flask-CORS |
| Automation | n8n, Gmail SMTP |
| Frontend | HTML, JavaScript, Chart.js |
| Data Source | Excel (openpyxl) |

---

## Project Structure

```
Cloud-FinOps-Analyzer/
|
|-- data/
|   |-- cloud_costs_Q1_2025.xlsx   # AWS service cost data (input)
|   |-- report.json                # Generated analysis output
|
|-- sql/schema.sql                 # Table, one-row-per-day index, migration for new columns
|-- n8n/                           # Exported daily email workflow + field reference
|
|-- config.py                      # Paths, SQL connection, port — overridable by env vars
|-- analyzer.py                    # Analysis engine: KPIs, breakdowns, savings opportunities
|-- watch.py                       # File watcher: re-runs the analysis and saves the daily snapshot
|-- api.py                         # Flask REST API + serves the dashboard
|-- dashboard.html                 # Interactive dashboard
|-- requirements.txt
|-- Finops Cost Analyzer.pptx       # Project presentation
```

---

## Getting Started

### Prerequisites

```bash
pip install -r requirements.txt
npm install -g n8n          # only for the daily email
```

### Step 1 — Run the analysis

```bash
python watch.py            # keep watching the Excel file
python watch.py --once     # or: analyse once and exit
```

On every change to the workbook: re-runs the analysis, rewrites `report.json`, and saves today's snapshot to SQL Server (a second change on the same day updates that row instead of adding a duplicate).

### Step 2 — Start the API and open the dashboard

```bash
python api.py
```

Open **http://localhost:5001/** — the dashboard is served by the API and loads the live report.
(Opening `dashboard.html` through VS Code Live Server also works; the Trends snapshots then need the API running.)

### Step 3 — Daily email (optional)

```bash
n8n start
```

Open `http://localhost:5678` and activate the workflow. The report email runs every day at 8:00 AM. See `n8n/README.md` for the available fields.

### SQL Server (optional)

Run `sql/schema.sql` once in SSMS. Without SQL Server everything still works — the snapshot step is skipped and the Trends page shows that snapshots are unavailable.

Settings such as the connection string can be overridden with environment variables (`FINOPS_SQL_CONN`, `FINOPS_XLSX`, `FINOPS_API_PORT`, … — see `config.py`).

---

## AWS Services Analyzed

Average monthly figures over Q1 2025:

| Service | Team | Avg Monthly Cost | Waste % | Recommendation |
|---|---|---|---|---|
| EC2 r6i.2xlarge | Trading Systems | $1,840 | 35% | Switch to Reserved Instance |
| EKS Cluster | Platform | $760 | 30% | Node autoscaling + Spot nodes for non-critical workloads |
| RDS db.r6g.large | Risk Management | $580 | 0% | Production — keep as is |
| S3 Standard | Data Lake | $444 | 28% | Lifecycle policy to Glacier |
| Data Transfer | All Teams | $310 | 20% | VPC endpoints, reduce cross-AZ traffic |
| EC2 t3.medium | Analytics | $307 | 62% | Rightsize to t3.small |
| RDS db.t3.medium | Reporting | $190 | 40% | Dev DB — schedule off-hours shutdown |
| S3 Intelligent-Tiering | Compliance | $186 | 0% | Regulatory data — keep |
| CloudWatch | DevOps | $140 | 50% | Reduce log retention to 30 days |
| Lambda | Automation | $95 | 0% | Pay-per-use — already optimized |

---

## Savings Roadmap

### Phase 1 — 4 weeks (quick wins)

| Action | Monthly Saving |
|---|---|
| Reserved Instance for EC2 Trading Systems | $644 |
| Schedule Dev RDS shutdown off-hours | $76 |
| **Phase 1 Total** | **$720/month** |

### Phase 2 — 6 weeks

| Action | Monthly Saving |
|---|---|
| EKS node autoscaling + Spot nodes | $228 |
| Rightsize EC2 Analytics (62% idle) | $191 |
| S3 Lifecycle Policy for Data Lake | $123 |
| **Phase 2 Total** | **$542/month** |

### Phase 3 — Ongoing

| Action | Monthly Saving |
|---|---|
| CloudWatch log retention reduced to 30 days | $70 |
| VPC Endpoints to reduce Data Transfer costs | $62 |
| **Phase 3 Total** | **$132/month** |

**Total: $1,394/month → $16,728/year (28.7% of AWS spend)**

---

## SQL Server Schema

```sql
CREATE TABLE daily_metrics (
    id                  INT IDENTITY(1,1) PRIMARY KEY,
    snapshot_date       DATE NOT NULL,          -- unique: one row per day
    snapshot_time       DATETIME DEFAULT GETDATE(),
    cloud_spend_usd     FLOAT,                  -- total spend for the period in the workbook
    cloud_savings_usd   FLOAT,
    cloud_waste_pct     FLOAT,                  -- cost-weighted
    most_expensive_svc  NVARCHAR(100),
    data_source         NVARCHAR(50),
    monthly_spend_usd   FLOAT,                  -- average month
    annual_savings_usd  FLOAT
);
```

The full script (including the migration for existing tables and duplicate clean-up) is in `sql/schema.sql`.

---

## Key Concepts

**Idle Time** — A server running but not processing workloads. EC2 Analytics runs at ~62% idle time — the organization pays for 100% of capacity but utilizes under 40%.

**Rightsizing** — Selecting the correct instance size for the actual workload. Downsizing EC2 Analytics from t3.medium to t3.small saves ~$191/month.

**Reserved Instances** — A commitment to use a specific instance type for 1 or 3 years in exchange for a 30-72% discount over on-demand pricing. EC2 Trading Systems saves $644/month with a 1-year reservation.

**Lifecycle Policy** — Automatically transitions S3 objects to cheaper storage classes (such as Glacier) after a defined number of days. Saves ~$123/month for the Data Lake bucket.

**Cost-weighted waste** — Total potential savings divided by total spend. A simple average of per-service waste percentages (26.5% here) would give a $95 service the same weight as a $1,840 one.

---

## About

Orli Bitau — Business Administration & Information Systems, Kiryat Ono Academic College

LinkedIn: linkedin.com/in/orlibitau
Email: orlibitau@gmail.com

---

*Data is synthetic — generated to reflect realistic AWS operational patterns.*
