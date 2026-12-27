from unittest.mock import patch

import pytest

from tfl_pipeline.reconciliation import (
    fetch_postgres_mart,
    fetch_snowflake_mart,
    reconcile_mart,
)


@patch("tfl_pipeline.reconciliation.fetch_snowflake_mart")
@patch("tfl_pipeline.reconciliation.fetch_postgres_mart")
def test_reconcile_mart_matching_values(mock_postgres, mock_snowflake):

    records = [
        ("central", "Central", 100, 80, 20, 80),
        ("victoria", "Victoria", 100, 90, 10, 90),
    ]

    mock_postgres.return_value = records
    mock_snowflake.return_value = records

    model_name = "mart_line_reliability"
    result = reconcile_mart(model_name)

    mock_postgres.assert_called_once_with(model_name)
    mock_snowflake.assert_called_once_with(model_name)

    assert result["model_name"] == model_name
    assert result["postgres_count"] == 2
    assert result["snowflake_count"] == 2
    assert result["counts_match"] is True
    assert result["values_match"] is True
    assert result["reconciliation_passed"] is True


@patch("tfl_pipeline.reconciliation.fetch_snowflake_mart")
@patch("tfl_pipeline.reconciliation.fetch_postgres_mart")
def test_reconcile_mart_mismatched_values(mock_postgres, mock_snowflake):
    postgres_records = [
        ("central", "Central", 100, 80, 20, 80),
    ]

    snowflake_records = [
        ("central", "Central", 100, 75, 25, 75),
    ]

    mock_postgres.return_value = postgres_records
    mock_snowflake.return_value = snowflake_records

    model_name = "mart_line_reliability"
    result = reconcile_mart(model_name)

    mock_postgres.assert_called_once_with(model_name)
    mock_snowflake.assert_called_once_with(model_name)

    assert result["postgres_count"] == 1
    assert result["snowflake_count"] == 1
    assert result["counts_match"] is True
    assert result["values_match"] is False
    assert result["reconciliation_passed"] is False


@patch("tfl_pipeline.reconciliation.fetch_snowflake_mart")
@patch("tfl_pipeline.reconciliation.fetch_postgres_mart")
def test_reconcile_mart_mismatched_counts(mock_postgres, mock_snowflake):
    postgres_records = [
        ("central", "Central", 100, 80, 20, 80),
        ("victoria", "Victoria", 100, 90, 10, 90),
    ]

    snowflake_records = [
        ("central", "Central", 100, 80, 20, 80),
    ]

    mock_postgres.return_value = postgres_records
    mock_snowflake.return_value = snowflake_records

    model_name = "mart_line_reliability"
    result = reconcile_mart(model_name)

    mock_postgres.assert_called_once_with(model_name)
    mock_snowflake.assert_called_once_with(model_name)

    assert result["postgres_count"] == 2
    assert result["snowflake_count"] == 1
    assert result["counts_match"] is False
    assert result["values_match"] is False
    assert result["reconciliation_passed"] is False


@patch("tfl_pipeline.reconciliation.get_connection")
def test_fetch_postgres_mart_rejects_invalid_model(mock_connection):

    model_name = "mart_line_lissie"

    with pytest.raises(ValueError, match=f"Unsupported model: {model_name}"):
        fetch_postgres_mart(model_name)

    mock_connection.assert_not_called()


@patch("tfl_pipeline.reconciliation.get_snowflake_connection")
def test_fetch_snowflake_mart_rejects_invalid_model(mock_connection):

    model_name = "mart_line_lissie"

    with pytest.raises(ValueError, match=f"Unsupported model: {model_name}"):
        fetch_snowflake_mart(model_name)

    mock_connection.assert_not_called()
