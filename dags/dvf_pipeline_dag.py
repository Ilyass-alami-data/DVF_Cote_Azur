from datetime import datetime, timedelta
from airflow import DAG
from airflow.operators.bash import BashOperator

# Règles de résilience appliquées à toutes les tâches
default_args = {
    "owner": "data_engineer",
    "depends_on_past": False,
    # 1. Nombre de nouvelles tentatives automatiques si une étape échoue (mets 2)
    "retries": 2,
    "retry_delay": timedelta(minutes=2),
}

with DAG(
    dag_id="dvf_cote_azur_etl_dbt",
    default_args=default_args,
    description="Pipeline End-to-End : API DVF -> SQLite Star Schema -> dbt Marts & Tests",
    # 2. Planification Cron : tous les lundis à 06h00 (mets "0 6 * * 1")
    schedule="0 6 * * 1",  # À COMPLÉTER
    start_date=datetime(2026, 1, 1),
    catchup=False,
    tags=["dvf", "etl", "dbt", "sqlite"],
) as dag:

    # Tâche 1 : Extraction depuis l'API data.gouv.fr (Bronze)
    t1_extract = BashOperator(
        task_id="extract_dvf_api",
        bash_command="cd /opt/airflow/project && python 2_extract_api.py",
    )

    # Tâche 2 : Nettoyage, Quarantaine et Chargement Star Schema (Silver -> Gold)
    t2_transform_load = BashOperator(
        task_id="transform_load_warehouse",
        bash_command="cd /opt/airflow/project && python 3_transform_load.py",
    )

    # Tâche 3 : Création des Data Marts analytiques avec dbt
    t3_dbt_run = BashOperator(
        task_id="dbt_run_marts",
        bash_command="cd /opt/airflow/project/dvf_dbt && dbt run --profiles-dir .",
    )

    # Tâche 4 : Exécution des 8 tests automatisés de qualité des données
    t4_dbt_test = BashOperator(
        task_id="dbt_test_quality",
        bash_command="cd /opt/airflow/project/dvf_dbt && dbt test --profiles-dir .",
    )

    t1_extract >> t2_transform_load >> t3_dbt_run >> t4_dbt_test 