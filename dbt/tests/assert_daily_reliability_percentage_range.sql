SELECT
    line_id,
    day_of_week,
    reliability_percentage
from
    {{ ref('mart_line_reliability_by_day') }}
where
    reliability_percentage < 0
    or reliability_percentage > 100
    or reliability_percentage is null