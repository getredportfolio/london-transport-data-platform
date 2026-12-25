{% macro iso_day_of_week(timestamp_column) %}
    {% if target.type == 'snowflake' %}
        DAYOFWEEKISO({{ to_london_time(timestamp_column) }})
    {% else %}
        EXTRACT(ISODOW FROM {{ to_london_time(timestamp_column) }})
    {% endif %}
{% endmacro %}