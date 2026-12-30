import pandas as pd
import pytest

from build_learnloop_outputs import UNKNOWN_META_CAMPAIGN_ID, aggregate_metrics, project_root

KEYS = ["date", "platform", "campaign_id", "campaign_name"]
MEASURES = ["impressions", "clicks", "spend_inr", "leads", "enrolments", "revenue_inr"]


def named_paid(mart):
    return mart[mart["platform"].isin(["google", "meta"]) & mart["campaign_id"].ne(UNKNOWN_META_CAMPAIGN_ID)]


def comparable(mart):
    mart = mart[KEYS + MEASURES].copy()
    mart["date"] = pd.to_datetime(mart["date"]).astype("datetime64[ns]")
    mart["campaign_id"] = mart["campaign_id"].astype(str)
    mart["campaign_name"] = mart["campaign_name"].astype(str)
    mart["platform"] = mart["platform"].astype(str)
    mart[MEASURES] = mart[MEASURES].astype(float)
    return mart.sort_values(KEYS).reset_index(drop=True)


@pytest.mark.parametrize("run", ["python_run", "sql_run"])
def test_mart_has_one_row_per_campaign_and_day(run, request):
    mart = request.getfixturevalue(run).mart
    assert len(mart) == 2718
    assert not mart.duplicated(["campaign_id", "date"]).any()


@pytest.mark.parametrize("run", ["python_run", "sql_run"])
def test_headline_totals_of_the_named_campaigns(run, request):
    paid = named_paid(request.getfixturevalue(run).mart)
    assert paid["campaign_id"].nunique() == 14
    assert paid["leads"].sum() == 48347
    assert paid["enrolments"].sum() == 1955
    assert round(paid["revenue_inr"].sum() / paid["spend_inr"].sum(), 2) == 28.36


@pytest.mark.parametrize("run", ["python_run", "sql_run"])
def test_leads_without_a_campaign_name_are_kept_apart(run, request):
    mart = request.getfixturevalue(run).mart
    unknown = mart[mart["campaign_id"].eq(UNKNOWN_META_CAMPAIGN_ID)]
    assert unknown["leads"].sum() == 486
    assert unknown["enrolments"].sum() == 23
    assert unknown["spend_inr"].sum() == 0


def test_attribution_window_is_the_90th_percentile_gap(python_run):
    assert python_run.window == 13


def test_every_enrolment_is_attributed_or_has_a_reason(python_run):
    status = python_run.reconciliation["attribution_status"].value_counts()
    assert status.to_dict() == {"attributed": 2724, "outside_window_excluded": 283, "missing_lead_excluded": 30}
    assert status["attributed"] == python_run.mart["enrolments"].sum()


def test_python_and_sql_build_the_same_mart(python_run, sql_run):
    pd.testing.assert_frame_equal(comparable(python_run.mart), comparable(sql_run.mart), check_exact=False, atol=0.01, rtol=0)


def test_python_and_sql_give_the_same_campaign_metrics(python_run, sql_run):
    metrics = ["spend_inr", "leads", "enrolments", "revenue_inr", "cpl_inr", "conversion_pct", "cost_per_enrolment_inr", "roas"]
    from_python = aggregate_metrics(named_paid(python_run.mart), ["campaign_name"]).set_index("campaign_name")[metrics].astype(float)
    from_sql = sql_run.summary.set_index("campaign_name")[metrics].astype(float)
    pd.testing.assert_frame_equal(from_python, from_sql.loc[from_python.index], check_names=False, check_index_type=False, atol=0.02, rtol=0)


def test_saved_mart_matches_the_raw_files(python_run):
    saved = pd.read_csv(project_root() / "data" / "output" / "mart_campaign_day.csv")
    pd.testing.assert_frame_equal(comparable(saved), comparable(python_run.mart), check_exact=False, atol=0.01, rtol=0)
