# Findings And Recommendations

## Executive Summary

LearnLoop spent INR 129.67 lakh on paid media in H1 2026 and generated 1,955 campaign-attributed enrolments worth INR 3,677.34 lakh, a healthy 28.36x ROAS.

The account is not uniformly healthy. The best scalable campaign, Meta_LAL_DataScience_IN, delivers 34.79x ROAS at INR 181 CPL, while Meta_Broad_Cloud_IN delivers only 3.42x ROAS despite a very cheap INR 91 CPL. That spread points to a clear budget reallocation opportunity.

First-touch, lead-date attribution is used with a 13-day window based on the observed P90 lead-to-enrolment gap. This excludes 283 late matched enrolments and 30 orphan enrolments from campaign-attributed metrics; both remain in `data/output/enrolment_attribution_reconciliation.csv`. The advice is the same with other windows: see [attribution_window.md](attribution_window.md).

## Visual Diagnostics

![Lead-to-enrolment gap histogram](assets/lead_to_enrolment_gap_histogram.png)

![Campaign performance matrix](assets/campaign_performance_matrix.png)

![Paid monthly trend](assets/monthly_paid_trend.png)

## Paid Monthly Trend

| Month | Spend | Leads | Enrolments | CPL | Conv. % | CPE | ROAS |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 2026-01 | INR 22.22 lakh | 8,485 | 363 | INR 262 | 4.28% | INR 6,121 | 30.60x |
| 2026-02 | INR 20.15 lakh | 7,628 | 320 | INR 264 | 4.20% | INR 6,297 | 29.27x |
| 2026-03 | INR 22.19 lakh | 7,824 | 345 | INR 284 | 4.41% | INR 6,433 | 28.21x |
| 2026-04 | INR 21.63 lakh | 8,724 | 334 | INR 248 | 3.83% | INR 6,475 | 29.56x |
| 2026-05 | INR 21.87 lakh | 8,128 | 338 | INR 269 | 4.16% | INR 6,472 | 30.28x |
| 2026-06 | INR 21.61 lakh | 7,558 | 255 | INR 286 | 3.37% | INR 8,474 | 22.21x |

Paid benchmark: CPL INR 268, conversion 4.04%, cost per enrolment INR 6,633, ROAS 28.36x.

June performance should be read with maturation bias in mind. June paid conversion is 3.37% versus the paid average of 4.04%, partly because late-June leads have less time to enrol inside the available data window.

## Recommendation 1: SCALE - Meta_LAL_DataScience_IN

THE NUMBERS:

- Spend: INR 8.39 lakh, 6.5% of paid spend
- Leads: 4,645, CPL INR 181
- Enrolments: 194, conversion 4.18%
- ROAS: 34.79x
- Compared to account average: CPL is 32.6% lower and ROAS is 22.7% higher

THE ACTION:

Move the budget of Meta_Broad_Cloud_IN into this campaign in steps, and stop when an extra enrolment costs more than the paid average. Launch one or two additional lookalike seed tests based on enrolled Data Science learners.

THE RATIONALE:

This is the cleanest scalable winner because it is not just brand or retargeting demand. It has above-average ROAS, below-average CPL, and enough volume to justify more budget while monitoring frequency, CPL, and cost per enrolment.

## Recommendation 2: CUT - Meta_Broad_Cloud_IN

THE NUMBERS:

- Spend: INR 9.12 lakh, 7.0% of paid spend
- Leads: 10,024, CPL INR 91
- Enrolments: 26, conversion 0.26%
- ROAS: 3.42x
- Compared to account average: CPL is 66.1% lower, but conversion is 93.6% lower and ROAS is 87.9% lower

THE ACTION:

Pause or cut most spend immediately, then rebuild only if the campaign can optimize toward qualified leads or enrolments rather than cheap form fills.

THE RATIONALE:

This campaign is a cheap-lead trap. It generates the most leads in the account, but almost none of them enrol, creating the worst cost per enrolment at INR 35,067 and the lowest ROAS by a wide margin.

## Recommendation 3: FIX - GL_PMax_AllPrograms_IN

THE NUMBERS:

- Spend: INR 11.80 lakh, 9.1% of paid spend
- Leads: 3,143, CPL INR 375
- Enrolments: 91, conversion 2.90%
- ROAS: 14.80x
- Compared to account average: CPL is 40.0% higher, conversion is 28.3% lower, and ROAS is 47.8% lower

THE ACTION:

Reduce budget 30-50% while auditing asset groups, search category insights, and program mix. Rebuild as program-specific PMax or move budget into the strongest program search and lookalike campaigns.

THE RATIONALE:

The all-program structure is likely hiding weak pockets of spend. The campaign is large enough to matter, but its blended CPL and ROAS are both materially worse than account average, so budget should be constrained until the drivers are isolated.

## Watchouts

GL_Brand_Search_IN has exceptional ROAS at 166.45x and conversion at 10.55%, but brand search is usually demand capture rather than fully incremental acquisition. Keep it protected and monitor impression share, but do not treat it as the main scale lever.

Meta_Retargeting_AllPrograms_IN and GL_Display_Retargeting_IN are strong, as expected for warm audiences. Scale cautiously only while frequency and incremental lift remain healthy.