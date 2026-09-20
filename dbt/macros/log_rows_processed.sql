{#
  Runs after every dbt command and saves how many rows each incremental model wrote
  to analytics.pipeline_run_log. Compare a full run with an incremental one there.
#}
{% macro log_rows_processed(results) %}
{% if execute %}
    {% for result in results
        if result.node.resource_type == 'model'
        and result.node.config.materialized == 'incremental'
        and result.status == 'success' %}
        {# Postgres answers SELECT when it builds the whole table, INSERT when it adds to it. #}
        {% set run_type = 'full' if result.adapter_response.code == 'SELECT' else 'incremental' %}
        {% set rows = result.adapter_response.rows_affected %}
        {% do log(result.node.name ~ ': ' ~ run_type ~ ' run, ' ~ rows ~ ' rows processed', info=True) %}

        create table if not exists analytics.pipeline_run_log (
            run_at timestamptz, model text, run_type text, rows_processed integer
        );
        insert into analytics.pipeline_run_log
        values (now(), '{{ result.node.name }}', '{{ run_type }}', {{ rows }});
    {% endfor %}
{% endif %}
{% endmacro %}
