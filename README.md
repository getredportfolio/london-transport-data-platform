# London Transport Data Platform

![CI](https://github.com/getredportfolio/london-transport-data-platform/actions/workflows/ci.yml/badge.svg)

An automated, multi-warehouse data engineering and analytics platform that ingests live London Underground data from the Transport for London API, validates and persists historical observations, replicates data to Snowflake, and produces tested analytical models using dbt.

The platform is orchestrated hourly using Apache Airflow and containerised with Docker Compose.

## Architecture

```mermaid
flowchart TD
    A[TfL API] --> B[Python Ingestion]
    B --> C[Pydantic Validation]
    C --> D[(PostgreSQL)]
    D --> E[Incremental Snowflake Loader]
    E --> F[(Snowflake)]
    D --> G[Raw Data Reconciliation]
    F --> G
    G --> H[PostgreSQL dbt Build]
    G --> I[Snowflake dbt Build]
    H --> J[Analytical Reconciliation]
    I --> J
    K[Apache Airflow] -. Orchestrates .-> B
    L[GitHub Actions] --> M[Ruff and pytest]
```

PostgreSQL acts as the primary ingestion database and source of historical observations. Snowflake operates as a cloud analytical warehouse containing a replicated dataset.

Shared dbt models produce consistent analytical outputs across both platforms.

## Features

- Automated ingestion of live TfL Underground status data.
- Pydantic validation of incoming API payloads.
- Entity upserts and append-only historical observations.
- Historical and incremental replication into Snowflake.
- Watermark-based loading and batched MERGE operations.
- RSA key-pair authentication and role-based access control.
- Multi-target dbt transformations across PostgreSQL and Snowflake.
- Reusable Jinja macros for cross-platform SQL compatibility.
- Raw data and analytical reconciliation.
- Hourly Airflow orchestration.
- Automated Python testing and GitHub Actions CI.

## Tech Stack

| Area | Technology |
|---|---|
| Programming | Python 3.13, SQL |
| API ingestion | Requests |
| Data validation | Pydantic |
| Relational database | PostgreSQL 17 |
| Cloud analytical warehouse | Snowflake |
| Database connectivity | psycopg, Snowflake Connector |
| Transformation | dbt Core, dbt-postgres, dbt-snowflake |
| Orchestration | Apache Airflow 3.4 |
| Containerisation | Docker, Docker Compose |
| Testing | pytest, unittest.mock, dbt data tests |
| Code quality | Ruff |
| Version control | Git, GitHub |
| Continuous integration | GitHub Actions |

## Database Design

### tube_lines

Stores one record per London Underground line.

| Column | Description |
|---|---|
| line_id | Primary identifier |
| line_name | Underground line name |
| ingested_at | Metadata ingestion timestamp |

Line metadata is upserted to prevent duplicate entity records.

### tube_status_snapshots

Stores recurring historical status observations.

| Column | Description |
|---|---|
| snapshot_id | Unique snapshot identifier |
| line_id | Associated Underground line |
| observed_at | Observation timestamp |
| status_severity | TfL status severity |
| status_description | Human-readable service status |

Observations are appended rather than overwritten, allowing historical service reliability to be analysed.

The observation timestamp represents when the platform collected the status, not a historical timestamp supplied by TfL.

## Snowflake Integration

Snowflake is configured as a cloud analytical warehouse alongside PostgreSQL.

### Infrastructure

| Object | Name |
|---|---|
| Warehouse | TFL_WH |
| Database | TFL_DB |
| Raw schema | RAW |
| Analytical schema | ANALYTICS |
| Pipeline role | TFL_PIPELINE_ROLE |
| Service user | TFL_PIPELINE_USER |

The warehouse uses an X-Small configuration with automatic suspension and resumption to reduce unnecessary compute consumption.

The pipeline authenticates using an encrypted RSA private key and a dedicated service user with scoped permissions.

### Incremental Loading

The initial migration transfers historical records from PostgreSQL into Snowflake.

Subsequent executions use watermark-based incremental loading:

1. Retrieve the highest snapshot ID stored in Snowflake.
2. Fetch PostgreSQL observations above that watermark.
3. Load new observations in batches.
4. Use MERGE operations to prevent duplicate snapshot IDs during sequential retries.
5. Reconcile source and destination records.

Tube line metadata is upserted, while status snapshots are treated as historical observations.

This reduces unnecessary data transfers compared with repeatedly loading the complete dataset.

### Cross-Warehouse Reconciliation

Two levels of reconciliation are implemented.

#### Raw Data Reconciliation

Validates:

- Source and destination record counts.
- Matching snapshot identifiers.
- Missing snapshots.
- Unexpected snapshots.
- Duplicate snapshot identifiers.

#### Analytical Reconciliation

Compares complete, consistently ordered analytical result sets across PostgreSQL and Snowflake.

Model names are restricted through an allowlist. PostgreSQL queries use safe SQL identifier composition, while Snowflake queries interpolate only approved model and column names.

Reconciliation failures raise exceptions during Airflow execution, preventing downstream tasks from being marked successful.

## dbt Models

The same dbt project supports PostgreSQL and Snowflake through separate execution targets.

### Staging Models

| Model | Grain |
|---|---|
| stg_tube_lines | One row per Underground line |
| stg_tube_status_snapshots | One row per observed status snapshot |

### Analytical Marts

| Model | Grain | Purpose |
|---|---|---|
| mart_line_reliability | Line | Overall historical reliability |
| mart_line_reliability_by_hour | Line and hour | Time-of-day service performance |
| mart_line_reliability_by_day | Line and ISO weekday | Day-of-week service performance |
| mart_line_reliability_windows | Line | Rolling 7, 30 and 90-day reliability |

### Reliability Calculation

```text
Good Service observations
------------------------- × 100
Total observations
```

TfL status severity `10` is treated as Good Service. Other reported severities are classified as disrupted observations.

The resulting percentage represents the proportion of collected status observations reporting Good Service. It is not an official TfL availability metric or a time-weighted SLA measure.

### Cross-Platform SQL Compatibility

Reusable dbt Jinja macros handle warehouse-specific SQL differences.

| Macro | Purpose |
|---|---|
| to_london_time | Convert timestamps to Europe/London local time |
| iso_day_of_week | Standardise weekdays from Monday = 1 to Sunday = 7 |
| reliability_as_of | Provide a consistent rolling-window reference timestamp |

During scheduled execution, Airflow generates one UTC reference timestamp and passes it to both dbt builds.

Rolling windows use fixed elapsed durations of 168, 720 and 2,160 hours. This prevents differing query execution times and daylight-saving boundaries from introducing inconsistent analytical results.

Airflow-built rolling views retain their reference timestamp until the next build.

## Airflow Orchestration

The DAG is defined in:

```text
airflow/dags/tfl_pipeline_dag.py
```

DAG ID:

```text
tfl_data_pipeline
```

### Execution Sequence

```mermaid
flowchart TD
    A[ingest_tfl] --> B[sync_snowflake]
    B --> C[reconcile_raw]
    C --> D[dbt_build_postgres]
    D --> E[dbt_build_snowflake]
    E --> F[reconcile_analytics]
```

The DAG runs hourly with:

- Catch-up disabled.
- A maximum of one active DAG run.
- Dependency-based task execution.
- Synchronisation and reconciliation logging.
- Failure propagation through task exceptions.
- A shared rolling-window reference timestamp passed through XCom.

The PostgreSQL and Snowflake dbt builds run sequentially to avoid concurrent writes to shared dbt build artifacts.

Airflow manages execution order and scheduling, while reusable Python functions contain the underlying ingestion, loading and reconciliation logic.

## Testing and Data Quality

### Python Tests

The Python test suite includes 25 tests covering:

- API responses and HTTP error propagation.
- Pydantic validation.
- PostgreSQL database operations.
- PostgreSQL integration testing.
- Ingestion pipeline behaviour.
- Snowflake incremental synchronisation.
- Watermark retrieval.
- Empty incremental loads.
- Loading failure propagation.
- Analytical value and count reconciliation.
- Invalid model identifier rejection.

Snowflake unit tests use mocked dependencies and do not require live cloud credentials.

### dbt Data Quality Tests

The dbt project contains 6 models and 24 data tests covering:

- Unique identifiers.
- Non-null identifiers.
- Referential integrity.
- Unique analytical grain.
- Valid hourly and weekday ranges.
- Observation count consistency.
- Reliability percentage ranges.

All models and tests are executed against both PostgreSQL and Snowflake.

### Verified End-to-End Results

A scheduled Airflow execution on 27 December 2026 successfully completed the following:

| Validation | Result |
|---|---|
| Python test suite | 25/25 passed |
| Airflow tasks | 6/6 successful |
| PostgreSQL dbt build | 30/30 passed |
| Snowflake dbt build | 30/30 passed |
| Historical snapshots reconciled | 1,104 |
| Missing or duplicate snapshot IDs | 0 |
| Analytical mart reconciliation | 4/4 passed |

The earlier end-to-end execution with three analytical marts completed in approximately 55 seconds in the local development environment.

These results represent observed development executions rather than formal production performance benchmarks.

## Repository Structure

```text
.
├── .github/
│   └── workflows/
│       └── ci.yml
├── airflow/
│   ├── dags/
│   │   └── tfl_pipeline_dag.py
│   └── Dockerfile
├── dbt/
│   ├── macros/
│   │   ├── iso_day_of_week.sql
│   │   ├── reliability_as_of.sql
│   │   └── to_london_time.sql
│   ├── models/
│   │   ├── stg_tube_lines.sql
│   │   ├── stg_tube_status_snapshots.sql
│   │   ├── mart_line_reliability.sql
│   │   ├── mart_line_reliability_by_hour.sql
│   │   ├── mart_line_reliability_by_day.sql
│   │   ├── mart_line_reliability_windows.sql
│   │   ├── schema.yml
│   │   └── sources.yml
│   ├── tests/
│   ├── dbt_project.yml
│   └── profiles.airflow.yml
├── sql/
│   ├── 001_create_tube_lines.sql
│   └── 002_create_tube_status_snapshots.sql
├── src/
│   └── tfl_pipeline/
│       ├── __main__.py
│       ├── api.py
│       ├── database.py
│       ├── pipeline.py
│       ├── reconciliation.py
│       ├── snowflake_database.py
│       ├── snowflake_loader.py
│       └── validation.py
├── tests/
│   ├── test_api.py
│   ├── test_database.py
│   ├── test_database_integration.py
│   ├── test_pipeline.py
│   ├── test_reconciliation.py
│   ├── test_smoke.py
│   ├── test_snowflake_loader.py
│   └── test_validation.py
├── .env.example
├── docker-compose.yml
└── pyproject.toml
```

## Local Setup

### Prerequisites

- Git
- Python 3.13+
- Docker Desktop or Docker Engine with Docker Compose
- Snowflake account for the full multi-warehouse workflow
- An encrypted RSA private key registered with the Snowflake service user

Clone the repository:

```bash
git clone https://github.com/getredportfolio/london-transport-data-platform.git
cd london-transport-data-platform
```

### 1. Configure Environment Variables

Copy `.env.example` to `.env` and configure the required values.

PowerShell:

```powershell
Copy-Item .env.example .env
```

Example configuration:

```env
POSTGRES_HOST=127.0.0.1
POSTGRES_DB=tfl
POSTGRES_USER=tfl_user
POSTGRES_PASSWORD=change_me
POSTGRES_PORT=5433

SNOWFLAKE_ACCOUNT=your_account_identifier
SNOWFLAKE_USER=TFL_PIPELINE_USER
SNOWFLAKE_ROLE=TFL_PIPELINE_ROLE
SNOWFLAKE_WAREHOUSE=TFL_WH
SNOWFLAKE_DATABASE=TFL_DB
SNOWFLAKE_SCHEMA=RAW
SNOWFLAKE_PRIVATE_KEY_PATH=/path/to/encrypted_private_key.p8
```

The Snowflake private key must be stored outside the repository.

The committed Airflow dbt profile uses environment-variable references rather than hardcoded credentials.

### 2. Provision Snowflake

Before running the complete workflow, provision:

- The TFL_WH warehouse.
- The TFL_DB database.
- RAW and ANALYTICS schemas.
- Raw TUBE_LINES and TUBE_STATUS_SNAPSHOTS tables.
- A dedicated pipeline role with scoped warehouse, database, schema and table permissions.
- A service user with the corresponding role and registered RSA public key.

The Snowflake source tables must match the PostgreSQL source schema, preserving snapshot identifiers and timezone-aware observation timestamps.

### 3. Create the Python Environment

```bash
python -m venv .venv
```

PowerShell:

```powershell
.\.venv\Scripts\Activate.ps1
```

macOS/Linux:

```bash
source .venv/bin/activate
```

Install dependencies:

```bash
pip install -e ".[dev,snowflake]"
```

### 4. Set the Snowflake Passphrase

PowerShell:

```powershell
$credential = Read-Host "Enter private key passphrase" -AsSecureString
$env:SNOWFLAKE_PRIVATE_KEY_PASSPHRASE = [System.Net.NetworkCredential]::new("", $credential).Password
$env:DBT_ENV_SECRET_SNOWFLAKE_PASSPHRASE = $env:SNOWFLAKE_PRIVATE_KEY_PASSPHRASE
```

The passphrase is provided at runtime rather than committed to the repository.

### 5. Start PostgreSQL

```bash
docker compose up -d postgres
```

Initialise the source database:

```bash
python -c "from pathlib import Path; from tfl_pipeline.database import get_connection; conn = get_connection(); conn.execute(Path('sql/001_create_tube_lines.sql').read_text()); conn.execute(Path('sql/002_create_tube_status_snapshots.sql').read_text()); conn.commit(); conn.close()"
```

### 6. Start Airflow

```bash
docker compose up -d --build airflow
```

Airflow is available at:

```text
http://localhost:8080
```

For the local standalone environment, retrieve the generated credentials with:

```bash
docker compose exec airflow cat /opt/airflow/simple_auth_manager_passwords.json.generated
```

Enable the tfl_data_pipeline DAG to begin hourly execution.

The complete Compose-based Airflow workflow requires valid Snowflake configuration and an accessible private key.

## Manual Execution

### Run TfL Ingestion Independently

```bash
python -m tfl_pipeline
```

This can be executed against a configured PostgreSQL database without authenticating to Snowflake.

### Synchronise Snowflake

```bash
python -c "from tfl_pipeline.snowflake_loader import sync_to_snowflake; print(sync_to_snowflake())"
```

### Reconcile Raw Data

```bash
python -c "from tfl_pipeline.reconciliation import reconcile_snapshots; print(reconcile_snapshots())"
```

### Build PostgreSQL Models

```bash
docker compose exec airflow dbt build --target dev --project-dir /opt/airflow/app/dbt --profiles-dir /opt/airflow/app/dbt
```

### Build Snowflake Models

```bash
docker compose exec airflow dbt build --target snowflake --project-dir /opt/airflow/app/dbt --profiles-dir /opt/airflow/app/dbt
```

Independent dbt builds use the current timestamp unless an explicit TFL_RELIABILITY_AS_OF environment variable is supplied.

For deterministic rolling-window reconciliation, use the scheduled DAG or provide the same reference timestamp to both builds.

Avoid manual writes or builds while the scheduled DAG is executing.

### Run Python Tests

```bash
pytest
ruff check .
ruff format --check .
```

The PostgreSQL integration tests require a running PostgreSQL instance.

## Continuous Integration

GitHub Actions runs on pushes and pull requests targeting main.

The CI workflow:

1. Checks out the repository.
2. Configures Python 3.13.
3. Installs development and Snowflake dependencies.
4. Starts an isolated PostgreSQL 17 service.
5. Initialises the database schema.
6. Executes Ruff linting.
7. Verifies formatting.
8. Runs pytest.

PostgreSQL integration tests execute against a real database service, while Snowflake unit tests use mocks.

Live Snowflake connectivity and dbt execution are currently validated outside CI through the local Airflow environment.

## Engineering Decisions

### Persist Historical Snapshots

TfL exposes current service status. Persisting recurring observations creates the historical dataset required for reliability analysis.

### Separate Entities from Observations

Tube metadata is upserted because lines represent stable entities. Status observations are appended because repeated observations are intentionally retained as historical data.

### Incremental Loading Instead of Full Refreshes

Watermark-based loading reduces unnecessary transfers and warehouse operations. However, it assumes that newly available records have IDs above the existing watermark.

Historical gaps and out-of-order records require additional recovery logic.

### Reusable dbt Models

Shared transformation logic and warehouse-specific macros avoid maintaining separate implementations of the same business metrics.

### Reconcile Values, Not Just Counts

Matching record counts alone cannot establish analytical consistency. Identifier reconciliation and complete analytical row comparisons provide complementary validation.

### Separate Orchestration from Business Logic

Airflow schedules and coordinates reusable Python and dbt components without duplicating their implementation.

### Consistent Rolling Windows

A shared UTC reference timestamp prevents differences caused by independent query execution times.

### Credential Management

Snowflake access uses a dedicated service user, role-based permissions and encrypted RSA authentication.

The private key is mounted read-only into Docker and is not copied into the image.

Runtime environment variables are used for local development. Production deployment would require dedicated secret management and stronger access controls.

### Multi-Warehouse Architecture

Snowflake is included to explore cloud data warehousing, incremental replication, SQL portability and analytical reconciliation.

For the current dataset size, a single PostgreSQL database would be sufficient. The additional warehouse is a deliberate architectural learning objective rather than a current scaling requirement.

## Cost Management

Snowflake compute consumption is reduced through:

- X-Small warehouse sizing.
- Automatic suspension and resumption.
- Incremental rather than repeated full-data loading.
- Batched MERGE operations.

Snowflake usage should be monitored throughout development. Ongoing use beyond trial credits may incur charges.

The Airflow environment can be paused or stopped when cloud processing is not required.

## Current Limitations

This is a portfolio and development platform, rather than a production deployment.

Current limitations include:

- Ingestion depends on the local Docker environment running.
- Missing observation periods cannot be reconstructed from the live TfL API.
- Watermark loading does not automatically recover historical gaps.
- Source and destination writes are not part of a distributed transaction.
- Snapshot identifiers are reconciled, but full raw field-level reconciliation is not yet implemented.
- Bulk extracts and reconciliation use in-memory Python collections.
- Reliability percentages are observation-based rather than time-weighted.
- Airflow metadata is not yet persisted across container recreation.
- Production secrets management, monitoring and alerting are pending.
- Automated Snowflake orchestration currently requires a configured Snowflake account.
- Formal warehouse cost and performance benchmarking is pending.

## Development Roadmap

### Completed

- [x] TfL API client and validation
- [x] PostgreSQL historical data persistence
- [x] dbt staging and analytical models
- [x] Hourly and daily reliability analytics
- [x] Rolling 7, 30 and 90-day reliability analytics
- [x] Docker Compose and Airflow orchestration
- [x] Snowflake infrastructure and secure authentication
- [x] Snowflake historical and incremental loading
- [x] Multi-warehouse dbt transformations
- [x] Raw and analytical reconciliation
- [x] Automated Snowflake orchestration
- [x] Python unit and integration testing
- [x] GitHub Actions CI configuration

### Planned

- [ ] Integrate Google BigQuery as an additional analytical warehouse.
- [ ] Extend cross-platform transformations and reconciliation to BigQuery.
- [ ] Introduce warehouse-specific partitioning and clustering strategies where appropriate.
- [ ] Benchmark Snowflake and BigQuery performance and cost.
- [ ] Implement observation coverage, data freshness and gap detection.
- [ ] Introduce historical gap recovery and field-level reconciliation.
- [ ] Improve incremental loading scalability.
- [ ] Deploy a continuously operating cloud-native pipeline using GCP.
- [ ] Evaluate Cloud Run Jobs and Cloud Scheduler for serverless execution.
- [ ] Implement monitoring, alerting and production secrets management.
- [ ] Expand CI to include dbt validation.
- [ ] Build a commuter-facing reliability and disruption explorer.
- [ ] Expand coverage to additional TfL transport modes.

## Project Goal

The project demonstrates the complete lifecycle of a modern data engineering and analytics platform:

```text
API ingestion
+ validation
+ historical persistence
+ incremental replication
+ cloud data warehousing
+ reusable SQL transformations
+ automated data-quality testing
+ cross-warehouse reconciliation
+ orchestration
+ containerisation
+ continuous integration
```

The result is a reproducible multi-warehouse platform that converts live transport data into tested, analytics-ready historical datasets.