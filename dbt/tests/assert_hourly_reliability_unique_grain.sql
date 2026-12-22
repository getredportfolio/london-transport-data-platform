SELECT
    line_id,
    hour_of_the_day
FROM
    {{ ref('mart_line_reliability_by_hour') }}
group by
    line_id,
    hour_of_the_day
HAVING
    count(*) > 1