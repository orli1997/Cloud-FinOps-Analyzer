# n8n workflow

Export the daily email workflow from n8n and save it here as `daily_report.json`
(n8n → open the workflow → ⋯ menu → **Download**).

Remove credentials before committing — n8n exports reference credentials by
name only, but double-check the file for SMTP passwords or email addresses.

## Fields available in `data/report.json`

| Field | Meaning |
|---|---|
| `avg_monthly_spend_usd` | Average monthly AWS spend |
| `avg_monthly_savings_usd` | Average monthly savings potential |
| `annual_savings_usd` | Savings potential per year (avg month × 12) |
| `avg_waste_pct` | Cost-weighted waste % (savings / spend) |
| `total_spend_usd` | Total spend for the whole period in the workbook (e.g. Q1 = 3 months) |
| `potential_savings_usd` | Savings potential for the whole period |
| `latest_month` | `{month, spend, savings, waste_pct, change_vs_prev_pct}` |
| `most_expensive_svc` | Service with the highest spend over the period |
| `savings_opportunities` | Ranked action list with recommendation per service |

Older field names (`total_spend_usd`, `potential_savings_usd`, `avg_waste_pct`,
`most_expensive_svc`, `cost_by_category`, `services`) are still present, so an
existing workflow keeps working. Note that `total_spend_usd` is a **period**
total — label it "Q1 total" in the email, not "monthly".
