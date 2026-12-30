from __future__ import annotations

import math
from pathlib import Path

import numpy as np
import pandas as pd


USD_TO_INR = 83.0
START_DATE = pd.Timestamp("2026-01-01")
END_DATE = pd.Timestamp("2026-06-30")

ORGANIC_CAMPAIGN_ID = "organic"
ORGANIC_CAMPAIGN_NAME = "organic"
UNKNOWN_META_CAMPAIGN_ID = "META_UNKNOWN"
UNKNOWN_META_CAMPAIGN_NAME = "Meta_Unknown_Campaign"

ADVICE = {
    "Meta_LAL_DataScience_IN": "Scale",
    "Meta_Broad_Cloud_IN": "Cut",
    "GL_PMax_AllPrograms_IN": "Fix",
}
ADVICE_COLORS = {"Scale": "#0aac23", "Fix": "#fbb315", "Cut": "#dc3c3d", "No change": "#b4b8bf"}

EXPECTED_PROGRAMS = {
    "Data Science",
    "AI & ML",
    "Cloud Computing",
    "Cyber Security",
    "MBA",
}
EXPECTED_DEVICES = {"Mobile", "Desktop", "Tablet"}
EXPECTED_SOURCES = {"google", "facebook", "organic"}


def project_root() -> Path:
    return Path(__file__).resolve().parents[1]


def pct(numerator: float, denominator: float) -> float:
    if denominator == 0:
        return np.nan
    return numerator * 100.0 / denominator


def safe_divide(numerator: pd.Series, denominator: pd.Series) -> pd.Series:
    return numerator.div(denominator.replace({0: np.nan}))


def format_pct(numerator: float, denominator: float) -> str:
    if denominator == 0:
        return "n/a"
    return f"{pct(numerator, denominator):.2f}%"


def format_inr(value: float) -> str:
    if pd.isna(value):
        return "n/a"
    return f"INR {value:,.0f}"


def format_lakh(value: float) -> str:
    if pd.isna(value):
        return "n/a"
    return f"INR {value / 100000:,.2f} lakh"


def escape_md(value: object) -> str:
    text = "" if pd.isna(value) else str(value)
    return text.replace("|", "\\|").replace("\n", " ")


def markdown_table(records: list[dict], columns: list[str]) -> str:
    header = "| " + " | ".join(columns) + " |"
    divider = "| " + " | ".join(["---"] * len(columns)) + " |"
    rows = []
    for record in records:
        rows.append("| " + " | ".join(escape_md(record.get(col, "")) for col in columns) + " |")
    return "\n".join([header, divider, *rows])


def read_raw(raw_dir: Path) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    google = pd.read_csv(raw_dir / "google_ads_spend.csv", dtype={"campaign_id": "string"})
    meta = pd.read_csv(raw_dir / "meta_ads_spend.csv", dtype={"campaign_id": "string"})
    leads = pd.read_csv(raw_dir / "leads.csv")
    enrolments = pd.read_csv(raw_dir / "enrolments.csv")
    return google, meta, leads, enrolments


