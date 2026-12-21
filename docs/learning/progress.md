# AutoInsight AI — Learning Progress Log

Tracks what has been taught, exercises set, your answers, review feedback and understanding status.
A topic is only marked **Understood** after your exercise answers have been reviewed and any gaps fixed.

## Teaching arrangement (current, decided 2026-12-15)
- **Teacher: ChatGPT only.** All concepts, examples and exercises are learned with ChatGPT.
- **Claude (main chat): technical implementation and code mentoring only.** Builds the project, explains every important technical decision, and reviews code you write for the project. Claude does not give lessons or exercises.
- **How the two connect:** you tell Claude in the main chat what you're currently learning. Claude records it in the table below and keeps the build in step with it: building on topics you've covered, and explaining project code in terms of what you've learned.
- **Schedule:** about 2 h/day (learning with ChatGPT, then building in the main chat).

## Currently learning (reported by you)

| Date reported | Topic (with ChatGPT) | Status | Notes for the build |
|---|---|---|---|
| 2026-12-15 | OEE and manufacturing KPIs | Done (merged to `main`) | Formulas and special cases correct first time. Missed input validation (4 tests failed) and used `print()` inside calculations; Claude fixed both in review. Your own tests in the "YOUR TESTS" section are still to do. |
| 2026-12-15 | MTBF and MTTR | Done (merged to `main`) | All 15 tests passed first try, with validation first (improvement on OEE). Fixed the MTTR error message with `enumerate()` after review. Own tests skipped by choice to keep moving; still to do in `test_reliability.py`. |
| 2026-12-15 | Quality KPIs (FPY, defect rate, PPM, scrap, rework) | Code done by Claude (2026-12-16, at your request); merged to `main` | You asked Claude to complete this exercise, so the code in `quality.py` and the 4 extra tests are Claude's, not yours. Worth reading through: the shared `_rate` helper (DRY), PPM handling `None` from `calculate_defect_rate`, and the extra test showing why mixing denominators breaks FPY + defect rate = 1. |
| 2026-12-16 | Supply chain KPIs (OTIF, supplier PPM, inventory turnover, days of inventory) | Code done by Claude (2026-12-16, at your request); merged to `main` | You asked Claude to complete this exercise, so the code in `supply_chain.py` and the 4 extra tests are Claude's, not yours. Worth reading: `calculate_otif` combining `is_on_time`/`is_in_full`, why turnover does not use `checked_rate`, and the test showing OTIF 0.4 is not on-time 0.6 x in-full 0.6. |
| 2026-12-16 | Downtime KPIs (downtime %, unplanned downtime share, machine utilisation) | Started by you, finished by Claude (2026-12-16, at your request); merged to `main` | You wrote all three as one-line divisions with the right denominators and a `> 0` guard returning `None`; 10 of 16 tests passed. Missing again: input validation (negatives, part > whole), the same gap as in OEE. Claude replaced the bodies with `checked_rate` calls, which supply those checks, and added the 4 extra tests. Recurring weak spot: validation. |
| 2026-12-20 | Database schema design (normalisation, star schema, keys, grain, indexes) | Done by Claude (2026-12-20, at your request); applied to the local database and merged to `main` (2026-12-20) | You found the template hard to start, so Claude completed the design (`docs/design/core_schema_design.md`, Part C and Q1–Q6) and migrations 001–004, and tested them on all real data in a rolled-back transaction. Worth studying: how each primary key came from checking the data (several errors/maintenance rows/failures per machine-hour), why failures got their own table (24 without a maintenance row), and the iso_year bug the test caught. |
| 2026-12-20 | Data validation checks (data quality dimensions, pandas boolean masks) | Checks started by you, finished by Claude (2026-12-20, at your request); pipeline built by Claude (2026-12-21); merged to `main` | You started `check_required_columns` but made it raise ValueError instead of returning the list of missing names (it compared the whole list with `in df.columns`), and `null_violations` was unfinished. Claude wrote all six functions with a shared `_require_column` helper and added 9 tests (empty table, numeric allowed values, a generator, a timestamp range). Worth studying: reporting vs raising (a missing column is the *answer* of `check_required_columns`, but an *error* for the others), `& notna()` so each problem is reported by one rule only, and `keep=False` in `duplicated`. Pipeline (Claude): migration 005 (raw + dq tables), `autoinsight.ingestion`, `scripts/run_pipeline.py`; loads all real data with 0 quarantined rows and is idempotent (verified). Decisions in `docs/design/ingestion_pipeline.md`. |
| 2026-12-21 | Data simulation (random seeds, Poisson / Binomial / Normal distributions, injected noise) | Building blocks and plant simulator done by Claude (2026-12-21, at your request); not merged yet | You asked Claude to complete this exercise before starting it, so `building_blocks.py` and the 6 extra tests are Claude's. Worth studying: why every function takes `rng` instead of a seed (one seed reproduces the whole run; each call moves the generator on), `good_parts` as total minus a Binomial draw, `delivery_delays` as two draws joined with `np.where` (late or not, then 1 + Poisson for how late), and `rng.choice(..., replace=False)` for an exact number of missing values. Claude then builds the plant simulator on top. Simulator (Claude): `plant.py` (all assumptions), `production.py`, `supply.py`, `simulator.py`, `scripts/simulate_data.py`, migration 006; loaded through the 1.4 pipeline, which quarantines exactly the 50 injected rows. Design: `docs/design/simulator_design.md`. |

