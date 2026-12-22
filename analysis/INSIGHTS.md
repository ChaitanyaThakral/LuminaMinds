# Lumina Mind: what to do next

**To:** Product manager | **Data:** 12 simulated weeks, 3,200 users, 7,464 sessions

> **All data is simulated.** The numbers below were measured by the pipeline, but the users are not real.
> Treat this as a worked example of the method, not as evidence about real people.

## In short

1. **Do not ship onboarding variant B yet.** It looks promising, but the test was inconclusive. Run a larger one.
2. **Aim re-engagement at professionals, in their first week.** They are the most likely to leave and not return.
3. **Make help resources easier to reach at night.** Night-time users are 20% of users but 44% of high-risk sessions.

## 1. Keep testing variant B

**Evidence** (`mart_ab_test`, `mart_onboarding_funnel`)
- Step 3 is the biggest leak: 438 of the 2,635 people who reach it stop there (17%). It is the worst step in every segment.
- B simplifies step 3. Completion was 61.9% with B and 58.7% with A, a lift of 3.3 points.
- The 95% confidence interval is -0.1 to +6.6 points (p = 0.06), so "no difference" is still possible.

**Expected impact:** about 33 more completed onboardings per 1,000 signups. The plausible range is from none to 66.

**Next step:** agree on the smallest lift worth shipping, then size a new test for it. Detecting 3 points needs about
4,180 users per variant. At the current 270 signups a week that takes about 31 weeks, so consider a bolder change to
step 3 that would show a larger effect sooner. Do not simply add users to the finished test until it passes.

## 2. Re-engage professionals early

**Evidence** (`dim_users`, `mart_retention_cohorts`)
- 59% of professionals do not return within 14 days, compared with 52% of all users.
- Weekly activity falls from 28% in week 1 to 10% in week 4, so a message in week 4 reaches people who have already left.

**Expected impact:** bringing professionals to the overall average would mean about 70 more returning users per 1,000
professional signups. That is a target, not a forecast.

**Next step:** test a reminder a few days after signup against no reminder. Users who send 5+ messages in their first
session return 1.8 times as often (67% vs 38%). That makes a longer first session worth testing too, but it does not
prove that messages cause people to return, because keener users may simply write more.

## 3. Put help resources in front of night-time users

**Evidence** (`fct_sessions`, `dim_users`)
- Night-time users have 0.52 high-risk sessions each. The next segment has 0.21.
- They account for 335 of 770 high-risk sessions. Help resources were opened in only 23% of those 335.

**Expected impact:** raising that 23% to 35% would mean about 40 more high-risk sessions ending with help opened over
12 weeks. The 35% is an assumption to test.

**Next step:** show help resources without an extra tap when a risk flag is raised late at night. Have a clinical
advisor review the wording first, and track help opened, not only engagement.

## Limits

- **The behaviour rules were written by the author.** Segment differences, the weekly decline and the link between
  first-session length and returning are built into the simulator. The pipeline recovers them. It does not discover them.
- **B's true effect is known here: +5 points.** The test missed it, which happens about 1 time in 5 at 80% power.
  With real users nobody would know this, so the recommendation relies only on the measured result.
- **Completing onboarding has no effect on returning in this simulation.** The value of a higher completion rate would
  need its own test.
- **Risk scores are sampled numbers,** not output from the real model, and they are not a clinical measure.

Numbers come from `make pipeline` and `make analysis` with the default settings (3,200 users, seed 42).
