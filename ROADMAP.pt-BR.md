# Roadmap

[English](ROADMAP.md) · **Português (Brasil)** · [Español (Latinoamérica)](ROADMAP.es-419.md)

Para onde o projeto vai daqui. O [README](README.pt-BR.md) descreve o que já existe; este
arquivo trata do que ainda não existe e das questões em aberto que já conhecemos.

## Onde estamos

`Caixa API -> data/raw -> transient.raw -> bronze -> silver -> gold`, tudo reconstruído a
partir de `data/raw/` com `./rebuild.sh`. A modelagem está fechada, e o relatório de
estatísticas lê dela: uma camada bronze tipada, um esquema estrela na silver,
`gold.cube_contest` (uma linha larga por concurso, dezenas em arrays, ganhadores por
faixa), `gold.similar_contests` (pares de concursos com 13 ou mais das mesmas 15
dezenas), `gold.ball_frequency` (por dezena, com que frequência ela saiu, em percentual,
em várias janelas), `gold.ball_gap` (por dezena, quantos concursos desde a última vez que
saiu e como isso se compara com o próprio histórico) e `gold.ball_quintets` (toda
combinação possível de 5 dezenas, com quantos concursos sortearam as 5 juntas; 5 porque
esse é o piso matemático que dois sorteios sempre têm em comum). Não há mais tabelas gold
planejadas; o que falta é *usar* o que já existe. O banco é um arquivo DuckDB commitado no
repositório. Além do relatório, os notebooks e um servidor MCP só de leitura também leem
dele, uma imagem Docker traz esse servidor pronto para usar, e a documentação existe em
inglês, português do Brasil e espanhol da América Latina.

## Feito na versão 1.1.0: o relatório de estatísticas

