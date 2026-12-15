# ADR-004: Python project setup and supporting libraries

**Status:** Accepted · **Date:** 2026-12-14

## Context
The project brief lists the core stack. A few small supporting libraries are needed to connect the pieces. The brief asks that each addition be justified.

## Decision
- **Python 3.13** (already installed on this machine) in a project **virtual environment** (`.venv`).
- **IDE: PyCharm Community Edition**, using the project `.venv` as its interpreter. `.idea/` is git-ignored. Database browsing uses pgAdmin 4.
- **Database: PostgreSQL 19** (installed locally at `D:\PgSql`).
- **src layout:** reusable code lives in `src/autoinsight/`, installed in "editable" mode (`pip install -e .`) so notebooks, the app and tests all import the same code.
- **Supporting libraries beyond the brief:**

| Library | Why we need it |
|---|---|
| `psycopg` (v3) | The PostgreSQL driver: how Python talks to the database |
| `SQLAlchemy` | Connection management, and `pandas.read_sql` / `to_sql` support |
| `python-dotenv` | Loads `.env` so credentials stay out of code |
| `pytest` | Unit tests (a project rule) |
| `jupyterlab` | Notebooks for EDA and learning |
| `ruff` | Linting and formatting for clean, consistent code |
| `anthropic` | The official SDK for the Claude API (Module 6) |
| `joblib` | Saving trained models (installed with scikit-learn) |
| `shap` | Model interpretation (Module 5, introduced when needed) |
| `scipy` | Statistical tests (Module 3, installed with scikit-learn) |

- Dependencies go in `requirements.txt` (for running) and `requirements-dev.txt` (tests and tools). Libraries are added **when the module that needs them begins**, not all upfront.

## Alternatives considered
- **conda / Anaconda:** popular in data science, but heavier. Plain `venv` and `pip` are enough and closer to how deployment works.
- **Poetry / uv:** modern dependency tools, but another thing to learn. `requirements.txt` is what the brief asks for.

## Consequences
- One command recreates the environment on any machine.
- Each new library is explained when it's introduced.
