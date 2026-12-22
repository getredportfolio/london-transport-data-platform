SELECT
    line_id,
    hour_of_the_day,
    reliability_percentage
from
    {{ ref('mart_line_reliability_by_hour') }}
where
    reliability_percentage < 0
    or reliability_percentage > 100
    or reliability_percentage is null