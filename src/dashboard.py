"""LearnLoop dashboard. Run with: streamlit run src/dashboard.py"""

from __future__ import annotations

import altair as alt
import pandas as pd
import streamlit as st

from build_learnloop_outputs import ADVICE, ADVICE_COLORS, UNKNOWN_META_CAMPAIGN_ID, aggregate_metrics, project_root

METRICS = {
    "Return on ad spend": ("roas", ".2f"),
    "Cost per enrolment (INR)": ("cost_per_enrolment_inr", ",.0f"),
    "Cost per lead (INR)": ("cpl_inr", ",.0f"),
    "Conversion (%)": ("conversion_pct", ".2f"),
    "Spend (INR)": ("spend_inr", ",.0f"),
    "Leads": ("leads", ",.0f"),
    "Enrolments": ("enrolments", ",.0f"),
}
BLUE = "#257de0"
FULL_WINDOW_NOTE = (
    "The data stops on 30 June, so leads from 18 June on had less than the full 13 days to enrol. "
    "That makes June look worse than it was."
)


@st.cache_data
def load_mart() -> pd.DataFrame:
    mart = pd.read_csv(project_root() / "data" / "output" / "mart_campaign_day.csv", parse_dates=["date"])
    mart["group"] = "Paid"
    mart.loc[mart["campaign_id"].eq(UNKNOWN_META_CAMPAIGN_ID), "group"] = "Facebook, no campaign name"
    mart.loc[mart["platform"].eq("organic"), "group"] = "Organic"
    return mart


def totals(rows: pd.DataFrame) -> pd.Series:
    return aggregate_metrics(rows.assign(all_rows="all"), ["all_rows"]).iloc[0]


def kpis(values: dict[str, str]) -> None:
    for column, (label, value) in zip(st.columns(len(values)), values.items()):
        column.metric(label, value)


def advice_chart(campaigns: pd.DataFrame, label: str) -> alt.Chart:
    field, number_format = METRICS[label]
    data = campaigns.dropna(subset=[field])
    data = data.assign(Advice=data["campaign_name"].map(ADVICE).fillna("No change"))
    data["Campaign"] = data["campaign_name"].where(
        data["Advice"].eq("No change"), data["campaign_name"] + " | " + data["Advice"].str.upper()
    )
    order = data.sort_values(field, ascending=False)["Campaign"].tolist()
    base = alt.Chart(data).encode(
        y=alt.Y("Campaign:N", sort=order, title=None, axis=alt.Axis(labelLimit=320)),
        x=alt.X(f"{field}:Q", title=label),
        tooltip=[
            "Campaign:N",
            "Advice:N",
            alt.Tooltip("spend_inr:Q", title="Spend (INR)", format=",.0f"),
            alt.Tooltip("leads:Q", title="Leads", format=","),
            alt.Tooltip("enrolments:Q", title="Enrolments", format=","),
            alt.Tooltip("roas:Q", title="Return on ad spend", format=".2f"),
        ],
    )
    colors = alt.Scale(domain=list(ADVICE_COLORS), range=list(ADVICE_COLORS.values()))
    bars = base.mark_bar(size=16, cornerRadiusEnd=4).encode(color=alt.Color("Advice:N", scale=colors, legend=alt.Legend(orient="top", title=None)))
    # "gray" stays readable on the light and the dark theme.
    values = base.mark_text(align="left", dx=5, color="gray").encode(text=alt.Text(f"{field}:Q", format=number_format))
    return (bars + values).properties(height=30 * len(data) + 60)


def line_chart(monthly: pd.DataFrame, label: str) -> alt.Chart:
    field, number_format = METRICS[label]
    return (
        alt.Chart(monthly)
        .mark_line(color=BLUE, strokeWidth=2, point=alt.OverlayMarkDef(color=BLUE, size=70))
        .encode(
            x=alt.X("month:O", title=None, axis=alt.Axis(labelAngle=0)),
            y=alt.Y(f"{field}:Q", title=label, scale=alt.Scale(zero=True)),
            tooltip=[alt.Tooltip("month:O", title="Month"), alt.Tooltip(f"{field}:Q", title=label, format=number_format)],
        )
        .properties(height=280)
    )


