-- Purpose: compute campaign and monthly performance metrics from mart_campaign_day.

WITH paid_mart AS (
    SELECT *
    FROM mart_campaign_day
    WHERE platform IN ('google', 'meta')
      AND campaign_name <> 'Meta_Unknown_Campaign'
),
campaign_summary AS (
    SELECT
        platform,
        campaign_id,
        campaign_name,
        SUM(spend_inr) AS spend_inr,
        SUM(leads) AS leads,
        SUM(enrolments) AS enrolments,
        SUM(revenue_inr) AS revenue_inr,
        SUM(spend_inr) / NULLIF(SUM(leads), 0) AS cpl_inr,
        SUM(enrolments) * 100.0 / NULLIF(SUM(leads), 0) AS conversion_pct,
        SUM(spend_inr) / NULLIF(SUM(enrolments), 0) AS cost_per_enrolment_inr,
        SUM(revenue_inr) / NULLIF(SUM(spend_inr), 0) AS roas
    FROM paid_mart
    GROUP BY 1, 2, 3
),
monthly_trend AS (
    SELECT
        date_trunc('month', date) AS month,
        SUM(spend_inr) AS spend_inr,
        SUM(leads) AS leads,
        SUM(enrolments) AS enrolments,
        SUM(revenue_inr) AS revenue_inr,
        SUM(spend_inr) / NULLIF(SUM(leads), 0) AS cpl_inr,
        SUM(enrolments) * 100.0 / NULLIF(SUM(leads), 0) AS conversion_pct,
        SUM(spend_inr) / NULLIF(SUM(enrolments), 0) AS cost_per_enrolment_inr,
        SUM(revenue_inr) / NULLIF(SUM(spend_inr), 0) AS roas
    FROM paid_mart
    GROUP BY 1
)
SELECT *
FROM campaign_summary
ORDER BY roas DESC;

-- To inspect monthly trend instead:
-- SELECT * FROM monthly_trend ORDER BY month;
