SELECT
    line_id,
    line_name,
    good_service_observations,
    disrupted_observations,
    total_observations
FROM
    {{ ref ('mart_line_reliability_by_day')}}
WHERE
    good_service_observations + disrupted_observations <> total_observations