def overview(mart: pd.DataFrame) -> None:
    st.title("Which ad campaigns to scale, cut or fix")
    st.caption("LearnLoop is a fictional company. January to June 2026, 13-day attribution window.")

    paid = mart[mart["group"].eq("Paid")]
    total = totals(paid)
    st.subheader("Paid: the 14 named Google and Meta campaigns")
    kpis(
        {
            "Spend (INR lakh)": f"{total['spend_inr'] / 100000:.2f}",
            "Leads": f"{total['leads']:,}",
            "Enrolments": f"{total['enrolments']:,}",
            "Cost per enrolment (INR)": f"{total['cost_per_enrolment_inr']:,.0f}",
            "Return on ad spend": f"{total['roas']:.2f}x",
        }
    )
    st.altair_chart(advice_chart(aggregate_metrics(paid, ["campaign_name"]), "Return on ad spend"), width="stretch")

    st.subheader("Not in the paid totals")
    st.caption("Organic leads have no ad spend. The ad spend behind the unnamed Facebook leads can't be assigned to a campaign.")
    rows = aggregate_metrics(mart[~mart["group"].eq("Paid")], ["group"])
    st.dataframe(
        rows[["group", "leads", "enrolments", "conversion_pct"]].rename(
            columns={"group": "Source", "leads": "Leads", "enrolments": "Enrolments", "conversion_pct": "Conversion (%)"}
        ),
        hide_index=True,
    )


def campaign_comparison(mart: pd.DataFrame) -> None:
    st.title("Campaign comparison")
    paid = mart[mart["group"].eq("Paid")]
    first, last = paid["date"].min().date(), paid["date"].max().date()

    left, middle, right = st.columns(3)
    label = left.selectbox("Metric", list(METRICS))
    platforms = middle.multiselect("Platform", ["google", "meta"], default=["google", "meta"])
    dates = right.date_input("Lead dates", (first, last), min_value=first, max_value=last)
    if len(dates) != 2:
        st.info("Choose an end date.")
        return

    rows = paid[paid["platform"].isin(platforms) & paid["date"].between(*map(pd.Timestamp, dates))]
    if rows.empty:
        st.info("Choose at least one platform.")
        return

    campaigns = aggregate_metrics(rows, ["platform", "campaign_name"])
    st.altair_chart(advice_chart(campaigns, label), width="stretch")
    missing = campaigns.loc[campaigns[METRICS[label][0]].isna(), "campaign_name"]
    if len(missing):
        st.caption("Not in the chart, because there were no leads or enrolments to divide by: " + ", ".join(missing))
    st.caption("The advice (scale, cut, fix) is based on all six months. It does not change with the filters.")
    if pd.Timestamp(dates[1]) > pd.Timestamp("2026-06-17"):
        st.caption(FULL_WINDOW_NOTE)
    columns = ["platform", "campaign_name", *(field for field, _ in METRICS.values())]
    names = {"platform": "Platform", "campaign_name": "Campaign", **{field: name for name, (field, _) in METRICS.items()}}
    st.dataframe(campaigns[columns].rename(columns=names), hide_index=True)


def trend(mart: pd.DataFrame) -> None:
    st.title("Monthly trend")
    mart = mart.assign(month=mart["date"].dt.strftime("%Y-%m"))

    st.subheader("Paid")
    paid = mart[mart["group"].eq("Paid")]
    left, right = st.columns(2)
    campaign = left.selectbox("Campaign", ["All paid campaigns", *sorted(paid["campaign_name"].unique())])
    label = right.selectbox("Metric", list(METRICS))
    if campaign != "All paid campaigns":
        paid = paid[paid["campaign_name"].eq(campaign)]
    st.altair_chart(line_chart(aggregate_metrics(paid, ["month"]), label), width="stretch")
    st.caption(FULL_WINDOW_NOTE)

    st.subheader("Organic")
    organic = aggregate_metrics(mart[mart["group"].eq("Organic")], ["month"])
    left, right = st.columns(2)
    left.altair_chart(line_chart(organic, "Leads"), width="stretch")
    right.altair_chart(line_chart(organic, "Conversion (%)"), width="stretch")


PAGES = {"Overview": overview, "Campaign comparison": campaign_comparison, "Trend": trend}

st.set_page_config(page_title="LearnLoop campaigns", layout="wide")
PAGES[st.sidebar.radio("Page", list(PAGES))](load_mart())
