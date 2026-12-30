from types import SimpleNamespace

import duckdb
import pytest

import build_learnloop_outputs as pipeline
from run_sql import run_sql

ROOT = pipeline.project_root()


@pytest.fixture(scope="session")
def python_run():
    """Build the mart from the raw files, without reading the saved outputs."""
    google, meta, leads_raw, enrolments_raw = pipeline.read_raw(ROOT / "data" / "raw")
    _, _, spend = pipeline.standardize_spend(google, meta)
    leads = pipeline.clean_leads(leads_raw, pipeline.build_campaign_dim(spend))
    window, enrolments = pipeline.compute_attribution_window(enrolments_raw, leads)
    mart, reconciliation = pipeline.build_mart(spend, leads, enrolments, window)
    return SimpleNamespace(window=window, mart=mart, reconciliation=reconciliation)


@pytest.fixture(scope="session")
def sql_run():
    """Build the mart with the SQL files in an in-memory database."""
    with duckdb.connect() as con:
        summary = run_sql(con, ROOT).df()
        mart = con.execute("SELECT * FROM mart_campaign_day").df()
    return SimpleNamespace(mart=mart, summary=summary)
