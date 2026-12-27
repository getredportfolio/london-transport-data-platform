from datetime import UTC, datetime
from unittest.mock import patch

import pytest

from tfl_pipeline.snowflake_loader import (
    get_snapshot_watermark,
    sync_to_snowflake,
)


@patch("tfl_pipeline.snowflake_loader.load_tube_status_snapshots")
@patch("tfl_pipeline.snowflake_loader.fetch_tube_status_snapshots")
@patch("tfl_pipeline.snowflake_loader.get_snapshot_watermark")
@patch("tfl_pipeline.snowflake_loader.load_tube_lines")
@patch("tfl_pipeline.snowflake_loader.fetch_tube_lines")
def test_sync_to_snowflake_loads_new_snapshot(
    mock_fetch_tube_lines,
    mock_load_tube_lines,
    mock_get_snapshot_watermark,
    mock_fetch_tube_status_snapshots,
    mock_load_tube_status_snapshots,
):

    observed_at = datetime(2026, 12, 27, 14, 0, tzinfo=UTC)

    lines = [("central", "Central", observed_at), ("victoria", "Victoria", observed_at)]

    snapshots = [
        (101, "central", observed_at, 8, "Minor Delays"),
        (102, "victoria", observed_at, 10, "Good Service"),
    ]

    mock_fetch_tube_lines.return_value = lines
    mock_get_snapshot_watermark.return_value = 100
    mock_fetch_tube_status_snapshots.return_value = snapshots

    result = sync_to_snowflake()

    mock_fetch_tube_lines.assert_called_once_with()
    mock_load_tube_lines.assert_called_once_with(lines)
    mock_get_snapshot_watermark.assert_called_once_with()
    mock_fetch_tube_status_snapshots.assert_called_once_with(100)
    mock_load_tube_status_snapshots.assert_called_once_with(snapshots)

    assert result == 2


@patch("tfl_pipeline.snowflake_loader.load_tube_status_snapshots")
@patch("tfl_pipeline.snowflake_loader.fetch_tube_status_snapshots")
@patch("tfl_pipeline.snowflake_loader.get_snapshot_watermark")
@patch("tfl_pipeline.snowflake_loader.load_tube_lines")
@patch("tfl_pipeline.snowflake_loader.fetch_tube_lines")
def test_sync_to_snowflake_no_new_snapshots(
    mock_fetch_tube_lines,
    mock_load_tube_lines,
    mock_get_snapshot_watermark,
    mock_fetch_tube_status_snapshots,
    mock_load_tube_status_snapshots,
):

    observed_at = datetime(2026, 12, 27, 14, 0, tzinfo=UTC)

    lines = [("central", "Central", observed_at), ("victoria", "Victoria", observed_at)]

    mock_fetch_tube_lines.return_value = lines
    mock_get_snapshot_watermark.return_value = 102
    mock_fetch_tube_status_snapshots.return_value = []

    result = sync_to_snowflake()

    mock_fetch_tube_lines.assert_called_once_with()
    mock_load_tube_lines.assert_called_once_with(lines)
    mock_get_snapshot_watermark.assert_called_once_with()
    mock_fetch_tube_status_snapshots.assert_called_once_with(102)
    mock_load_tube_status_snapshots.assert_not_called()

    assert result == 0


@patch("tfl_pipeline.snowflake_loader.load_tube_status_snapshots")
@patch("tfl_pipeline.snowflake_loader.fetch_tube_status_snapshots")
@patch("tfl_pipeline.snowflake_loader.get_snapshot_watermark")
@patch("tfl_pipeline.snowflake_loader.load_tube_lines")
@patch("tfl_pipeline.snowflake_loader.fetch_tube_lines")
def test_sync_to_snowflake_propagates_load_failure(
    mock_fetch_tube_lines,
    mock_load_tube_lines,
    mock_get_snapshot_watermark,
    mock_fetch_tube_status_snapshots,
    mock_load_tube_status_snapshots,
):

    observed_at = datetime(2026, 12, 27, 14, 0, tzinfo=UTC)

    lines = [("central", "Central", observed_at), ("victoria", "Victoria", observed_at)]

    snapshots = [
        (101, "central", observed_at, 8, "Minor Delays"),
        (102, "victoria", observed_at, 10, "Good Service"),
    ]

    mock_fetch_tube_lines.return_value = lines
    mock_get_snapshot_watermark.return_value = 100
    mock_fetch_tube_status_snapshots.return_value = snapshots

    mock_load_tube_status_snapshots.side_effect = RuntimeError("Snowflake load failed")

    with pytest.raises(RuntimeError, match="Snowflake load failed"):
        sync_to_snowflake()

    mock_fetch_tube_lines.assert_called_once_with()
    mock_load_tube_lines.assert_called_once_with(lines)
    mock_get_snapshot_watermark.assert_called_once_with()
    mock_fetch_tube_status_snapshots.assert_called_once_with(100)
    mock_load_tube_status_snapshots.assert_called_once_with(snapshots)


@patch("tfl_pipeline.snowflake_loader.get_snowflake_connection")
def test_get_snapshot_watermark(mock_get_connection):

    mock_connection = mock_get_connection.return_value.__enter__.return_value
    mock_cursor = mock_connection.cursor.return_value.__enter__.return_value

    mock_cursor.fetchone.return_value = (1068,)

    result = get_snapshot_watermark()

    mock_get_connection.assert_called_once_with()
    mock_cursor.execute.assert_called_once()
    mock_cursor.fetchone.assert_called_once_with()

    assert result == 1068
