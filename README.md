# Cloud FinOps Analyzer

A full-stack AWS cloud cost analysis tool that identifies waste, calculates potential savings, and delivers automated daily reports.

---

## Overview

Cloud costs are one of the fastest-growing budget items in modern organizations. Without proper visibility, teams overspend on idle resources without realizing it. This tool provides a complete FinOps pipeline — from raw cost data to automated reporting and historical trend analysis.

**The tool answers three questions:**
- Where is money being wasted right now?
- How much can we save, and what should we fix first?
- How are cloud costs trending over time?

---

## Key Results

| Metric | Value |
|---|---|
| Monthly AWS Spend Analyzed | $14,555 |
| Potential Monthly Savings | $4,182 |
| Annual Savings Target | $50,184 |
| Average Waste Percentage | 26.5% |
| AWS Services Tracked | 10 |
| Optimizable Services | 8 out of 10 |

---

## Architecture

```
Excel Cost Data  (cloud_costs_Q1_2025.xlsx)
        |
        v
Python Analysis  (watch.py)
  - Reads cloud cost data from Excel
  - Calculates KPIs: Total Spend, Potential Savings, Waste %
  - Identifies most expensive service per category
  - Writes output to report.json
        |
        v
SQL Server  (OpsAnalyzer database, daily_metrics table)
  - Stores one snapshot row per day
  - Enables historical trend analysis across time periods
        |
        v
Flask API  (api.py, port 5001)
  - GET /api/history — serves daily snapshots to dashboard
  - GET /api/health  — health check
        |
        v
n8n Workflow  (runs daily at 8:00 AM)
  - Reads report.json
  - Extracts cloud KPIs
  - Sends formatted HTML email via Gmail SMTP
        |
        v
HTML Dashboard  (dashboard.html)
  - Cloud Overview: KPI cards + cost by category chart
  - Cost by Service: full service breakdown table
  - Trends: historical line charts with period filters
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
cloud-finops-analyzer/
|
|-- data/
|   |-- cloud_costs_Q1_2025.xlsx   # AWS service cost data (input)
|   |-- report.json                # Generated analysis output
|
|-- watch.py                       # File watcher and analysis engine
|-- analyzer.py                    # Core analysis functions and KPI calculations
|-- api.py                         # Flask REST API for historical data
|-- dashboard.html                 # Live interactive dashboard
|-- generate_data.py               # Synthetic data generator
|-- README.md
```

---

## Getting Started

### Prerequisites

```bash
pip install pandas pyodbc flask flask-cors openpyxl
npm install -g n8n
```

### Step 1 — Start the analysis engine

```bash
python watch.py
```

Monitors `cloud_costs_Q1_2025.xlsx` for changes. On change: runs analysis, saves results to SQL Server, updates `report.json`.

### Step 2 — Start the REST API

```bash
python api.py
```

Starts Flask on port 5001. Required for the Trends page to display historical data.

### Step 3 — Start n8n

```bash
n8n start
```

Open `http://localhost:5678` and activate the workflow. The daily email report will run automatically at 8:00 AM.

### Step 4 — Open the dashboard

Open `dashboard.html` in VS Code and click Go Live (port 5500):

```
http://127.0.0.1:5500/dashboard.html
```

**SQL Server note:** The tool runs without SQL Server — inserts are skipped gracefully if the connection fails. Only the Trends page will be empty.

---

## AWS Services Analyzed

| Service | Team | Monthly Cost | Waste % | Recommendation |
|---|---|---|---|---|
| EC2 r6i.2xlarge | Trading Systems | $1,840 | 35% | Switch to Reserved Instance |
| EKS Cluster | Platform | $760 | 30% | Enable node autoscaling |
| RDS db.r6g.large | Risk Management | $580 | 0% | Production — keep as is |
| EC2 t3.medium | Analytics | $310 | 60% | Rightsize to t3.small |
| S3 Standard | Data Lake | $444 | 28% | Add lifecycle policy to Glacier |
| S3 Intelligent | Compliance | $180 | 0% | Regulatory data — keep |
| Lambda | Automation | $95 | 0% | Pay-per-use — already optimized |
| CloudWatch | DevOps | $140 | 50% | Reduce log retention to 30 days |
| Data Transfer | All Teams | $310 | 20% | Use VPC endpoints |
| EKS Cluster | Platform | $760 | 30% | Configure Spot nodes |

---

## Savings Roadmap

### Phase 1 — 4 weeks

| Action | Monthly Saving |
|---|---|
| Reserved Instances for EC2 Trading Systems | $644 |
| Schedule Dev RDS shutdown off-hours | $76 |
| Phase 1 Total | $720/month |

### Phase 2 — 6 weeks

| Action | Monthly Saving |
|---|---|
| Rightsize EC2 Analytics (60% idle time) | $192 |
| S3 Lifecycle Policy for Data Lake | $124 |
| Phase 2 Total | $316/month |

### Phase 3 — Ongoing

| Action | Monthly Saving |
|---|---|
| CloudWatch log retention reduced to 30 days | $70 |
| VPC Endpoints to reduce Data Transfer costs | $62 |
| Phase 3 Total | $132/month |

**Total annual savings potential: $50,184/year (28.7% reduction)**

---

## SQL Server Schema

```sql
CREATE TABLE daily_metrics (
    id                  INT IDENTITY(1,1) PRIMARY KEY,
    snapshot_date       DATE NOT NULL,
    snapshot_time       DATETIME DEFAULT GETDATE(),
    cloud_spend_usd     FLOAT,
    cloud_savings_usd   FLOAT,
    cloud_waste_pct     FLOAT,
    most_expensive_svc  NVARCHAR(100),
    data_source         NVARCHAR(50) DEFAULT 'cloud_costs_Q1_2025.xlsx'
);
```

One row is inserted per day. As snapshots accumulate, the Trends page displays Daily, Weekly, Monthly, Quarterly, and Yearly views.

---

## Key Concepts

**Idle Time** — A server running but not processing workloads. EC2 Analytics runs at 60% idle time — the organization pays for 100% of capacity but utilizes only 40%.

**Rightsizing** — Selecting the correct instance size for the actual workload. Downsizing EC2 Analytics from t3.medium to t3.small saves $192/month with no performance impact.

**Reserved Instances** — A commitment to use a specific instance type for 1 or 3 years in exchange for a 30-72% discount over on-demand pricing. EC2 Trading Systems saves $644/month with a 1-year reservation.

**Lifecycle Policy** — Automatically transitions S3 objects to cheaper storage classes (such as Glacier) after a defined number of days. Saves $124/month for the Data Lake bucket.

---

## About

Orli Bitau — Business Administration & Information Systems, Kiryat Ono Academic College

LinkedIn: linkedin.com/in/orlibitau
Email: orlibitau@gmail.com

---

*Data is synthetic — generated to reflect realistic AWS operational patterns.*
