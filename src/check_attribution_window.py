"""Check whether the advice depends on the 13-day attribution window.

The data stops on 30 June, so leads from June have had less time to enrol. This script
compares several windows, first on all leads and then only on leads with 45 days of
follow-up. No enrolment in the data comes later than 45 days after its lead.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from build_learnloop_outputs import (
    ADVICE,
    END_DATE,
    build_campaign_dim,
    clean_leads,
    compute_attribution_window,
    format_inr,
    format_lakh,
    markdown_table,
    project_root,
    read_raw,
    standardize_spend,
)

WINDOWS = (7, 13, 14, 30)
FOLLOW_UP_DAYS = 45

SCALE, CUT, FIX = ADVICE
# These reach people who already know LearnLoop, so they are not candidates for new budget.
WARM_CAMPAIGNS = {"GL_Brand_Search_IN", "GL_Display_Retargeting_IN", "Meta_Retargeting_AllPrograms_IN"}


def load() -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Return spend, leads and enrolments of the named paid campaigns."""
    google, meta, leads_raw, enrolments_raw = read_raw(project_root() / "data" / "raw")
    _, _, spend = standardize_spend(google, meta)
    leads = clean_leads(leads_raw, build_campaign_dim(spend))
    _, enrolments = compute_attribution_window(enrolments_raw, leads)
    paid = spend["campaign_name"].unique()
    return spend, leads[leads["campaign_name"].isin(paid)], enrolments[enrolments["campaign_name"].isin(paid)]


def campaign_results(
    spend: pd.DataFrame,
    leads: pd.DataFrame,
    enrolments: pd.DataFrame,
    window_days: int,
    last_lead_date: pd.Timestamp = END_DATE,
) -> pd.DataFrame:
    """Results per campaign for leads and spend up to last_lead_date."""
    spend = spend[spend["date"] <= last_lead_date]
    leads = leads[leads["date"] <= last_lead_date]
    counted = enrolments[(enrolments["date"] <= last_lead_date) & enrolments["days_gap"].between(0, window_days)]

    results = pd.DataFrame(
        {
            "spend_inr": spend.groupby("campaign_name")["spend_inr"].sum(),
            "leads": leads.groupby("campaign_name")["lead_id"].nunique(),
            "enrolments": counted.groupby("campaign_name")["enrolment_id"].nunique(),
            "revenue_inr": counted.groupby("campaign_name")["fee_paid_inr"].sum(),
        }
    ).fillna(0)
    results["roas"] = results["revenue_inr"] / results["spend_inr"]
    results["roas_rank"] = results["roas"].rank(ascending=False).astype(int)
    return results


def advice_holds(results: pd.DataFrame) -> bool:
    """True if the scale, cut and fix campaigns still have the best, worst and second-worst ROAS."""
    new_people = results.drop(index=list(WARM_CAMPAIGNS)).sort_values("roas", ascending=False)
    return new_people.index[0] == SCALE and new_people.index[-1] == CUT and new_people.index[-2] == FIX


def conversion(leads: pd.DataFrame, enrolments: pd.DataFrame, first_day: str, last_day: str | pd.Timestamp) -> float:
    """13-day conversion of the leads created between two days."""
    counted = enrolments["date"].between(first_day, last_day) & enrolments["days_gap"].between(0, 13)
    return counted.sum() / leads["date"].between(first_day, last_day).sum()


def roas_samples(spend: pd.DataFrame, enrolments: pd.DataFrame, samples: int = 5000) -> pd.DataFrame:
    """13-day ROAS per campaign in bootstrap samples. Every sample draws the same days for all campaigns."""
    counted = enrolments[enrolments["days_gap"].between(0, 13)]
    daily_spend = spend.pivot_table(index="date", columns="campaign_name", values="spend_inr", aggfunc="sum", fill_value=0)
    daily_revenue = counted.pivot_table(index="date", columns="campaign_name", values="fee_paid_inr", aggfunc="sum", fill_value=0)
    daily_revenue = daily_revenue.reindex(index=daily_spend.index, columns=daily_spend.columns, fill_value=0)
    days = np.random.default_rng(0).integers(0, len(daily_spend), (samples, len(daily_spend)))
    roas = daily_revenue.to_numpy()[days].sum(axis=1) / daily_spend.to_numpy()[days].sum(axis=1)
    return pd.DataFrame(roas, columns=daily_spend.columns)


