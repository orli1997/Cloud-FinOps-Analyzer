-- Cloud FinOps Analyzer — SQL Server schema
-- Run once in SSMS against the OpsAnalyzer database.

IF OBJECT_ID('dbo.daily_metrics', 'U') IS NULL
BEGIN
    CREATE TABLE dbo.daily_metrics (
        id                  INT IDENTITY(1,1) PRIMARY KEY,
        snapshot_date       DATE NOT NULL,
        snapshot_time       DATETIME DEFAULT GETDATE(),
        cloud_spend_usd     FLOAT,          -- total spend for the whole period in the workbook
        cloud_savings_usd   FLOAT,          -- potential savings for the whole period
        cloud_waste_pct     FLOAT,          -- cost-weighted: savings / spend
        most_expensive_svc  NVARCHAR(100),
        data_source         NVARCHAR(50) DEFAULT 'cloud_costs_Q1_2025.xlsx'
    );
END
GO

-- New columns (safe to run on an existing table)
IF COL_LENGTH('dbo.daily_metrics', 'monthly_spend_usd') IS NULL
    ALTER TABLE dbo.daily_metrics ADD monthly_spend_usd FLOAT NULL;      -- average month
IF COL_LENGTH('dbo.daily_metrics', 'annual_savings_usd') IS NULL
    ALTER TABLE dbo.daily_metrics ADD annual_savings_usd FLOAT NULL;
GO

-- One snapshot per day: remove older duplicates, keep the latest row of each day
;WITH ranked AS (
    SELECT id, ROW_NUMBER() OVER (PARTITION BY snapshot_date ORDER BY snapshot_time DESC, id DESC) AS rn
    FROM dbo.daily_metrics
)
DELETE FROM ranked WHERE rn > 1;
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'UX_daily_metrics_snapshot_date')
    CREATE UNIQUE INDEX UX_daily_metrics_snapshot_date ON dbo.daily_metrics (snapshot_date);
GO
