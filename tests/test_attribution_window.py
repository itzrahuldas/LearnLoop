import pandas as pd
import pytest

from build_learnloop_outputs import END_DATE
from check_attribution_window import (
    CUT,
    FIX,
    SCALE,
    WARM_CAMPAIGNS,
    advice_holds,
    campaign_results,
    conversion,
    load,
    roas_samples,
)

FULL_FOLLOW_UP = END_DATE - pd.Timedelta(days=45)


@pytest.fixture(scope="module")
def data():
    return load()


@pytest.mark.parametrize("last_lead_date", [END_DATE, FULL_FOLLOW_UP])
@pytest.mark.parametrize("window_days", [7, 13, 14, 30])
def test_advice_does_not_depend_on_the_window(data, window_days, last_lead_date):
    assert advice_holds(campaign_results(*data, window_days, last_lead_date))


@pytest.mark.parametrize(
    ("window_days", "last_lead_date", "leads", "enrolments", "roas"),
    [
        (7, END_DATE, 48347, 1597, 23.28),
        (13, END_DATE, 48347, 1955, 28.36),
        (30, END_DATE, 48347, 2096, 30.42),
        (13, FULL_FOLLOW_UP, 36913, 1526, 29.20),
        (45, FULL_FOLLOW_UP, 36913, 1710, 32.77),
    ],
)
def test_totals_for_each_window_and_cohort(data, window_days, last_lead_date, leads, enrolments, roas):
    total = campaign_results(*data, window_days, last_lead_date).sum()
    assert total["leads"] == leads
    assert total["enrolments"] == enrolments
    assert round(total["revenue_inr"] / total["spend_inr"], 2) == roas


def test_june_conversion_with_and_without_the_cut_off_days(data):
    _, leads, enrolments = data
    assert round(conversion(leads, enrolments, "2026-06-01", "2026-06-30"), 4) == 0.0337
    assert round(conversion(leads, enrolments, "2026-06-01", "2026-06-17"), 4) == 0.0370


def test_no_enrolment_comes_later_than_the_follow_up_period(data):
    _, _, enrolments = data
    assert enrolments["days_gap"].max() <= 45


def test_advice_check_notices_a_different_ranking(data):
    results = campaign_results(*data, 13)
    results.loc[CUT, "roas"] = 100
    assert not advice_holds(results)


def test_claims_about_how_sure_the_ranking_is(data):
    spend, _, enrolments = data
    results = campaign_results(*data, 13).drop(index=list(WARM_CAMPAIGNS))
    cost = results["spend_inr"] / results["enrolments"]
    samples = roas_samples(spend, enrolments)[results.index]
    low, high = samples.quantile(0.025), samples.quantile(0.975)
    assert cost.idxmin() == SCALE
    assert high[CUT] < low.drop(CUT).min()
    assert low[SCALE] == pytest.approx(30.1, abs=0.5)
    assert high[SCALE] == pytest.approx(39.8, abs=0.5)
    assert set(high.index[high > low[SCALE]]) == {SCALE, "Meta_Prospecting_MBA_IN", "Meta_Prospecting_AIML_IN"}
    assert samples.idxmax(axis=1).eq(SCALE).mean() > 0.7
    assert samples.idxmin(axis=1).eq(CUT).all()
    second_last = samples.drop(columns=CUT).idxmin(axis=1).value_counts(normalize=True)
    assert second_last[FIX] == pytest.approx(0.82, abs=0.03)
    assert second_last.index[1] == "Meta_Prospecting_DataScience_IN"
