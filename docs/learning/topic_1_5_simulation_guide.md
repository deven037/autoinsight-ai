# Topic 1.5: Simulation building blocks (how-to guide)

**Your exercise:** write the six functions in `src/autoinsight/simulation/building_blocks.py`.
**Specification:** `tests/unit/test_building_blocks.py` (32 tests). Run them with:

```powershell
.\.venv\Scripts\python.exe -m pytest tests/unit/test_building_blocks.py -q
```

Learn with ChatGPT first: *random seeds and reproducibility*, and three distributions:
**Poisson** (counts of rare events), **Binomial** (how many of n items pass/fail),
**Normal** (measurement noise). Ask for one real-world example of each from a factory.

---

## 1. Where this fits

The public datasets give us machines, sensors and failures, but no production output,
quality or deliveries, so most KPIs can't be calculated yet. The simulator creates that
data (labelled `project_simulated`, ADR-001). It is made of small random pieces:

| Building block | Distribution | Used for |
|---|---|---|
| `poisson_counts` | Poisson | minor stops per shift, defects found in an audit |
| `good_parts` | Binomial | good parts out of parts made → FPY, defect rate, PPM |
| `delivery_delays` | Bernoulli + Poisson | supplier deliveries → OTIF |
| `add_relative_noise` | Normal | realistic wobble on cycle times and quantities |
| `inject_missing` | (random choice) | dirty data for the 1.4 checks to find |
| `inject_duplicates` | (random choice) | dirty data for the 1.4 checks to find |

---

## 2. The method (use it for every function)

1. **Validate the input first** and raise `ValueError` with a clear message.
   *(Your recurring weak spot: about a third of the tests check this.)*
2. **Draw from `rng`**, the `numpy.random.Generator` you are given. Never
   `np.random.poisson(...)` (the old global generator) or `import random`.
3. **Draw everything in one call** with a `size`, not a loop.
4. **Return a new object**; don't change the input (`df.copy()`, or numpy
   operations that create new arrays).

Why pass `rng` around instead of a seed? The simulator creates one generator from one
seed (`np.random.default_rng(2015)`) and hands it to every function in turn. Each call
moves the generator forward, so different functions get different numbers, but the
whole run is still exactly repeatable from that one seed.

---

## 3. Worked example: `poisson_counts`

```python
def poisson_counts(rng: np.random.Generator, mean: float, size: int) -> np.ndarray:
    if mean < 0:                                                   # step 1
        raise ValueError(f"mean must be 0 or more, got {mean}")
    if size < 0:
        raise ValueError(f"size must be 0 or more, got {size}")
    return rng.poisson(mean, size)                                 # steps 2, 3, 4
```

- `rng.poisson(mean, size)` returns `size` whole numbers; their average is close to `mean`.
- One call makes all the numbers: no loop.
- The same seed gives the same array: `poisson_counts(np.random.default_rng(7), 3, 5)`
  is identical every time you run it.

Several functions need "must be between 0 and 1" or "must be 0 or more". Put that in
a small helper (like `checked_rate` and `_require_column` before) instead of
repeating it.

---

## 4. Syntax patterns (on a neutral example: a coffee shop)

```python
rng = np.random.default_rng(123)

rng.poisson(4.0, size=7)                   # customers arriving per minute, 7 minutes
rng.binomial(n=[30, 50], p=0.1)            # of 30 and 50 cups, how many are spilled
rng.normal(loc=1.0, scale=0.02, size=3)    # random factors around 1 (mean 1, sd 0.02)
rng.random(5)                              # 5 numbers between 0 and 1
rng.random(5) < 0.25                       # True with probability 0.25 each
rng.choice(10, size=3, replace=False)      # 3 different positions out of 0-9
rng.integers(0, 10, size=4)                # 4 positions 0-9, repeats allowed

np.where(mask, a, b)                       # a where mask is True, else b
np.clip(values, 0, None)                   # raise everything below 0 up to 0
np.asarray(x)                              # accept lists and arrays alike
np.full(5, 100.0)                          # [100.0, 100.0, 100.0, 100.0, 100.0]

menu = pd.DataFrame({"drink": ["tea", "latte", "mocha"], "price": [2.0, 3.5, 4.0]})
copy = menu.copy()                         # change the copy, not the original
copy.loc[copy.index[[0, 2]], "price"] = np.nan   # set rows 0 and 2 to missing
pd.concat([menu, menu.iloc[[1, 1]]], ignore_index=True)  # append row 1 twice, new index
```

Pitfalls:
- **Late deliveries must be at least 1 day late but average `mean_days_late`.**
  `1 + rng.poisson(mean_days_late - 1)` does both: the smallest value is 1, and the
  average is 1 + (mean_days_late − 1).
- **Decide on-time vs late separately** from how late: draw `rng.random(size) < on_time_rate`
  first, then use `np.where`.
- `rng.binomial(total, defect_rate)` gives **defective** parts; you need the **good** ones.
- `rng.choice(n, size=k, replace=False)` picks *positions*; with a DataFrame use
  `df.index[positions]` to turn them into index labels.
- `round(rate * len(df))` is the exact number of values to remove; don't draw a
  random count.

---

## 5. What Claude builds after your functions pass

> **Built 2026-12-21.** Final design, assumptions and verification: `docs/design/simulator_design.md`.

Recorded now so the decisions are visible before any code is written. Details will be
fixed in `docs/design/simulator_design.md`.

- **The plant:** the 100 Azure machines grouped into production lines, running 3 shifts
  a day over the telemetry year (2015), so simulated output lines up with the real
  machine data.
- **Production per line per shift:** planned time, downtime, ideal cycle time, parts
  made and good parts: everything `calculate_oee` needs. Downtime comes from the real
  Azure failures and maintenance on that line's machines, plus simulated minor stops,
  so a failure in the machine data shows up as lost output.
- **Quality:** defects, scrap and rework per shift (feeds FPY, PPM, scrap and rework rate).
- **Supply chain:** materials, suppliers with different reliability, purchase orders,
  deliveries and inventory (feeds OTIF, supplier PPM, inventory turnover).
- **Dirty data on purpose** (requirement R3): missing values, duplicates and outliers
  at documented rates. The simulator writes CSV files to `data/simulated/`, and the
  1.4 pipeline loads them like any other source. The data quality report should then
  find exactly what was injected, which tests both the simulator and the checks.
- **One seed, recorded:** the same seed always gives the same files.
- **New tables** in a new migration (006): lines, shifts, materials, suppliers, and the
  production, quality and delivery facts.
