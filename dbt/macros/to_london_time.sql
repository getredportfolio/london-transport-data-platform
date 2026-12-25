{% macro to_london_time(timestamp_column) %}
    {% if target.type == 'snowflake' %}
        CONVERT_TIMEZONE('Europe/London', {{ timestamp_column }})
    {% else %}
        {{ timestamp_column }} AT TIME ZONE 'Europe/London'
    {% endif %}
{% endmacro %}