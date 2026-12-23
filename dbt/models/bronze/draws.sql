-- Bronze layer: every scalar (non-list, non-nested) attribute from the raw
-- API payload, with its proper type and an English column name — but no
-- business logic, joins, or derived columns. Dropped because they carry no
-- information (the same in every contest): `numero` (always equal to
-- `contest_number`); `id` and `premiacaoContingencia` (always null);
-- `nomeTimeCoracaoMesSorte` (always blank), `numeroJogo` (always 8),
-- `tipoJogo` (always LOTOFACIL), `tipoPublicacao` (one value) and
-- `ultimoConcurso` (true on every row).
select
    contest_number,
    (payload ->> 'acumulado')::boolean as is_accumulated,
    strptime(payload ->> 'dataApuracao', '%d/%m/%Y')::date as draw_date,
    strptime(payload ->> 'dataProximoConcurso', '%d/%m/%Y')::date as next_draw_date,
    (payload ->> 'exibirDetalhamentoPorCidade')::boolean as show_city_detail,
    (payload ->> 'indicadorConcursoEspecial')::integer as special_contest_indicator,
    payload ->> 'localSorteio' as draw_location,
    payload ->> 'nomeMunicipioUFSorteio' as draw_city_state,
    (payload ->> 'numeroConcursoAnterior')::integer as previous_contest_number,
    (payload ->> 'numeroConcursoFinal_0_5')::integer as final_contest_number_0_5,
    (payload ->> 'numeroConcursoProximo')::integer as next_contest_number,
    payload ->> 'observacao' as remarks,
    (payload ->> 'valorArrecadado')::decimal(18, 2) as collected_amount,
    (payload ->> 'valorAcumuladoConcurso_0_5')::decimal(18, 2) as accumulated_amount_0_5,
    (payload ->> 'valorAcumuladoConcursoEspecial')::decimal(18, 2) as special_accumulated_amount,
    (payload ->> 'valorAcumuladoProximoConcurso')::decimal(18, 2) as next_accumulated_amount,
    (payload ->> 'valorEstimadoProximoConcurso')::decimal(18, 2) as next_estimated_prize,
    (payload ->> 'valorSaldoReservaGarantidora')::decimal(18, 2) as guarantee_fund_balance,
    (payload ->> 'valorTotalPremioFaixaUm')::decimal(18, 2) as total_prize_tier_one_amount
from {{ source('transient', 'raw') }}