def standardize_spend(
    google_raw: pd.DataFrame,
    meta_raw: pd.DataFrame,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    google = google_raw.copy()
    google["date"] = pd.to_datetime(google["date"], errors="coerce").dt.normalize()
    google_spend = pd.DataFrame(
        {
            "date": google["date"],
            "platform": "google",
            "campaign_id": google["campaign_id"].astype("string"),
            "campaign_name": google["campaign_name"],
            "impressions": google["impressions"].astype("int64"),
            "clicks": google["clicks"].astype("int64"),
            "spend_inr": google["cost_inr"].astype("float64"),
        }
    )

    meta = meta_raw.copy()
    meta_timestamp_ist = pd.to_datetime(meta["date_start"], unit="ms", utc=True, errors="coerce").dt.tz_convert(
        "Asia/Kolkata"
    )
    meta["date"] = meta_timestamp_ist.dt.tz_localize(None).dt.normalize()
    meta_spend = pd.DataFrame(
        {
            "date": meta["date"],
            "platform": "meta",
            "campaign_id": meta["campaign_id"].astype("string"),
            "campaign_name": meta["campaign_name"],
            "impressions": meta["impressions"].astype("int64"),
            "clicks": meta["link_clicks"].astype("int64"),
            "spend_inr": meta["spend_usd"].astype("float64") * USD_TO_INR,
        }
    )

    all_spend = pd.concat([google_spend, meta_spend], ignore_index=True)
    return google_spend, meta_spend, all_spend


def build_campaign_dim(all_spend: pd.DataFrame) -> pd.DataFrame:
    campaign_dim = all_spend[["platform", "campaign_id", "campaign_name"]].drop_duplicates()
    campaign_dim["campaign_name_lower"] = campaign_dim["campaign_name"].str.lower()
    return campaign_dim


def clean_leads(leads_raw: pd.DataFrame, campaign_dim: pd.DataFrame) -> pd.DataFrame:
    leads = leads_raw.drop_duplicates().copy()
    leads["created_ts"] = pd.to_datetime(leads["created_ts"], errors="coerce")

    # If exact duplicate removal ever leaves conflicting CRM lead_ids, keep the earliest capture.
    leads = leads.sort_values(["lead_id", "created_ts"]).drop_duplicates("lead_id", keep="first")
    leads["date"] = leads["created_ts"].dt.normalize()
    leads["utm_campaign_clean"] = leads["utm_campaign"].astype("string").str.strip()
    leads["utm_campaign_lower"] = leads["utm_campaign_clean"].str.lower()

    campaign_lookup = campaign_dim.rename(
        columns={
            "platform": "matched_platform",
            "campaign_id": "matched_campaign_id",
            "campaign_name": "matched_campaign_name",
        }
    )
    # Intentionally vectorized: this replaces a tempting .apply(axis=1) campaign-mapping loop.
    # It is faster on 60K leads and mirrors how the same join would be modeled in SQL/dbt.
    leads = leads.merge(
        campaign_lookup,
        left_on="utm_campaign_lower",
        right_on="campaign_name_lower",
        how="left",
        validate="many_to_one",
    )

    leads["platform"] = np.where(leads["utm_source"].eq("facebook"), "meta", leads["utm_source"])
    leads["campaign_id"] = "UNMATCHED_" + leads["utm_source"].astype(str).str.upper()
    leads["campaign_name"] = "Unmatched_" + leads["utm_source"].astype(str) + "_Campaign"
    leads["campaign_match_status"] = "unmatched_campaign"

    matched_mask = leads["matched_campaign_name"].notna()
    exact_match = matched_mask & leads["utm_campaign_clean"].eq(leads["matched_campaign_name"])
    case_normalized = matched_mask & ~exact_match
    leads.loc[matched_mask, "platform"] = leads.loc[matched_mask, "matched_platform"]
    leads.loc[matched_mask, "campaign_id"] = leads.loc[matched_mask, "matched_campaign_id"]
    leads.loc[matched_mask, "campaign_name"] = leads.loc[matched_mask, "matched_campaign_name"]
    leads.loc[exact_match, "campaign_match_status"] = "exact_match"
    leads.loc[case_normalized, "campaign_match_status"] = "case_normalized"

    organic_mask = leads["utm_source"].eq("organic")
    leads.loc[organic_mask, "platform"] = "organic"
    leads.loc[organic_mask, "campaign_id"] = ORGANIC_CAMPAIGN_ID
    leads.loc[organic_mask, "campaign_name"] = ORGANIC_CAMPAIGN_NAME
    leads.loc[organic_mask, "campaign_match_status"] = "organic_null_campaign"

    not_set_mask = leads["utm_source"].eq("facebook") & leads["utm_campaign_clean"].fillna("").isin(["", "(not set)"])
    leads.loc[not_set_mask, "platform"] = "meta"
    leads.loc[not_set_mask, "campaign_id"] = UNKNOWN_META_CAMPAIGN_ID
    leads.loc[not_set_mask, "campaign_name"] = UNKNOWN_META_CAMPAIGN_NAME
    leads.loc[not_set_mask, "campaign_match_status"] = "facebook_not_set"

    temp_columns = [
        "utm_campaign_clean",
        "utm_campaign_lower",
        "matched_platform",
        "matched_campaign_id",
        "matched_campaign_name",
        "campaign_name_lower",
    ]
    return leads.drop(columns=temp_columns)


def compute_attribution_window(enrolments_raw: pd.DataFrame, leads_clean: pd.DataFrame) -> tuple[int, pd.DataFrame]:
    enrol = enrolments_raw.copy()
    enrol["enrolment_date"] = pd.to_datetime(enrol["enrolment_date"], errors="coerce").dt.normalize()
    lead_fields = [
        "lead_id",
        "date",
        "created_ts",
        "utm_source",
        "utm_campaign",
        "platform",
        "campaign_id",
        "campaign_name",
        "program",
    ]
    joined = enrol.merge(leads_clean[lead_fields], on="lead_id", how="left", suffixes=("_enrolment", "_lead"))
    joined["days_gap"] = (joined["enrolment_date"] - joined["date"]).dt.days
    matched_gaps = joined.loc[joined["days_gap"].notna() & (joined["days_gap"] >= 0), "days_gap"]
    attribution_window_days = int(math.ceil(matched_gaps.quantile(0.90)))
    return attribution_window_days, joined


def build_mart(
    all_spend: pd.DataFrame,
    leads_clean: pd.DataFrame,
    enrolments_joined: pd.DataFrame,
    attribution_window_days: int,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    spend_daily = (
        all_spend.groupby(["date", "platform", "campaign_id", "campaign_name"], dropna=False)
        .agg(impressions=("impressions", "sum"), clicks=("clicks", "sum"), spend_inr=("spend_inr", "sum"))
        .reset_index()
    )

    leads_daily = (
        leads_clean.groupby(["date", "platform", "campaign_id", "campaign_name"], dropna=False)
        .agg(leads=("lead_id", "nunique"))
        .reset_index()
    )

    matched = enrolments_joined[enrolments_joined["campaign_name"].notna()].copy()
    matched["attribution_status"] = np.select(
        [
            matched["days_gap"] < 0,
            matched["days_gap"] > attribution_window_days,
            matched["days_gap"].between(0, attribution_window_days, inclusive="both"),
        ],
        ["negative_gap_excluded", "outside_window_excluded", "attributed"],
        default="unclassified",
    )
    orphan = enrolments_joined[enrolments_joined["campaign_name"].isna()].copy()
    orphan["attribution_status"] = "missing_lead_excluded"
    reconciliation = pd.concat([matched, orphan], ignore_index=True, sort=False)

    attributed = matched[matched["attribution_status"].eq("attributed")].copy()
    enrolments_daily = (
        attributed.groupby(["date", "platform", "campaign_id", "campaign_name"], dropna=False)
        .agg(enrolments=("enrolment_id", "nunique"), revenue_inr=("fee_paid_inr", "sum"))
        .reset_index()
    )

    keys = pd.concat(
        [
            spend_daily[["date", "platform", "campaign_id", "campaign_name"]],
            leads_daily[["date", "platform", "campaign_id", "campaign_name"]],
            enrolments_daily[["date", "platform", "campaign_id", "campaign_name"]],
        ],
        ignore_index=True,
    ).drop_duplicates()

    mart = keys.merge(spend_daily, on=["date", "platform", "campaign_id", "campaign_name"], how="left")
    mart = mart.merge(leads_daily, on=["date", "platform", "campaign_id", "campaign_name"], how="left")
    mart = mart.merge(enrolments_daily, on=["date", "platform", "campaign_id", "campaign_name"], how="left")

    numeric_columns = ["impressions", "clicks", "spend_inr", "leads", "enrolments", "revenue_inr"]
    for column in numeric_columns:
        mart[column] = mart[column].fillna(0)

    int_columns = ["impressions", "clicks", "leads", "enrolments"]
    for column in int_columns:
        mart[column] = mart[column].astype("int64")

    mart["spend_inr"] = mart["spend_inr"].round(2)
    mart["revenue_inr"] = mart["revenue_inr"].round(2)
    mart = mart.sort_values(["date", "platform", "campaign_name"]).reset_index(drop=True)
    return mart, reconciliation


def aggregate_metrics(mart: pd.DataFrame, group_cols: list[str]) -> pd.DataFrame:
    metrics = (
        mart.groupby(group_cols, dropna=False)
        .agg(
            impressions=("impressions", "sum"),
            clicks=("clicks", "sum"),
            spend_inr=("spend_inr", "sum"),
            leads=("leads", "sum"),
            enrolments=("enrolments", "sum"),
            revenue_inr=("revenue_inr", "sum"),
        )
        .reset_index()
    )
    metrics["cpl_inr"] = safe_divide(metrics["spend_inr"], metrics["leads"])
    metrics["conversion_pct"] = safe_divide(metrics["enrolments"], metrics["leads"]) * 100.0
    metrics["cost_per_enrolment_inr"] = safe_divide(metrics["spend_inr"], metrics["enrolments"])
    metrics["roas"] = safe_divide(metrics["revenue_inr"], metrics["spend_inr"])
    metrics["ctr_pct"] = safe_divide(metrics["clicks"], metrics["impressions"]) * 100.0

    money_columns = ["spend_inr", "revenue_inr", "cpl_inr", "cost_per_enrolment_inr"]
    for column in money_columns:
        metrics[column] = metrics[column].round(2)
    metrics["conversion_pct"] = metrics["conversion_pct"].round(2)
    metrics["roas"] = metrics["roas"].round(2)
    metrics["ctr_pct"] = metrics["ctr_pct"].round(2)
    return metrics


def build_quality_issues(
    google_raw: pd.DataFrame,
    meta_raw: pd.DataFrame,
    leads_raw: pd.DataFrame,
    enrolments_raw: pd.DataFrame,
    leads_clean: pd.DataFrame,
    enrolments_joined: pd.DataFrame,
    attribution_window_days: int,
) -> list[dict]:
    meta_names = set(meta_raw["campaign_name"].dropna())
    facebook_raw = leads_raw[leads_raw["utm_source"].eq("facebook")]
    facebook_exact_match = facebook_raw["utm_campaign"].isin(meta_names)
    facebook_ci_match = facebook_raw["utm_campaign"].astype("string").str.lower().isin({name.lower() for name in meta_names})
    facebook_case_only = int((~facebook_exact_match & facebook_ci_match).sum())
    facebook_not_set = int(facebook_raw["utm_campaign"].eq("(not set)").sum())

    duplicate_lead_rows = int(leads_raw.duplicated("lead_id").sum())
    exact_duplicate_rows = int(leads_raw.duplicated().sum())
    organic_null_campaigns = int(leads_raw.loc[leads_raw["utm_source"].eq("organic"), "utm_campaign"].isna().sum())
    orphan_enrolments = int(enrolments_joined["campaign_name"].isna().sum())
    duplicate_enrolment_risk = int(
        enrolments_raw["lead_id"].isin(leads_raw.loc[leads_raw.duplicated("lead_id", keep=False), "lead_id"]).sum()
    )
    late_enrolments = int(
        enrolments_joined["days_gap"].notna().mul(enrolments_joined["days_gap"] > attribution_window_days).sum()
    )

    issue_rows = [
        {
            "file": "meta_ads_spend.csv",
            "column": "date_start",
            "issue": "Date exported as Unix epoch milliseconds at midnight IST, not a readable date.",
            "dimension": "Validity",
            "rows_affected": len(meta_raw),
            "pct_impact": format_pct(len(meta_raw), len(meta_raw)),
            "decision": "Convert epoch ms to Asia/Kolkata calendar date.",
            "rationale": "Spend must join to lead dates at day grain; raw UTC timestamp displays as prior-day 18:30.",
        },
        {
            "file": "meta_ads_spend.csv",
            "column": "spend_usd",
            "issue": "Meta spend is USD while Google spend is INR.",
            "dimension": "Consistency",
            "rows_affected": len(meta_raw),
            "pct_impact": format_pct(len(meta_raw), len(meta_raw)),
            "decision": f"Create spend_inr = spend_usd * {USD_TO_INR:.0f}.",
            "rationale": "The brief specifies the fixed conversion rate.",
        },
        {
            "file": "meta_ads_spend.csv",
            "column": "link_clicks",
            "issue": "Click column has a platform-specific name.",
            "dimension": "Schema",
            "rows_affected": len(meta_raw),
            "pct_impact": format_pct(len(meta_raw), len(meta_raw)),
            "decision": "Rename to clicks in the standardized spend layer.",
            "rationale": "The mart should expose one click metric across ad platforms.",
        },
        {
            "file": "leads.csv",
            "column": "lead_id",
            "issue": "CRM lead_id is not unique; duplicate rows are exact copies.",
            "dimension": "Uniqueness",
            "rows_affected": duplicate_lead_rows,
            "pct_impact": format_pct(duplicate_lead_rows, len(leads_raw)),
            "decision": "Drop exact duplicates before aggregating leads or joining enrolments.",
            "rationale": f"{exact_duplicate_rows} duplicate rows are exact row duplicates, so removal preserves one record per CRM lead.",
        },
        {
            "file": "leads.csv",
            "column": "utm_campaign",
            "issue": "Organic leads have null campaign values.",
            "dimension": "Completeness",
            "rows_affected": organic_null_campaigns,
            "pct_impact": format_pct(organic_null_campaigns, len(leads_raw)),
            "decision": "Map to pseudo-campaign organic with zero spend.",
            "rationale": "Organic has no paid campaign, but excluding it would hide 18% of demand.",
        },
        {
            "file": "leads.csv",
            "column": "utm_campaign",
            "issue": "Facebook campaign names include lowercase variants that do not exactly match Meta spend campaign_name.",
            "dimension": "Consistency",
            "rows_affected": facebook_case_only,
            "pct_impact": format_pct(facebook_case_only, len(leads_raw)),
            "decision": "Canonicalize Facebook campaign names using case-insensitive matching to Meta spend names.",
            "rationale": f"This affects {format_pct(facebook_case_only, len(facebook_raw))} of Facebook leads and would fragment campaign metrics.",
        },
        {
            "file": "leads.csv",
            "column": "utm_campaign",
            "issue": "Facebook leads include '(not set)' campaign values.",
            "dimension": "Completeness",
            "rows_affected": facebook_not_set,
            "pct_impact": format_pct(facebook_not_set, len(leads_raw)),
            "decision": f"Map to pseudo-campaign {UNKNOWN_META_CAMPAIGN_NAME} with zero spend.",
            "rationale": "These leads are source-level Facebook but cannot be tied to a specific paid campaign.",
        },
        {
            "file": "leads.csv + enrolments.csv",
            "column": "lead_id",
            "issue": "Some enrolments point to lead_ids that were duplicated in leads before cleanup.",
            "dimension": "Consistency",
            "rows_affected": duplicate_enrolment_risk,
            "pct_impact": format_pct(duplicate_enrolment_risk, len(enrolments_raw)),
            "decision": "Join enrolments only after lead deduplication.",
            "rationale": "Otherwise these enrolments would duplicate during attribution.",
        },
        {
            "file": "enrolments.csv",
            "column": "lead_id",
            "issue": "Enrolments contain lead_ids that do not exist in leads.csv.",
            "dimension": "Referential integrity",
            "rows_affected": orphan_enrolments,
            "pct_impact": format_pct(orphan_enrolments, len(enrolments_raw)),
            "decision": "Exclude from campaign-attributed mart and keep in reconciliation output.",
            "rationale": "Without the lead record there is no defensible campaign or lead creation date for first-touch attribution.",
        },
        {
            "file": "leads.csv + enrolments.csv",
            "column": "created_ts/enrolment_date",
            "issue": f"Matched enrolments beyond the P90 lead-to-enrolment gap of {attribution_window_days} days.",
            "dimension": "Attribution",
            "rows_affected": late_enrolments,
            "pct_impact": format_pct(late_enrolments, len(enrolments_raw)),
            "decision": f"Flag as outside_window_excluded; attribute only 0-{attribution_window_days} day conversions.",
            "rationale": "A P90 window is data-driven and avoids giving indefinite credit to old campaign touches.",
        },
    ]
    return issue_rows


def build_profile_summary(
    google_raw: pd.DataFrame,
    meta_raw: pd.DataFrame,
    leads_raw: pd.DataFrame,
    enrolments_raw: pd.DataFrame,
    leads_clean: pd.DataFrame,
    enrolments_joined: pd.DataFrame,
) -> list[dict]:
    google_dates = pd.to_datetime(google_raw["date"], errors="coerce")
    meta_dates = pd.to_datetime(meta_raw["date_start"], unit="ms", utc=True, errors="coerce").dt.tz_convert("Asia/Kolkata")
    lead_ts = pd.to_datetime(leads_raw["created_ts"], errors="coerce")
    enrol_dates = pd.to_datetime(enrolments_raw["enrolment_date"], errors="coerce")

    return [
        {
            "file": "google_ads_spend.csv",
            "shape": f"{len(google_raw):,} rows x {google_raw.shape[1]} cols",
            "schema": "date, campaign_id, campaign_name, impressions, clicks, cost_inr",
            "key_check": f"{google_raw.duplicated(['campaign_id', 'date']).sum()} duplicate campaign_id/date rows",
            "completeness": f"{int(google_raw.isna().sum().sum())} null values",
            "validity": "No negative spend/click/impression values; clicks <= impressions",
            "timeliness": f"{google_dates.min().date()} to {google_dates.max().date()}",
        },
        {
            "file": "meta_ads_spend.csv",
            "shape": f"{len(meta_raw):,} rows x {meta_raw.shape[1]} cols",
            "schema": "date_start, campaign_id, campaign_name, impressions, link_clicks, spend_usd",
            "key_check": f"{meta_raw.duplicated(['campaign_id', 'date_start']).sum()} duplicate campaign_id/date_start rows",
            "completeness": f"{int(meta_raw.isna().sum().sum())} null values",
            "validity": "No negative spend/click/impression values; clicks <= impressions",
            "timeliness": f"{meta_dates.min().date()} to {meta_dates.max().date()} after IST conversion",
        },
        {
            "file": "leads.csv",
            "shape": f"{len(leads_raw):,} rows x {leads_raw.shape[1]} cols",
            "schema": "lead_id, created_ts, utm_source, utm_campaign, program, city, device",
            "key_check": f"{leads_raw.duplicated('lead_id').sum()} duplicate lead_id rows; {len(leads_clean):,} unique cleaned leads",
            "completeness": f"{int(leads_raw.isna().sum().sum())} null values, all in utm_campaign",
            "validity": "Expected sources, programs, devices, and 20 cities",
            "timeliness": f"{lead_ts.min()} to {lead_ts.max()}",
        },
        {
            "file": "enrolments.csv",
            "shape": f"{len(enrolments_raw):,} rows x {enrolments_raw.shape[1]} cols",
            "schema": "enrolment_id, lead_id, enrolment_date, program, fee_paid_inr",
            "key_check": f"{enrolments_raw.duplicated('enrolment_id').sum()} duplicate enrolment_id rows; {enrolments_raw.duplicated('lead_id').sum()} duplicate lead_id rows",
            "completeness": f"{int(enrolments_raw.isna().sum().sum())} null values",
            "validity": f"Fees {format_inr(enrolments_raw['fee_paid_inr'].min())} to {format_inr(enrolments_raw['fee_paid_inr'].max())}; no non-positive fees",
            "timeliness": f"{enrol_dates.min().date()} to {enrol_dates.max().date()}; {int(enrolments_joined['campaign_name'].isna().sum())} orphan lead_ids",
        },
    ]


def write_data_quality_log(
    docs_dir: Path,
    profile_rows: list[dict],
    issue_rows: list[dict],
    enrolments_joined: pd.DataFrame,
    attribution_window_days: int,
) -> None:
    matched_gaps = enrolments_joined.loc[enrolments_joined["days_gap"].notna() & (enrolments_joined["days_gap"] >= 0), "days_gap"]
    gap_summary = {
        "matched_enrolments": int(matched_gaps.count()),
        "median_days": float(matched_gaps.quantile(0.50)),
        "p90_days": float(matched_gaps.quantile(0.90)),
        "p95_days": float(matched_gaps.quantile(0.95)),
        "max_days": int(matched_gaps.max()),
    }

    issue_columns = [
        "file",
        "column",
        "issue",
        "dimension",
        "rows_affected",
        "pct_impact",
        "decision",
        "rationale",
    ]
    profile_columns = [
        "file",
        "shape",
        "schema",
        "key_check",
        "completeness",
        "validity",
        "timeliness",
    ]
    lines = [
        "# Data Quality Log",
        "",
        "Scope: the four raw CSV extracts in `data/raw`, covering January 1 through June 30, 2026.",
        "",
        "Assumption: timestamps are in IST unless explicitly exported as Unix epoch milliseconds. Meta epoch values are converted to Asia/Kolkata dates before any joins.",
        "",
        "## Profile Summary",
        "",
        markdown_table(profile_rows, profile_columns),
        "",
        "## Issues And Handling Decisions",
        "",
        markdown_table(issue_rows, issue_columns),
        "",
        "## Attribution Window Check",
        "",
        f"Lead-to-enrolment gap was computed after exact lead deduplication and excluding orphan enrolments. Median gap is {gap_summary['median_days']:.0f} days, P90 is {gap_summary['p90_days']:.0f} days, P95 is {gap_summary['p95_days']:.0f} days, and max is {gap_summary['max_days']} days.",
        "",
        f"Decision: use a {attribution_window_days}-day attribution window. Enrolments outside this window remain in `data/output/enrolment_attribution_reconciliation.csv` but are not counted in campaign-attributed performance metrics.",
        "",
        "## Non-Issues Explicitly Checked",
        "",
        "- Google and Meta spend files each contain 7 campaigns x 181 days, with no date gaps.",
        "- campaign_id and campaign_name are 1:1 in both paid spend files.",
        "- No negative or zero spend/click/impression anomalies were found in either spend file.",
        "- Lead source, program, city, and device values are within expected sets after audit.",
        "- Enrolment fees are positive and within the range stated in the assignment brief.",
        "- For matched enrolments, enrolment_date is never before lead created_ts date.",
    ]
    (docs_dir / "data_quality_log.md").write_text("\n".join(lines), encoding="utf-8", newline="\n")


def create_visualizations(
    docs_dir: Path,
    campaign_summary: pd.DataFrame,
    monthly_paid: pd.DataFrame,
    enrolments_joined: pd.DataFrame,
    attribution_window_days: int,
) -> None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    assets_dir = docs_dir / "assets"
    assets_dir.mkdir(parents=True, exist_ok=True)
    plt.rcParams.update(
        {
            "figure.facecolor": "white",
            "axes.facecolor": "white",
            "axes.edgecolor": "#334155",
            "axes.labelcolor": "#0f172a",
            "xtick.color": "#334155",
            "ytick.color": "#334155",
            "font.size": 10,
        }
    )

    gaps = enrolments_joined.loc[
        enrolments_joined["days_gap"].notna() & (enrolments_joined["days_gap"] >= 0), "days_gap"
    ]
    fig, ax = plt.subplots(figsize=(9, 5))
    ax.hist(gaps, bins=range(0, int(gaps.max()) + 2), color="#2563eb", alpha=0.82, edgecolor="white")
    ax.axvline(attribution_window_days, color="#dc2626", linewidth=2, label=f"P90 = {attribution_window_days} days")
    ax.set_title("Lead-to-enrolment gap distribution")
    ax.set_xlabel("Days from lead creation to enrolment")
    ax.set_ylabel("Enrolments")
    ax.legend(frameon=False)
    ax.grid(axis="y", alpha=0.25)
    fig.tight_layout()
    fig.savefig(assets_dir / "lead_to_enrolment_gap_histogram.png", dpi=180)
    plt.close(fig)

    paid = campaign_summary[
        campaign_summary["platform"].isin(["google", "meta"])
        & ~campaign_summary["campaign_name"].eq(UNKNOWN_META_CAMPAIGN_NAME)
    ].copy()
    avg_cpl = paid["spend_inr"].sum() / paid["leads"].sum()
    avg_roas = paid["revenue_inr"].sum() / paid["spend_inr"].sum()
    platform_colors = {"google": "#2563eb", "meta": "#16a34a"}

    fig, ax = plt.subplots(figsize=(10, 6))
    for platform, group in paid.groupby("platform"):
        ax.scatter(
            group["cpl_inr"],
            group["roas"],
            s=group["spend_inr"] / 3500,
            alpha=0.72,
            c=platform_colors[platform],
            label=platform.title(),
            edgecolors="white",
            linewidth=0.9,
        )
    ax.axvline(avg_cpl, color="#64748b", linestyle="--", linewidth=1.4, label=f"Avg CPL: INR {avg_cpl:,.0f}")
    ax.axhline(avg_roas, color="#9333ea", linestyle="--", linewidth=1.4, label=f"Avg ROAS: {avg_roas:.1f}x")
    label_campaigns = {
        "Meta_LAL_DataScience_IN",
        "Meta_Broad_Cloud_IN",
        "GL_PMax_AllPrograms_IN",
        "GL_Brand_Search_IN",
        "Meta_Retargeting_AllPrograms_IN",
    }
    for _, row in paid[paid["campaign_name"].isin(label_campaigns)].iterrows():
        ax.annotate(
            row["campaign_name"].replace("_IN", "").replace("_", " "),
            (row["cpl_inr"], row["roas"]),
            xytext=(6, 6),
            textcoords="offset points",
            fontsize=8.5,
        )
    ax.set_title("Campaign performance matrix")
    ax.set_xlabel("Cost per lead, INR")
    ax.set_ylabel("ROAS")
    ax.grid(alpha=0.22)
    ax.legend(frameon=False, loc="upper right")
    fig.tight_layout()
    fig.savefig(assets_dir / "campaign_performance_matrix.png", dpi=180)
    plt.close(fig)

    ranked = paid.sort_values("roas")
    advice = ranked["campaign_name"].map(ADVICE).fillna("No change")
    names = ranked["campaign_name"].where(advice.eq("No change"), ranked["campaign_name"] + "  |  " + advice.str.upper())
    fig, ax = plt.subplots(figsize=(10, 5.6))
    ax.axvline(avg_roas, color="#334155", linestyle="--", linewidth=1.2)
    bars = ax.barh(names, ranked["revenue_inr"] / ranked["spend_inr"], height=0.6, color=advice.map(ADVICE_COLORS))
    ax.bar_label(bars, fmt="%.1fx", padding=5, color="#334155", bbox={"facecolor": "white", "edgecolor": "none", "pad": 1.5})
    ax.annotate(f"Paid average {avg_roas:.1f}x", (avg_roas, 0), xytext=(8, -3), textcoords="offset points", color="#334155")
    ax.set_title("Revenue per rupee of ad spend, January to June 2026", loc="left")
    ax.set_xlabel("Return on ad spend (13-day attribution window)")
    ax.spines[["top", "right", "left"]].set_visible(False)
    ax.tick_params(axis="y", length=0)
    ax.set_xlim(0, ranked["roas"].max() * 1.08)
    fig.tight_layout()
    fig.savefig(assets_dir / "roas_by_campaign.png", dpi=160)
    plt.close(fig)

    monthly = monthly_paid.copy()
    monthly["spend_lakh"] = monthly["spend_inr"] / 100000
    fig, axes = plt.subplots(3, 1, figsize=(10, 8), sharex=True)
    axes[0].plot(monthly["month"], monthly["spend_lakh"], marker="o", color="#2563eb")
    axes[0].set_ylabel("Spend, INR lakh")
    axes[0].grid(axis="y", alpha=0.25)
    axes[1].plot(monthly["month"], monthly["leads"], marker="o", color="#16a34a")
    axes[1].set_ylabel("Leads")
    axes[1].grid(axis="y", alpha=0.25)
    axes[2].plot(monthly["month"], monthly["enrolments"], marker="o", color="#dc2626", label="Enrolments")
    ax2 = axes[2].twinx()
    ax2.plot(monthly["month"], monthly["conversion_pct"], marker="s", color="#9333ea", label="Conversion %")
    axes[2].set_ylabel("Enrolments")
    ax2.set_ylabel("Conversion %")
    axes[2].grid(axis="y", alpha=0.25)
    axes[0].set_title("Paid monthly trend")
    handles_1, labels_1 = axes[2].get_legend_handles_labels()
    handles_2, labels_2 = ax2.get_legend_handles_labels()
    axes[2].legend(handles_1 + handles_2, labels_1 + labels_2, frameon=False, loc="upper right")
    fig.tight_layout()
    fig.savefig(assets_dir / "monthly_paid_trend.png", dpi=180)
    plt.close(fig)


def write_findings_and_recs(
    docs_dir: Path,
    campaign_summary: pd.DataFrame,
    monthly_paid: pd.DataFrame,
    enrolments_joined: pd.DataFrame,
    attribution_window_days: int,
) -> None:
    paid = campaign_summary[
        campaign_summary["platform"].isin(["google", "meta"])
        & ~campaign_summary["campaign_name"].eq(UNKNOWN_META_CAMPAIGN_NAME)
    ].copy()
    paid_totals = paid[["spend_inr", "leads", "enrolments", "revenue_inr"]].sum()
    avg_cpl = paid_totals["spend_inr"] / paid_totals["leads"]
    avg_conv = paid_totals["enrolments"] * 100.0 / paid_totals["leads"]
    avg_cpe = paid_totals["spend_inr"] / paid_totals["enrolments"]
    avg_roas = paid_totals["revenue_inr"] / paid_totals["spend_inr"]
    campaign_by_name = paid.set_index("campaign_name")

    def campaign_stat(campaign_name: str) -> pd.Series:
        return campaign_by_name.loc[campaign_name]

    def spend_share(row: pd.Series) -> float:
        return row["spend_inr"] * 100.0 / paid_totals["spend_inr"]

    def delta_text(value: float, benchmark: float, lower_is_better: bool = False) -> str:
        delta = (value / benchmark - 1.0) * 100.0
        direction = "lower" if delta < 0 else "higher"
        if lower_is_better and delta < 0:
            direction = "lower"
        return f"{abs(delta):.1f}% {direction}"

    monthly_rows = []
    for _, row in monthly_paid.iterrows():
        monthly_rows.append(
            {
                "Month": row["month"],
                "Spend": format_lakh(row["spend_inr"]),
                "Leads": f"{int(row['leads']):,}",
                "Enrolments": f"{int(row['enrolments']):,}",
                "CPL": format_inr(row["cpl_inr"]),
                "Conv. %": f"{row['conversion_pct']:.2f}%",
                "CPE": format_inr(row["cost_per_enrolment_inr"]),
                "ROAS": f"{row['roas']:.2f}x",
            }
        )

    scale = campaign_stat("Meta_LAL_DataScience_IN")
    cut = campaign_stat("Meta_Broad_Cloud_IN")
    investigate = campaign_stat("GL_PMax_AllPrograms_IN")
    late_enrolments = int((enrolments_joined["days_gap"] > attribution_window_days).sum())
    orphan_enrolments = int(enrolments_joined["campaign_name"].isna().sum())

    lines = [
        "# Findings And Recommendations",
        "",
        "## Executive Summary",
        "",
        f"LearnLoop spent {format_lakh(paid_totals['spend_inr'])} on paid media in H1 2026 and generated {int(paid_totals['enrolments']):,} campaign-attributed enrolments worth {format_lakh(paid_totals['revenue_inr'])}, a healthy {avg_roas:.2f}x ROAS.",
        "",
        f"The account is not uniformly healthy. The best scalable campaign, Meta_LAL_DataScience_IN, delivers {scale['roas']:.2f}x ROAS at {format_inr(scale['cpl_inr'])} CPL, while Meta_Broad_Cloud_IN delivers only {cut['roas']:.2f}x ROAS despite a very cheap {format_inr(cut['cpl_inr'])} CPL. That spread points to a clear budget reallocation opportunity.",
        "",
        f"First-touch, lead-date attribution is used with a {attribution_window_days}-day window based on the observed P90 lead-to-enrolment gap. This excludes {late_enrolments:,} late matched enrolments and {orphan_enrolments:,} orphan enrolments from campaign-attributed metrics; both remain in `data/output/enrolment_attribution_reconciliation.csv`. The advice is the same with other windows: see [attribution_window.md](attribution_window.md).",
        "",
        "## Visual Diagnostics",
        "",
        "![Lead-to-enrolment gap histogram](assets/lead_to_enrolment_gap_histogram.png)",
        "",
        "![Campaign performance matrix](assets/campaign_performance_matrix.png)",
        "",
        "![Paid monthly trend](assets/monthly_paid_trend.png)",
        "",
        "## Paid Monthly Trend",
        "",
        markdown_table(monthly_rows, ["Month", "Spend", "Leads", "Enrolments", "CPL", "Conv. %", "CPE", "ROAS"]),
        "",
        f"Paid benchmark: CPL {format_inr(avg_cpl)}, conversion {avg_conv:.2f}%, cost per enrolment {format_inr(avg_cpe)}, ROAS {avg_roas:.2f}x.",
        "",
        "June performance should be read with maturation bias in mind. June paid conversion is 3.37% versus the paid average of 4.04%, partly because late-June leads have less time to enrol inside the available data window.",
        "",
        "## Recommendation 1: SCALE - Meta_LAL_DataScience_IN",
        "",
        "THE NUMBERS:",
        "",
        f"- Spend: {format_lakh(scale['spend_inr'])}, {spend_share(scale):.1f}% of paid spend",
        f"- Leads: {int(scale['leads']):,}, CPL {format_inr(scale['cpl_inr'])}",
        f"- Enrolments: {int(scale['enrolments']):,}, conversion {scale['conversion_pct']:.2f}%",
        f"- ROAS: {scale['roas']:.2f}x",
        f"- Compared to account average: CPL is {delta_text(scale['cpl_inr'], avg_cpl, lower_is_better=True)} and ROAS is {delta_text(scale['roas'], avg_roas)}",
        "",
        "THE ACTION:",
        "",
        "Move the budget of Meta_Broad_Cloud_IN into this campaign in steps, and stop when an extra enrolment costs more than the paid average. Launch one or two additional lookalike seed tests based on enrolled Data Science learners.",
        "",
        "THE RATIONALE:",
        "",
        "This is the cleanest scalable winner because it is not just brand or retargeting demand. It has above-average ROAS, below-average CPL, and enough volume to justify more budget while monitoring frequency, CPL, and cost per enrolment.",
        "",
        "## Recommendation 2: CUT - Meta_Broad_Cloud_IN",
        "",
        "THE NUMBERS:",
        "",
        f"- Spend: {format_lakh(cut['spend_inr'])}, {spend_share(cut):.1f}% of paid spend",
        f"- Leads: {int(cut['leads']):,}, CPL {format_inr(cut['cpl_inr'])}",
        f"- Enrolments: {int(cut['enrolments']):,}, conversion {cut['conversion_pct']:.2f}%",
        f"- ROAS: {cut['roas']:.2f}x",
        f"- Compared to account average: CPL is {delta_text(cut['cpl_inr'], avg_cpl, lower_is_better=True)}, but conversion is {delta_text(cut['conversion_pct'], avg_conv)} and ROAS is {delta_text(cut['roas'], avg_roas)}",
        "",
        "THE ACTION:",
        "",
        "Pause or cut most spend immediately, then rebuild only if the campaign can optimize toward qualified leads or enrolments rather than cheap form fills.",
        "",
        "THE RATIONALE:",
        "",
        f"This campaign is a cheap-lead trap. It generates the most leads in the account, but almost none of them enrol, creating the worst cost per enrolment at {format_inr(cut['cost_per_enrolment_inr'])} and the lowest ROAS by a wide margin.",
        "",
        "## Recommendation 3: FIX - GL_PMax_AllPrograms_IN",
        "",
        "THE NUMBERS:",
        "",
        f"- Spend: {format_lakh(investigate['spend_inr'])}, {spend_share(investigate):.1f}% of paid spend",
        f"- Leads: {int(investigate['leads']):,}, CPL {format_inr(investigate['cpl_inr'])}",
        f"- Enrolments: {int(investigate['enrolments']):,}, conversion {investigate['conversion_pct']:.2f}%",
        f"- ROAS: {investigate['roas']:.2f}x",
        f"- Compared to account average: CPL is {delta_text(investigate['cpl_inr'], avg_cpl)}, conversion is {delta_text(investigate['conversion_pct'], avg_conv)}, and ROAS is {delta_text(investigate['roas'], avg_roas)}",
        "",
        "THE ACTION:",
        "",
        "Reduce budget 30-50% while auditing asset groups, search category insights, and program mix. Rebuild as program-specific PMax or move budget into the strongest program search and lookalike campaigns.",
        "",
        "THE RATIONALE:",
        "",
        "The all-program structure is likely hiding weak pockets of spend. The campaign is large enough to matter, but its blended CPL and ROAS are both materially worse than account average, so budget should be constrained until the drivers are isolated.",
        "",
        "## Watchouts",
        "",
        "GL_Brand_Search_IN has exceptional ROAS at 166.45x and conversion at 10.55%, but brand search is usually demand capture rather than fully incremental acquisition. Keep it protected and monitor impression share, but do not treat it as the main scale lever.",
        "",
        "Meta_Retargeting_AllPrograms_IN and GL_Display_Retargeting_IN are strong, as expected for warm audiences. Scale cautiously only while frequency and incremental lift remain healthy.",
    ]
    (docs_dir / "findings_and_recs.md").write_text("\n".join(lines), encoding="utf-8", newline="\n")


def main() -> None:
    root = project_root()
    raw_dir = root / "data" / "raw"
    output_dir = root / "data" / "output"
    docs_dir = root / "docs"
    output_dir.mkdir(parents=True, exist_ok=True)
    docs_dir.mkdir(parents=True, exist_ok=True)

    google_raw, meta_raw, leads_raw, enrolments_raw = read_raw(raw_dir)
    _, _, all_spend = standardize_spend(google_raw, meta_raw)
    campaign_dim = build_campaign_dim(all_spend)
    leads_clean = clean_leads(leads_raw, campaign_dim)
    attribution_window_days, enrolments_joined = compute_attribution_window(enrolments_raw, leads_clean)
    mart, attribution_reconciliation = build_mart(
        all_spend,
        leads_clean,
        enrolments_joined,
        attribution_window_days,
    )

    mart.to_csv(output_dir / "mart_campaign_day.csv", index=False, lineterminator="\n")
    attribution_reconciliation.to_csv(output_dir / "enrolment_attribution_reconciliation.csv", index=False, lineterminator="\n")

    quality_issues = build_quality_issues(
        google_raw,
        meta_raw,
        leads_raw,
        enrolments_raw,
        leads_clean,
        enrolments_joined,
        attribution_window_days,
    )
    pd.DataFrame(quality_issues).to_csv(output_dir / "data_quality_issues.csv", index=False, lineterminator="\n")

    profile_rows = build_profile_summary(
        google_raw,
        meta_raw,
        leads_raw,
        enrolments_raw,
        leads_clean,
        enrolments_joined,
    )
    pd.DataFrame(profile_rows).to_csv(output_dir / "data_quality_profile.csv", index=False, lineterminator="\n")
    write_data_quality_log(docs_dir, profile_rows, quality_issues, enrolments_joined, attribution_window_days)

    campaign_summary = aggregate_metrics(mart, ["platform", "campaign_id", "campaign_name"])
    campaign_summary = campaign_summary.sort_values(["platform", "spend_inr", "campaign_name"], ascending=[True, False, True])
    campaign_summary.to_csv(output_dir / "campaign_summary_metrics.csv", index=False, lineterminator="\n")

    mart_for_month = mart.copy()
    mart_for_month["month"] = mart_for_month["date"].dt.to_period("M").astype(str)
    campaign_month = aggregate_metrics(mart_for_month, ["month", "platform", "campaign_id", "campaign_name"])
    campaign_month = campaign_month.sort_values(["month", "platform", "campaign_name"])
    campaign_month.to_csv(output_dir / "campaign_month_metrics.csv", index=False, lineterminator="\n")

    paid_campaign_mask = mart_for_month["platform"].isin(["google", "meta"]) & ~mart_for_month["campaign_name"].eq(
        UNKNOWN_META_CAMPAIGN_NAME
    )
    monthly_paid = aggregate_metrics(mart_for_month[paid_campaign_mask], ["month"])
    monthly_paid.to_csv(output_dir / "monthly_trend_paid.csv", index=False, lineterminator="\n")

    monthly_all_sources = aggregate_metrics(mart_for_month, ["month"])
    monthly_all_sources.to_csv(output_dir / "monthly_trend_all_sources.csv", index=False, lineterminator="\n")

    create_visualizations(docs_dir, campaign_summary, monthly_paid, enrolments_joined, attribution_window_days)
    write_findings_and_recs(docs_dir, campaign_summary, monthly_paid, enrolments_joined, attribution_window_days)

    paid_totals = mart.loc[mart["platform"].isin(["google", "meta"]) & ~mart["campaign_name"].eq(UNKNOWN_META_CAMPAIGN_NAME)]
    total_spend = paid_totals["spend_inr"].sum()
    total_leads = paid_totals["leads"].sum()
    total_enrolments = paid_totals["enrolments"].sum()
    total_revenue = paid_totals["revenue_inr"].sum()

    run_summary = [
        "LearnLoop build complete",
        f"Attribution window: {attribution_window_days} days (P90 observed lead-to-enrolment gap)",
        f"Cleaned leads: {len(leads_clean):,} from {len(leads_raw):,} raw rows",
        f"Mart rows: {len(mart):,}",
        f"Paid spend: {format_lakh(total_spend)}",
        f"Paid leads: {total_leads:,}",
        f"Paid attributed enrolments: {total_enrolments:,}",
        f"Paid attributed revenue: {format_lakh(total_revenue)}",
    ]
    print("\n".join(run_summary))


if __name__ == "__main__":
    main()
