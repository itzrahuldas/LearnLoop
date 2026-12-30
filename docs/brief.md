# Brief: where to move the ad budget

**Problem.** LearnLoop (a fictional online course company) spent INR 129.67 lakh on 14 Google and Meta campaigns from January to June 2026. The campaign with the cheapest leads looks like the best one. Judged on enrolments, it is the worst.

## Decision

| Campaign | Cost per lead | Cost per enrolment | ROAS | Decision |
| --- | ---: | ---: | ---: | --- |
| `Meta_Broad_Cloud_IN` | INR 91 | INR 35,067 | 3.4x | **Cut** |
| `Meta_LAL_DataScience_IN` | INR 181 | INR 4,327 | 34.8x | **Scale** in steps |
| `GL_PMax_AllPrograms_IN` | INR 375 | INR 12,969 | 14.8x | **Fix**: less budget, split by course |

Brand search and retargeting return more, but mostly reach people who already know LearnLoop. Keep them as they are. Review `Meta_Prospecting_DataScience_IN` next: it has the largest budget (INR 14.01 lakh) and returns 16.8x with the same course as the scale campaign.

## Expected effect

Move the INR 9.12 lakh of `Meta_Broad_Cloud_IN` to `Meta_LAL_DataScience_IN` in steps, and stop when an extra enrolment costs more than INR 6,633, the average of all paid campaigns. If the whole amount can be moved before that point, it brings at least 111 more enrolments in six months. It may not: the move would more than double the campaign's budget.

## KPI definitions

| KPI | Definition |
| --- | --- |
| Lead | One `lead_id` in the CRM. Leads without a paid campaign name are reported separately |
| Enrolment | A paid enrolment within 13 days of the lead, credited to the lead's campaign and day |
| Cost per lead, cost per enrolment | Ad spend / leads, ad spend / enrolments |
| ROAS (return on ad spend) | Course fees from those enrolments / ad spend. Revenue, not profit |

## Limits

- **No experiment.** We don't know who would have enrolled without the ad.
- **The scale choice is likely, not certain.** It has the best ROAS of the campaigns that reach new people in 75% of bootstrap samples. The cut is clear in all of them.
- **Different courses.** The scale campaign sells Data Science, not Cloud Computing.
- **Data ends on 30 June.** Late enrolments are missing, but the advice is the same with windows of 7, 13, 14 and 30 days.

Numbers: `python src/build_learnloop_outputs.py` and `python src/check_attribution_window.py`.
