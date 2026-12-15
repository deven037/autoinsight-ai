# 02: Technical Architecture

**Status:** Draft, awaiting approval
**Last updated:** 2026-12-14
**Related decisions:** [docs/decisions/](decisions/)

---

## 1. Architecture at a glance

AutoInsight AI is a **layered analytics platform**. Data moves in one direction, from raw files to trusted tables to insights, and each layer has one job.

```mermaid
flowchart LR
    subgraph S[1. Sources]
        A1[AI4I 2020<br/>UCI · synthetic]
        A2[Azure PdM<br/>Microsoft · synthetic]
        A3[Project simulator<br/>production · quality · supply chain]
    end

    subgraph P[2. Ingestion & validation · Python]
        I[Ingest to raw schema]
        V{Validate}
        Q[(Quarantine +<br/>DQ report)]
    end

    subgraph D[3. PostgreSQL]
        R[(raw)]
        C[(core<br/>star schema)]
        M[(mart<br/>KPI views)]
        ML[(ml<br/>predictions)]
        AU[(app<br/>audit log)]
    end

    subgraph U[4. Consumers]
        PBI[Power BI<br/>dashboards]
        NB[Jupyter<br/>EDA]
        MOD[ML pipeline<br/>RF · XGBoost]
        ST[Streamlit app]
        AI[AI assistant<br/>Claude API]
    end

    A1 & A2 & A3 --> I --> R --> V
    V -- pass --> C --> M
    V -- fail --> Q
    C --> NB
    C --> MOD --> ML
    M --> PBI
    M & ML --> ST
    ST <--> AI
    AI -- allow-listed tools<br/>read-only role --> M
    AI --> AU
```

### Layers and responsibilities

| Layer | Technology | Responsibility |
|---|---|---|
| Sources | CSV files | Public datasets plus project-simulated data |
| Ingestion | Python, pandas, SQLAlchemy | Load files into the `raw` schema exactly as received |
| Validation | Python (pandas checks), SQL constraints | Check quality, quarantine bad rows, write a report |
| Storage | PostgreSQL | `raw` → `core` (clean star schema) → `mart` (KPI views) |
| Analytics | SQL, pandas, NumPy, Matplotlib, Seaborn | KPIs, EDA, statistics |
| BI | Power BI Desktop | Interactive dashboards on top of `mart` |
| ML | scikit-learn, XGBoost | Failure prediction, writes to the `ml` schema |
| AI | Claude API (Anthropic Python SDK) | Plain-English Q&A over allow-listed tools |
| App | Streamlit | One interface that brings all modules together |

---

## 2. Database design

### 2.1 Schemas (layers inside PostgreSQL)

| Schema | Contents | Who writes | Who reads |
|---|---|---|---|
| `raw` | Source files loaded as-is (all columns text, plus load metadata) | Ingestion pipeline | Validation |
| `core` | Cleaned, typed, related tables (star schema) | Transform step | Analysts, ML, marts |
| `mart` | Views and materialised views with KPIs, pre-aggregated | SQL scripts | Power BI, Streamlit, assistant |
| `ml` | Model registry and failure predictions | ML pipeline | Streamlit, Power BI, assistant |
| `dq` | Quarantined rows and data quality check results | Validation | Data team |
| `app` | Assistant audit log | Streamlit app | Admins |

> **Why layers?** If a transform has a bug, we fix it and rebuild `core` from `raw`. We never have to re-download the sources. This is the standard "bronze, silver, gold" pattern used in industry.

### 2.2 Core star schema (first draft)

A **star schema** has central *fact* tables (events and measurements, many rows) surrounded by *dimension* tables (descriptions: who, what, where, when). Power BI is designed around this shape.

**Dimensions**

| Table | Key columns |
|---|---|
| `dim_date` | date_key, date, day_of_week, week, month, quarter, year, is_working_day |
| `dim_shift` | shift_key, shift_name, start_time, end_time |
| `dim_production_area` | area_key, area_name (Stamping, Body, Paint, Powertrain, Assembly) |
| `dim_line` | line_key, line_name, area_key, ideal_cycle_time_sec |
| `dim_machine` | machine_key, source_machine_id, line_key, model, age_years, install_date, data_source |
| `dim_product` | product_key, product_code, product_name, quality_variant (L/M/H) |
| `dim_defect_type` | defect_key, defect_name, category, severity |
| `dim_failure_mode` | failure_mode_key, code (TWF/HDF/PWF/OSF/RNF or component), description |
| `dim_supplier` | supplier_key, supplier_name, country, tier |
| `dim_material` | material_key, material_name, unit, unit_cost, supplier_key |

**Facts**

