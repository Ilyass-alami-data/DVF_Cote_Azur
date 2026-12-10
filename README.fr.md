**[🇬🇧 English](README.md)** | **[🇫🇷 Français](README.fr.md)**

# Pipeline Data Engineering & BI — Immobilier Côte d'Azur (DVF)

![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![dbt](https://img.shields.io/badge/dbt-Core-FF694B)
![Airflow](https://img.shields.io/badge/Apache%20Airflow-Orchestration-017CEE?logo=apacheairflow&logoColor=white)
![Docker](https://img.shields.io/badge/Docker-Compose-2496ED?logo=docker&logoColor=white)
![Azure](https://img.shields.io/badge/Microsoft%20Azure-Cloud%20Ready-0078D4)
![PowerBI](https://img.shields.io/badge/Power%20BI-DAX%20%26%20BI-F2C811)

> **Pipeline Data Engineering de bout en bout** automatisant la collecte, la fiabilisation, la modélisation décisionnelle et l'analyse statistique des transactions immobilières officielles (**DVF**) sur les départements des **Alpes-Maritimes (06)** et du **Var (83)**.

---

## Contexte du Projet & Problématique

| Champ | Détail |
| :--- | :--- |
| **Projet** | `[DATA-104]` Industrialisation du suivi du marché immobilier Côte d'Azur (`06` & `83`) |
| **Cas d'usage** | Cabinet d'investissement immobilier souhaitant détecter les biens sous-évalués et suivre la dispersion des prix/m² par commune sans retraitement manuel sous Excel. |
| **Problématique** | Les données publiques DVF brutes comportent plus de **40 % d'anomalies** (mutations multi-lots sans surface bâtie, prix aberrants, locaux hors périmètre) qui faussent les moyennes. Il fallait bâtir un pipeline **idempotent, auditable et automatisé**, prêt pour une migration **Microsoft Azure**. |

---

## Défis Techniques & Solutions par Phase

| Phase du Projet | Contraintes & Difficultés rencontrées | Solutions & Outils déployés |
| :--- | :--- | :--- |
| **1. Ingestion & Data Quality** | Volumétrie paginée de l'API DVF, données brutes bruitées faussant le prix/m² et risque de doublons lors des relances. | Extraction paginée avec reprise sur état (`extract_state.json`), **3 barrières de qualité** routant **40,57 %** des rejets vers une *Dead-Letter Queue* (`quarantine_ventes`), et chargement incrémental via empreinte **SHA-256** (`row_hash`). |
| **2. Modélisation & SQL Avancé** | Comparer chaque transaction à la référence de sa commune et de son département sans perdre le niveau de détail unitaire. | Conception d'un **Star Schema** (`fact_ventes`, `dim_commune`, `dim_type_bien`, `dim_date`) et requêtes SQL avec **CTE (`WITH`)** et **Window Functions** (`RANK() OVER`, `LAG()`, `SUM() OVER`). |
| **3. Industrialisation** | Éliminer l'exécution manuelle des scripts, garantir l'ordre des tâches et éviter les conflits de dépendances Python sous Windows. | Conteneurisation via **Docker & Docker Compose**, orchestration par DAG **Apache Airflow** (`extract -> load -> dbt run -> dbt test`) et tests de non-régression automatisés sous **dbt**. |
| **4. Architecture Cloud Azure** | Concevoir une cible conforme aux standards **Azure (DP-203)** tout en gardant un dépôt 100 % reproductible localement et sans fuite de secrets. | Package **`cloud_azure/`** : schémas DDL migrés vers **Azure SQL Database**, script d'ingestion Data Lake **Azure Blob Storage** (`azure-storage-blob`) et modèle **`.env.example`** à la racine (à copier vers `.env`, qui est ignoré par Git). |
| **5. Data Analyse & Dataviz** | Connecter Power BI à SQLite en local et mesurer la volatilité des prix ainsi que la fiabilité du pipeline. | Liaison via pilote **SQLite3 ODBC**, mesures **DAX** statistiques (`AVERAGE`, `STDEV.P`, `CALCULATE`, `DIVIDE`) et tableau de bord interactif **Power BI**. |

---

## Architecture du Pipeline

```text
API JSON DVF (06 & 83) ──► Extraction Python (.jsonl) ──► Qualité des données (quarantaine 40,57 %)
                                                                  │
Tableau de bord Power BI ◄── Modèles & tests dbt ◄── Entrepôt SQLite (star schema)
        ▲                                                           │
        └──────── Orchestration Apache Airflow & Docker ────────────┘
                         + Artefacts Microsoft Azure (cloud_azure/)
```

---

## Résultats Clés & Livrables Visuels

* **Volume analysé :** `122,52 M€` de transactions validées (**67,5 %** en appartements / **32,5 %** en maisons).
* **Indicateurs marché :** Prix moyen de **`4 910 €/m²`** (écart-type de **`2 640 €/m²`**), dominé par Saint-Tropez, Beaulieu-sur-Mer et Gassin.
* **Observabilité Data :** Taux de qualité mesuré en continu à **`59,43 %`** grâce au suivi de la table de quarantaine.

### 1. Orchestration automatisée (Apache Airflow + dbt)

![Pipeline Airflow DVF Côte d'Azur](airflow_dag_preview.png)

### 2. Tableau de bord décisionnel (Power BI & DAX)

![Dashboard DVF Côte d'Azur](dashboard_preview.png)

Un export statique du rapport est aussi disponible : [`dashboard_dvf_cote_azur.pdf`](dashboard_dvf_cote_azur.pdf).

---

## Structure du Dépôt

```text
DVF_Cote_Azur/
├── 1_init_warehouse.py             # Création du star schema SQLite et contraintes d'intégrité
├── 2_extract_api.py                # Extraction API incrémentale (départements 06 et 83)
├── 3_transform_load.py             # Nettoyage, quarantaine et upsert idempotent (SHA-256)
├── 4_sql_analytics.py              # Analyses SQL avancées (CTE & window functions)
├── dags/dvf_pipeline_dag.py        # DAG d'orchestration Apache Airflow
├── dvf_dbt/                        # Modèles SQL, tests schema.yml et sources
├── cloud_azure/                    # DDL Azure SQL + script d'upload Blob Storage
├── Dockerfile & docker-compose.yml # Environnement Airflow + dbt conteneurisé
├── .env.example                    # Placeholders de secrets locaux (copier vers .env)
├── dashboard_preview.png           # Aperçu du dashboard Power BI
└── dashboard_dvf_cote_azur.pdf     # Export PDF statique du rapport
```

---

## Note d'extraction (plafond de développement)

`2_extract_api.py` s'exécute actuellement avec un **plafond de pagination de développement** : le point d'entrée `__main__` appelle l'extracteur avec `page_size=50` et `max_pages=3` par département (la valeur par défaut de la fonction est `max_pages=6`). Cela garde les exécutions locales courtes. Pour une extraction historique complète, passer `max_pages=None` (ou augmenter le plafond) dans `2_extract_api.py`.

Les fichiers bruts produits par une exécution (`raw_dvf.jsonl`, `dvf_cote_azur.db`, `extract_state.json`, `manifest.json`) sont ignorés par Git et régénérés par le pipeline.

---

## Installation & Exécution

```bash
# 1. Créer un environnement virtuel et installer les dépendances
python -m venv .venv
source .venv/bin/activate          # Windows : .venv\Scripts\activate
pip install -r requirements.txt

# 2. Optionnel : identifiants Azure / Airflow
cp .env.example .env               # puis renseigner les valeurs en local

# 3. Exécuter le pipeline ETL en local
python 1_init_warehouse.py
python 2_extract_api.py
python 3_transform_load.py
python 4_sql_analytics.py

# 4. Construire les marts dbt et lancer les 8 tests de qualité
cd dvf_dbt && dbt run --profiles-dir . && dbt test --profiles-dir .

# 5. Démarrer la stack conteneurisée (UI Airflow sur http://localhost:8080)
#    Le login par défaut vient de .env / .env.example (AIRFLOW_ADMIN_USER / AIRFLOW_ADMIN_PASSWORD).
docker compose up -d
```

Pour envoyer un fichier `raw_dvf.jsonl` généré vers Azure Blob Storage après avoir renseigné `.env` :

```bash
python cloud_azure/upload_to_blob.py
```

`dvf_dbt/profiles.yml` utilise un **chemin relatif portable** (`../dvf_cote_azur.db`), sans chemin Windows codé en dur.
