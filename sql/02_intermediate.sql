-- Purpose: dedupe leads, canonicalize campaign names, and prepare enrolment attribution.

CREATE OR REPLACE VIEW int_campaign_dim AS
SELECT DISTINCT
    platform,
    campaign_id,
    campaign_name,
    lower(campaign_name) AS campaign_name_lower
FROM stg_spend;

CREATE OR REPLACE VIEW int_leads_dedup AS
WITH exact_dedup AS (
    SELECT DISTINCT *
    FROM leads
),
ranked AS (
    SELECT
        *,
        row_number() OVER (PARTITION BY lead_id ORDER BY CAST(created_ts AS TIMESTAMP)) AS lead_rank
    FROM exact_dedup
)
SELECT *
FROM ranked
WHERE lead_rank = 1;

CREATE OR REPLACE VIEW int_leads_clean AS
SELECT
    l.lead_id,
    CAST(l.created_ts AS TIMESTAMP) AS created_ts,
    CAST(l.created_ts AS DATE) AS date,
    l.utm_source,
    l.utm_campaign,
    l.program,
    l.city,
    l.device,
    CASE
        WHEN l.utm_source = 'organic' THEN 'organic'
        WHEN l.utm_source = 'facebook' THEN 'meta'
        ELSE COALESCE(c.platform, l.utm_source)
    END AS platform,
    CASE
        WHEN l.utm_source = 'organic' THEN 'organic'
        WHEN l.utm_source = 'facebook' AND COALESCE(l.utm_campaign, '') = '(not set)' THEN 'META_UNKNOWN'
        ELSE COALESCE(c.campaign_id, 'UNMATCHED_' || upper(l.utm_source))
    END AS campaign_id,
    CASE
        WHEN l.utm_source = 'organic' THEN 'organic'
        WHEN l.utm_source = 'facebook' AND COALESCE(l.utm_campaign, '') = '(not set)' THEN 'Meta_Unknown_Campaign'
        ELSE COALESCE(c.campaign_name, 'Unmatched_' || l.utm_source || '_Campaign')
    END AS campaign_name
FROM int_leads_dedup l
LEFT JOIN int_campaign_dim c
    ON lower(l.utm_campaign) = c.campaign_name_lower;

CREATE OR REPLACE VIEW int_enrolments_joined AS
SELECT
    e.enrolment_id,
    e.lead_id,
    CAST(e.enrolment_date AS DATE) AS enrolment_date,
    e.program AS enrolment_program,
    e.fee_paid_inr,
    l.date AS lead_date,
    l.platform,
    l.campaign_id,
    l.campaign_name,
    date_diff('day', l.date, CAST(e.enrolment_date AS DATE)) AS days_gap
FROM enrolments e
LEFT JOIN int_leads_clean l
    ON e.lead_id = l.lead_id;

-- The Python runner computes this from the actual data.
-- Current observed P90 lead-to-enrolment gap: 13 days.
