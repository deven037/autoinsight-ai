# 05: Development Roadmap

**Status:** Draft, awaiting approval
**Pace:** about 2 hours a day (40 min theory · 40 min exercises · 40 min build), assuming roughly 6 days a week
**Estimated total:** about **20–24 weeks** (5–6 months). These are estimates, not deadlines: a module ends when its *definition of done* is met **and** you've understood the topics.

**How we work:**
- **Learning: ChatGPT** (decided 2026-12-15). The "Learn" column below lists what each topic needs you to know. It works as a checklist to take to ChatGPT.
- **Building: Claude (main chat).** Implementation, explanations of technical decisions, and reviews of code you write. You tell Claude what you're currently learning, and it's recorded in `docs/learning/progress.md` so the build stays in step.
- Time estimates will be revisited after Module 1, once your real pace is clear.
- Each module ends with a review, a Git tag (`v0.1-module1`, ...) and an update to the README

---

## Phase 0: Planning and setup *(this week, about 3–4 sessions)*

| Step | Output |
|---|---|
| Planning documents (this set) | `docs/01`–`06`, ADRs |
| **Your approval** | Decisions accepted or changed |
| Install software | PostgreSQL, Power BI Desktop, Python venv (see doc 06) |
| Git and GitHub | `git init`, `.gitignore`, first commit, GitHub repository |
| Project skeleton | `pyproject.toml`, `requirements.txt`, `.env.example`, `src/autoinsight/` |

**Done when:** `pytest` runs (even with zero tests), Python can connect to PostgreSQL, and the repo is on GitHub.

---

## Module 1: Business Understanding and Data Engineering *(about 3–4 weeks)*

| Topic | Learn | Build |
|---|---|---|
| 1.1 Business requirements and KPIs | KPI design, OEE, MTBF/MTTR, FPY, OTIF | KPI catalogue reviewed, first tested `calculate_oee()` |
| 1.2 Dataset evaluation | Data profiling, licences, provenance | Download AI4I and Azure PdM (after approval), `data/README.md` |
| 1.3 Database schema design | Normalisation vs. star schema, keys, grain, indexes | Migrations: schemas, roles, `core` tables |
| 1.4 Ingestion and validation pipelines | ETL, idempotency, data quality dimensions | Ingestion, validators, quarantine, DQ report |
| 1.5 Data simulation | Distributions, seeds, realistic noise | Simulator for production, quality and supply chain |

**Done when:** one command loads all sources into `core` with a DQ report, it can be run twice without duplicates, and validators have unit tests.

---

## Module 2: Advanced SQL Analytics *(about 3 weeks)*

| Topic | Learn | Build |
|---|---|---|
| 2.1 Joins and subqueries | Join types, join fan-out pitfalls | Production and downtime queries |
| 2.2 CTEs | Readable multi-step logic | OEE calculation query |
| 2.3 Aggregations | GROUP BY, HAVING, ROLLUP | KPI summaries by line, area and shift |
| 2.4 Window functions | ROW_NUMBER, RANK, LAG/LEAD, running totals, moving averages | MTBF between failures, trends, rankings |
| 2.5 KPI views and performance | Views, materialised views, indexes, EXPLAIN | `mart` schema with all KPIs |

**Done when:** every KPI in the catalogue exists as a `mart` view and matches the Python test values.

---

## Module 3: Python Data Analytics *(about 3–4 weeks)*

| Topic | Learn | Build |
|---|---|---|
| 3.1 pandas and NumPy fundamentals | DataFrames, vectorisation, merging | Load `core` data into pandas |
| 3.2 Data cleaning | Types, duplicates, inconsistent values | Cleaning functions with tests |
| 3.3 Missing values | MCAR/MAR/MNAR, imputation choices | Documented treatment per column |
| 3.4 Outliers | IQR, z-score, domain rules; error vs. real extreme | Outlier report on telemetry and AI4I |
| 3.5 Transformations | Scaling, encoding, time features, resampling | Reusable transformation functions |
| 3.6 Statistics | Distributions, correlation, hypothesis tests | Shift and line comparisons |
| 3.7 Visualisation | Matplotlib/Seaborn, chart choice, storytelling | EDA notebooks with conclusions |

