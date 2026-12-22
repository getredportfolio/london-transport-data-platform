with lines as (
    SELECT
        *
    FROM
        {{ ref('stg_tube_lines') }}
),
statuses as (
    select
        *
    from
        {{ ref('stg_tube_status_snapshots') }}
)
SELECT
    lines.line_id,
    lines.line_name,
    extract(
        hour
        from
            statuses.observed_at at time zone 'Europe/London'
    ) as hour_of_the_day,
    count(*) as total_observations,
    sum(
        CASE
            WHEN statuses.status_severity = 10 then 1
            else 0
        end
    ) as good_service_observations,
    sum(
        CASE
            WHEN statuses.status_severity <> 10 then 1
            else 0
        end
    ) as disrupted_observations,
    round(
        100.0 * sum(
            CASE
                WHEN statuses.status_severity = 10 then 1
                else 0
            end
        ) / nullif(count(statuses.snapshot_id), 0),
        2
    ) as reliability_percentage
FROM
    lines
    INNER JOIN statuses ON lines.line_id = statuses.line_id
group by
    lines.line_id,
    lines.line_name,
    hour_of_the_day