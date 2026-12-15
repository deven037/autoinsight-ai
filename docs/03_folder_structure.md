# 03: Proposed GitHub Folder Structure

**Status:** Draft, awaiting approval. Folders are created **as each module needs them**, not all at once.

```
autoinsight-ai/
│
├── README.md                    # Project overview, setup, screenshots
├── requirements.txt             # Runtime dependencies (pinned)
├── requirements-dev.txt         # pytest, ruff, jupyterlab
├── pyproject.toml               # Package metadata + pytest/ruff settings
├── .env.example                 # Documents required variables, NO real values
├── .gitignore                   # Ignores .env, .venv, .idea/, data files, models
│
├── docs/                        # All design and learning documentation
│   ├── 01_requirements_analysis.md
│   ├── 02_technical_architecture.md
│   ├── 03_folder_structure.md
│   ├── 04_dataset_research.md
│   ├── 05_roadmap.md
│   ├── 06_installation_requirements.md
│   ├── decisions/               # Architecture Decision Records (ADR-00x)
│   └── learning/
│       └── progress.md          # Bridge between the teaching chat and the build chat
│
├── data/
│   ├── README.md                # Data dictionary, sources, licences, provenance  (committed)
│   ├── external/                # Downloaded public datasets          (git-ignored)
│   ├── simulated/               # Simulator output, regenerable       (git-ignored)
│   └── sample/                  # Tiny samples for tests and demos    (committed)
│
├── database/
│   ├── migrations/              # 001_create_schemas.sql, 002_create_roles.sql, ...
│   ├── views/                   # mart KPI view definitions
│   └── queries/                 # Module 2 analytical SQL, one file per question
│
├── src/
│   └── autoinsight/             # The importable Python package
│       ├── __init__.py
│       ├── config.py            # Reads environment variables
│       ├── db/                  # Connection helpers
│       ├── ingestion/           # Load files into the raw schema
│       ├── validation/          # Data quality checks
│       ├── simulation/          # Seeded data simulator
│       ├── transform/           # raw → core
│       ├── analytics/           # KPI functions, statistics
│       ├── ml/                  # features, train, evaluate, explain, predict
│       └── assistant/           # Claude client, tools, prompts, audit log
│
├── scripts/                     # Command-line entry points
│   ├── run_pipeline.py          # e.g. python scripts/run_pipeline.py --source ai4i
│   ├── generate_simulated_data.py
│   └── train_model.py
│
├── notebooks/                   # EDA and storytelling (numbered)
│   ├── 01_ai4i_eda.ipynb
│   └── ...
│
├── powerbi/
│   ├── AutoInsight.pbix
│   ├── measures.dax             # Copy of DAX measures under version control
│   └── screenshots/
│
├── app/                         # Streamlit application
│   ├── Home.py
│   └── pages/
│
├── models/                      # Trained model files               (git-ignored)
├── reports/
│   └── figures/                 # Exported charts for docs/README
│
├── tests/
│   ├── unit/                    # KPI functions, validators, tool argument checks
│   └── integration/             # Against a test database
│
└── exercises/                   # Your learning exercises, by module
    ├── module_01/
    └── ...
```

## Why it's organised this way

| Choice | Reason |
|---|---|
| **`src/autoinsight/` package** | Logic is written once and imported by scripts, notebooks, the app and tests. Nothing gets copy-pasted. |
| **Notebooks are not the source of truth** | Notebooks are great for exploring, but hard to test and review. Logic that we keep moves into `src/`. |
| **`database/` separate from Python** | SQL is a first-class deliverable (Module 2) and is reviewed like code. |
| **Data files git-ignored** | Large files don't belong in Git, and licences may forbid redistribution. Download and generation scripts recreate them. |
| **`data/README.md` committed** | Anyone can see where each dataset came from and whether it's real or simulated. |
| **`exercises/` in the repo** | Shows your learning journey, and lets me review your work file by file. |
| **`.env.example`** | Documents what configuration is needed, without exposing secrets. |

## Naming conventions

| Item | Convention | Example |
|---|---|---|
| Python files, functions, variables | `snake_case` | `calculate_oee()` |
| Python classes | `PascalCase` | `ValidationResult` |
| Constants | `UPPER_SNAKE_CASE` | `MAX_ROWS_RETURNED` |
| SQL tables and columns | `snake_case`, singular facts and dims with prefix | `fact_production`, `dim_machine` |
| SQL files | numbered, descriptive | `003_create_core_dimensions.sql` |
| Notebooks | numbered, descriptive | `02_downtime_analysis.ipynb` |
| Git branches | `type/short-description` | `feature/ai4i-ingestion` |
| Git commits | imperative mood | `Add null-rate validation check` |
