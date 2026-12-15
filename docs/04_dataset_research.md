# 04: Dataset Research

**Status:** Draft. **Nothing has been downloaded yet.** Each download needs your approval first.
**Last updated:** 2026-12-14

> **Most important finding:** the two best-known predictive maintenance datasets are **synthetic**, created by their authors to imitate real machines. This is normal, because companies rarely publish real failure data. We'll say so openly everywhere.

---

## Recommended datasets

### 1. AI4I 2020 Predictive Maintenance Dataset ✅ *Recommended: core ML dataset*

| Item | Detail |
|---|---|
| **Source** | UCI Machine Learning Repository, dataset #601 ([link](https://archive.ics.uci.edu/dataset/601/ai4i+2020+predictive+maintenance+dataset)) |
| **Author / paper** | S. Matzka, "Explainable Artificial Intelligence for Predictive Maintenance Applications", AI4I conference, 2020 |
| **Licence** | CC BY 4.0: free to use with attribution |
| **Records** | 10,000 rows |
| **Columns (14)** | `UDI` (row id), `Product ID`, `Type` (L/M/H quality variant), `Air temperature [K]`, `Process temperature [K]`, `Rotational speed [rpm]`, `Torque [Nm]`, `Tool wear [min]`, `Machine failure` (target), and 5 failure-mode flags: `TWF` (tool wear), `HDF` (heat dissipation), `PWF` (power), `OSF` (overstrain), `RNF` (random) |
| **Real or synthetic?** | **Synthetic.** Modelled after a milling machine. Temperatures come from a random-walk process, and torque is drawn from a normal distribution around 40 Nm. |
| **Business relevance** | Machining (for example, powertrain parts). Shows how process conditions relate to failure modes. |
| **Fits our project** | Module 3 (EDA, outliers, statistics) and Module 5 (classification, imbalance, interpretation) |
| **Limitations** | Synthetic, with rules that are partly *deterministic* (some failure modes follow exact thresholds), so models can look unrealistically good. No timestamps, so it isn't a time series. A single machine type. Failures are rare, a few percent of rows (exact rate confirmed when we profile it). |

### 2. Microsoft Azure Predictive Maintenance Dataset ✅ *Recommended: machine fleet backbone*

| Item | Detail |
|---|---|
| **Source** | Released by Microsoft with its Azure ML *Predictive Maintenance Modelling Guide*. Commonly obtained from a Kaggle mirror. |
| **Licence** | ⚠️ **Not yet confirmed.** We must check the licence on the exact download page before using it. |
| **Records** | 5 related tables: hourly **telemetry** (reported as 876,100 rows), **errors**, **maintenance**, **failures**, **machines** (100 machines) |
| **Columns** | Telemetry: `datetime`, `machineID`, `volt`, `rotate`, `pressure`, `vibration`. Errors: `datetime`, `machineID`, `errorID`. Maintenance: `datetime`, `machineID`, `comp` (component replaced). Failures: `datetime`, `machineID`, `failure` (component). Machines: `machineID`, `model`, `age`. |
| **Real or synthetic?** | **Synthetic** (simulated by Microsoft). Covers one year of hourly data (2015), with maintenance records also from 2014. |
| **Business relevance** | Exactly the data a maintenance team works with: sensors, error logs, maintenance history and failures across a fleet. |
| **Fits our project** | Gives the fictional plant its **100 machines and timeline**. Feeds Module 1 (multi-table ingestion, foreign keys), Module 2 (joins, window functions for MTBF/MTTR), Module 4 (machine dashboard) and Module 5 (time-based "fail in the next 24 h" model). |
| **Limitations** | Synthetic. Generic machines, not labelled as automotive. Times are rounded to the hour. The licence must be checked. |

### 3. Project simulator (our own) ✅ *Recommended: fills the gaps*

| Item | Detail |
|---|---|
| **Source** | Python code we write in `src/autoinsight/simulation/`, using a fixed random seed |
| **Generates** | Production plans and output per line and shift · quality inspections and defects · materials, inventory, suppliers, purchase orders and deliveries |
| **Linked to real events** | Downtime from Azure PdM failures and maintenance reduces simulated output on the affected line, so the whole dataset tells one story |
| **Realism we'll add on purpose** | Shift effects, weekly seasonality, supplier reliability differences, missing values, duplicates, outliers and data-entry errors, so cleaning and validation have something to do |
| **Labelled as** | `project_simulated` in every table |
| **Limitations** | Patterns exist because *we* put them there. Insights show method, not real-world truth. All assumptions are documented. |

---

## Optional / stretch

### 4. Bosch Production Line Performance ⚠️ *Optional case study only*

| Item | Detail |
|---|---|
| **Source** | Kaggle competition, 2016 |
| **Real or synthetic?** | **Real** production data from Bosch (an automotive supplier), but **anonymised** |
| **Records** | About 1.18 million parts in the training set. About 4,264 features (numeric, categorical and timestamp), across 4 production lines and about 51–52 stations. |
| **Target** | Part fails its quality check. Only about 0.58% of parts fail. |
| **Why not core** | Features have no business names (for example `L0_S0_F0`), the files total several GB, they're extremely sparse, and use is governed by Kaggle competition rules |
| **Possible use** | A Module 3 or Module 5 side exercise on a *real*, extremely imbalanced, high-dimensional quality dataset, loaded as a sample only |

---

## Considered and not selected

| Dataset | Reason not used |
|---|---|
| NASA C-MAPSS turbofan degradation | Aerospace engines, and a remaining-useful-life problem rather than an automotive plant |
| UCI SECOM | Semiconductor manufacturing, not automotive, with anonymised features |
| UCI Steel Plates Faults | Steel surface defects. Possible extra quality exercise, but not automotive. |
| General retail supply-chain datasets (Kaggle) | Retail logistics, which doesn't fit plant material flows; simulating gives us a better fit |

---

## Mapping: data to modules

| Module | AI4I 2020 | Azure PdM | Simulator | Bosch (optional) |
|---|:-:|:-:|:-:|:-:|
| 1 Data engineering | ✅ | ✅ | ✅ | |
| 2 SQL analytics | | ✅ | ✅ | |
| 3 Python analytics | ✅ | ✅ | ✅ | ◻ |
| 4 Power BI | | ✅ | ✅ | |
| 5 Predictive maintenance | ✅ | ✅ | | ◻ |
| 6 AI assistant | via predictions | ✅ | ✅ | |

## Before each download, we confirm
1. Exact URL and file names
2. File size
3. Licence text
4. Row and column counts match this document (or we update it)

Each dataset is then recorded in `data/README.md`.

---

**Sources consulted:**
[UCI: AI4I 2020](https://archive.ics.uci.edu/dataset/601/ai4i+2020+predictive+maintenance+dataset) ·
[Microsoft: Predictive Maintenance Modelling Guide](https://learn.microsoft.com/en-us/archive/blogs/machinelearning/predictive-maintenance-modelling-guide-in-the-cortana-intelligence-gallery) ·
[Survey describing the Azure PdM dataset (arXiv 2110.05015)](https://arxiv.org/pdf/2110.05015) ·
[Bosch Kaggle challenge analysis (arXiv 1701.00705)](https://arxiv.org/abs/1701.00705) ·
[Bosch dataset rare-event study (arXiv 2407.01644)](https://arxiv.org/pdf/2407.01644)
