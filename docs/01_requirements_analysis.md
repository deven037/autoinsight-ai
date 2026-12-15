# 01: Requirements Analysis

**Project:** AutoInsight AI, an intelligent automotive manufacturing analytics platform
**Status:** Draft, awaiting approval
**Last updated:** 2026-12-14

---

## 1. Business context

AutoInsight AI serves a mid-sized automotive component and vehicle manufacturer. The company is fictional, but its data is grounded in public datasets (see [04_dataset_research.md](04_dataset_research.md)). The plant runs several production areas (stamping, body shop, paint, powertrain machining, final assembly) on two shifts, using a fleet of about 100 machines.

Management currently has these problems:

- Production, maintenance, quality and inventory data sit in separate systems, so nobody sees the whole picture.
- KPIs are calculated by hand in spreadsheets, late and inconsistently.
- Maintenance is reactive: machines are fixed after they fail, which causes unplanned downtime.
- Managers can't get quick answers to ad-hoc questions without an analyst.

**Goal:** one platform that turns raw manufacturing data into trusted KPIs, dashboards, failure predictions and plain-English insights.

---

## 2. Stakeholders and their questions

| Stakeholder | Key questions | Served by |
|---|---|---|
| **Plant Manager / Executives** | Are we on target? Where are we losing capacity? What's the trend? | Executive dashboard, AI assistant |
| **Production Supervisor** | Did each line hit its plan this shift? Which lines are slow? | Production dashboard, SQL reports |
| **Maintenance Manager** | Which machines fail most? How long do repairs take? Which machines are at risk now? | Machine dashboard, PdM model |
| **Quality Manager** | What are our top defect types? Which lines or products drive scrap? | Quality dashboard, Pareto analysis |
| **Supply Chain Manager** | Are we at risk of stock-outs? Which suppliers deliver late or with defects? | Supply chain dashboard |
| **Data / IT team** | Is the data complete and valid? Is the system secure? | Validation reports, tests, docs |

---

## 3. Functional requirements

### FR-1 Data engineering (Module 1)
- FR-1.1 Load public datasets and project-simulated data into PostgreSQL.
- FR-1.2 Validate every load: schema, data types, nulls, ranges, duplicates and referential integrity.
- FR-1.3 Quarantine rejected rows and produce a data quality report. Never drop bad rows silently.
- FR-1.4 Record **data provenance** (real / third-party synthetic / project-simulated) on every table.
- FR-1.5 Make pipelines re-runnable: running twice must not create duplicates (idempotent).

### FR-2 SQL analytics (Module 2)
- FR-2.1 Calculate all KPIs in section 4 in SQL, exposed as reusable views.
- FR-2.2 Support trend analysis (daily, weekly, monthly), rankings and running totals using window functions.

### FR-3 Python analytics (Module 3)
- FR-3.1 Exploratory data analysis (EDA) notebooks for each domain.
- FR-3.2 Documented missing-value and outlier treatment, with the reason for each choice.
- FR-3.3 Statistical checks, for example whether defect rates differ significantly by shift or line.

### FR-4 Business intelligence (Module 4)
- FR-4.1 A Power BI report with Executive, Production, Machine, Quality and Supply Chain pages.
- FR-4.2 KPI cards with targets and conditional formatting; drill-down by date, line, machine and product.
- FR-4.3 DAX measures that reconcile with the SQL KPI views (same numbers).

### FR-5 Predictive maintenance (Module 5)
- FR-5.1 Predict machine failure (binary), and where the data supports it, the failure type.
- FR-5.2 Compare a baseline, Random Forest and XGBoost using metrics suited to imbalanced data.
- FR-5.3 Explain predictions: which features drive risk, globally and for each machine.
- FR-5.4 Store predictions in the database for dashboards and the assistant.

### FR-6 AI analytics assistant (Module 6)
- FR-6.1 Answer plain-English questions using **only data returned by approved tools**.
- FR-6.2 Show the numbers and sources behind every answer, so it is traceable.
- FR-6.3 Generate an automated weekly performance summary.
- FR-6.4 Run tools securely: read-only database access, allow-listed queries, limits, and an audit log.

### FR-7 Application (Module 7)
- FR-7.1 A Streamlit app with KPI overview, analysis pages, a risk monitor and the assistant.
- FR-7.2 Deployed and reachable through a URL, with documentation for running it locally.

---

## 4. KPI catalogue

Every KPI below gets one SQL definition, one Python test with a hand-calculated example, and a matching DAX measure. The formulas are the **single source of truth**.

### 4.1 Production performance

| KPI | Formula | Notes |
|---|---|---|
| **Availability** | Run Time ÷ Planned Production Time | Run Time = Planned Production Time − Downtime |
| **Performance** | (Ideal Cycle Time × Total Count) ÷ Run Time | Must not exceed 1.0. A value above 1 means the ideal cycle time or the counts are wrong, so it is rejected as a data error, not silently capped. |
| **Quality rate** | Good Count ÷ Total Count | |
| **OEE** | Availability × Performance × Quality | World-class benchmark is about 85% |
| Throughput | Good Count ÷ Run Time (units/hour) | |
| Schedule attainment | Actual Output ÷ Planned Output | |
| Average cycle time | Run Time ÷ Total Count | |

