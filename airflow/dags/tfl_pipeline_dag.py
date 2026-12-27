import logging

import pendulum
from airflow.providers.standard.operators.bash import BashOperator
from airflow.sdk import dag, task

logger = logging.getLogger(__name__)


@dag(
    dag_id="tfl_data_pipeline",
    schedule="@hourly",
    start_date=pendulum.datetime(2026, 11, 14, tz="UTC"),
    catchup=False,
    max_active_runs=1,
)
def tfl_data_pipeline():

    @task
    def ingest_tfl():
        from tfl_pipeline.pipeline import run_ingestion

        run_ingestion()

    @task
    def sync_snowflake():
        from tfl_pipeline.snowflake_loader import sync_to_snowflake

        count = sync_to_snowflake()
        logger.info("Synced %s snapshots to Snowflake", count)

    @task
    def reconcile_raw():
        from tfl_pipeline.reconciliation import reconcile_snapshots

        result = reconcile_snapshots()

        logger.info("Raw reconciliation: %s", result)

        if not result["reconciliation_passed"]:
            raise RuntimeError("Raw snapshot reconciliation failed")

        as_of = pendulum.now("UTC").isoformat()
        logger.info("Rolling window reference timestamp: %s", as_of)

        return as_of

    dbt_build_postgres = BashOperator(
        task_id="dbt_build_postgres",
        bash_command=(
            "dbt build --target dev "
            "--project-dir /opt/airflow/app/dbt "
            "--profiles-dir /opt/airflow/app/dbt"
        ),
        env={"TFL_RELIABILITY_AS_OF": "{{ ti.xcom_pull(task_ids='reconcile_raw') }}"},
        append_env=True,
    )

    dbt_build_snowflake = BashOperator(
        task_id="dbt_build_snowflake",
        bash_command=(
            "dbt build --target snowflake "
            "--project-dir /opt/airflow/app/dbt "
            "--profiles-dir /opt/airflow/app/dbt"
        ),
        env={"TFL_RELIABILITY_AS_OF": "{{ ti.xcom_pull(task_ids='reconcile_raw') }}"},
        append_env=True,
    )

    @task
    def reconcile_analytics():
        from tfl_pipeline.reconciliation import MART_CONFIG, reconcile_mart

        for model_name in MART_CONFIG:
            result = reconcile_mart(model_name)

            logger.info("Analytical reconciliation: %s", result)

            if not result["reconciliation_passed"]:
                raise RuntimeError(f"Analytical reconciliation failed: {model_name}")

    (
        ingest_tfl()
        >> sync_snowflake()
        >> reconcile_raw()
        >> dbt_build_postgres
        >> dbt_build_snowflake
        >> reconcile_analytics()
    )


tfl_data_pipeline()
