**[🇬🇧 English](README.md)** | **[🇫🇷 Français](README.fr.md)**

# End-to-End Data Engineering & BI Pipeline — French Riviera Real Estate (DVF)

![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![dbt](https://img.shields.io/badge/dbt-Core-FF694B)
![Airflow](https://img.shields.io/badge/Apache%20Airflow-Orchestration-017CEE?logo=apacheairflow&logoColor=white)
![Docker](https://img.shields.io/badge/Docker-Compose-2496ED?logo=docker&logoColor=white)
![Azure](https://img.shields.io/badge/Microsoft%20Azure-Cloud%20Ready-0078D4)
![PowerBI](https://img.shields.io/badge/Power%20BI-DAX%20%26%20BI-F2C811)

> **End-to-end Data Engineering pipeline** automating the ingestion, data quality validation, dimensional modeling, and statistical analysis of official French real estate transactions (**DVF**) across the **Alpes-Maritimes (06)** and **Var (83)** departments.

---

## Business Ticket & Problem Statement

| Field | Details |
| :--- | :--- |
| **Ticket** | `[DATA-104]` Productionizing French Riviera (`06` & `83`) real estate market analytics |
| **Client / Need** | Real estate investment firm seeking to identify undervalued properties and track price/m² dispersion per municipality without manual Excel processing. |
| **Problem Statement** | Raw public DVF datasets contain over **40% anomalies** (multi-lot transactions without built area, outlier prices, out-of-scope properties) that skew averages. The goal was to build an **idempotent, auditable, and automated** pipeline ready for **Microsoft Azure** migration. |

---

## Technical Challenges & Solutions by Phase

| Project Phase | Constraints & Challenges | Solutions & Tools Deployed |
| :--- | :--- | :--- |
| **1. Ingestion & Data Quality** | Paginated DVF API volume, noisy raw data skewing price/m², and duplicate risks upon re-runs. | Stateful paginated extraction (`extract_state.json`), **3 quality gates** routing **40.57%** of rejected records to a *Dead-Letter Queue* (`quarantine_ventes`), and incremental loading via **SHA-256** hashing (`row_hash`). |
| **2. Modeling & Advanced SQL** | Comparing each transaction against its municipality and department benchmarks without losing unit-level granularity. | **Star Schema** design (`fact_ventes`, `dim_commune`, `dim_type_bien`, `dim_date`) and analytical SQL using **CTEs (`WITH`)** and **window functions** (`RANK() OVER`, `LAG()`, `SUM() OVER`). |
| **3. Industrialization** | Eliminating manual script execution, enforcing task dependencies, and avoiding Python dependency conflicts on Windows. | Containerization with **Docker & Docker Compose**, orchestration via an **Apache Airflow** DAG (`extract -> load -> dbt run -> dbt test`), and automated regression tests with **dbt**. |
| **4. Azure Cloud Architecture** | Designing a target architecture aligned with **Azure (DP-203)** standards while keeping the repository 100% reproducible locally with zero secret leaks. | `cloud_azure/` package: DDL migrated to **Azure SQL Database**, Data Lake ingestion script for **Azure Blob Storage** (`azure-storage-blob`), and a root **`.env.example`** template (copy it to `.env`, which is git-ignored). |
| **5. Data Analysis & Visualization** | Connecting Power BI locally to SQLite and measuring price volatility alongside pipeline reliability. | Connected via the **SQLite3 ODBC** driver, built statistical **DAX** measures (`AVERAGE`, `STDEV.P`, `CALCULATE`, `DIVIDE`), and designed an interactive **Power BI** dashboard. |

---

## Pipeline Architecture

```text
DVF JSON API (06 & 83) ──► Python extraction (.jsonl) ──► Data quality (40.57% quarantined)
                                                                  │
Power BI dashboard ◄── dbt models & tests ◄── SQLite warehouse (star schema)
        ▲                                                           │
        └──────── Apache Airflow & Docker orchestration ────────────┘
                         + Microsoft Azure artifacts (cloud_azure/)
```

---

## Key Results & Visual Deliverables

* **Analyzed volume:** `€122.52M` in validated transactions (**67.5%** apartments / **32.5%** houses).
* **Market KPIs:** Average price of **`€4,910/m²`** (standard deviation of **`€2,640/m²`**), led by Saint-Tropez, Beaulieu-sur-Mer, and Gassin.
* **Data observability:** Continuous data quality rate tracked at **`59.43%`** via the quarantine table.

### 1. Automated orchestration (Apache Airflow + dbt)

![Airflow Pipeline DVF French Riviera](airflow_dag_preview.png)

### 2. Business intelligence dashboard (Power BI & DAX)

![Power BI Dashboard DVF French Riviera](dashboard_preview.png)

A static export of the report is also available as [`dashboard_dvf_cote_azur.pdf`](dashboard_dvf_cote_azur.pdf).

---

## Repository Structure

```text
DVF_Cote_Azur/
├── 1_init_warehouse.py             # SQLite star schema creation & integrity constraints
├── 2_extract_api.py                # Incremental API extraction (departments 06 & 83)
├── 3_transform_load.py             # Cleaning, quarantine routing & idempotent upsert (SHA-256)
├── 4_sql_analytics.py              # Advanced SQL analytics (CTEs & window functions)
├── dags/dvf_pipeline_dag.py        # Apache Airflow orchestration DAG
├── dvf_dbt/                        # Analytical SQL models, schema.yml tests & sources
├── cloud_azure/                    # Azure SQL DDL + Blob Storage upload script
├── Dockerfile & docker-compose.yml # Reproducible containerized Airflow + dbt environment
├── .env.example                    # Local secret placeholders (copy to .env, never commit)
├── dashboard_preview.png           # Power BI dashboard preview
└── dashboard_dvf_cote_azur.pdf     # Static PDF export of the executive report
```

---

## Extraction note (development cap)

`2_extract_api.py` currently runs in a **development pagination cap**: the `__main__` entry point calls the extractor with `page_size=50` and `max_pages=3` per department (the function default is `max_pages=6`). This keeps local and CI-style runs short. For a full historical extract, pass `max_pages=None` (or raise the cap) in `2_extract_api.py`.

Raw files produced by a run (`raw_dvf.jsonl`, `dvf_cote_azur.db`, `extract_state.json`, `manifest.json`) are git-ignored and are regenerated by the pipeline.

---

## Setup & Execution

```bash
# 1. Create a virtual environment and install dependencies
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt

# 2. Optional: Azure / Airflow credentials
cp .env.example .env               # then fill in values locally

# 3. Run the ETL pipeline locally
python 1_init_warehouse.py
python 2_extract_api.py
python 3_transform_load.py
python 4_sql_analytics.py

# 4. Build dbt marts and run the 8 data quality tests
cd dvf_dbt && dbt run --profiles-dir . && dbt test --profiles-dir .

# 5. Start the containerized stack (Airflow UI on http://localhost:8080)
#    Default UI login comes from .env / .env.example (AIRFLOW_ADMIN_USER / AIRFLOW_ADMIN_PASSWORD).
docker compose up -d
```

To upload a generated `raw_dvf.jsonl` file to Azure Blob Storage after filling `.env`:

```bash
python cloud_azure/upload_to_blob.py
```

`dvf_dbt/profiles.yml` uses a **portable relative path** (`../dvf_cote_azur.db`) so the project runs on any machine without hardcoded Windows paths.