> **Validation rule:** OEE also equals (Good Count × Ideal Cycle Time) ÷ Planned Production Time. We compute it both ways in tests, and the results must match.

### 4.2 Machine utilisation and downtime

| KPI | Formula |
|---|---|
| **MTBF** (Mean Time Between Failures) | Total operating time ÷ Number of failures |
| **MTTR** (Mean Time To Repair) | Total repair time ÷ Number of repairs |
| Downtime % | Downtime ÷ Planned Production Time |
| Unplanned downtime share | Unplanned downtime ÷ Total downtime |
| Machine utilisation | Run Time ÷ Calendar Time |
| Failures per machine | Count of failure events, grouped by machine, model and age band |

### 4.3 Quality

| KPI | Formula |
|---|---|
| **First Pass Yield (FPY)** | Units passing the first inspection without rework ÷ Units inspected |
| Defect rate | Defective units ÷ Units inspected |
| **PPM defective** | (Defective units ÷ Units inspected) × 1,000,000 |
| Scrap rate | Scrapped units ÷ Total units produced |
| Rework rate | Reworked units ÷ Total units produced |
| Defect Pareto | Defects by type, sorted, with cumulative % (80/20 rule) |

### 4.4 Supply chain and inventory

| KPI | Formula |
|---|---|
| **Inventory turnover** | Cost of materials consumed ÷ Average inventory value |
| Days of inventory on hand | Inventory on hand ÷ Average daily consumption |
| Stock-out rate | Days a material was at zero stock ÷ Total material-days |
| **Supplier OTIF** | Deliveries on time *and* in full ÷ Total deliveries |
| Supplier quality (PPM) | Rejected units received ÷ Units received × 1,000,000 |
| Average lead time | Average of (Delivery date − Order date), and its standard deviation |

### 4.5 Predictive maintenance (model KPIs)

| Metric | Why it matters |
|---|---|
| **Recall (failure class)** | Share of real failures we catch. Missed failures are expensive. |
| **Precision (failure class)** | Share of alarms that are real. Too many false alarms and technicians stop trusting the model. |
| PR-AUC | Overall ranking quality. Better than ROC-AUC when failures are rare. |
| F1 / F2 score | F2 weights recall higher, which suits maintenance |
| Confusion matrix | Shows exactly where the model makes mistakes |
| Expected cost | (Missed failures × cost of breakdown) + (False alarms × cost of inspection) |

> **Accuracy is not used as a headline metric.** When only a few percent of records are failures, a model that always predicts "no failure" scores very high accuracy and is useless.
>
> **No model results are quoted anywhere until we have actually trained and evaluated the model.**

---

## 5. Non-functional requirements

| Area | Requirement |
|---|---|
| **Security** | No credentials in code or Git. Use `.env` locally (git-ignored) and the platform's secret store when deployed. The assistant connects through a **read-only** database role. |
| **Correctness** | KPI functions have unit tests with hand-calculated expected values. SQL, Python and DAX results are reconciled. |
| **Reproducibility** | The simulator uses a fixed random seed. Pipelines are idempotent, and model training records seed, data version and parameters. |
| **Transparency** | Every table and chart states its data provenance. Simulated data is never presented as real. |
| **Maintainability** | Modular code, type hints, docstrings, consistent naming and architecture decision records. |
| **Performance** | Dashboard queries return in under about 3 seconds on a laptop, helped by indexed fact tables and pre-aggregated views. |
| **Cost** | Free tools wherever possible. Claude API usage is metered, so we keep prompts and results compact. |

---

## 6. Scope

**In scope:** batch (daily) analytics, a single plant, historical data, a failure-prediction model, a read-only AI assistant.

**Out of scope (for now):** real-time streaming from machines (IoT), multiple plants, write-back to operational systems, user accounts and authentication beyond a simple app password, and mobile apps.

---

## 7. Assumptions and risks

| # | Assumption / risk | Mitigation |
|---|---|---|
| R1 | No single public dataset covers all six areas | Hybrid of public and simulated data, clearly labelled (see ADR-001) |
| R2 | Public "predictive maintenance" datasets are themselves synthetic | State this openly. Treat results as a demonstration of method, not real-world accuracy. |
| R3 | Simulated data can make analysis look "too clean" | Inject realistic noise, missing values, outliers and drift on purpose, and document what was injected |
| R4 | Dataset licences may restrict use | Check the licence before each download and record it in `data/README.md` |
| R5 | Learning pace varies | The roadmap is in weeks, not fixed dates. Each module ends at a "definition of done", not a deadline. |
| R6 | Claude API costs | Usage limits, small result sets and caching. The assistant is optional when running locally. |
