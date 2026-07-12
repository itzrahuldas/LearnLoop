-- Purpose: build the campaign x day mart using first-touch, lead-date attribution.

CREATE OR REPLACE TABLE mart_campaign_day AS
WITH spend_daily AS (
    SELECT
        date,
        platform,
        campaign_id,
        campaign_name,
        SUM(impressions) AS impressions,
        SUM(clicks) AS clicks,
        SUM(spend_inr) AS spend_inr
    FROM stg_spend
    GROUP BY 1, 2, 3, 4
),
leads_daily AS (
    SELECT
        date,
        platform,
        campaign_id,
        campaign_name,
        COUNT(DISTINCT lead_id) AS leads
    FROM int_leads_clean
    GROUP BY 1, 2, 3, 4
),
enrolments_attributed AS (
    SELECT
        lead_date AS date,
        platform,
        campaign_id,
        campaign_name,
        COUNT(DISTINCT enrolment_id) AS enrolments,
        SUM(fee_paid_inr) AS revenue_inr
    FROM int_enrolments_joined
    WHERE campaign_name IS NOT NULL
      AND days_gap BETWEEN 0 AND 13
    GROUP BY 1, 2, 3, 4
),
keys AS (
    SELECT date, platform, campaign_id, campaign_name FROM spend_daily
    UNION
    SELECT date, platform, campaign_id, campaign_name FROM leads_daily
    UNION
    SELECT date, platform, campaign_id, campaign_name FROM enrolments_attributed
)
SELECT
    k.date,
    k.platform,
    k.campaign_id,
    k.campaign_name,
    COALESCE(s.impressions, 0) AS impressions,
    COALESCE(s.clicks, 0) AS clicks,
    COALESCE(s.spend_inr, 0) AS spend_inr,
    COALESCE(l.leads, 0) AS leads,
    COALESCE(e.enrolments, 0) AS enrolments,
    COALESCE(e.revenue_inr, 0) AS revenue_inr
FROM keys k
LEFT JOIN spend_daily s
    USING (date, platform, campaign_id, campaign_name)
LEFT JOIN leads_daily l
    USING (date, platform, campaign_id, campaign_name)
LEFT JOIN enrolments_attributed e
    USING (date, platform, campaign_id, campaign_name);
