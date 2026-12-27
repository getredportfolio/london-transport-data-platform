from psycopg import sql

from tfl_pipeline.database import get_connection
from tfl_pipeline.snowflake_database import get_snowflake_connection

MART_CONFIG = {
    "mart_line_reliability": ("line_id",),
    "mart_line_reliability_by_hour": ("line_id", "hour_of_the_day"),
    "mart_line_reliability_by_day": ("line_id", "day_of_week"),
    "mart_line_reliability_windows": ("line_id",),
}


def fetch_postgres_snapshot_ids():
    with get_connection() as connection, connection.cursor() as cursor:
        sql = """
            SELECT snapshot_id
            FROM tube_status_snapshots
        """

        cursor.execute(sql)
        return cursor.fetchall()


def fetch_snowflake_snapshot_ids():
    with get_snowflake_connection() as connection, connection.cursor() as cursor:
        sql = """
                    SELECT snapshot_id
                    FROM TFL_DB.RAW.TUBE_STATUS_SNAPSHOTS
                """

        cursor.execute(sql)
        return cursor.fetchall()


def reconcile_snapshots():
    postgres_records = fetch_postgres_snapshot_ids()
    snowflake_records = fetch_snowflake_snapshot_ids()

    postgres_ids = {row[0] for row in postgres_records}
    snowflake_ids = {row[0] for row in snowflake_records}

    missing_from_snowflake = postgres_ids - snowflake_ids
    unexpected_in_snowflake = snowflake_ids - postgres_ids

    ids_match = postgres_ids == snowflake_ids

    postgres_count = len(postgres_records)
    snowflake_count = len(snowflake_records)

    postgres_duplicates = postgres_count - len(postgres_ids)
    snowflake_duplicates = snowflake_count - len(snowflake_ids)

    counts_match = postgres_count == snowflake_count

    reconciliation_passed = (
        counts_match
        and ids_match
        and postgres_duplicates == 0
        and snowflake_duplicates == 0
    )

    return {
        "missing_from_snowflake": missing_from_snowflake,
        "unexpected_in_snowflake": unexpected_in_snowflake,
        "ids_match": ids_match,
        "postgres_count": postgres_count,
        "snowflake_count": snowflake_count,
        "postgres_duplicates": postgres_duplicates,
        "snowflake_duplicates": snowflake_duplicates,
        "counts_match": counts_match,
        "reconciliation_passed": reconciliation_passed,
    }


def fetch_postgres_mart(model_name):
    if model_name not in MART_CONFIG:
        raise ValueError(f"Unsupported model: {model_name}")

    order_by = MART_CONFIG[model_name]
    with get_connection() as connection, connection.cursor() as cursor:
        query = sql.SQL("SELECT * FROM {} ORDER BY {}").format(
            sql.Identifier("analytics", model_name),
            sql.SQL(", ").join(sql.Identifier(column) for column in order_by),
        )

        cursor.execute(query)
        return cursor.fetchall()


def fetch_snowflake_mart(model_name):
    if model_name not in MART_CONFIG:
        raise ValueError(f"Unsupported model: {model_name}")

    order_columns = ", ".join(MART_CONFIG[model_name])
    with get_snowflake_connection() as connection, connection.cursor() as cursor:
        query = f"""
            SELECT *
            FROM TFL_DB.ANALYTICS.{model_name}
            ORDER BY {order_columns}
        """

        cursor.execute(query)
        return cursor.fetchall()


def reconcile_mart(model_name):
    postgres_reliability = fetch_postgres_mart(model_name)
    snowflake_reliability = fetch_snowflake_mart(model_name)

    postgres_count = len(postgres_reliability)
    snowflake_count = len(snowflake_reliability)

    counts_match = postgres_count == snowflake_count
    values_match = postgres_reliability == snowflake_reliability

    reconciliation_passed = counts_match and values_match

    return {
        "model_name": model_name,
        "postgres_count": postgres_count,
        "snowflake_count": snowflake_count,
        "counts_match": counts_match,
        "values_match": values_match,
        "reconciliation_passed": reconciliation_passed,
    }
