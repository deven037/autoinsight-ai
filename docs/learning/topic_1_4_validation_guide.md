# Topic 1.4: Data validation checks (how-to guide)

**Your exercise:** write the six functions in `src/autoinsight/validation/checks.py`.
**Specification:** `tests/unit/test_checks.py` (24 tests). Run them with:

```powershell
.\.venv\Scripts\python.exe -m pytest tests/unit/test_checks.py -q
```

Learn with ChatGPT first: *data quality dimensions* (completeness, validity, uniqueness,
referential integrity, consistency) and *pandas boolean masks*.

---

## 1. Where this fits

Topic 1.4 turns the downloaded CSV files into rows in the tables you created in 1.3:

```
CSV files → raw tables (text, as received) → CHECKS → core tables
                                               └──→ dq.quarantine (rows that broke a rule, and which rule)
```

Your part is the **checks**: small functions that look at a DataFrame and say which
rows break a rule. Claude builds the rest of the pipeline on top of them (section 6).

Why checks in Python when the database already has CHECK constraints? A constraint
rejects the **whole load** at the first bad row. A check finds **every** bad row,
so good rows still load and bad rows are reported.

---

## 2. The method (use it for every function)

1. **Validate the input first.** Column not in `df`? Raise `ValueError` naming it.
   Bounds that make no sense? Raise. *(This is the step missed in OEE and downtime.)*
2. **Pick the column:** `values = df[column]`.
3. **Build a mask:** one comparison that gives True/False for every row at once.
   No loops.
4. **Leave missing values out** (except in the null check): `mask & values.notna()`.
5. **Return the mask.** It keeps `df`'s index automatically.

---

## 3. Worked example: `null_violations`

```python
def null_violations(df: pd.DataFrame, column: str) -> pd.Series:
    """Completeness: True where ``column`` has a missing value."""
    if column not in df.columns:                                   # step 1
        raise ValueError(f"column {column!r} is not in the DataFrame")
    return df[column].isna()                                       # steps 2, 3, 5
```

- `df.columns` is the list of column names; `in` checks membership.
- `{column!r}` puts quotes around the name in the message: `column 'rotate' is not ...`.
- `.isna()` is True for `None`, `NaN` and `NaT` (missing time) alike.
- Step 4 doesn't apply: finding missing values is this rule's whole job.

Five functions need step 1. Writing it five times is repetition; put it in a small
helper (for example `_require_column(df, column)`) and call it. You did the same
with `checked_rate` for the KPIs.

---

## 4. Syntax patterns (on a neutral example, not the exercise)

```python
books = pd.DataFrame(
    {"isbn": ["A1", "A2", "A2", None], "pages": [120, -5, 300, 80],
     "genre": ["poetry", "crime", "cookery", "crime"]},
    index=[7, 8, 9, 10],
)

books["pages"] < 0                     # mask: [False, True, False, False]
(books["pages"] < 0) | (books["pages"] > 250)    # OR  -> use |, not `or`
books["isbn"].notna() & (books["pages"] > 0)     # AND -> use &, not `and`
~books["genre"].isin({"poetry", "crime"})        # NOT in a set: ~ flips the mask
books.duplicated(subset=["isbn"], keep=False)    # every copy of a repeated key
pd.Series(False, index=books.index)              # all-False mask to build on
mask |= books["pages"] > 250                     # add another condition to it
list(some_iterable)                              # turn any iterable into a list once
```

Pitfalls:
- Brackets matter: `books["pages"] < 0 | books["pages"] > 250` raises "truth value of a Series is ambiguous", because `|` is applied before `<` and `>`.
  Wrap each comparison: `(…) | (…)`.
- `keep=False` in `duplicated` flags all copies. The default (`"first"`) skips the first.
- `isin` with a missing value gives False, so `~isin` gives True. That's why
  step 4 (`& values.notna()`) is needed for allowed values and references.
- An `Iterable` (like a generator) can only be read once. Convert with `list(...)`
  before checking it is empty *and* using it.

---

## 5. The six functions at a glance

| Function | Dimension | Main tool | Raises ValueError when |
|---|---|---|---|
| `check_required_columns` | schema | list comprehension | (never) |
| `null_violations` | completeness | `.isna()` | column missing |
| `range_violations` | validity | `<`, `>`, `\|` | column missing; no bounds; min > max |
| `allowed_value_violations` | validity | `.isin()` | column missing; `allowed` empty |
| `duplicate_violations` | uniqueness | `.duplicated(keep=False)` | a column missing; no columns |
| `missing_reference_violations` | referential integrity | `.isin()` | column missing |

Why is an empty `allowed` an error but an empty `valid_values` isn't? An empty allowed
list is a mistake in how the rule was written. An empty reference set is a fact about
the data (for example, no machines loaded), and every row pointing at it really is
broken.

---

## 6. What Claude builds after your checks pass

> **Built 2026-12-21.** Final design and verification: `docs/design/ingestion_pipeline.md`.

Recorded here so the decisions are visible before any code is written:

- **Migration 005:** `raw` tables (every column as text, plus `load_id` and file name),
  `dq.load_run` (one row per pipeline run), `dq.quarantine` (bad rows, with the rule
  that rejected them) and `dq.check_results` (pass/fail counts per rule per run).
- **Idempotent loading:** each run deletes that source's rows and reloads them inside
  one transaction, so running it twice never creates duplicates, and a failed run
  leaves the old data untouched.
- **Rules per table:** for example telemetry → no nulls, `(machine, hour)` unique,
  machine exists in machines, voltage within a range read from the data profile.
- **`scripts/run_pipeline.py`:** one command loads all sources and prints a DQ report.
- **Database roles** (`autoinsight_etl`, `reader`, `assistant`): *deferred* until
  the module that first uses them (Power BI in Module 4, the assistant in Module 6).
  Each role needs its own password in `.env`. Creating them now would add secrets
  nothing uses yet. For now the pipeline runs as `autoinsight_owner` on your own
  computer.

**Done when** (roadmap): one command loads all sources into `core` with a DQ report,
running it twice gives no duplicates, and the checks have unit tests.
