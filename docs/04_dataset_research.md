# 04: Dataset Research

**Status:** AI4I 2020 and Azure PdM (Microsoft's copy) were **approved and downloaded on 2026-12-16**; their records, checksums and profiles are in [data/README.md](../data/README.md). Any other download still needs your approval first.
**Last updated:** 2026-12-16 (AI4I and Azure PdM checked at their sources)

> **Most important finding:** the two best-known predictive maintenance datasets are **synthetic**, created by their authors to imitate real machines. This is normal, because companies rarely publish real failure data. We'll say so openly everywhere.

---

## Recommended datasets

### 1. AI4I 2020 Predictive Maintenance Dataset ✅ *Recommended: core ML dataset*

| Item | Detail |
|---|---|
| **Source** | UCI Machine Learning Repository, dataset #601 ([link](https://archive.ics.uci.edu/dataset/601/ai4i+2020+predictive+maintenance+dataset)) |
| **Author / paper** | S. Matzka, "Explainable Artificial Intelligence for Predictive Maintenance Applications", AI4I conference, 2020 |
| **Licence** | CC BY 4.0, stated on the UCI page: sharing and adaptation for any purpose, with credit. Cite: *AI4I 2020 Predictive Maintenance Dataset* (2020), UCI Machine Learning Repository, https://doi.org/10.24432/C5HS5C |
| **Download** *(verified 2026-12-16)* | https://archive.ics.uci.edu/static/public/601/ai4i+2020+predictive+maintenance+dataset.zip (about 510 KB). Contains one file, `ai4i2020.csv`. UCI states no missing values. |
| **Records** | 10,000 rows (UCI page) |
| **Columns (14)** | `UDI` (row id), `Product ID`, `Type` (L/M/H quality variant), `Air temperature [K]`, `Process temperature [K]`, `Rotational speed [rpm]`, `Torque [Nm]`, `Tool wear [min]`, `Machine failure` (target), and 5 failure-mode flags: `TWF` (tool wear), `HDF` (heat dissipation), `PWF` (power), `OSF` (overstrain), `RNF` (random) |
| **Real or synthetic?** | **Synthetic.** Modelled after a milling machine. Temperatures come from a random-walk process, and torque is drawn from a normal distribution around 40 Nm. |
| **Business relevance** | Machining (for example, powertrain parts). Shows how process conditions relate to failure modes. |
| **Fits our project** | Module 3 (EDA, outliers, statistics) and Module 5 (classification, imbalance, interpretation) |
| **Limitations** | Synthetic, with rules that are partly *deterministic* (some failure modes follow exact thresholds), so models can look unrealistically good. No timestamps, so it isn't a time series. A single machine type. Failures are rare, a few percent of rows (exact rate confirmed when we profile it). |

### 2. Microsoft Azure Predictive Maintenance Dataset ✅ *Recommended: machine fleet backbone*

| Item | Detail |
|---|---|
| **Source** | Released by Microsoft with its *Predictive Maintenance Modelling Guide* (2016). Two copies exist (checked 2026-12-16), see the table below. |
| **Licence** | Microsoft's copy: the repository's `LICENSE` file is **CC BY 4.0**, and no separate data licence was found. Kaggle copy: licence shown as **"Unknown"**. |
| **Records** | 5 related tables: hourly **telemetry**, **errors**, **maintenance**, **failures**, **machines**. We use Microsoft's 1,000-machine copy and load **machines 1–100** (876,100 telemetry rows); counts in [data/README.md](../data/README.md). |
| **Columns** | Telemetry: `datetime`, `machineID`, `volt`, `rotate`, `pressure`, `vibration`. Errors: `datetime`, `machineID`, `errorID`. Maintenance: `datetime`, `machineID`, `comp` (component replaced). Failures: `datetime`, `machineID`, `failure` (component). Machines: `machineID`, `model`, `age`. |
| **Real or synthetic?** | **Synthetic** (simulated by Microsoft). Covers one year of hourly data (2015), with maintenance records also from 2014. |
| **Business relevance** | Exactly the data a maintenance team works with: sensors, error logs, maintenance history and failures across a fleet. |
| **Fits our project** | Gives the fictional plant its **100 machines and timeline**. Feeds Module 1 (multi-table ingestion, foreign keys), Module 2 (joins, window functions for MTBF/MTTR), Module 4 (machine dashboard) and Module 5 (time-based "fail in the next 24 h" model). |
| **Limitations** | Synthetic. Generic machines, not labelled as automotive. Times are rounded to the hour. |

**The two copies (checked 2026-12-16):**

| | Microsoft (official) | Kaggle re-upload |
|---|---|---|
| Location | `github.com/microsoft/SQL-Server-R-Services-Samples`, folder `PredictiveMaintenanceModelingGuide/Data` (repository archived, read-only). Files are stored with Git LFS. | `kaggle.com/datasets/arnabbiswas1/microsoft-azure-predictive-maintenance` (re-uploaded in Oct 2020 "after the original Microsoft blog post became unavailable") |
| Licence | CC BY 4.0 (repository `LICENSE`) | Unknown |
| Machines | **1,000** | **100** |
| Files | `telemetry.csv` 810 MB (8,761,000 rows) · `maint.csv` 1.07 MB (32,592 rows) · `errors.csv` 0.41 MB (11,967 rows) · `failures.csv` 0.22 MB · `machines.csv` 16 KB (1,000 rows) | `PdM_telemetry/errors/maint/failures/machines.csv`, 80.4 MB in total (telemetry reported as 876,100 rows) |
| Download | Direct from GitHub, no login | Needs a Kaggle account |

Row counts for the Microsoft copy come from the outputs of Microsoft's own ingestion notebook (`Azure-Samples/MachineLearningSamples-PredictiveMaintenance`); the failures count wasn't visible there. Sizes come from the Git LFS pointer files. All counts are re-checked when we profile the data.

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
[Microsoft data folder (GitHub)](https://github.com/microsoft/SQL-Server-R-Services-Samples/tree/master/PredictiveMaintenanceModelingGuide/Data) ·
[Kaggle re-upload](https://www.kaggle.com/datasets/arnabbiswas1/microsoft-azure-predictive-maintenance) ·
[Microsoft: Predictive Maintenance Modelling Guide](https://learn.microsoft.com/en-us/archive/blogs/machinelearning/predictive-maintenance-modelling-guide-in-the-cortana-intelligence-gallery) ·
[Survey describing the Azure PdM dataset (arXiv 2110.05015)](https://arxiv.org/pdf/2110.05015) ·
[Bosch Kaggle challenge analysis (arXiv 1701.00705)](https://arxiv.org/abs/1701.00705) ·
[Bosch dataset rare-event study (arXiv 2407.01644)](https://arxiv.org/pdf/2407.01644)