> **History:** from 2026-12-14 to 2026-12-15 Claude taught in a side chat (Option B, then a two-stage general → project approach). That arrangement has ended. Its records are kept below as an archive: they still show useful weak spots (rounding too early, missing reasoning).

---

# Archive: Claude side-chat teaching (2026-12-14 to 2026-12-15)

## Status legend
`Not started` · `In progress` · `Exercises set` · `Under review` · `Understood`

## Module overview

| # | Module | Status |
|---|--------|--------|
| 1 | Business Understanding & Data Engineering | In progress |
| 2 | Advanced SQL Analytics | Not started |
| 3 | Python Data Analytics | Not started |
| 4 | Business Intelligence (Power BI) | Not started |
| 5 | Predictive Maintenance (ML) | Not started |
| 6 | AI Analytics Assistant (Claude API) | Not started |
| 7 | Application & Deployment | Not started |

## Module 1 topics

| Topic | Status | Date started | Date understood |
|-------|--------|--------------|-----------------|
| 1.1 Business requirements & manufacturing KPIs (OEE) | Paused (under review) | 2026-12-14 | — |
| 1.2 Dataset research & evaluation | Not started | — | — |
| 1.3 Database schema design | Not started | — | — |
| 1.4 Data ingestion & validation pipelines | Not started | — | — |

## General KPI course (side track, started 2026-12-15)
Taken before finishing Lesson 1.1, at the learner's request. Lesson 1.1 resumes afterwards.

| Lesson | Topic | Status |
|--------|-------|--------|
| G1 | Metric vs. KPI | Exercises set |
| G2 | Leading vs. lagging KPIs | Not started |
| G3 | Designing a KPI (definition card, SMART) | Not started |
| G4 | KPI trees | Not started |
| G5 | Targets & benchmarks | Not started |
| G6 | KPI pitfalls (Goodhart, vanity metrics, averages) | Not started |

---

## Session log

### 2026-12-15: General Lesson G1: Metric vs. KPI
**Taught:** metric vs. KPI, the four-test check (goal, target, owner, action), vanity metrics.
**Exercises set:** G1-A to G1-C.
**Your answers (G1-A, 2026-12-15):** 1 Metric, 2 KPI, 3 KPI, 4 KPI, 5 Metric (vanity), 6 Metric. No reasons given.
**Review:** 5/6 correct. #3 (patients treated per day) is wrong: it measures throughput, not waiting time, so it fails the goal test for this goal. Reasons were required but missing.
**Gaps:** judging "sounds important" instead of "is directly linked to *this* goal"; reasoning not shown (again, as in 1.1-A).
**Pending:** G1-B, G1-C.

### 2026-12-14: Lesson 1.1: Business requirements & manufacturing KPIs
**Taught:**
- Turning business questions into measurable KPIs
- OEE = Availability × Performance × Quality, with a worked example

**Exercises set:** 1.1-A to 1.1-D (see lesson in chat).

**Your answers (2026-12-15, partial):**
- 1.1-A: A = 90%, P = 89.9%, Q = 95%, OEE = 0.90 × 0.89 × 0.95 = 76%
- 1.1-B: Biggest loss is performance, 11.1% lost
- 1.1-C, 1.1-D: not yet submitted

**Review & feedback:**
- 1.1-A: All three factors correct ✓. OEE is slightly off: 89.9% was rounded to 0.89 mid-calculation, giving 76.1%. Correct OEE = 0.900 × 0.899 × 0.950 = **76.9%**. Cross-check (646 × 0.5 ÷ 420 = 76.9%) not done. Working not shown.
- 1.1-B: Correct factor (performance) ✓. Loss size wrong: 100 − 89.9 = **10.1%**, not 11.1%. Cause and recommended action missing.

**Mistakes / gaps to revisit:**
- Rounding intermediate values too early → keep full precision, round only the final answer
- Skipped the cross-check validation step
- Interpretation incomplete: identified the factor but gave no cause or action
- 1.1-C: couldn't solve it after hints. Taught explicitly on 2026-12-15: choosing a KPI from the decision it supports (downtime % / MTBF / MTTR; defect rate vs First Pass Yield; days of supply vs turnover vs stockouts). Check-up exercise 1.1-E set to confirm understanding.
- 1.1-E part 1 (2026-12-15): "MTTR, because repairs take hours". Correct ✓, but the reasoning was thin (didn't say why MTBF would miss the problem). Part 2 (value of MTBF) not answered.
- Still pending: corrected 1.1-A working, 1.1-B cause + action, 1.1-D, 1.1-E part 2

---

## Concepts mastered
_(none yet)_

## Recurring mistakes to watch
- Early rounding of intermediate results (first seen 1.1-A)
- Answers given without reasoning (1.1-A, G1-A)
