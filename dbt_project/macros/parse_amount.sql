{#
  Converts a text amount ('1234.50' or '1 234,50') to a number,
  portably across DuckDB / Snowflake. Returns NULL if unreadable.
#}
{% macro parse_amount(column) -%}
    {%- if target.type == 'snowflake' -%}
        try_to_number(replace(replace({{ column }}, ' ', ''), ',', '.'), 12, 2)
    {%- else -%}
        try_cast(replace(replace({{ column }}, ' ', ''), ',', '.') as decimal(12, 2))
    {%- endif -%}
{%- endmacro %}

{# Custom schema: keeps schema names as they are (staging, marts) #}
{% macro generate_schema_name(custom_schema_name, node) -%}
    {%- if custom_schema_name is none -%}{{ target.schema }}{%- else -%}{{ custom_schema_name | trim }}{%- endif -%}
{%- endmacro %}
