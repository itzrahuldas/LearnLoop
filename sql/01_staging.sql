-- Purpose: standardize platform-specific spend extracts into one shape.

CREATE OR REPLACE VIEW stg_google_spend AS
SELECT
    CAST(date AS DATE) AS date,
    'google' AS platform,
    CAST(campaign_id AS VARCHAR) AS campaign_id,
    campaign_name,
    impressions,
    clicks,
    CAST(cost_inr AS DOUBLE) AS spend_inr
FROM google_ads_spend;

CREATE OR REPLACE VIEW stg_meta_spend AS
SELECT
    CAST(to_timestamp(date_start / 1000) AT TIME ZONE 'Asia/Kolkata' AS DATE) AS date,
    'meta' AS platform,
    CAST(campaign_id AS VARCHAR) AS campaign_id,
    campaign_name,
    impressions,
    link_clicks AS clicks,
    CAST(spend_usd AS DOUBLE) * 83.0 AS spend_inr
FROM meta_ads_spend;

CREATE OR REPLACE VIEW stg_spend AS
SELECT * FROM stg_google_spend
UNION ALL
SELECT * FROM stg_meta_spend;
