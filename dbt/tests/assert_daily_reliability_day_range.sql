SELECT
    line_id,
    day_of_week
FROM
    {{ ref('mart_line_reliability_by_day') }}
WHERE
    day_of_week < 1
    or day_of_week > 7