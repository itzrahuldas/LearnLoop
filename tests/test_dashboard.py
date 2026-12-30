from datetime import date

import pytest
from streamlit.testing.v1 import AppTest

from build_learnloop_outputs import project_root


@pytest.fixture
def app():
    return AppTest.from_file(str(project_root() / "src" / "dashboard.py"), default_timeout=30).run()


def test_overview_shows_the_paid_totals_without_the_unnamed_leads(app):
    assert not app.exception
    shown = {metric.label: metric.value for metric in app.metric}
    assert shown["Leads"] == "48,347"
    assert shown["Enrolments"] == "1,955"
    assert shown["Return on ad spend"] == "28.36x"


def test_unpaid_leads_have_their_own_table(app):
    table = app.dataframe[0].value.set_index("Source")
    assert table.loc["Organic", "Leads"] == 10873
    assert table.loc["Facebook, no campaign name", "Leads"] == 486


def test_comparison_page_has_only_paid_campaigns_and_filters_them(app):
    app.sidebar.radio[0].set_value("Campaign comparison").run()
    assert not app.exception
    assert len(app.dataframe[0].value) == 14
    app.multiselect[0].set_value(["google"]).run()
    assert not app.exception
    assert set(app.dataframe[0].value["Platform"]) == {"google"}
    app.multiselect[0].set_value([]).run()
    assert not app.exception
    assert app.info[0].value == "Choose at least one platform."


def test_date_filter_and_campaigns_without_enrolments(app):
    app.sidebar.radio[0].set_value("Campaign comparison").run()
    app.selectbox[0].set_value("Cost per enrolment (INR)")
    app.date_input[0].set_value((date(2026, 1, 1), date(2026, 1, 1))).run()
    assert not app.exception
    table = app.dataframe[0].value
    assert table["Leads"].sum() == 278
    missing = [caption.value for caption in app.caption if caption.value.startswith("Not in the chart")]
    assert "Meta_Broad_Cloud_IN" in missing[0]


def test_trend_page_works_for_one_campaign(app):
    app.sidebar.radio[0].set_value("Trend").run()
    assert not app.exception
    app.selectbox[0].set_value("Meta_Broad_Cloud_IN").run()
    assert not app.exception
