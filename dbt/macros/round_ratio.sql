{#
    numerator / denominator, rounded half up to `scale` decimals, exactly. DuckDB divides
    decimals as floating point, so round(100.0 * a / b, 4) can land on the wrong side of a tie;
    this stays in integers until the last step, which multiplies by an exact 0.0001. Both
    arguments are non-negative integers; a null or zero denominator gives null.

    Usage: {{ round_ratio('100 * hits', '15 * contests', 4) }} as total_pct
#}
{% macro round_ratio(numerator, denominator, scale) -%}
    ((
        (2 * {{ 10 ** scale }} * ({{ numerator }})::hugeint + ({{ denominator }}))
        // nullif(2 * ({{ denominator }}), 0)
    )::decimal(18, 0) * {{ '%.*f' % (scale, 10 ** -scale) }})::decimal(18, {{ scale }})
{%- endmacro %}
