SELECT
    line_id,
    day_of_week
FROM
    {{ ref('mart_line_reliability_by_day') }}
group by
    line_id,
    day_of_week
HAVING
    count(*) > 1