**Done when:** each domain has an EDA notebook with written conclusions, and the cleaning logic lives in `src/` with tests.

---

## Module 4: Business Intelligence with Power BI *(about 3 weeks)*

| Topic | Learn | Build |
|---|---|---|
| 4.1 Connecting and modelling | Import vs. DirectQuery, relationships, date table | Star model connected to PostgreSQL |
| 4.2 DAX fundamentals | Measures vs. calculated columns, CALCULATE, filter context | Core KPI measures |
| 4.3 Time intelligence | YTD, MoM, rolling averages | Trend measures |
| 4.4 Dashboard design | Layout, visual hierarchy, colour, accessibility | 6 report pages |
| 4.5 Interactivity | Slicers, drill-through, tooltips, bookmarks | Interactive navigation |

**Done when:** the DAX numbers reconcile with the `mart` views, and the `.pbix` file, `measures.dax` and screenshots are committed.

---

## Module 5: Predictive Maintenance *(about 4 weeks)*

| Topic | Learn | Build |
|---|---|---|
| 5.1 Framing ML problems | Classification, target definition, leakage | Problem statements for both datasets |
| 5.2 Feature engineering | Rolling windows, lags, time since last maintenance | Feature pipeline (Azure PdM) |
| 5.3 Baselines and evaluation | Train/test split, cross-validation, imbalanced-data metrics | Baseline model and evaluation module |
| 5.4 Random Forest | Decision trees, bagging, hyperparameters | RF model |
| 5.5 XGBoost | Gradient boosting, regularisation, early stopping | XGBoost model |
| 5.6 Thresholds and cost | Precision-recall trade-off, business cost | Chosen threshold, with the reasoning |
| 5.7 Interpretation | Feature importance, permutation, SHAP | Explanations per prediction |
| 5.8 Deployment of predictions | Model registry, batch scoring | `ml.failure_predictions` table |

**Done when:** models are compared on *measured* results recorded in `ml.model_registry`, predictions are in the database, and a model card documents its limitations.

---

## Module 6: AI Analytics Assistant *(about 3 weeks)*

| Topic | Learn | Build |
|---|---|---|
| 6.1 LLM fundamentals | Tokens, context, cost, hallucination | Claude API "hello world" with secure configuration |
| 6.2 Tool use | Tool schemas, the tool loop | Allow-listed tools over `mart` |
| 6.3 Security | Least privilege, validation, prompt injection, audit | Read-only role, validators, audit log |
| 6.4 Grounding and prompting | System prompts, citing data, saying "I don't know" | Assistant prompt and test questions |
| 6.5 Evaluation | Testing LLM answers against known results | Test set of questions with expected numbers |
| 6.6 Automated reporting | Structured generation | Weekly performance brief |

**Done when:** the assistant answers the test question set with numbers that match SQL, refuses questions it can't answer from the data, and logs every tool call.

---

## Module 7: Application and Deployment *(about 2–3 weeks)*

| Topic | Learn | Build |
|---|---|---|
| 7.1 Streamlit fundamentals | Layout, state, caching | App skeleton and Home page |
| 7.2 Module integration | Connecting modules through `src/` | All pages |
| 7.3 Testing | Integration tests, smoke tests | Test suite green |
| 7.4 Documentation | README, user guide, architecture | Final docs |
| 7.5 Deployment | Hosted database, secrets, cloud deployment | Live app URL |

**Done when:** the app is live, the README has setup steps and screenshots, all tests pass, and the repo is portfolio-ready.

---

## Milestones

| Tag | Milestone |
|---|---|
| `v0.0-setup` | Environment and repository ready |
| `v0.1-data` | Data platform loaded and validated |
| `v0.2-sql` | KPI views complete |
| `v0.3-eda` | Analysis notebooks complete |
| `v0.4-bi` | Power BI dashboards complete |
| `v0.5-ml` | Predictive maintenance models complete |
| `v0.6-ai` | AI assistant complete |
| `v1.0` | Deployed application |