| Table | Grain (what one row is) | Main measures |
|---|---|---|
| `fact_production` | line × shift × product × date | planned_time_min, run_time_min, planned_qty, total_qty, good_qty |
| `fact_downtime_event` | one stoppage | start_ts, end_ts, duration_min, is_planned, reason |
| `fact_machine_telemetry` | machine × hour | voltage, rotation, pressure, vibration |
| `fact_maintenance` | one maintenance action | component, is_failure_repair, repair_duration_min |
| `fact_machine_error` | one error event | error_code |
| `fact_quality_inspection` | inspection batch | units_inspected, units_defective, units_scrapped, units_reworked, defect_key |
| `fact_inventory_daily` | material × date | on_hand_qty, consumed_qty, received_qty |
| `fact_purchase_delivery` | one delivery | order_date, promised_date, delivered_date, ordered_qty, delivered_qty, rejected_qty |

Every fact and dimension table carries a `data_source` column (`public_synthetic`, `project_simulated` or `public_real`) and a `load_id` so it can be traced back to the load that created it.

Full column definitions, keys and indexes are designed in **Module 1, Topic 1.3**. This is a draft we'll refine together.

### 2.3 Database roles (least privilege)

| Role | Rights | Used by |
|---|---|---|
| `autoinsight_owner` | Owns schemas, runs migrations | Setup scripts only |
| `autoinsight_etl` | Write `raw`, `dq`, `core`, `ml` | Pipelines |
| `autoinsight_reader` | `SELECT` on `core`, `mart`, `ml` | Power BI, Streamlit, notebooks |
| `autoinsight_assistant` | `SELECT` on `mart` and `ml` **only** | AI assistant tools |

---

## 3. Data pipeline design (Module 1)

```
extract → load raw → validate → transform → load core → refresh marts
```

- **Idempotent loads.** Each run gets a `load_id`. Re-running replaces that source's data rather than appending duplicates.
- **Validation checks** (written as small, testable Python functions):
  - Schema: expected columns are present, with the right types
  - Completeness: null rate per column against a threshold
  - Validity: values in range (for example, torque ≥ 0 and temperature in kelvin within physical limits)
  - Uniqueness: primary keys are not duplicated
  - Referential integrity: every machine_id in telemetry exists in machines
  - Consistency: end_ts ≥ start_ts, and good_qty ≤ total_qty
- **Output:** passing rows go to `core`, failing rows go to `dq.quarantine` with the rule that rejected them, and a summary goes to `dq.check_results`.
- **Configuration:** connection settings come from environment variables (`.env`), never from code.

---

## 4. Analytics design (Modules 2–3)

- **SQL** (`database/queries/`): one file per analysis, with KPI views in `mart` built from CTEs and window functions.
- **Python** (`src/autoinsight/analytics/`): reusable KPI functions, each a pure function with unit tests. For example, `calculate_oee(planned_time, downtime, ideal_cycle_time, total_count, good_count)`.
- **Notebooks** (`notebooks/`): for exploration and storytelling only. Any logic worth keeping moves into `src/` with tests.
- **Reconciliation test:** for a sample period, the KPI from SQL, Python and (manually) Power BI must match.

---

## 5. BI design (Module 4)

- Power BI Desktop connects to PostgreSQL (`mart` and `core`) as `autoinsight_reader`.
- The model is a star schema with relationships to `dim_date`, plus a marked date table for time intelligence.
- DAX measures live in display folders by domain, with a mirror copy in `powerbi/measures.dax` so they're under version control.
- Pages: Executive overview · Production & OEE · Machines & downtime · Quality · Supply chain · Failure risk.

**Sharing limitation:** publishing to the web needs a Power BI work account. We'll commit the `.pbix` file, a PDF export and screenshots to GitHub, and the Streamlit app provides the publicly reachable dashboards.

---

## 6. Machine learning design (Module 5)

```
features → train/test split → baseline → Random Forest → XGBoost → evaluate → interpret → register → predict
```

- **Datasets:** AI4I 2020 for the first, cleaner classification problem (failure yes/no, and failure type). The Azure PdM telemetry then gives a time-based problem: *will this machine fail in the next 24 hours?*
- **Leakage controls:** split by **time** for the telemetry problem (train on the past, test on the future). No feature may use information from after the prediction time. Scaling and encoding are fitted on training data only, inside a scikit-learn `Pipeline`.
- **Imbalance:** stratified splits, class weights, and tuning the probability threshold for business cost. Resampling (for example SMOTE) is discussed but only used if it measurably helps.
- **Evaluation:** recall, precision, PR-AUC, F2, confusion matrix and expected cost (see the KPI catalogue). Results are recorded from real runs only.
- **Interpretation:** feature importance, permutation importance, and SHAP values (an extra library, introduced and explained in Module 5).
- **Model registry (simple):** the saved model file (`joblib`) plus a row in `ml.model_registry` holding version, training date, data version, parameters and measured metrics.
- **Scoring:** a batch job writes `ml.failure_predictions` (machine, timestamp, probability, risk band, top contributing features).

---

## 7. AI analytics assistant design (Module 6)

### 7.1 How it works

