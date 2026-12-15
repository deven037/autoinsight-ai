# 06: Software Installation Requirements

**Checked on this machine:** 2026-12-14 (Windows 11 Pro)

## Status overview

| Software | Purpose | Status on your PC | Needed by |
|---|---|---|---|
| **Python 3.13** | Main language | ✅ Installed (via the `py` launcher) | Phase 0 |
| **Git** | Version control | ✅ Installed (2.52) | Phase 0 |
| **PyCharm Community 2025.2** | IDE (our editor) | ✅ Installed | Phase 0 |
| **PostgreSQL 19.0** | Database | ✅ Installed at `D:\PgSql`, service running. ⚠️ `psql` not on PATH. | Phase 0 |
| **pgAdmin 4** | Graphical database tool | ✅ Installed at `D:\pgAdmin 4` | Phase 0 |
| **GitHub account** | Remote repository / portfolio | ❓ Please confirm | Phase 0 |
| **Power BI Desktop** | Dashboards | ❌ Not found | Module 4 (can install now) |
| **Anthropic Console account** | Claude API access | ❓ Not needed yet | Module 6 |

---

## 1. Fix: the `python` command

Typing `python` currently opens the Microsoft Store stub instead of your Python 3.13. Either:
- **Option A (recommended):** Settings → Apps → Advanced app settings → **App execution aliases** → turn **off** `python.exe` and `python3.exe`. Or
- **Option B:** always use the launcher: `py -3.13`.

Once we create the virtual environment, `python` inside it will work either way.

## 2. PostgreSQL (installed: add `psql` to PATH)

PostgreSQL 19.0 is installed at `D:\PgSql` and its Windows service (`postgresql-x64-19`) is running. The `psql` command-line tool works, but Windows can't find it yet, because `D:\PgSql\bin` isn't on your PATH.

Add it to your **user** PATH (one time):

```powershell
[Environment]::SetEnvironmentVariable("Path", [Environment]::GetEnvironmentVariable("Path","User") + ";D:\PgSql\bin", "User")
```

Then open a **new** terminal (and restart PyCharm) and check:

```powershell
psql --version
```

Keep your `postgres` superuser password in a password manager. Never put it in chat or in code: the project reads it from a `.env` file.

## 3. Power BI Desktop (install any time before Module 4)

Install **Power BI Desktop** from the **Microsoft Store** (free, and it updates automatically). You don't need a Power BI Pro licence for local development.

## 4. GitHub

- Create or confirm a GitHub account.
- Set your Git identity once, if you haven't already (I can check this for you):

```powershell
git config --global user.name "Your Name"
```

```powershell
git config --global user.email "you@example.com"
```

- Creating the GitHub repository happens in Phase 0, and I'll walk you through it.

## 5. PyCharm setup

We use **PyCharm Community Edition** as the IDE. Setup, done together in Phase 0:

| Setting | Where | Value |
|---|---|---|
| Project interpreter | Settings → Project → Python Interpreter → Add → Existing | `.venv\Scripts\python.exe` in the project |
| Source root | Right-click `src` → Mark Directory as → Sources Root | So `import autoinsight` resolves |
| Test runner | Settings → Tools → Python Integrated Tools | `pytest` |
| Terminal | Settings → Tools → Terminal | PowerShell, with the venv activated automatically |

**Tools PyCharm Community may not include, and what we use instead:**

| Task | Tool |
|---|---|
| Browsing the database, running SQL by hand | **pgAdmin 4** (installed), or `psql` in the PyCharm terminal |
| Jupyter notebooks | If notebook editing isn't available in your edition, run **JupyterLab** in the browser (`jupyter lab`) |
| Linting / formatting | `ruff` from the terminal (optionally the *Ruff* plugin from the JetBrains Marketplace) |

Recommended plugins: **Ruff**, **CSV Editor** (Marketplace, free).

The `.idea/` folder (PyCharm's settings) is kept out of Git via `.gitignore`.

## 6. Python environment (we'll do this together in Phase 0)

```powershell
py -3.13 -m venv .venv
```

```powershell
.\.venv\Scripts\Activate.ps1
```

```powershell
python -m pip install --upgrade pip
```

Libraries are added **per module** (see [ADR-004](decisions/ADR-004-python-project-setup.md)):

| When | Libraries |
|---|---|
| Phase 0 / Module 1 | pandas, numpy, sqlalchemy, psycopg[binary], python-dotenv, pytest, ruff, jupyterlab |
| Module 3 | matplotlib, seaborn, scipy |
| Module 5 | scikit-learn, xgboost, shap |
| Module 6 | anthropic |
| Module 7 | streamlit |

## 7. Claude API (Module 6, not needed yet)

When we reach Module 6:
- **Local development:** sign in from the terminal with `ant auth login` (Anthropic CLI, using a Claude Console account, which is separate from claude.ai). No key to copy around.
- **Deployment:** create an API key in the Claude Console and store it **only** in the deployment platform's secret store.
- API usage is paid per token, so we'll set a spending limit in the Console.

---

## Your action list for now

- [ ] Turn off the `python` App execution aliases (section 1)
- [ ] Add `D:\PgSql\bin` to PATH, then confirm `psql --version` works (section 2)
- [ ] Confirm you have a GitHub account (section 4)
- [ ] Optional now: Power BI Desktop and the PyCharm plugins
