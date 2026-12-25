from tfl_pipeline.database import get_connection
from tfl_pipeline.snowflake_database import get_snowflake_connection


def fetch_tube_lines():
    with get_connection() as connection, connection.cursor() as cursor:
        sql = """
            SELECT line_id, line_name, ingested_at
            FROM tube_lines
        """

        cursor.execute(sql)
        return cursor.fetchall()


def fetch_tube_status_snapshots(watermark=0):
    with get_connection() as connection, connection.cursor() as cursor:
        sql = """
            SELECT
                snapshot_id,
                line_id,
                observed_at,
                status_severity,
                status_description
            FROM tube_status_snapshots
            WHERE snapshot_id > %s
            ORDER BY snapshot_id ASC
        """

        cursor.execute(sql, (watermark,))
        return cursor.fetchall()


def load_tube_lines(tube_lines):
    with get_snowflake_connection() as connection, connection.cursor() as cursor:
        sql = """
            MERGE INTO TFL_DB.RAW.TUBE_LINES AS target
            USING (
                SELECT
                    %s AS line_id,
                    %s AS line_name,
                    %s::TIMESTAMP_TZ AS ingested_at
            ) AS source
            ON target.line_id = source.line_id

            WHEN MATCHED THEN
                UPDATE SET
                    target.line_name = source.line_name,
                    target.ingested_at = source.ingested_at

            WHEN NOT MATCHED THEN
                INSERT (line_id, line_name, ingested_at)
                VALUES (
                    source.line_id,
                    source.line_name,
                    source.ingested_at
                )
        """

        for line_id, line_name, ingested_at in tube_lines:
            cursor.execute(
                sql,
                (line_id, line_name, ingested_at.isoformat()),
            )


def load_tube_status_snapshots(snapshots, batch_size=500):
    with get_snowflake_connection() as connection, connection.cursor() as cursor:
        for start in range(0, len(snapshots), batch_size):
            batch = snapshots[start : start + batch_size]

            placeholders = ", ".join(["(%s, %s, %s, %s, %s)"] * len(batch))

            sql = f"""
                MERGE INTO TFL_DB.RAW.TUBE_STATUS_SNAPSHOTS AS target

                USING (
                    SELECT
                        column1::NUMBER(19, 0) AS snapshot_id,
                        column2 AS line_id,
                        column3::TIMESTAMP_TZ AS observed_at,
                        column4::INTEGER AS status_severity,
                        column5 AS status_description
                    FROM VALUES {placeholders}
                ) AS source

                ON target.snapshot_id = source.snapshot_id

                WHEN NOT MATCHED THEN
                    INSERT (
                        snapshot_id,
                        line_id,
                        observed_at,
                        status_severity,
                        status_description
                    )
                    VALUES (
                        source.snapshot_id,
                        source.line_id,
                        source.observed_at,
                        source.status_severity,
                        source.status_description
                    )
            """

            params = []

            for snapshot_id, line_id, observed_at, severity, description in batch:
                params.extend(
                    (
                        snapshot_id,
                        line_id,
                        observed_at.isoformat(),
                        severity,
                        description,
                    )
                )

            cursor.execute(sql, tuple(params))


def get_snapshot_watermark():
    with get_snowflake_connection() as connection, connection.cursor() as cursor:
        sql = """
            SELECT COALESCE(MAX(snapshot_id), 0)
            FROM TFL_DB.RAW.TUBE_STATUS_SNAPSHOTS
        """

        cursor.execute(sql)
        return cursor.fetchone()[0]


def sync_to_snowflake():
    tube_lines = fetch_tube_lines()
    load_tube_lines(tube_lines)

    watermark = get_snapshot_watermark()
    snapshots = fetch_tube_status_snapshots(watermark)

    if snapshots:
        load_tube_status_snapshots(snapshots)

    return len(snapshots)
