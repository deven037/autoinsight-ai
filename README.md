# AutoInsight AI

**An intelligent analytics platform for automotive manufacturing.**

AutoInsight AI turns manufacturing data into trusted KPIs, interactive dashboards, machine-failure predictions and plain-English insights for plant management.

> 🚧 **Status: Phase 0, planning.** Nothing is implemented yet. See the roadmap below.

## What it covers

| Area | Examples |
|---|---|
| Production performance | OEE (Availability × Performance × Quality), throughput, schedule attainment |
| Machines | Downtime, MTBF, MTTR, utilisation |
| Quality | First Pass Yield, PPM defective, defect Pareto |
| Supply chain | Inventory cover, stock-out risk, supplier OTIF |
| Predictive maintenance | Failure risk per machine (Random Forest, XGBoost) with explanations |
| AI assistant | Plain-English questions answered from data through secure, read-only tools (Claude API) |

## Tech stack

Python · PostgreSQL · pandas · NumPy · Matplotlib · Seaborn · scikit-learn · XGBoost · Power BI · Streamlit · Claude API · Git/GitHub

## Data transparency

This project uses a **mix of public synthetic datasets and project-simulated data**. Every table is labelled with its source. Model results are demonstrations of method, not claims about real-world plants. See [docs/04_dataset_research.md](docs/04_dataset_research.md).

## Documentation

| Document | Contents |
|---|---|
| [01 Requirements analysis](docs/01_requirements_analysis.md) | Stakeholders, requirements, KPI catalogue |
| [02 Technical architecture](docs/02_technical_architecture.md) | Layers, database design, ML and AI assistant design |
| [03 Folder structure](docs/03_folder_structure.md) | Repository layout and naming conventions |
| [04 Dataset research](docs/04_dataset_research.md) | Sources, licences, limitations |
| [05 Roadmap](docs/05_roadmap.md) | Modules, topics, milestones |
| [06 Installation](docs/06_installation_requirements.md) | Software setup |
| [Decision records](docs/decisions/) | Why key technical choices were made |
| [Learning log](docs/learning/progress.md) | Learning progress alongside the build |

## Roadmap

- [ ] Phase 0: Planning and setup
- [ ] Module 1: Business understanding and data engineering
- [ ] Module 2: Advanced SQL analytics
- [ ] Module 3: Python data analytics
- [ ] Module 4: Business intelligence (Power BI)
- [ ] Module 5: Predictive maintenance
- [ ] Module 6: AI analytics assistant
- [ ] Module 7: Application and deployment
