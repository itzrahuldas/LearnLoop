# Data Quality Log

Scope: the four raw CSV extracts in `data/raw`, covering January 1 through June 30, 2026.

Assumption: timestamps are in IST unless explicitly exported as Unix epoch milliseconds. Meta epoch values are converted to Asia/Kolkata dates before any joins.

## Profile Summary

| file | shape | schema | key_check | completeness | validity | timeliness |
| --- | --- | --- | --- | --- | --- | --- |
| google_ads_spend.csv | 1,267 rows x 6 cols | date, campaign_id, campaign_name, impressions, clicks, cost_inr | 0 duplicate campaign_id/date rows | 0 null values | No negative spend/click/impression values; clicks <= impressions | 2026-01-01 to 2026-06-30 |
| meta_ads_spend.csv | 1,267 rows x 6 cols | date_start, campaign_id, campaign_name, impressions, link_clicks, spend_usd | 0 duplicate campaign_id/date_start rows | 0 null values | No negative spend/click/impression values; clicks <= impressions | 2026-01-01 to 2026-06-30 after IST conversion |
| leads.csv | 60,602 rows x 7 cols | lead_id, created_ts, utm_source, utm_campaign, program, city, device | 896 duplicate lead_id rows; 59,706 unique cleaned leads | 11059 null values, all in utm_campaign | Expected sources, programs, devices, and 20 cities | 2026-01-01 02:02:16 to 2026-06-30 23:59:40 |
| enrolments.csv | 3,037 rows x 5 cols | enrolment_id, lead_id, enrolment_date, program, fee_paid_inr | 0 duplicate enrolment_id rows; 0 duplicate lead_id rows | 0 null values | Fees INR 99,503 to INR 395,011; no non-positive fees | 2026-01-02 to 2026-06-30; 30 orphan lead_ids |

## Issues And Handling Decisions

| file | column | issue | dimension | rows_affected | pct_impact | decision | rationale |
| --- | --- | --- | --- | --- | --- | --- | --- |
| meta_ads_spend.csv | date_start | Date exported as Unix epoch milliseconds at midnight IST, not a readable date. | Validity | 1267 | 100.00% | Convert epoch ms to Asia/Kolkata calendar date. | Spend must join to lead dates at day grain; raw UTC timestamp displays as prior-day 18:30. |
| meta_ads_spend.csv | spend_usd | Meta spend is USD while Google spend is INR. | Consistency | 1267 | 100.00% | Create spend_inr = spend_usd * 83. | The brief specifies the fixed conversion rate. |
| meta_ads_spend.csv | link_clicks | Click column has a platform-specific name. | Schema | 1267 | 100.00% | Rename to clicks in the standardized spend layer. | The mart should expose one click metric across ad platforms. |
| leads.csv | lead_id | CRM lead_id is not unique; duplicate rows are exact copies. | Uniqueness | 896 | 1.48% | Drop exact duplicates before aggregating leads or joining enrolments. | 896 duplicate rows are exact row duplicates, so removal preserves one record per CRM lead. |
| leads.csv | utm_campaign | Organic leads have null campaign values. | Completeness | 11059 | 18.25% | Map to pseudo-campaign organic with zero spend. | Organic has no paid campaign, but excluding it would hide 18% of demand. |
| leads.csv | utm_campaign | Facebook campaign names include lowercase variants that do not exactly match Meta spend campaign_name. | Consistency | 8038 | 13.26% | Canonicalize Facebook campaign names using case-insensitive matching to Meta spend names. | This affects 24.42% of Facebook leads and would fragment campaign metrics. |
| leads.csv | utm_campaign | Facebook leads include '(not set)' campaign values. | Completeness | 493 | 0.81% | Map to pseudo-campaign Meta_Unknown_Campaign with zero spend. | These leads are source-level Facebook but cannot be tied to a specific paid campaign. |
| leads.csv + enrolments.csv | lead_id | Some enrolments point to lead_ids that were duplicated in leads before cleanup. | Consistency | 56 | 1.84% | Join enrolments only after lead deduplication. | Otherwise these enrolments would duplicate during attribution. |
| enrolments.csv | lead_id | Enrolments contain lead_ids that do not exist in leads.csv. | Referential integrity | 30 | 0.99% | Exclude from campaign-attributed mart and keep in reconciliation output. | Without the lead record there is no defensible campaign or lead creation date for first-touch attribution. |
| leads.csv + enrolments.csv | created_ts/enrolment_date | Matched enrolments beyond the P90 lead-to-enrolment gap of 13 days. | Attribution | 283 | 9.32% | Flag as outside_window_excluded; attribute only 0-13 day conversions. | A P90 window is data-driven and avoids giving indefinite credit to old campaign touches. |

## Attribution Window Check

Lead-to-enrolment gap was computed after exact lead deduplication and excluding orphan enrolments. Median gap is 4 days, P90 is 13 days, P95 is 25 days, and max is 45 days.

Decision: use a 13-day attribution window. Enrolments outside this window remain in `data/output/enrolment_attribution_reconciliation.csv` but are not counted in campaign-attributed performance metrics.

## Non-Issues Explicitly Checked

- Google and Meta spend files each contain 7 campaigns x 181 days, with no date gaps.
- campaign_id and campaign_name are 1:1 in both paid spend files.
- No negative or zero spend/click/impression anomalies were found in either spend file.
- Lead source, program, city, and device values are within expected sets after audit.
- Enrolment fees are positive and within the range stated in the assignment brief.
- For matched enrolments, enrolment_date is never before lead created_ts date.