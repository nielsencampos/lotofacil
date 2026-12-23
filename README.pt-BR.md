<p align="center">
  <img src="docs/assets/logo-wordmark.svg" alt="Logo do lotofacil: uma grade 5x5 de 25 bolas com 15 acesas, ao lado do nome, do subtítulo Data pipeline and statistics, Lotofácil, e de Python, dbt, DuckDB e MCP" width="480">
</p>

# lotofacil

[English](README.md) · **Português (Brasil)** · [Español (Latinoamérica)](README.es-419.md)

[![CI](https://github.com/nielsencampos/lotofacil/actions/workflows/ci.yml/badge.svg)](https://github.com/nielsencampos/lotofacil/actions/workflows/ci.yml)
![Python 3.12+](https://img.shields.io/badge/python-3.12+-blue.svg)
![dbt](https://img.shields.io/badge/dbt-1.12+-FF694B.svg?logo=dbt&logoColor=white)
![DuckDB 2.0+](https://img.shields.io/badge/DuckDB-2.0+-FFF000.svg?logo=duckdb&logoColor=black)
[![Ruff](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/astral-sh/ruff/main/assets/badge/v2.json)](https://github.com/astral-sh/ruff)
[![uv](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/astral-sh/uv/main/assets/badge/v0.json)](https://github.com/astral-sh/uv)
![Claude](https://img.shields.io/badge/Claude-claude--code-D97757?logo=anthropic&logoColor=white)

Estatística descritiva da Lotofácil, uma loteria brasileira: pipeline dbt medallion em DuckDB, relatório trilíngue e servidor MCP somente leitura.

> [!IMPORTANT]
> **Um projeto de estudo, não um jeito de ganhar.** Este é um projeto de engenharia de
> dados e estatística descritiva, para pesquisa e aprendizado. Ele não prevê resultados
> e não aumenta a chance de ninguém: cada sorteio é independente dos anteriores.
>
> Uma aposta simples escolhe 15 dos 25 números, e existem C(25,15) = 3.268.760 sorteios
> possíveis, então a chance de acertar os 15 é de 1 em 3.268.760. As chances de cada
> faixa de prêmio:
>
> | Acertos | Chance por aposta simples |
> |--------:|--------------------------:|
> | 15      | 1 em 3.268.760            |
> | 14      | 1 em ~21.792              |
> | 13      | 1 em ~692                 |
> | 12      | 1 em ~60                  |
> | 11      | 1 em ~11,4                |
>
> Jogue com responsabilidade: loteria é só para maiores de 18 anos, aposte apenas o que
> pode perder e procure ajuda se o jogo deixar de ser diversão.

O projeto busca os resultados na API pública da Caixa, guarda as respostas
brutas em JSON, carrega tudo no DuckDB e modela os dados com dbt: uma
camada `bronze` tipada, uma camada `silver` em esquema estrela (dimensões e
fatos) e uma camada `gold` com cinco tabelas pensadas para quem vai ler os
dados (um cubo largo por concurso, similaridade entre concursos, frequência
das dezenas, intervalo entre aparições das dezenas e quinas de dezenas). Veja o
[ROADMAP.pt-BR.md](ROADMAP.pt-BR.md) para os próximos passos.

## Relatório de estatísticas

O [relatório de estatísticas](https://nielsencampos.github.io/lotofacil/pt-br/)
([in English](https://nielsencampos.github.io/lotofacil/),
[en español](https://nielsencampos.github.io/lotofacil/es-419/)) foi escrito
para quem não programa. Ele confere se os sorteios parecem justos (frequência
das dezenas, pares e ímpares, soma das dezenas e sequências, com correção de
Holm), compara as chances com os ganhadores informados em cada faixa, mostra
quanto do dinheiro arrecadado volta em prêmios e quanto uma aposta devolve, e
compara os concursos parecidos com o que o acaso prevê.

Ele lê só as tabelas da gold e não precisa de rede:

```bash
uv run lotofacil report           # gera docs/report/index.html (inglês), pt-br/ e es-419/
uv run lotofacil report --check   # o que o CI roda: falha se o relatório commitado estiver desatualizado
```

O relatório fica commitado, então toda atualização de dados aparece nele, e
um workflow do GitHub Pages (`.github/workflows/pages.yml`) publica o
`docs/report/`. Os textos ficam em `src/lotofacil/report/texts/` (um TOML por
língua) e as contas, com testes em `tests/`, em `src/lotofacil/report/`.

## Servidor MCP

O `lotofacil mcp` deixa um host MCP (Claude Desktop, Claude Code, uma IDE)
consultar as tabelas da gold e da silver, só para leitura, pelo protocolo
[MCP](https://modelcontextprotocol.io). Ele conversa por
stdio, então nenhuma porta fica aberta, e só precisa do extra `mcp`: o banco já
vem no repositório.

```bash
uv sync --extra mcp
```

Depois, registre o servidor no host, com o caminho desta pasta. No Claude Code:

```bash
claude mcp add lotofacil -- uv run --directory /caminho/para/lotofacil --extra mcp lotofacil mcp
```

No Claude Desktop, o mesmo comando vai no `claude_desktop_config.json`:

```json
{
  "mcpServers": {
    "lotofacil": {
      "command": "uv",
      "args": ["run", "--directory", "/caminho/para/lotofacil", "--extra", "mcp", "lotofacil", "mcp"]
    }
  }
}
```

Sem clonar o repositório, a [imagem Docker](#imagem-docker)
roda o mesmo servidor com o banco dentro dela.

O que ele oferece:

- **Tools**: `describe_tables`, `read_table` (uma tabela, com colunas, filtros
  e ordenação, no máximo 500 linhas), `get_contest`, `ball_stats`,
  `similar_contests`, `quintet_count`, `report_tests` (os testes do relatório
  que conferem se os sorteios parecem justos, com os p-valores corrigidos por
  Holm) e `query_sql` (um `select` do próprio host na gold e na silver, para o
  que as outras não respondem).
- **Prompts**, na língua da `MCP_LANGUAGE`, que a pessoa escolhe no host:
  `describe_contest`, `explain_report_section` (uma seção do relatório de
  estatísticas), `sales_vs_prize` (a arrecadação em relação ao prêmio acumulado,
  ao dia da semana e aos feriados) e `check_a_claim` (uma afirmação sobre
  sorteios passados, conferida como um teste declarado antes e corrigido pelo
  número de comparações). Todos pedem descrição ou validação, nunca previsão.
- **Resources**: `lotofacil://rules` (as regras de base e as limitações
  conhecidas dos dados), `lotofacil://schema/gold` e `lotofacil://schema/silver`
  (todas as tabelas e colunas, descritas).

Ele abre o `data/lotofacil.duckdb`, que tem a gold e a silver e mais nada, só para
leitura e com limite de 5 segundos por consulta. O DuckDB fica sem acesso a
qualquer outro arquivo, à rede e a extensões, e as configurações dele ficam
travadas, então uma consulta não consegue afrouxar nada disso.

A `query_sql` não procura palavras proibidas no texto do SQL. É o DuckDB que diz se
o texto é uma consulta só, e o limite de 500 linhas é aplicado por cima do
resultado, seja qual for o texto. A consulta roda num processo separado, com limites
impostos pelo sistema operacional, porque as configurações do DuckDB não seguram o
tempo nem a memória em todos os casos: uma única chamada de função pode dormir além
do limite de tempo ou alocar além do limite de memória. No Linux, o sistema limita o
espaço de endereçamento do processo (2 GB), o tempo de CPU e o tamanho de qualquer
arquivo que ele grave (zero). O macOS não aplica o limite do espaço de
endereçamento, e o Windows não tem nenhum desses limites, então ali o limite de
memória é mais fraco. Em todos os sistemas, o servidor encerra o processo quando o
tempo acaba. O `tests/test_mcp_server.py` tenta contra o banco real todos os desvios
que conhece. Com SQL livre, o modelo do host consegue calcular qualquer coisa, então
ali as regras de base são um conselho ao host, e não algo que o servidor garanta.

A `MCP_LANGUAGE` (`en`, `pt-BR` ou `es-419`), no ambiente ou no `.env`, escolhe a
língua das descrições de tabelas e colunas. Os textos que o modelo do host lê
trazem as regras de base: frequências e intervalos descrevem o passado e não dizem
nada sobre o próximo sorteio. O código fica em `src/lotofacil/mcp_server/` e os
testes em `tests/test_mcp_server.py` e em `tests/test_mcp_contract.py`, que confere só o
que um host MCP enxerga, seja qual for o banco de dados; os próximos passos estão no
[ROADMAP](ROADMAP.pt-BR.md).

## Imagem Docker

A imagem `ghcr.io/nielsencampos/lotofacil` traz o servidor MCP e o arquivo do banco
que está no repositório, o `data/lotofacil.duckdb`. Não há nada para instalar ou
montar depois do pull; basta ter o Docker. Já para rodar o projeto a partir de um clone,
o Docker não é necessário.

Ela conversa por stdio. O `-i` é obrigatório: sem ele o contêiner fica sem
stdin e o servidor não ouve o host.

```bash
docker run -i --rm ghcr.io/nielsencampos/lotofacil:3.0.0 mcp
```

No Claude Code:

```bash
claude mcp add lotofacil -- docker run -i --rm ghcr.io/nielsencampos/lotofacil:3.0.0 mcp
```

No Claude Desktop (`claude_desktop_config.json`):

```json
{
  "mcpServers": {
    "lotofacil": {
      "command": "docker",
      "args": ["run", "-i", "--rm", "ghcr.io/nielsencampos/lotofacil:3.0.0", "mcp"]
    }
  }
}
```

Um `-e MCP_LANGUAGE=pt-BR` (ou `es-419`) antes do nome da imagem escolhe a língua
das descrições, e o `--rm` descarta o contêiner quando o host o fecha.

Para consultar as tabelas com as suas próprias ferramentas, você não precisa da
imagem: abra o [`data/lotofacil.duckdb`](data/lotofacil.duckdb) em qualquer cliente
do DuckDB.

Tags:

| Tag | O que é |
|---|---|
| `3.0.0` | A versão 3.0.0 com os dados mais recentes publicados para ela: é a dos comandos acima. |
| `3.0.0-c<concurso>` | A versão 3.0.0 com os dados até aquele concurso. É publicada uma única vez e nunca muda: serve para fixar também os dados. |
| `latest` | A versão e os dados mais recentes. |

A [página do pacote](https://github.com/nielsencampos/lotofacil/pkgs/container/lotofacil)
lista as tags publicadas. O Docker continua usando a cópia que já baixou, então
rode `docker pull` com a mesma tag para receber dados mais novos.

O `Dockerfile` fixa todas as versões que usa (a imagem base, o `uv` e, pelo
`uv.lock`, os pacotes Python), e o Dependabot propõe as atualizações. A imagem copia
o arquivo pronto, sem montar o banco: ele só é gravado depois que todos os testes do
dbt passam, e o CI confere se ele bate com o `data/raw/`. O CI monta a imagem em todo
pull request, e o `docker/smoke_test.sh` conversa com ela como um host MCP faria (o
job `docker`). A imagem é publicada pelo `.github/workflows/docker.yml` depois de cada
merge na `main` que mude os dados, o código ou a imagem, então uma atualização dos
dados volta a publicá-la no mesmo fluxo.

## Arquitetura

```
Caixa API --> data/raw/*.json --> transient.raw --> bronze --> silver --> gold --> data/lotofacil.duckdb
       update.sh             load               dbt        dbt        dbt    publish
                                  |-------- dbt/target/build.duckdb ---------|
```

- **Fonte**: `https://servicebus2.caixa.gov.br/portaldeloterias/api/lotofacil/{contest_number}`
  (sem o número do concurso, devolve o sorteio mais recente; um número que
  ainda não existe devolve um erro HTTP).
- **`data/raw/`**: um arquivo JSON por concurso (por exemplo, `data/raw/1.json`,
  `data/raw/2.json`, ...), guardado como a fonte da verdade, bruta e
  versionada. A API não tem um endpoint que liste todos os concursos, então o
  atualizador pergunta à API qual é o último concurso e busca os que faltam, do
  primeiro ainda não salvo até ele. Um erro da API é uma falha, não o fim da
  lista.
- **DuckDB**: o banco é um arquivo, sem servidor para subir. São dois:
  - `dbt/target/build.duckdb` é o arquivo de trabalho, com todas as camadas. O
    `rebuild.sh` o cria do zero, e o git o ignora.
  - `data/lotofacil.duckdb` fica commitado e só tem a silver e a gold (5,8 MB). É
    este que o relatório, os notebooks e o servidor MCP leem. O `lotofacil publish`
    o grava a partir do arquivo de trabalho, depois que todos os testes do dbt
    passam.
- **`transient.raw`**: o JSON de cada concurso, numa coluna `JSON`, com o número do
  concurso como chave. Quem carrega é o Python (`lotofacil load`), não o dbt.
- **dbt (camada bronze)**: uma tabela por atributo do JSON que tem dado de
  verdade, com tipos e nomes em inglês, mas sem regra de negócio, joins ou
  colunas derivadas:
  - `draws`: todos os atributos escalares do JSON (datas, valores, flags,
    etc.). Os campos que não carregam informação (sempre nulos, sempre com o
    mesmo valor ou redundantes com `contest_number`) ficam de fora; os
    motivos estão no cabeçalho de `dbt/models/bronze/draws.sql`.
  - `ball_draws`, `prize_tiers`, `winning_municipalities`: cada uma desaninha
    um dos atributos de lista ou objeto do JSON. `listaDezenas` (redundante
    com `dezenasSorteadasOrdemSorteio`) e as listas que vêm sempre vazias ou
    nulas (`listaDezenasSegundoSorteio`, `listaResultadoEquipeEsportiva`) são
    ignoradas.
  - `ball_names`, `ball_orders` (seeds do dbt): dicionários estáticos, sem
    relação com um concurso específico. Ligam o número da dezena (1 a 25) ao
    nome dela, e a posição no sorteio (1 a 15) ao nome dela. `ball_draws` faz
    join com os dois.
  - `holidays` (seed do dbt): feriados nacionais do Brasil de 2003 até o ano
    que vem, que alimentam a `dim_date`. O arquivo é gerado a partir da
    BrasilAPI (`uv run lotofacil holidays`) e fica commitado, então o build
    não precisa de rede; rode de novo mais ou menos uma vez por ano para
    estender o calendário.
  - `bet_prices` (seed do dbt): o preço da aposta mínima ao longo do tempo,
    identificado pelo primeiro concurso vendido a esse preço, com a fonte de
    cada reajuste. A API não manda o preço; o relatório precisa dele para o
    valor de uma aposta.

  Toda tabela e todo seed da camada bronze tem chave primária, garantida por
  testes do dbt: `not_null` com `unique` ou, nas chaves compostas, com um
  pequeno teste genérico customizado (`unique_combination_of_columns`, em
  `dbt/macros/`), porque o teste `unique` nativo do dbt só cobre uma coluna.
  A camada bronze não tem chaves estrangeiras; a silver tem (veja abaixo).
  Toda tabela e coluna tem descrição em inglês nos arquivos yml do dbt, e o
  `persist_docs` grava essas descrições no banco como comentários de verdade,
  que `duckdb_tables()` e `duckdb_columns()` listam. `transient.raw` não é
  gerenciada pelo dbt, então os comentários dela ficam direto em
  `sql/schema.sql`.

- **dbt (camada silver)**: um esquema estrela construído a partir da camada bronze,
  limpo e renomeado segundo o glossário abaixo.

  ```mermaid
  erDiagram
      dim_contest }o--|| dim_location : dim_location_id
      dim_contest }o--|| dim_date : "draw_dim_date_id"
      dim_contest }o--|| dim_date : "next_draw_dim_date_id"
      fact_contest_summary ||--|| dim_contest : dim_contest_id
      fact_ball_draws }o--|| dim_contest : dim_contest_id
      fact_ball_draws }o--|| dim_draw_position : dim_draw_position_id
      fact_ball_draws }o--|| dim_ball : dim_ball_id
      fact_prize_tiers }o--|| dim_contest : dim_contest_id
      fact_prize_tiers }o--|| dim_prize_tier : dim_prize_tier_id
      fact_winning_municipalities }o--|| dim_contest : dim_contest_id
      fact_winning_municipalities }o--|| dim_location : dim_location_id
  ```

  - **Chaves**: toda dimensão tem uma chave primária `dim_*_id` e todo fato uma
    `fact_*_id`; os fatos só apontam para as dimensões via `dim_*_id` (nada de
    datas soltas ou nomes repetidos). A chave natural de cada tabela continua
    única. Os ids são o próprio número natural quando ele existe
    (`dim_contest_id` = número do concurso, `dim_ball_id` = número da dezena),
    `yyyymmdd` para `dim_date_id`, e um md5 numérico e determinístico da chave
    natural para `dim_location_id` e os `fact_*_id`
    (`dbt/macros/numeric_md5.sql`). Ao contrário do `row_number()`, eles não
    mudam entre um rebuild e outro, e ficam abaixo de 2^53, então JavaScript,
    Excel e ferramentas de BI não arredondam. Cada `fact_*_id` usa só o grão no
    hash (por exemplo, concurso + posição no sorteio, não a dezena), então um
    resultado corrigido não muda o id da linha.
  - **CTEs de importação**: todo modelo traz cada tabela que lê numa CTE
    própria no início do `with` (com o nome da origem e só as colunas
    usadas), e faz os joins e agregações em cima dessas CTEs, nunca em cima
    de um `{{ ref(...) }}` solto num `from`/`join`. Assim cada
    modelo documenta exatamente de quais colunas depende.
  - **`dim_location`** é compartilhada pelos sorteios (local + cidade +
    estado) e pelas apostas ganhadoras (só cidade + estado, com local
    `---NAO SE APLICA---`).
    **`dim_date`** tem uma linha por dia do calendário, do primeiro concurso
    até o `next_draw_date` mais recente, com ano, semestre, trimestre,
    bimestre, mês e semana ISO, nomes de dias e meses em português, e flags,
    inclusive de feriados nacionais (do seed `holidays`).
    A `dim_contest` aponta para ela duas vezes (`draw_dim_date_id`,
    `next_draw_dim_date_id`), uma dimensão com papéis diferentes.
  - **Normalização de texto** (`dbt/macros/normalize_texts.sql`): maiúsculas +
    trim + o `strip_accents()` do DuckDB, com ordinais, travessões e aspas
    curvas trocados por caracteres simples, campos vazios preenchidos com
    `---NAO INFORMADO---`, vendas online (`--`/`XX`, "canal eletrônico")
    padronizadas como `XX`, siglas truncadas `C`/`G` corrigidas para `CE`/`GO`,
    e erros de digitação e variantes conhecidas dos locais de sorteio mapeados
    para 5 nomes canônicos (um local em branco vira `---NAO INFORMADO---`; as
    apostas ganhadoras, que não têm local, recebem `---NAO SE APLICA---`). Um
    teste `accepted_values` em `dim_location.location_nm` falha quando aparece
    um local novo, ainda não mapeado, para que ele seja tratado de forma
    consciente. Os mesmos macros são usados por todos os modelos que mexem
    nessas colunas; senão os joins entre eles deixariam de bater sem nenhum
    aviso.
  - **Glossário** (sufixos de coluna): `_id` chave, `_nbr` número, `_nm`
    nome, `_cd` código, `_dt` data, `_flg` flag booleana, `_desc` descrição,
    `_amt` valor decimal, `_qtty` quantidade inteira, `_pct` percentual
    (0 a 100), `_avg` média decimal.
  - **Tags** permitem selecionar grupos de modelos sem depender da pasta:
    `bronze`, `silver`, `gold`, `dim`, `fact`, `cube`, `similarity`,
    `frequency`, `gap`, `quintet`, `dictionary` (os seeds); por exemplo,
    `dbt run --select tag:dim` ou `dbt build --select tag:silver,tag:fact`.
  - Chaves primárias, únicas e estrangeiras (24, 10 e 11, somando todas as
    camadas) são garantidas por testes do dbt, não por constraints no banco: os
    índices que o DuckDB cria para elas levariam o arquivo commitado de 5,8 MB
    para 18,9 MB. Uma chave quebrada faz o `rebuild.sh` falhar antes de o
    arquivo ser publicado.

- **dbt (camada gold)**: tabelas construídas só a partir da silver e
  pensadas para quem vai ler os dados, não para a modelagem, cada uma
  independente das outras (veja o modelo de dados abaixo). `cube_contest` é
  uma linha larga por concurso, consultada sem joins; `similar_contests` é
  uma ponte de pares de concursos que sortearam quase as mesmas 15 dezenas;
  `ball_frequency` tem uma linha por dezena, com a participação dela nas
  dezenas sorteadas, em percentual, em várias janelas; `ball_gap` tem uma
  linha por dezena, com quantos concursos se passaram desde a última vez que
  ela saiu e como isso se compara com o próprio histórico dela;
  `ball_quintets` tem uma linha por combinação possível de 5 dezenas, com
  quantos concursos sortearam as 5 juntas.

Buscar e montar são passos independentes: o `update.sh` só fala com a API da Caixa
e grava em `data/raw/`; o `rebuild.sh` só lê `data/raw/` e grava os dois arquivos do
banco. Tudo roda na sua máquina via [uv](https://docs.astral.sh/uv/), sem Docker e
sem servidor.

`data/raw/` é a fonte da verdade e nada é incremental: toda execução refaz todas as
tabelas do zero. Dá para apagar os dois arquivos do banco quando quiser; o
`./rebuild.sh` traz os dois de volta.

## Estrutura do projeto

```
data/raw/               JSON brutos baixados da API (1.json, 2.json, ...)
data/lotofacil.duckdb   O banco: silver e gold, gravado pelo lotofacil publish
src/lotofacil/          Pacote Python: cliente da API, busca/carga/publicação, relatório, servidor MCP, CLI
sql/schema.sql          DDL da tabela transient.raw
dbt/                    Projeto dbt Core (modelos bronze + silver + gold, seeds, macros)
Dockerfile              Imagem com o servidor MCP e o arquivo do banco (docker/: os scripts dela e o smoke test)
update.sh               Busca concursos novos para data/raw/
rebuild.sh              lotofacil load + dbt build + lotofacil publish: rebuild completo num passo só
scripts/                Geradores do dicionário de dados e dos notebooks, checagem dos documentos em pt-BR e es-419 com o LanguageTool
tests/                  Testes (pytest) das estatísticas e da formatação do relatório, dos clientes da API e dos feriados (HTTP simulado, sem rede) e do servidor MCP
notebooks/              O relatório de estatísticas passo a passo, um notebook Jupyter por língua (gerados)
docs/assets/            Identidade visual (logo)
docs/DATA_DICTIONARY.md Todas as tabelas e colunas, gerado a partir dos yml do dbt
docs/report/            O relatório de estatísticas (gerado pelo lotofacil report, publicado pelo Pages)
docs/SESSION_PROMPT.md  Prompt para colar no começo de uma sessão com um assistente de IA
CLAUDE.md               Regras do projeto para assistentes de IA
.claude/skills/         Skills de revisão para assistentes de IA (ponytail-review, ponytail-audit)
.pre-commit-config.yaml Checagens que rodam a cada commit e no CI
.github/workflows/      CI (lint, text, dbt, docker), Pages, a imagem Docker, a atualização manual dos dados
.actrc                  Fixa a imagem do runner para rodar o CI localmente com act
.env                    Configurações locais, opcional (no .gitignore)
```

## Requisitos

- [uv](https://docs.astral.sh/uv/) (roda o pipeline em Python e o dbt). O DuckDB vem
  como pacote Python, sem mais nada para instalar.
- Docker, só para usar a [imagem Docker](#imagem-docker) ou o
  [`act`](#rodando-localmente-com-o-act).

## Primeiros passos

O banco está no repositório, então, logo depois do clone, o `data/lotofacil.duckdb` já
pode ser lido pelo relatório, pelos notebooks, pelo servidor MCP ou por qualquer
cliente do DuckDB. Para trazer concursos novos e montar o banco de novo:

1. Busque os concursos novos:

   ```bash
   ./update.sh
   ```

   Pergunta à API qual é o último concurso e baixa todos os que ainda não
   estão em `data/raw/` (a partir do 1, na primeira vez). Um concurso que a
   API ainda não publicou por completo (sem o rateio dos prêmios, as cidades
   ganhadoras ou a data do próximo sorteio, por exemplo) fica para a próxima
   execução, e um erro da API faz o comando falhar, em vez de parecer que não
   há nada novo. Rode de novo quando quiser para pegar os concursos sorteados
   depois (veja [Atualizando os dados](#atualizando-os-dados)).

2. Monte todas as camadas e publique o banco:

   ```bash
   ./rebuild.sh
   ```

   Carrega todos os JSON de `data/raw/` num arquivo de trabalho novo, roda o
   `dbt build` (seeds, modelos e testes) e, só se todos os testes passarem, grava a
   silver e a gold em `data/lotofacil.duckdb`. Se algo falhar, o arquivo publicado
   fica como estava. Pode rodar de novo quando quiser.

   Os bytes do arquivo publicado mudam a cada execução, mesmo quando as tabelas não
   mudam. Se você não mexeu em dados, modelos nem descrições, desfaça a mudança com
   `git restore data/lotofacil.duckdb` em vez de fazer commit dela.

As configurações (caminhos, endereços das APIs, língua do servidor MCP) têm valores
padrão que já funcionam. Para mudar alguma, copie o `.env.example` para `.env`, que
está no `.gitignore`.

> [!NOTE]
> **Atualizando para a versão 3.0.0?** O DuckDB entrou no lugar do PostgreSQL, então o
> projeto não usa mais contêiner nem servidor de banco. Remova o que a versão antiga
> deixou: rode `docker compose down -v` antes de atualizar o código ou, se já atualizou,
> apague à mão o contêiner `db` e o volume `pgdata` (`docker ps -a` e `docker volume ls`
> mostram os nomes deles). Nada se perde: tudo vem de `data/raw/`.
>
> O `load.sh`, o `lotofacil init-db` e o papel `lotofacil_reader` não existem mais, e as
> linhas `POSTGRES_*` e `MCP_POSTGRES_PASSWORD` do `.env` são ignoradas. A imagem Docker
> não serve mais um PostgreSQL na porta 5432: ela só tem o servidor MCP.

## Referência da CLI

O `update.sh` e o `rebuild.sh` cobrem os casos comuns, mas cada
passo também pode ser chamado direto com `uv run lotofacil <comando>`:

```bash
uv run lotofacil update                         # busca concursos novos + carrega tudo o que está em data/raw/
uv run lotofacil update --skip-load             # só busca concursos novos (o que o update.sh roda)

uv run lotofacil fetch --contest 3783           # busca um concurso específico
uv run lotofacil fetch --start 3700 --end 3783  # busca um intervalo
uv run lotofacil fetch --latest                 # busca só o concurso mais recente

uv run lotofacil load                           # carrega todos os JSON de data/raw/ no arquivo de trabalho
uv run lotofacil publish                        # grava a silver e a gold, como o dbt montou, em data/lotofacil.duckdb
uv run lotofacil publish --check                # não grava nada; falha se as tabelas dos dois arquivos forem diferentes

uv run lotofacil holidays                       # refaz dbt/seeds/holidays.csv a partir da BrasilAPI

uv run lotofacil report                         # gera o relatório de estatísticas a partir da gold

uv run --extra mcp lotofacil mcp                # serve a gold e a silver a um host MCP por stdio
```

## Modelo de dados

| Camada  | Modelo                      | Grão                                         | Chave primária                        |
|---------|-----------------------------|----------------------------------------------|---------------------------------------|
| raw     | `transient.raw`             | uma linha por concurso (JSON)                | `contest_number`                      |
| bronze  | `draws`                     | uma linha por concurso, só atributos escalares, tipados | `contest_number`           |
| bronze  | `ball_draws`                | uma linha por concurso x posição no sorteio (1-15), tipada | `(contest_number, draw_order)` |
| bronze  | `prize_tiers`               | uma linha por concurso x faixa de prêmio, tipada | `(contest_number, prize_tier_number)` |
| bronze  | `winning_municipalities`    | uma linha por concurso x município ganhador, tipada | `(contest_number, winner_index)` |
| bronze  | `ball_names` (seed)         | estática: uma linha por dezena (1-25)        | `number`                              |
| bronze  | `ball_orders` (seed)        | estática: uma linha por posição no sorteio (1-15) | `draw_order`                     |
| bronze  | `holidays` (seed)           | estática: uma linha por feriado nacional     | `holiday_date`                        |
| bronze  | `bet_prices` (seed)         | estática: uma linha por preço da aposta mínima | `first_contest_number`              |
| silver  | `dim_contest`               | uma linha por concurso                       | `dim_contest_id` (= número do concurso) |
| silver  | `dim_location`              | uma linha por (local, cidade, estado)        | `dim_location_id` (md5 numérico)      |
| silver  | `dim_date`                  | uma linha por dia do calendário              | `dim_date_id` (`yyyymmdd`)            |
| silver  | `dim_ball`                  | uma linha por dezena (1-25)                  | `dim_ball_id`                         |
| silver  | `dim_draw_position`         | uma linha por posição no sorteio (1-15)      | `dim_draw_position_id`                |
| silver  | `dim_prize_tier`            | uma linha por faixa de prêmio (5)            | `dim_prize_tier_id` (= acertos, 11-15) |
| silver  | `fact_contest_summary`      | uma linha por concurso (medidas de dinheiro) | `fact_contest_summary_id`             |
| silver  | `fact_ball_draws`           | uma linha por concurso x posição no sorteio  | `fact_ball_draw_id`                   |
| silver  | `fact_prize_tiers`          | uma linha por concurso x faixa de prêmio     | `fact_prize_tier_id`                  |
| silver  | `fact_winning_municipalities` | uma linha por concurso x município ganhador | `fact_winning_municipality_id`       |

A gold é a camada de consumo: tabelas pensadas para leitura, construídas só
a partir da silver, sem nenhuma chave além da natural.

| Camada  | Modelo                      | Grão                                         | Chave primária                        |
|---------|-----------------------------|----------------------------------------------|---------------------------------------|
| gold    | `cube_contest`              | uma linha por concurso, tudo num lugar só    | `contest_nbr`                         |
| gold    | `similar_contests`          | uma linha por par de concursos com 13+ dezenas em comum | `(contest_a_nbr, contest_b_nbr)` |
| gold    | `ball_frequency`            | uma linha por dezena (1-25)                  | `ball_nbr`                            |
| gold    | `ball_gap`                  | uma linha por dezena (1-25)                  | `ball_nbr`                            |
| gold    | `ball_quintets`             | uma linha por combinação possível de 5 dezenas | `(ball_1_nbr .. ball_5_nbr)`        |

Todas as colunas de todas as tabelas estão descritas no
[dicionário de dados](docs/DATA_DICTIONARY.pt-BR.md), gerado a partir dos yml
do dbt.

`cube_contest` traz a data e o local do sorteio, as dezenas sorteadas em dois
arrays de inteiros (`balls_draw_order`, na ordem em que saíram, e
`balls_sorted`, em ordem numérica), os ganhadores e o prêmio de cada faixa
(de `tier_15_*` a `tier_11_*`), os municípios ganhadores da faixa de 15
acertos (`tier_15_winning_locations`, uma lista de structs; a fonte não diz a
faixa, mas a lista só existe nos concursos com ganhador de 15 acertos, e as
faixas de 11 a 14 não têm dado de local) e as medidas de dinheiro, entre
elas o preço da aposta quando o concurso foi vendido (`bet_price_amt`). Como a
soma dos ganhadores desses municípios nem sempre bate com o
`tier_15_winner_qtty` na fonte (79 concursos divergem), os dois aparecem
como vieram, sem reconciliação.

`similar_contests` encontra concursos cujas 15 dezenas sorteadas batem
quase ou totalmente com as de outro concurso, com `contest_a_nbr` sempre o
mais antigo. O corte é de 13+ dezenas em comum, e não a faixa mais baixa de
prêmio (11): dois concursos quaisquer já têm cerca de 9 dezenas em comum por
acaso, então 11+ já são cerca de 11% dos ~7,5 milhões de pares possíveis
(cerca de 789 mil deles), o que não é parecido de verdade, enquanto 13+ é uma
cauda de cerca de 11 mil pares que vale a pena olhar (até o concurso 3861,
10.819 têm 13 em comum e 369 têm 14; nenhum tem as 15 por enquanto, contra
cerca de 2,3 esperados por acaso, e o relatório compara os dois). O teste
singular `similar_contests_no_identical_draws` avisa, sem quebrar o build,
quando um par tiver as 15 iguais. A data do sorteio, o local
(`location_nm`/`city_nm`/`state_cd`) e as informações de ganhadores de 15
acertos (`tier_15_winner_qtty`, `tier_15_winning_municipality_qtty`,
`tier_15_winning_locations`) aparecem por concurso
(`contest_a_*`/`contest_b_*`), do mesmo jeito que no `cube_contest`, então o
par se lê sem precisar de join com ele.

`ball_frequency` traz, por dezena, a participação dela nas dezenas sorteadas
(não nos concursos) em janelas cumulativas pela ordem dos sorteios: o
último concurso (`last_contest_pct`, que só pode ser 0 ou 100/15 = 6,6667,
já que um sorteio escolhe 15 das 25 dezenas), e os últimos 2, 3, 5, 10, 15 e
25 concursos tomados juntos (`last_2_contests_pct` são os 2 últimos
concursos somados, não só o penúltimo; o mesmo vale até
`last_25_contests_pct`). Além disso, o último 1, 2, 3, 5 e 10 anos de
calendário contados a partir do sorteio mais recente (de `last_1_year_pct` a
`last_10_years_pct`) e o histórico completo (`total_pct`). Os 25 percentuais
de cada janela sempre somam 100.

`ball_gap` traz, por dezena, o `current_gap_qtty` (concursos desde a última
aparição; 0 se ela saiu no concurso mais recente) ao lado do `max_gap_qtty`
e do `avg_gap_avg` (o maior intervalo e o intervalo médio que ela já teve
entre duas aparições seguidas). Eles só descrevem o passado: um intervalo longo
não aumenta a chance de a dezena sair no próximo concurso. `max_gap_qtty`/`avg_gap_avg` só contam
intervalos já encerrados, então uma dezena pode estar batendo o próprio recorde
(`current_gap_qtty` maior que o próprio `max_gap_qtty`) até esse intervalo
terminar.

`ball_quintets` tem uma linha para cada combinação possível de 5 das 25
dezenas (C(25,5) = 53.130), com `together_qtty`/`together_pct`: quantos
concursos sortearam as 5 juntas e qual parcela do total eles representam. São 5, e não 2,
porque dois sorteios de 15 entre 25 sempre têm pelo menos 15 + 15 - 25 = 5
dezenas em comum (um piso matemático, não coincidência). Isso torna os
~5,65% de chance por concurso de uma quina específica uma unidade mais
interessante do que os ~35% de um par (quase uniforme entre os 300 pares,
praticamente ruído). Todas as combinações estão lá, até as que nunca
aconteceram (`together_qtty = 0`), não só as observadas.

## Notebooks

A pasta `notebooks/` refaz o relatório de estatísticas passo a passo, um
notebook por língua (`report.en.ipynb`, `report.pt-BR.ipynb`,
`report.es-419.ipynb`). Para cada seção do relatório, ele mostra a consulta à
camada gold, a tabela que ela devolve e os mesmos números, tabelas e gráficos,
calculados pelas próprias funções do relatório; uma célula confere que eles
batem com o `uv run lotofacil report`. Depois do relatório vem uma consulta
para cada tabela silver e gold, com a descrição da tabela e das colunas vinda
dos arquivos yml do dbt. Os notebooks ficam no repositório com as saídas, então
dá para lê-los no GitHub, onde só as tabelas interativas (do itables, que
precisam do Jupyter) não aparecem.

```bash
uv sync --group notebook
uv run jupyter lab               # depois abra notebooks/report.pt-BR.ipynb, .en ou .es-419
```

Eles leem o `data/lotofacil.duckdb`. Os notebooks são escritos pelo
`scripts/notebooks.py`: as células de código ficam nele mesmo, o Markdown no
`scripts/notebooks.pt-BR.toml` (e no `.en` e no `.es-419`), e as descrições das
tabelas vêm dos arquivos yml do dbt. Mude esses arquivos, não os `.ipynb`, e
depois reescreva e rode os três:

```bash
uv run python scripts/notebooks.py           # lê o data/lotofacil.duckdb
uv run python scripts/notebooks.py --check   # o que o pre-commit roda: não precisa de banco
```

`pandas` e `itables` (tabelas paginadas e pesquisáveis) fazem parte do grupo
`notebook`.

Duas armadilhas ao explorar o banco a partir de um notebook:

- Abra o arquivo com `duckdb.connect("data/lotofacil.duckdb", read_only=True)`.
  Vários processos podem ler ao mesmo tempo, mas uma única conexão aberta para
  escrita bloqueia todos os outros, inclusive o servidor MCP.
- O `update.sh` e o `rebuild.sh` sincronizam com `uv sync --inexact`, então não
  removem o grupo `notebook`; um `uv sync` puro remove.

## Lint

```bash
uv run pre-commit install           # uma vez: roda as checagens a cada commit
uv run pre-commit run --all-files   # roda em todo o repositório
```

Os hooks usam as versões fixadas no `uv.lock`, então o Dependabot as mantém
atualizadas:

- **codespell** confere a ortografia em inglês no código, nos comentários e
  na documentação. Os arquivos em português e em espanhol (`*.pt-BR.*`,
  `*.es-419.*`) ficam de fora, porque o dicionário dele só tem inglês.
- **Ruff** faz o lint e a formatação do Python, com linhas de até 100
  caracteres, inclusive das células de código de `notebooks/`. `data/` (JSON
  brutos) fica de fora.
- **sqlfluff** faz o lint dos modelos e testes do dbt (dialeto DuckDB,
  templater jinja com as funções nativas do dbt, então não precisa de banco):
  palavras-chave em minúsculas, `as` explícito nos aliases, 100 colunas.
  `uv run sqlfluff fix <arquivo>` corrige a maioria dos casos. Os laços Jinja que
  ele não consegue formatar ficam cercados por `-- noqa: disable=...`;
  `dbt/macros/` não passa pelo lint.

Os textos em português e em espanhol (`*.pt-BR.md`, `*.es-419.md`,
`*pt-BR.toml` e `*es-419.toml`) passam por uma checagem de gramática e ortografia
com o [LanguageTool](https://languagetool.org), já que o codespell só
conhece inglês. Ele precisa de Java 17 ou mais recente, então roda no CI e
sob demanda, não a cada commit:

```bash
scripts/languagetool.sh --background   # baixa o LanguageTool 6.6 em .cache/ uma vez e sobe o servidor
uv run python scripts/check_text.py    # confere todos os .md e .toml em pt-BR e es-419
```

O `scripts/text_check.toml` lista o que o LanguageTool erra aqui (nomes de
ferramentas, jargão de desenvolvimento como `commit` e `join`), cada item
com o motivo, em comum ou por língua. O espanhol passa pelo `es` do
LanguageTool, que não tem variante latino-americana. Só entram ali falsos positivos, nunca um erro de verdade. Se a
porta 8081 estiver ocupada, defina `LANGUAGETOOL_PORT` para o servidor e
`LANGUAGETOOL_URL` para a checagem.

## CI

O `.github/workflows/ci.yml` roda em todo pull request e em todo push na
`main`. Todos os jobs, menos o `docker`, instalam com `uv sync --locked` (o `lint` e o `dbt`
acrescentam o extra `mcp`, e o `dbt`, o grupo `notebook`), então uma mudança no `pyproject.toml` sem o
`uv.lock` correspondente falha logo de cara.

- **`lint`**: `uv run pre-commit run --all-files` (codespell, Ruff, sqlfluff,
  a checagem do dicionário de dados e a dos notebooks: as células batem com o
  `scripts/notebooks.py`, todas as células de código rodaram sem erro e
  nenhuma saída tem um caminho local), depois `uv run pytest`.
- **`text`**: sobe o LanguageTool (guardado em cache entre as execuções) e
  confere os documentos em português e em espanhol com o `scripts/check_text.py`.
- **`dbt`**: monta e testa todas as camadas a partir dos JSON já commitados em
  `data/raw/` (sem chamar a API da Caixa), confere com o `lotofacil publish --check`
  se o `data/lotofacil.duckdb` commitado tem as mesmas tabelas e depois roda o
  `uv run pytest -m database` (as tools e os limites do servidor MCP contra o banco
  real), o `lotofacil report --check`, para que o relatório commitado sempre bata
  com os dados, e, por fim, o `scripts/notebooks.py`, que roda os três notebooks
  do relatório do começo ao fim e falha em qualquer erro (as saídas não são
  comparadas).
- **`docker`**: monta a [imagem Docker](#imagem-docker) e roda o
  `docker/smoke_test.sh`, uma conversa MCP por stdio com o contêiner. Nada é
  publicado.

A imagem é publicada no GitHub Packages pelo `.github/workflows/docker.yml`
depois de um merge na `main` que mude os dados, o código ou a imagem. Também dá
para rodar esse workflow à mão pela aba Actions, mas só na `main`: em qualquer
outra branch ele não publica nada.

Quando o `docs/report/` muda na `main`, ele é publicado no GitHub Pages pelo
`.github/workflows/pages.yml`.

### Atualizando os dados

Os concursos novos entram à mão, a partir de uma máquina no Brasil:

```bash
./update.sh                      # busca os concursos novos para data/raw/
./rebuild.sh                     # monta, testa e publica o data/lotofacil.duckdb
uv run lotofacil report          # gera o docs/report/ de novo
uv run python scripts/notebooks.py   # roda os notebooks/ de novo
```

Depois, faça commit de `data/raw/`, `data/lotofacil.duckdb`, `docs/report/` e `notebooks/`
numa branch e abra um pull request; o Pages publica o relatório quando o pull request
entrar na `main`. Faça commit do arquivo do banco uma vez só por atualização: cada versão
dele soma de 0,2 a 0,35 MB ao histórico do git.

> [!NOTE]
> **A atualização agendada está desligada.** A versão 1.2.0 trouxe o
> `.github/workflows/update-data.yml` para fazer tudo isso no GitHub todo dia,
> mas a API da Caixa responde **`403 Forbidden`** aos runners do GitHub. Um
> teste de diagnóstico mostrou que o firewall da Azion na frente do
> `caixa.gov.br` os bloqueia pela origem: até a página inicial do site
> responde 403, cabeçalhos de navegador não mudam nada, e a mesma chamada
> feita de uma máquina no Brasil responde 200. Por isso o workflow só roda à
> mão e está desativado nas configurações de Actions. Um runner próprio, um
> proxy no Brasil ou um espelho da API mantido por terceiros contornariam o
> bloqueio; nenhum é usado, o último porque o `data/raw/` precisa ser
> exatamente o que a Caixa mandou.

O workflow continua no repositório caso isso mude. Ativado e disparado pela
aba Actions, ele busca os concursos novos, monta e testa tudo do mesmo jeito
que o job `dbt`, gera o relatório de novo, roda de novo os notebooks e abre um pull request
`data/contest-<número>` com merge automático. Ele para se ainda houver um pull
request `data/*` aberto e nunca faz push na `main`. Ele abre o pull request
com o token de um aplicativo do GitHub (um GitHub App), porque eventos feitos
com o `GITHUB_TOKEN` não disparam outros workflows e o CI não rodaria nele. A
configuração, feita uma vez:

- Um aplicativo com leitura e escrita em `Contents` e `Pull requests`,
  instalado só neste repositório, com o ID de cliente na variável de Actions
  `UPDATER_APP_CLIENT_ID` e uma chave privada no segredo
  `UPDATER_APP_PRIVATE_KEY`.
- `Allow auto-merge` (e `Automatically delete head branches`) ligados nas
  configurações do repositório.
- Uma regra na `main` (um `ruleset`, na tela do GitHub) exigindo as
  verificações `lint`, `text`, `dbt` e `docker`.

### Publicando uma versão

1. Numa branch, troque a versão no `pyproject.toml`, no `dbt/dbt_project.yml` e nas
   tags da seção [Imagem Docker](#imagem-docker) do README, nas três línguas (o
   `tests/test_readme.py` falha se alguma ficar para trás). Depois rode `uv lock`,
   que atualiza a versão do próprio projeto no `uv.lock`.
2. Abra um pull request só com isso e faça o merge quando o CI passar. Deixe esse
   passo por último: uma imagem `<versão>-c<concurso>` é publicada uma única vez,
   então o que entrar depois dela só ganha uma tag fixa com uma versão nova ou um
   concurso novo.
3. Espere o workflow `Docker image` terminar na `main`. Até lá, os
   comandos do README apontam para uma tag que ainda não existe.
4. Confira na
   [página do pacote](https://github.com/nielsencampos/lotofacil/pkgs/container/lotofacil)
   se `<versão>`, `<versão>-c<concurso>` e `latest` estão lá.
5. Crie uma tag anotada `v<versão>` nesse commit da `main` e faça o push dela.
6. Publique a release no GitHub a partir da tag, com o título `v<versão> — <resumo>` e
   as notas em inglês, português e espanhol: as novidades, o que fazer ao atualizar e o
   link de comparação com a versão anterior.

### Rodando localmente com o `act`

O [`act`](https://github.com/nektos/act) roda workflows do GitHub Actions
localmente no Docker, para validar mudanças no CI antes do push:

```bash
act -l              # lista os jobs que o act encontra
act -j lint
act -j dbt
```

O `.actrc` fixa a imagem do runner (`catthehacker/ubuntu:act-latest`) para o
`act` não perguntar qual usar. As imagens do `act` trazem Node.js porque a
maioria das GitHub Actions (como a `actions/checkout`) é escrita em JS; isso
é esperado, não sinal de configuração errada.

## Dependabot

O `.github/dependabot.yml` mantém três ecossistemas atualizados toda semana:
`uv` (`pyproject.toml` e `uv.lock` juntos), `github-actions` (`.github/workflows/`)
e `docker` (as imagens que servem de base para o `Dockerfile`). Ele roda na
infraestrutura do próprio GitHub, não no CI.

Também dá para simular uma rodada localmente com a
[Dependabot CLI](https://github.com/dependabot/cli) (também baseada em
Docker, como o `act`), que foi como se descobriu que as versões de
`actions/checkout`/`astral-sh/setup-uv` no `ci.yml` estavam desatualizadas:

```bash
export LOCAL_GITHUB_ACCESS_TOKEN=$(gh auth token)
dependabot update github_actions <owner>/<repo> --local .
```

O `--local .` aponta para o diretório de trabalho em vez de clonar o repo,
então considera mudanças ainda não commitadas. Ele mostra o PR que *abriria*,
sem abrir de verdade.

## Como contribuir

Issues e pull requests são bem-vindos. Veja o
[CONTRIBUTING.pt-BR.md](CONTRIBUTING.pt-BR.md) para o fluxo de trabalho, o
[CODE_OF_CONDUCT.pt-BR.md](CODE_OF_CONDUCT.pt-BR.md) para o comportamento
esperado e o [SECURITY.pt-BR.md](SECURITY.pt-BR.md) para relatar uma
vulnerabilidade de forma privada.

## Apoie

O projeto é livre e de código aberto. Se ele foi útil para você, dá para
apoiar pelo GitHub:
[♥ Patrocinar no GitHub](https://github.com/sponsors/nielsencampos)

## Licença

MIT; veja o [LICENSE](LICENSE).

---

Feito com o [Claude Code](https://claude.ai/code), da [Anthropic](https://anthropic.com).
