# Which ad campaigns to scale, cut or fix

[![CI](https://github.com/itzrahuldas/LearnLoop/actions/workflows/ci.yml/badge.svg)](https://github.com/itzrahuldas/LearnLoop/actions/workflows/ci.yml)

LearnLoop is a fictional online upskilling company that runs Google and Meta campaigns in India. This project joins its ad spend, leads and enrolments from January to June 2026 and answers one question: where should the ad budget go?

## The decision

- **Cut `Meta_Broad_Cloud_IN`.** It has the cheapest leads (INR 91 each) but only 26 of 10,024 enrolled, so one enrolment costs INR 35,067.
- **Scale `Meta_LAL_DataScience_IN`.** Of the campaigns that reach new people, it has the highest return (34.8x) and the lowest cost per enrolment (INR 4,327).
- **Fix `GL_PMax_AllPrograms_IN`.** It took 9.1% of the budget and has the second-lowest return.

![Return on ad spend of the 14 paid campaigns, with the campaigns to scale, fix and cut in colour](docs/assets/roas_by_campaign.png)

Brand search and retargeting have a higher return, but they mostly reach people who already know LearnLoop, so they are not the place for new budget. The one-page version is in [docs/brief.md](docs/brief.md).

## Headline results

| Metric | Result |
| --- | ---: |
| Paid media spend | INR 129.67 lakh |
| Paid leads | 48,347 |
| Paid enrolments (within 13 days of the lead) | 1,955 |
| Paid revenue (course fees) | INR 36.77 crore |
| Return on ad spend | 28.36x |

These totals cover the 14 named Google and Meta campaigns. They leave out `META_UNKNOWN`: 486 Facebook leads and 23 enrolments that have no campaign name. They also leave out 10,873 organic leads. The numbers come from `python src/build_learnloop_outputs.py`.

## Run it

You need Python 3.11 or newer. On macOS or Linux the first command may be `python3 -m venv .venv`.

```bash
git clone https://github.com/itzrahuldas/LearnLoop.git
cd LearnLoop
python -m venv .venv
.venv\Scripts\activate          # Windows; on macOS or Linux: source .venv/bin/activate
pip install -r requirements.txt

python src/build_learnloop_outputs.py       # rebuild the tables, charts and findings
python src/run_sql.py                       # build the same tables with DuckDB SQL
python src/check_attribution_window.py      # test the 13-day window
pytest                                      # run the tests
streamlit run src/dashboard.py              # open the dashboard
```

The tests build the campaign-day table twice, once with pandas and once with the SQL files, and check that both give the same 2,718 rows and the same totals.

## Dashboard

An overview, a campaign comparison and a monthly trend. Paid and unpaid leads are kept apart on every page.

![Overview page of the Streamlit dashboard](docs/assets/dashboard_overview.png)

## Does the 13-day window change the advice?

No. An enrolment counts if it comes within 13 days of the lead, which covers 90% of the observed gaps. The data stops on 30 June, so late enrolments are cut off. I repeated the ranking with other windows, first with all leads and then with only the leads that have 45 days of follow-up:

| Window | ROAS, all leads | ROAS, leads with 45 days of follow-up | Same advice |
| --- | ---: | ---: | --- |
| 7 days | 23.28x | 23.79x | yes |
| 13 days | 28.36x | 29.20x | yes |
| 14 days | 28.71x | 29.52x | yes |
| 30 days | 30.42x | 31.52x | yes |

The ranking has some noise. When I resample the days, the cut campaign is last every time, the scale campaign is first among the campaigns that reach new people in 75% of the samples, and the fix campaign is second to last in 82%. The numbers come from `python src/check_attribution_window.py`; the full test is in [docs/attribution_window.md](docs/attribution_window.md).

## Data problems found and handled

- Meta spend dates are epoch milliseconds at midnight IST and must be converted before joins.
- Meta spend is in USD and Google spend in INR. Meta is converted at 1 USD = INR 83.
- `leads.csv` has 896 exact duplicate rows.
- 8,038 Facebook lead rows use lowercase campaign names that would split Meta results.
- 493 Facebook lead rows have `(not set)` as the campaign (486 after removing duplicates).
- 30 enrolments have no matching lead, and 283 come after the 13-day window. Both are kept in the reconciliation file.

See [docs/data_quality_log.md](docs/data_quality_log.md) for every issue and the checks that found nothing.

## Modelling choices

| Decision | Reason |
| --- | --- |
| One row per campaign and day | The grain that spend, leads and enrolments share |
| Enrolments are credited to the lead's campaign and creation date | Spend and its results land on the same day |
| 13-day attribution window | 90th percentile of the observed lead-to-enrolment gaps |
| Campaign names are matched without regard to case | Joins the lowercase Facebook names to the spend file |
| Organic leads and unnamed Facebook leads stay in the table, but not in the paid totals | Leaving them out would hide demand. Organic leads have no ad spend, and the spend behind the unnamed leads can't be assigned to a campaign |

## Files

| Path | Content |
| --- | --- |
| `data/raw/` | The four source files, unchanged |
| `data/output/` | The campaign-day table, metrics and reconciliation |
| `src/build_learnloop_outputs.py` | Python pipeline |
| `src/run_sql.py`, `sql/` | The same steps in DuckDB SQL |
| `src/check_attribution_window.py` | Attribution window test |
| `src/dashboard.py` | Streamlit dashboard |
| `tests/` | Tests for the totals, the SQL match, the advice and the dashboard |
| `docs/` | Brief, findings, attribution test and data quality log |
| `notebooks/analysis.ipynb` | Exploration behind the pipeline |

## Background

This began as a marketing analytics assignment. The raw files are in the repo so that anyone can rebuild every number.
