SELECT
    line_id,
    hour_of_the_day
FROM
    {{ ref('mart_line_reliability_by_hour') }}
WHERE
    hour_of_the_day < 0
    or hour_of_the_day > 23