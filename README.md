# LearnLoop Marketing Analytics Engineering Assignment

## At A Glance

This repository turns four disconnected marketing extracts into a trusted campaign-day mart for LearnLoop, a fictional online upskilling company running Google and Meta campaigns in India.

The analysis covers January 1 to June 30, 2026 and answers three practical questions:

- Which data quality issues affect trust in the numbers?
- Which campaigns generated efficient leads, enrolments, and revenue?
- Where should the marketing team scale, cut, hold, or investigate spend?

## Headline Results

| Metric | Result |
| --- | ---: |
| Cleaned leads | 59,706 |
| Raw duplicate lead rows removed | 896 |
| Paid media spend | INR 129.67 lakh |
| Paid attributed leads | 48,347 |
| Paid attributed enrolments | 1,955 |
| Paid attributed revenue | INR 36.77 crore |
| Paid ROAS | 28.36x |
| Attribution window | 13 days, based on observed P90 lead-to-enrolment gap |

Main recommendation: reallocate budget away from `Meta_Broad_Cloud_IN` and `GL_PMax_AllPrograms_IN`, then scale `Meta_LAL_DataScience_IN` with controlled monitoring. Brand search and retargeting are strong, but should be treated as demand capture / warm-audience channels rather than unlimited scale levers.

## Quick Start

Install dependencies:

```bash
pip install -r requirements.txt
```

Run the full Python pipeline from the project root:

```bash
python src/build_learnloop_outputs.py
```

The command refreshes:

- `data/output/mart_campaign_day.csv`
- metric extracts in `data/output/`
- `docs/data_quality_log.md`
- `docs/findings_and_recs.md`
- charts in `docs/assets/`

## Optional SQL Path

The SQL is runnable with DuckDB from the project root:

```bash
duckdb learnloop.duckdb < sql/00_load_data.sql
duckdb learnloop.duckdb < sql/01_staging.sql
duckdb learnloop.duckdb < sql/02_intermediate.sql
duckdb learnloop.duckdb < sql/03_mart.sql
duckdb learnloop.duckdb < sql/04_metrics.sql
```

The Python and DuckDB paths produce the same key mart totals: 2,718 mart rows, 0 duplicate campaign-day keys, INR 129.67 lakh paid spend, 48,347 paid leads, and 1,955 paid attributed enrolments.

## Repository Map

| Path | Purpose |
| --- | --- |
| `data/raw/` | Untouched source CSV extracts |
| `data/output/` | Generated mart, metrics, audit CSVs, and attribution reconciliation |
| `src/build_learnloop_outputs.py` | Canonical reproducible Python pipeline |
| `sql/` | DuckDB load, staging, intermediate, mart, and metrics SQL |
| `docs/data_quality_log.md` | Data audit with issue size, impact, decision, and rationale |
| `docs/findings_and_recs.md` | Executive findings and top three actions |
| `docs/assets/` | Generated visual diagnostics embedded in findings |
| `notebooks/analysis.ipynb` | Optional companion notebook for exploratory review |

## Modeling Choices

| Decision | Rationale |
| --- | --- |
| Mart grain: `campaign_id + date` | One row per campaign per day, matching the requested campaign-day grain |
| Meta date conversion | `date_start` is Unix epoch milliseconds at midnight IST, so it is converted to Asia/Kolkata calendar date |
| Currency normalization | Meta USD spend is converted at 1 USD = INR 83, as specified in the brief |
| Lead deduplication | 896 duplicate lead rows are exact duplicates, so they are dropped before aggregation and enrolment joins |
| Campaign matching | Lowercase Meta UTM variants are canonicalized to spend campaign names using a vectorized campaign-dimension join |
| Organic handling | Organic leads are retained under pseudo-campaign `organic` with zero paid spend |
| Unknown Meta handling | Facebook leads with `(not set)` campaign are retained under `Meta_Unknown_Campaign` |
| Enrolment attribution | First-touch attribution to the lead's acquisition campaign and lead creation date |
| Attribution window | 13 days, based on P90 of observed lead-to-enrolment gap |

## Data Quality Findings

The audit documents every issue handled in the pipeline. Highest-impact findings:

- Meta spend dates are epoch milliseconds and must be converted before joins.
- Meta spend is USD while Google spend is INR.
- `leads.csv` contains 896 exact duplicate lead rows.
- 8,038 Facebook leads use lowercase campaign names that would fragment Meta performance without canonicalization.
- 493 Facebook leads have `(not set)` campaign values.
- 30 enrolments are orphan records with no matching `lead_id` in leads.
- 283 matched enrolments fall outside the 13-day attribution window and are preserved in reconciliation.

See `docs/data_quality_log.md` for the full issue log and non-issues explicitly checked.

## Final Deliverables

- Mart: `data/output/mart_campaign_day.csv`
- Campaign metrics: `data/output/campaign_summary_metrics.csv`
- Campaign-month metrics: `data/output/campaign_month_metrics.csv`
- Monthly trend: `data/output/monthly_trend_paid.csv`
- Data quality log: `docs/data_quality_log.md`
- Findings and recommendations: `docs/findings_and_recs.md`
- Reconciliation: `data/output/enrolment_attribution_reconciliation.csv`

## Tools Used

- Python 3.11
- pandas
- numpy
- matplotlib
- DuckDB-compatible SQL

## Production Note

Raw CSVs are committed under `data/raw/` for take-home reproducibility. In production, these extracts would be sourced from a warehouse or data lake and excluded from version control.
