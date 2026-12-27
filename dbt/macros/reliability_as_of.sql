{% macro reliability_as_of() %}
    {% set as_of = env_var('TFL_RELIABILITY_AS_OF', '') %}

    {% if not as_of %}
        current_timestamp
    {% elif target.type == 'snowflake' %}
        CAST('{{ as_of }}' AS TIMESTAMP_TZ)
    {% else %}
        CAST('{{ as_of }}' AS TIMESTAMPTZ)
    {% endif %}
{% endmacro %}