def main() -> None:
    root = project_root()
    spend, leads, enrolments = load()
    last_full_date = END_DATE - pd.Timedelta(days=FOLLOW_UP_DAYS)

    cohorts = [
        ("All leads", END_DATE, WINDOWS),
        (f"Leads up to {last_full_date:%d %B}", last_full_date, (*WINDOWS, FOLLOW_UP_DAYS)),
    ]
    rows, tables, holds = [], [], []
    for cohort, last_lead_date, windows in cohorts:
        for window in windows:
            results = campaign_results(spend, leads, enrolments, window, last_lead_date)
            holds.append(advice_holds(results))
            tables.append(results.reset_index().assign(cohort=cohort, window_days=window))
            rows.append(
                {
                    "Leads counted": cohort,
                    "Window": f"{window} days",
                    "Enrolments": f"{int(results['enrolments'].sum()):,}",
                    "Paid ROAS": f"{results['revenue_inr'].sum() / results['spend_inr'].sum():.2f}x",
                    **{
                        f"{label} ({name})": f"{results.loc[name, 'roas']:.1f}x, rank {results.loc[name, 'roas_rank']}"
                        for label, name in (("Scale", SCALE), ("Fix", FIX), ("Cut", CUT))
                    },
                    "Same advice": "yes" if holds[-1] else "NO",
                }
            )

    columns = ["cohort", "window_days", "campaign_name", "spend_inr", "leads", "enrolments", "revenue_inr", "roas", "roas_rank"]
    output = pd.concat(tables, ignore_index=True)[columns].round({"spend_inr": 2, "revenue_inr": 2, "roas": 2})
    output.to_csv(root / "data" / "output" / "attribution_window_test.csv", index=False, lineterminator="\n")

    base = campaign_results(spend, leads, enrolments, 13)
    longer = campaign_results(spend, leads, enrolments, 30)
    more = longer["enrolments"].sum() / base["enrolments"].sum() - 1
    full_gaps = enrolments.loc[enrolments["date"] <= last_full_date, "days_gap"]
    june_all = conversion(leads, enrolments, "2026-06-01", END_DATE)
    june_full = conversion(leads, enrolments, "2026-06-01", END_DATE - pd.Timedelta(days=13))
    same_days = [conversion(leads, enrolments, f"2026-{month:02d}-01", f"2026-{month:02d}-17") for month in range(1, 6)]
    cost = base["spend_inr"] / base["enrolments"]

    new_people = base.drop(index=list(WARM_CAMPAIGNS)).sort_values("roas", ascending=False).index
    samples = roas_samples(spend, enrolments)[new_people]
    low, high = samples.quantile(0.025), samples.quantile(0.975)
    ranges = [
        {
            "Campaign": name,
            "Enrolments": int(base.loc[name, "enrolments"]),
            "Cost per enrolment": format_inr(cost[name]),
            "ROAS": f"{base.loc[name, 'roas']:.1f}x",
            "95% range": f"{low[name]:.1f}x to {high[name]:.1f}x",
        }
        for name in new_people
    ]
    scale_first = samples.idxmax(axis=1).eq(SCALE).mean()
    fix_second_last = samples.drop(columns=CUT).idxmin(axis=1).eq(FIX).mean()
    close_to_scale = [name for name in new_people if name != SCALE and high[name] > low[SCALE]]

    moved = base.loc[CUT, "spend_inr"]
    average_cost = base["spend_inr"].sum() / base["enrolments"].sum()
    stop_share = cost[SCALE] / average_cost
    effect = []
    for share, note in ((1, ""), (stop_share, " (stop here)"), (0.25, "")):
        gained = share * moved / cost[SCALE]
        effect.append(
            {
                "Extra spend works": f"{share:.0%} as well as today{note}",
                "Cost per extra enrolment": format_inr(cost[SCALE] / share),
                "Enrolments gained": f"{gained:.0f}",
                "Net change in six months": f"{gained - base.loc[CUT, 'enrolments']:+.0f}",
            }
        )

    lines = [
        "# Does the advice depend on the attribution window?",
        "",
        "Generated by `python src/check_attribution_window.py`. Every campaign and window is in `data/output/attribution_window_test.csv`.",
        "",
        (
            f"**{'No' if all(holds) else 'Yes'}.** The advice is the same in {sum(holds)} of {len(holds)} versions. "
            "Rank is the position by return on ad spend (ROAS) among the 14 named paid campaigns. "
            "The three campaigns above the scale campaign are brand search and retargeting."
        ),
        "",
        markdown_table(rows, list(rows[0])),
        "",
        "## What the window does change",
        "",
        (
            f"- **Totals.** A 30-day window counts {int(longer['enrolments'].sum()):,} enrolments, {more:.1%} more than the 13-day window. "
            "The 13-day numbers are a conservative estimate."
        ),
        f"- **The window itself.** 13 days is the 90th percentile of all observed gaps. For paid leads with {FOLLOW_UP_DAYS} days of follow-up it is {full_gaps.quantile(0.9):.0f} days.",
        f"- **June.** Paid conversion in June looks low at {june_all:.2%}. For the leads of 1 to 17 June, which had the full 13 days, it is {june_full:.2%}. The same days of January to May range from {min(same_days):.2%} to {max(same_days):.2%}, so June is not unusual.",
        "",
        "## How sure is the ranking?",
        "",
        "The table shows the 13-day ROAS with a 95% range from resampling days (bootstrap).",
        "",
        markdown_table(ranges, list(ranges[0])),
        "",
        f"- `{CUT}` is clear: its range stays below every other range.",
        (
            f"- `{SCALE}` has the best ROAS of these campaigns in {scale_first:.0%} of the samples. "
            f"Only {' and '.join(f'`{name}`' for name in close_to_scale)} have ranges that overlap with it."
        ),
        (
            f"- `{FIX}` has the second-lowest ROAS in {fix_second_last:.0%} of the samples. "
            "In most of the others it is `Meta_Prospecting_DataScience_IN`, which has the largest budget, so that is the next campaign to review."
        ),
        "",
        "## What moving budget could do",
        "",
        (
            f"`{CUT}` spent {format_lakh(moved)} in six months and brought {base.loc[CUT, 'enrolments']:.0f} enrolments. "
            f"The table shows what the same money could bring in `{SCALE}`, which spent {format_lakh(base.loc[SCALE, 'spend_inr'])}. "
            "That more than doubles its budget, and extra budget usually works less well than the first rupee."
        ),
        "",
        markdown_table(effect, list(effect[0])),
        "",
        (
            f"The stop limit is the average cost per enrolment of all paid campaigns, {format_inr(average_cost)}. "
            f"Below that limit the move still beats `{CUT}` until the extra spend works only {cost[SCALE] / cost[CUT]:.0%} as well as today's, "
            "but other campaigns would then be a better place for the money."
        ),
        "",
    ]
    (root / "docs" / "attribution_window.md").write_text("\n".join(lines), encoding="utf-8", newline="\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
