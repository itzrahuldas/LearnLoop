# LearnLoop Marketing Analytics Engineering Assignment

## How To Run

1. Install dependencies:

```bash
pip install -r requirements.txt
```

2. Run the end-to-end build from the project root:

```bash
python src/build_learnloop_outputs.py
```

3. Outputs are written to `data/output/` and documentation is in `docs/`.

Optional SQL path, using the DuckDB CLI:

```bash
duckdb learnloop.duckdb < sql/00_load_data.sql
duckdb learnloop.duckdb < sql/01_staging.sql
duckdb learnloop.duckdb < sql/02_intermediate.sql
duckdb learnloop.duckdb < sql/03_mart.sql
duckdb learnloop.duckdb < sql/04_metrics.sql
```

## Project Structure

- `data/raw/`: untouched source CSVs
- `data/output/`: generated mart, metrics, audit, and reconciliation extracts
- `src/build_learnloop_outputs.py`: reproducible Python pipeline
- `sql/`: runnable DuckDB SQL showing the load, staging, intermediate, mart, and metrics logic
- `docs/data_quality_log.md`: data audit with issue impact and handling decisions
- `docs/findings_and_recs.md`: concise findings and top 3 recommendations
- `docs/assets/`: generated visual diagnostics used in the findings document

## Approach Summary

- Data audit profiled all four files across shape, schema, uniqueness, completeness, validity, consistency, and timeliness.
- Mart grain is one row per `campaign_id` x `date`; pseudo campaign IDs are used for `organic` and `Meta_Unknown_Campaign`.
- Paid spend is standardized to INR; Meta spend uses the assignment rate of 1 USD = INR 83.
- Enrolments are first-touch attributed to the lead's acquisition campaign and the lead creation date.
- Attribution window is 13 days, based on the observed P90 lead-to-enrolment gap after lead deduplication.

## Key Assumptions

1. Meta `date_start` is Unix epoch milliseconds and must be converted to the Asia/Kolkata calendar date.
2. Meta spend is converted to INR at 83, as specified in the brief.
3. Exact duplicate lead rows are removed before aggregating leads or joining enrolments.
4. Lowercase Meta UTM campaign names are canonicalized to the matching Meta spend campaign name.
5. Organic leads are retained as campaign `organic` with zero ad spend.
6. Facebook leads with `(not set)` campaign are retained under `Meta_Unknown_Campaign` with zero matched spend.
7. Orphan enrolments without a matching `lead_id` are excluded from campaign-attributed metrics and retained in the reconciliation output.
8. Enrolments outside the 13-day attribution window are flagged in reconciliation and excluded from campaign-attributed metrics.

## Main Outputs

- `data/output/mart_campaign_day.csv`
- `data/output/campaign_summary_metrics.csv`
- `data/output/campaign_month_metrics.csv`
- `data/output/monthly_trend_paid.csv`
- `data/output/monthly_trend_all_sources.csv`
- `data/output/data_quality_issues.csv`
- `data/output/enrolment_attribution_reconciliation.csv`
- `docs/assets/lead_to_enrolment_gap_histogram.png`
- `docs/assets/campaign_performance_matrix.png`
- `docs/assets/monthly_paid_trend.png`

## Headline Numbers

- Cleaned leads: 59,706 from 60,602 raw rows after removing 896 exact duplicate rows.
- Paid spend: INR 129.67 lakh across Google and Meta.
- Paid attributed performance: 48,347 leads, 1,955 enrolments, INR 36.77 crore revenue, 28.36x ROAS.
- All-source attributed performance: 59,706 leads, 2,724 enrolments, INR 51.70 crore revenue.

## Tools Used

- Python 3.11
- pandas
- numpy
- matplotlib
- DuckDB-compatible SQL

> Note: raw CSVs are committed under `data/raw/` for take-home reproducibility. In a production environment, these extracts would be sourced from a warehouse or data lake and excluded from version control.