```mermaid
sequenceDiagram
    participant U as Manager (Streamlit)
    participant O as Orchestrator (Python)
    participant C as Claude API
    participant T as Tool functions
    participant DB as PostgreSQL (read-only)
    U->>O: "Why did OEE drop on Line 3 last week?"
    O->>C: question + system prompt + tool definitions
    C->>O: tool call: get_kpi_trend(kpi="oee", line="Line 3", ...)
    O->>O: validate arguments (schema, allow-list, date limits)
    O->>T: run tool
    T->>DB: parameterised SELECT on mart views
    DB-->>T: rows
    T-->>O: compact JSON result
    O->>O: write audit log
    O->>C: tool result
    C->>O: answer citing the numbers
    O->>U: answer + table/chart of the data used
```

### 7.2 Design decisions

- **API:** the Claude **Messages API** with **user-defined tools**. Our own Python code runs the tool loop, which lets us validate every call, log it, and stop when needed (see ADR-003).
- **Model:** `claude-opus-5-5` (the current default Claude model) with adaptive thinking. The model name lives in configuration, so it can change without code changes. Whether a cheaper model is good enough is a measured decision for Module 6, not a guess.
- **Tools are allow-listed functions, not free-form SQL.** First draft:

| Tool | Purpose |
|---|---|
| `list_available_metrics` | Tells the model which KPIs, lines and date ranges exist |
| `get_kpi_summary(kpi, start_date, end_date, group_by)` | KPI values grouped by line, area, shift or product |
| `get_kpi_trend(kpi, start_date, end_date, grain, filters)` | Time series for one KPI |
| `get_downtime_breakdown(start_date, end_date, line)` | Downtime by reason or machine, with MTBF and MTTR |
| `get_defect_pareto(start_date, end_date, line)` | Defect types with cumulative % |
| `get_inventory_risk(days_ahead)` | Materials at risk of stock-out |
| `get_supplier_scorecard(start_date, end_date)` | OTIF, supplier PPM, lead time |
| `get_machine_risk(top_n)` | Highest-risk machines with their top risk factors |

### 7.3 Security controls ("secure tool execution")

1. **Least privilege:** tools connect as `autoinsight_assistant`, which can only `SELECT` from `mart` and `ml`.
2. **No generated SQL is executed.** Each tool runs a fixed, parameterised query. The model only supplies parameter values.
3. **Argument validation:** strict JSON schemas, allow-lists for KPI, line and grain names, and a maximum date span.
4. **Resource limits:** `statement_timeout`, a row cap on results, and a cap on tool calls per question.
5. **Grounding rule:** the system prompt tells the model to state numbers only if they came from a tool result, and to say "the data doesn't show that" when it doesn't.
6. **Audit log:** every question, tool call, argument, row count, latency and token usage goes into `app.assistant_audit_log`.
7. **Secrets:** the API key comes from the environment (`.env` locally, the platform's secret store when deployed). Locally you can sign in with `ant auth login` instead of creating a key.
8. **Output handling:** tool results are treated as data, never as instructions. Answers in the UI show the underlying data table, so users can check them.

### 7.4 Automated reporting
A "Weekly performance brief" calls a fixed sequence of tools (the code decides which, not the model). Claude then writes a narrative summary, which is shown in the app and can be downloaded as Markdown.

---

## 8. Application design (Module 7)

Streamlit multipage app (`app/`):

| Page | Content |
|---|---|
| Home | KPI cards (OEE, downtime, FPY, OTIF, at-risk machines), data provenance notice |
| Production | OEE breakdown, trends, line comparison |
| Machines | Downtime Pareto, MTBF/MTTR, telemetry explorer |
| Quality | Defect Pareto, FPY trends, SPC-style control chart |
| Supply chain | Inventory cover, stock-out risk, supplier scorecard |
| Failure risk | Model predictions, risk ranking, explanations |
| AI assistant | Chat interface and weekly brief |
| About / Data | Data sources, licences, real vs. simulated labels |

- Data access goes through `src/autoinsight/db/`, with caching (`st.cache_data`) so queries aren't repeated.
- The app contains no business logic. It calls functions in `src/autoinsight/`, which are already tested.

---

## 9. Cross-cutting concerns

| Concern | Approach |
|---|---|
| **Configuration** | `src/autoinsight/config.py` reads environment variables, and `.env.example` documents them with no real values |
| **Logging** | Python `logging` module, with one logger per module. No `print()` in library code. |
| **Error handling** | Specific exceptions with clear messages. Pipelines fail loudly and never half-load silently. |
| **Testing** | `pytest`: unit tests for KPI functions, validators and tool argument checks, plus integration tests against a test database |
| **Code quality** | Type hints, docstrings, `ruff` for linting and formatting |
| **Version control** | Git, with feature branches per topic, small commits and a Git tag at the end of each module |
| **Documentation** | `docs/` for design, `docs/decisions/` for ADRs, and `data/README.md` as the data dictionary with provenance |

---

## 10. Deployment (Module 7, to be decided then)

- **App:** Streamlit Community Cloud (free, deploys from GitHub).
- **Database:** a hosted PostgreSQL service is needed so the cloud app can reach the data. Candidates are Neon or Supabase free tiers. This is a new technology, so it gets its own ADR in Module 7.
- **Secrets:** Streamlit's secrets manager, never the repository.
- **Fallback:** a small demo extract, if the hosted database isn't available.
