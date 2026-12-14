{#
    Lets the read-only role of the MCP server (sql/schema.sql) read gold and silver. dbt
    recreates every table on each run and the new tables have no grants, so this runs at the
    end of every dbt invocation. It does nothing for a role or a schema that does not exist
    yet (dbt run before lotofacil init-db, or dbt seed before the first dbt run).
#}
{% macro grant_reader(role='lotofacil_reader', schemas=['silver', 'gold']) -%}
    do $$
    declare
        layer text;
    begin
        if not exists (select from pg_roles where rolname = '{{ role }}') then
            return;
        end if;
        foreach layer in array array['{{ schemas | join("', '") }}'] loop
            if exists (select from pg_namespace where nspname = layer) then
                execute format('grant usage on schema %I to {{ role }}', layer);
                execute format('grant select on all tables in schema %I to {{ role }}', layer);
            end if;
        end loop;
    end
    $$
{%- endmacro %}