As três primeiras ideias do roadmap anterior agora são o
[relatório de estatísticas](https://nielsencampos.github.io/lotofacil/pt-br/)
(`uv run lotofacil report`; veja o [README](README.pt-BR.md#relatório-de-estatísticas)):

1. **Os sorteios parecem justos?** Frequência das dezenas (com a variância de sorteios sem
   reposição), pares e ímpares, soma das dezenas e sequências, com correção de Holm.
2. **O que a teoria prevê e o que se observa.** As chances hipergeométricas de cada faixa
   comparadas com os ganhadores informados, usando as apostas que o `collected_amt` e o
   novo seed `bet_prices` permitem estimar.
3. **Prêmio e valor esperado.** A parcela da arrecadação paga em prêmios, por ano, e
   quanto uma aposta devolve no preço atual.

Os concursos parecidos são comparados com as contagens que o acaso prevê, e um teste do dbt
avisa se dois concursos algum dia repetirem as 15 dezenas.

## Tentado na versão 1.2.0: a atualização agendada dos dados

Um workflow do GitHub Actions ia buscar os concursos novos todo dia e abrir um pull request
que entraria sozinho na `main` quando o CI passasse. A API da Caixa bloqueia os runners do
GitHub (veja a limitação abaixo), então o workflow está desligado e os dados são atualizados
à mão (veja o [README](README.pt-BR.md#atualizando-os-dados)). O que veio junto continua: o
`lotofacil update` agora falha quando a API dá erro e espera os concursos publicados por
completo, e a `main` exige as verificações do CI antes de um merge.

## Feito na versão 2.0.0: o servidor MCP, o espanhol e os notebooks

- **Um servidor MCP.** O `lotofacil mcp` serve as tabelas da gold e da silver, só para
  leitura, a um host MCP (Claude Desktop, Claude Code, uma IDE), para que se possa perguntar
  sobre os dados em linguagem natural (veja o [README](README.pt-BR.md#servidor-mcp)): um
  papel no banco que só lê a gold e a silver, sete tools fixas, as descrições de todas as
  tabelas e colunas em inglês, português ou espanhol e as regras de base enviadas junto.
- **Espanhol da América Latina** como terceira língua da documentação, do relatório, do
  dicionário de dados e das descrições do MCP.
- **Os notebooks do relatório** (`notebooks/`, um por língua; veja o
  [README](README.pt-BR.md#notebooks)): o relatório refeito passo a passo e, depois, uma
  consulta para cada tabela da silver e da gold.

## Feito na versão 2.1.0: consultas livres, prompts e uma imagem Docker

A versão 3.0.0 trocou as partes dos itens 1 e 3 que dependiam do PostgreSQL (veja abaixo).

1. **Consultas livres.** A `query_sql` roda um `select` do próprio host na gold e na
   silver, protegida pelo PostgreSQL, e não por uma checagem do texto do SQL. Os padrões
   do papel (só leitura e limite de tempo) não bastavam sozinhos (a sessão consegue
   mudá-los), então o texto vai para um cursor, que aceita uma única consulta, pelo
   protocolo estendido, que recusa um segundo comando; as linhas vêm do `fetch`; o limite
   de tempo é definido antes; e o papel perdeu o `set_config()` e ganhou um
   `temp_file_limit` que só um superusuário muda. Os testes tentam contra o banco real
   todos os desvios conhecidos.
2. **Prompts.** `describe_contest`, `explain_report_section`, `sales_vs_prize` e
   `check_a_claim`, em inglês, português ou espanhol.
3. **Uma imagem Docker.** A `ghcr.io/nielsencampos/lotofacil` traz o PostgreSQL com o banco
   já montado e o servidor MCP por stdio, então basta ter o Docker para usar os dados (veja
   o [README](README.pt-BR.md#imagem-docker)).

Os textos das tools e dos prompts nunca chamam uma dezena de "atrasada" ou "quente" (um
teste confere as palavras), e os únicos p-valores que as tools fixas dão vêm do relatório,
já corrigidos. Com SQL livre, um modelo consegue calcular qualquer coisa, então ali as
regras passam a ser um conselho ao host, e não algo que o servidor consiga garantir.

## Feito na versão 3.0.0: DuckDB no lugar do PostgreSQL

O DuckDB substituiu o PostgreSQL por completo. Antes veio um protótipo, em que as 24 tabelas
saíram idênticas às do PostgreSQL, até o concurso 3861. O que foi decidido, e por quê:

- **O banco é um arquivo só, commitado.** O `data/lotofacil.duckdb` tem apenas a silver e a
  gold (5,8 MB). O dbt monta todas as camadas em `dbt/target/build.duckdb`, que o git ignora,
  e o `lotofacil publish` grava o arquivo commitado só depois que os testes passam.
  `data/raw/` continua sendo a fonte da verdade. Cada atualização de dados soma de 0,2 a
  0,35 MB ao histórico do git.
- **As chaves são garantidas só por testes do dbt**: 24 primárias, 10 únicas e 11
  estrangeiras. Declaradas no banco, elas criariam índices que levariam o arquivo a 18,9 MB.
- **Nada é incremental.** Isso foi testado na `gold.similar_contests`: com 7 concursos novos,
  ela levou 0,14 s, contra 0,16 s na montagem completa, e uma correção num concurso antigo
  deixou 9 linhas desatualizadas.
- **A `query_sql` roda num processo separado**, com limites do sistema operacional, porque as
  configurações do DuckDB não seguram o tempo nem a memória em todos os casos. No macOS e no
  Windows, o limite de memória é mais fraco.
- **O projeto roda sem Docker.** A imagem Docker só tem o servidor MCP e o arquivo do banco,
  que entra nela já pronto.

A montagem ficou mais rápida, medida numa máquina de nuvem com 4 núcleos:

| | PostgreSQL | DuckDB |
|---|---:|---:|
| `dbt run` | 46,9 s | 6,5 s |
| `gold.similar_contests` | 43,2 s | 0,16 s |

O ganho na `gold.similar_contests` vem quase todo da consulta nova, que compara os concursos
como números de 25 bits: só com ela, o PostgreSQL já leva 1,0 s.

## Próximos passos

1. **Comportamento das vendas.** Como o `collected_amt` varia com o prêmio acumulado, o
   dia da semana, os feriados e os sorteios da Independência. É aqui que existe um efeito
   de verdade.
2. **O resultado da frequência das dezenas.** O teste de frequência do relatório rejeita
   um sorteio justo (p-valor corrigido de cerca de 0,001 até o concurso 3867), enquanto
   pares e ímpares, somas e sequências parecem justos. Olhando depois, o desvio está
   quase todo na segunda metade do histórico. Essa divisão foi escolhida depois de ver os
   dados, então é uma pista, não um resultado. Um estudo seguinte deve dizer antes o que
   vai testar (por exemplo, mudanças de equipamento ou de local, pelo `location_nm` e
   pelas datas) e corrigir por isso. Nada disso faria uma dezena ficar "atrasada".
3. **Intervalos.** Já atendido pela `gold.ball_gap` (intervalo atual, máximo e médio por
   dezena); é só descritivo, não há mais nada a calcular aqui.

### Regras de base

- Os sorteios são independentes: resultados passados não dizem nada sobre o próximo,
  então nada disto prevê os números. Apresente como descrição e validação, nunca como
  método.
- Com 25 dezenas e milhares de sorteios, algum padrão vai parecer significativo por puro
  acaso. Informe p-valores com correção para testes múltiplos e diga quantas coisas
  foram testadas.
- Aprendizado de máquina modela o *dinheiro* (`collected_amt` a partir do prêmio
  acumulado, do dia da semana e dos feriados), não o sorteio. Um modelo que "prevê" as
  dezenas deve acertar exatamente o que o acaso acerta, o que por si só já é uma boa
  checagem de sanidade.

### Ferramentas

- O `matplotlib` é dependência de execução (os gráficos do relatório); os p-valores do
  qui-quadrado saem de uma função exata curta, então o `scipy` não é necessário. Adicione o `statsmodels` ao grupo `notebook` quando um notebook precisar dele
  (`uv add --group notebook ...`).
- Ficar com pandas e SQL no DuckDB. O PySpark só acrescentaria uma JVM para alguns
  milhares de concursos.
- O [CLAUDE.md](CLAUDE.md) registra essas regras e as limitações dos dados abaixo, para
  que toda sessão com um assistente de IA comece a partir delas.

## Limitações conhecidas dos dados

- **A API da Caixa não responde aos runners do GitHub.** O firewall da Azion na frente do
  `caixa.gov.br` responde 403 a eles, até para a página inicial do site, com ou sem
  cabeçalhos de navegador, enquanto uma máquina no Brasil recebe 200. A busca precisa rodar
  do Brasil, então a atualização dos dados é manual. Um runner próprio ou um proxy no Brasil
  contornariam o bloqueio; um espelho mantido por terceiros não serve, porque o `data/raw/`
  guarda exatamente o que a Caixa mandou.

- **Só existem locais para a faixa principal.** A lista de municípios ganhadores não diz
  a faixa na fonte. Ela existe para todo concurso com ganhador de 15 acertos (3.367 de
  3.867, até o concurso 3867) e para nenhum sem, por isso o cubo a chama de `tier_15_*`.
  Isso é uma inferência, não algo que a Caixa documente. As faixas de 11 a 14 não têm
  nenhum dado de local.
- **Os ganhadores por município nem sempre fecham.** A soma deles difere do
  `tier_15_winner_qtty` em 79 concursos (até o concurso 3867), quase sempre por poucas
  unidades. A maior diferença é a do concurso 2034: a fonte informa 103 ganhadores, mas
  os municípios somam 43. Os dois números ficam como a fonte mandou.
- **Algumas datas do próximo concurso estão erradas na fonte.** O `next_draw_dt` fica como
  veio. O concurso 2581 (de 2022) traz uma data de 2008, o 845 traz uma data uma semana
  antes do próprio sorteio e o 3715 traz o dia do próprio sorteio. Em 13 concursos (até o
  concurso 3867), ela não é a data em que o concurso seguinte foi sorteado.
- **O preço da aposta não vem da API.** Ele vem do seed `bet_prices`, montado a partir
  de atos oficiais e de anúncios da Caixa. Para 2009, 2014 e 2015 a fonte dá só uma data,
  então o primeiro concurso com o preço novo é o primeiro sorteado depois dela; a data de
  2009 é a que tem a fonte mais fraca. O número de apostas é estimado como
  `collected_amt / bet_price_amt`, em apostas simples equivalentes.
- **O concurso 3780 tem metade dos prêmios fixos.** Os prêmios de 11, 12 e 13 acertos valem
  2, 4 e 10 vezes o preço da aposta simples, mas, neste concurso da Independência
  (15/09/2026), a fonte traz R$ 3,50, R$ 7,00 e R$ 17,50 em vez de R$ 7,00, R$ 14,00 e
  R$ 35,00. O motivo não foi confirmado, então os valores ficam como vieram. Eles reduzem o
  retorno médio de uma aposta ao preço atual no relatório: até o concurso 3867, ele é de
  R$ 1,37 e seria de cerca de R$ 1,39 com os prêmios de sempre.
- **A arrecadação começa no concurso 429.** Antes dele, o `collected_amt` (e as colunas do
  concurso especial e da reserva) vêm zerados na fonte, embora o prêmio de cada faixa
  esteja lá, então as seções de dinheiro do relatório começam ali.
- **Os feriados vêm da BrasilAPI**, que lista tudo como nacional, inclusive Carnaval,
  Sexta-feira Santa, Páscoa e Corpus Christi. O seed fica commitado;
  `uv run lotofacil holidays` o estende (mais ou menos uma vez por ano), e o teste
  `dim_date_years_have_holidays` falha quando falta um ano (a próxima vez é em 2028). Uma
  coluna com o tipo de feriado ou um `business_day_flg` exigiria decidir o que conta como
  dia útil.
- **O texto da camada bronze fica como a fonte mandou.** Maiúsculas e remoção de acentos
  acontecem na silver, então as colunas de texto das camadas bronze e silver são diferentes de
  propósito.
