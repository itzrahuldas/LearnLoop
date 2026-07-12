-- Load the four raw CSV extracts into DuckDB tables.
-- Run from the project root before 01_staging.sql.

CREATE OR REPLACE TABLE google_ads_spend AS
SELECT *
FROM read_csv_auto('data/raw/google_ads_spend.csv', header = true);

CREATE OR REPLACE TABLE meta_ads_spend AS
SELECT *
FROM read_csv_auto('data/raw/meta_ads_spend.csv', header = true);

CREATE OR REPLACE TABLE leads AS
SELECT *
FROM read_csv_auto('data/raw/leads.csv', header = true);

CREATE OR REPLACE TABLE enrolments AS
SELECT *
FROM read_csv_auto('data/raw/enrolments.csv', header = true);
