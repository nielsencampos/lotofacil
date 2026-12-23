<p align="center">
  <img src="docs/assets/logo-wordmark.svg" alt="Logo de lotofacil: una cuadrícula de 5x5 con 25 bolas, 15 de ellas encendidas, junto al nombre, el lema Data pipeline and statistics, Lotofácil, y Python, dbt, DuckDB y MCP" width="480">
</p>

# lotofacil

[English](README.md) · [Português (Brasil)](README.pt-BR.md) · **Español (Latinoamérica)**

[![CI](https://github.com/nielsencampos/lotofacil/actions/workflows/ci.yml/badge.svg)](https://github.com/nielsencampos/lotofacil/actions/workflows/ci.yml)
![Python 3.12+](https://img.shields.io/badge/python-3.12+-blue.svg)
![dbt](https://img.shields.io/badge/dbt-1.12+-FF694B.svg?logo=dbt&logoColor=white)
![DuckDB 2.0+](https://img.shields.io/badge/DuckDB-2.0+-FFF000.svg?logo=duckdb&logoColor=black)
[![Ruff](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/astral-sh/ruff/main/assets/badge/v2.json)](https://github.com/astral-sh/ruff)
[![uv](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/astral-sh/uv/main/assets/badge/v0.json)](https://github.com/astral-sh/uv)
![Claude](https://img.shields.io/badge/Claude-claude--code-D97757?logo=anthropic&logoColor=white)

Estadística descriptiva de la Lotofácil, una lotería brasileña: pipeline dbt medallion en DuckDB, informe trilingüe y servidor MCP de solo lectura.

> [!IMPORTANT]
> **Un proyecto de estudio, no una forma de ganar.** Es un proyecto de ingeniería de datos
> y estadística descriptiva, hecho para investigar y aprender. No predice resultados ni
> mejora las probabilidades de nadie: cada sorteo es independiente de los anteriores.
>
> Una apuesta simple elige 15 de los 25 números, y hay C(25,15) = 3,268,760 sorteos
> posibles, así que la probabilidad de acertar los 15 es de 1 en 3,268,760. Las
> probabilidades de cada categoría de premio:
>
> | Aciertos | Probabilidad por apuesta simple |
> |---------:|--------------------------------:|
> | 15       | 1 en 3,268,760                  |
> | 14       | 1 en ~21,792                    |
> | 13       | 1 en ~692                       |
> | 12       | 1 en ~60                        |
> | 11       | 1 en ~11.4                      |
>
> Hay que jugar con responsabilidad: la lotería es solo para mayores de edad (18+), conviene
> apostar únicamente lo que uno puede permitirse perder y buscar ayuda si deja de ser un
> pasatiempo.

El proyecto obtiene los resultados de los sorteos de la API pública de la Caixa, guarda
las respuestas sin procesar en JSON, las carga en DuckDB y las modela con dbt: una
capa `bronze` con tipos, una capa `silver` en esquema estrella (dimensiones y hechos) y
una capa `gold` de cinco tablas pensadas para quien va a leer los datos (un cubo ancho
por concurso, similitud entre concursos, frecuencia de los números, ausencia de los
números y quintetos de números). Los próximos pasos están en
[ROADMAP.es-419.md](ROADMAP.es-419.md).

## Informe de estadísticas

El [informe de estadísticas](https://nielsencampos.github.io/lotofacil/es-419/)
([in English](https://nielsencampos.github.io/lotofacil/),
[em português](https://nielsencampos.github.io/lotofacil/pt-br/)) está escrito para
quienes no programan. Revisa si los sorteos parecen justos (frecuencia de los números,
pares e impares, suma de los números y rachas, con la corrección de Holm), compara
las probabilidades con los ganadores informados en cada categoría, muestra qué parte del
dinero recaudado vuelve en premios y cuánto devuelve una apuesta, y compara los
concursos parecidos con lo que se esperaría por azar.

Solo lee las tablas de gold y no necesita conexión a la red:

```bash
uv run lotofacil report           # genera docs/report/index.html (inglés), pt-br/ y es-419/
uv run lotofacil report --check   # lo que corre el CI: falla si el informe guardado en el repositorio está desactualizado
```

El informe se guarda en el repositorio, así que cada actualización de
los datos queda reflejada en él, y un workflow de GitHub Pages
(`.github/workflows/pages.yml`) publica `docs/report/`. Sus textos están en
`src/lotofacil/report/texts/` (un archivo TOML por idioma) y sus cálculos, con pruebas en
`tests/`, en `src/lotofacil/report/`.

## Servidor MCP

`lotofacil mcp` permite que un host MCP (Claude Desktop, Claude Code, un IDE) consulte
las tablas de gold y silver, en modo de solo lectura, mediante el
[Model Context Protocol](https://modelcontextprotocol.io). Se comunica por stdio, así
que no deja ningún puerto escuchando, y solo necesita el extra `mcp`: la base de datos
ya viene en el repositorio.

```bash
uv sync --extra mcp
```

Después hay que registrarlo en el host, con la ruta de esta carpeta. En Claude Code:

```bash
claude mcp add lotofacil -- uv run --directory /ruta/a/lotofacil --extra mcp lotofacil mcp
```

En Claude Desktop, el mismo comando va en `claude_desktop_config.json`:

```json
{
  "mcpServers": {
    "lotofacil": {
      "command": "uv",
      "args": ["run", "--directory", "/ruta/a/lotofacil", "--extra", "mcp", "lotofacil", "mcp"]
    }
  }
}
```

Sin clonar el repositorio, la
[imagen de Docker](#imagen-de-docker) ejecuta el mismo servidor con la base de datos
adentro.

Lo que ofrece:

- **Tools**: `describe_tables`, `read_table` (una tabla, con columnas, filtros y orden,
  hasta 500 filas), `get_contest`, `ball_stats`, `similar_contests`, `quintet_count`,
  `report_tests` (las pruebas de imparcialidad del informe, con los valores p ajustados
  por Holm) y `query_sql` (un `select` propio del host sobre gold y silver, para lo que
  las otras no responden).
- **Prompts**, en el idioma de `MCP_LANGUAGE`, que una persona elige en el host:
  `describe_contest`, `explain_report_section` (una sección del informe de
  estadísticas), `sales_vs_prize` (la recaudación frente al premio acumulado, el día de
  la semana y los feriados) y `check_a_claim` (una afirmación sobre sorteos pasados,
  verificada como una prueba planteada de antemano y corregida por el número de
  comparaciones). Todos piden descripción o validación, nunca una predicción.
- **Resources**: `lotofacil://rules` (las reglas básicas y los límites conocidos de los
  datos), `lotofacil://schema/gold` y `lotofacil://schema/silver` (todas las tablas y
  columnas, con su descripción).

Abre `data/lotofacil.duckdb`, que tiene gold y silver y nada más, en modo de solo
lectura y con un límite de 5 segundos por consulta. DuckDB queda sin acceso a cualquier
otro archivo, a la red y a las extensiones, y con su configuración bloqueada, así que
una consulta no puede aflojar nada de eso.

`query_sql` no busca palabras prohibidas en el texto del SQL. Es DuckDB quien dice si el
texto es una sola consulta, y el límite de 500 filas se aplica sobre el resultado, sea
cual sea el texto. La consulta se ejecuta en un proceso aparte, con límites que impone
el sistema operativo, porque la configuración de DuckDB no contiene el tiempo ni la
memoria en todos los casos: una sola llamada a una función puede dormir más allá del
límite de tiempo o reservar más memoria que la permitida. En Linux, el sistema limita el
espacio de direcciones del proceso (2 GB), el tiempo de CPU y el tamaño de cualquier
archivo que escriba (cero). macOS no aplica el límite del espacio de direcciones y
Windows no tiene ninguno de estos límites, así que ahí el límite de memoria es más
débil. En todos los sistemas, el servidor termina el proceso cuando se acaba el tiempo.
`tests/test_mcp_server.py` intenta contra la base real todos los desvíos que conoce. Con
SQL libre, el modelo del host puede calcular cualquier cosa, así que ahí las reglas
básicas son un consejo para el host, no algo que el servidor garantice.

`MCP_LANGUAGE` (`en`, `pt-BR` o `es-419`), en el entorno o en el `.env`, define el idioma
de las descripciones de tablas y columnas. Los textos que lee el modelo del host
incluyen las reglas básicas: las frecuencias y las ausencias describen el pasado y no
dicen nada sobre el próximo sorteo. El código está en `src/lotofacil/mcp_server/` y las
pruebas en `tests/test_mcp_server.py` y en `tests/test_mcp_contract.py`, que revisa solo
lo que ve un host MCP, sea cual sea el motor de base de datos; los próximos pasos están
en el [ROADMAP](ROADMAP.es-419.md).

## Imagen de Docker

La imagen `ghcr.io/nielsencampos/lotofacil` contiene el servidor MCP y el archivo de la
base de datos que está en el repositorio, `data/lotofacil.duckdb`. No hay nada que
instalar ni construir después del pull; solo hace falta Docker. En cambio, para ejecutar
el proyecto desde un clon no se necesita Docker.

Se comunica por stdio. El `-i` es obligatorio: sin él, el contenedor no
recibe stdin y el servidor no escucha al host.

```bash
docker run -i --rm ghcr.io/nielsencampos/lotofacil:3.0.0 mcp
```

En Claude Code:

```bash
claude mcp add lotofacil -- docker run -i --rm ghcr.io/nielsencampos/lotofacil:3.0.0 mcp
```

En Claude Desktop (`claude_desktop_config.json`):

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

Un `-e MCP_LANGUAGE=es-419` (o `pt-BR`) antes del nombre de la imagen define el
idioma de las descripciones, y `--rm` descarta el contenedor cuando el host lo cierra.

Para consultar las tablas con tus propias herramientas no necesitas la imagen: abre
[`data/lotofacil.duckdb`](data/lotofacil.duckdb) con cualquier cliente de DuckDB.

Etiquetas:

| Etiqueta | Qué es |
|---|---|
| `3.0.0` | La versión 3.0.0 con los datos más recientes publicados para ella: es la de los comandos de arriba. |
| `3.0.0-c<concurso>` | La versión 3.0.0 con los datos hasta ese concurso. Se publica una sola vez y nunca cambia: sirve para fijar también los datos. |
| `latest` | La versión y los datos más recientes. |

La [página del paquete](https://github.com/nielsencampos/lotofacil/pkgs/container/lotofacil)
muestra las etiquetas publicadas. Docker sigue usando la copia que ya descargó, así
que ejecuta `docker pull` con la misma etiqueta para recibir datos más nuevos.

El `Dockerfile` fija todas las versiones que usa (la imagen base, `uv` y, mediante
`uv.lock`, los paquetes de Python), y Dependabot propone sus actualizaciones. La imagen
copia el archivo ya listo, sin construir la base de datos: ese archivo solo se escribe
después de que pasan todas las pruebas de dbt, y el CI verifica que coincida con
`data/raw/`. El CI construye la imagen en cada pull request, y `docker/smoke_test.sh` se
comunica con ella como lo haría un host MCP (el job `docker`).
`.github/workflows/docker.yml` publica la imagen después de cada merge a `main` que
cambie los datos, el código o la imagen, así que una actualización de los datos la
vuelve a publicar en el mismo flujo.

## Arquitectura

```
Caixa API --> data/raw/*.json --> transient.raw --> bronze --> silver --> gold --> data/lotofacil.duckdb
       update.sh             load               dbt        dbt        dbt    publish
                                  |-------- dbt/target/build.duckdb ---------|
```

- **Fuente**: `https://servicebus2.caixa.gov.br/portaldeloterias/api/lotofacil/{contest_number}`
  (sin el número de concurso devuelve el último sorteo; un número de concurso que no
  existe devuelve un error HTTP).
- **`data/raw/`**: un archivo JSON por concurso (por ejemplo, `data/raw/1.json`,
  `data/raw/2.json`, ...), que se conserva como la fuente de verdad, sin procesar y
  versionada. No hay un endpoint que liste todos los concursos, así que el actualizador
  le pide a la API el último concurso y descarga los que faltan, desde el primero que
  aún no está guardado hasta ese. Un error de la API es una falla, no el final de la lista.
- **DuckDB**: la base de datos es un archivo, sin ningún servidor que levantar. Hay dos:
  - `dbt/target/build.duckdb` es el archivo de trabajo, con todas las capas.
    `rebuild.sh` lo crea desde cero y git lo ignora.
  - `data/lotofacil.duckdb` está en el repositorio y solo tiene silver y gold (5.8 MB).
    Es el que leen el informe, los notebooks y el servidor MCP. `lotofacil publish` lo
    escribe a partir del archivo de trabajo, después de que pasan todas las pruebas de
    dbt.
- **`transient.raw`**: el JSON de cada concurso, en una columna `JSON`, con el número de
  concurso como clave. La carga la hace Python (`lotofacil load`), no dbt.
- **dbt (capa bronze)**: una tabla por cada atributo del JSON que trae datos reales, con
  tipos y nombres en inglés, pero sin lógica de negocio, joins ni columnas derivadas:
  - `draws`: todos los atributos escalares del JSON (fechas, montos, indicadores,
    etc.). Los campos que no aportan información (siempre nulos, siempre con el mismo
    valor o redundantes con `contest_number`) se descartan; los motivos están en el
    encabezado de `dbt/models/bronze/draws.sql`.
  - `ball_draws`, `prize_tiers`, `winning_municipalities`: cada una desanida uno de los
    atributos de tipo lista u objeto del JSON. Se omiten `listaDezenas` (redundante con
    `dezenasSorteadasOrdemSorteio`) y las listas que siempre llegan vacías o nulas
    (`listaDezenasSegundoSorteio`, `listaResultadoEquipeEsportiva`).
  - `ball_names`, `ball_orders` (seeds de dbt): diccionarios estáticos que no dependen
    de ningún concurso: número (1-25) -> nombre, y posición en el sorteo (1-15) ->
    nombre. `ball_draws` hace join con ambos.
  - `holidays` (seed de dbt): feriados nacionales de Brasil desde 2003 hasta el año
    próximo, que alimentan `dim_date`. Se genera a partir de BrasilAPI
    (`uv run lotofacil holidays`) y se guarda en el repositorio, así que el build no
    necesita red; conviene volver a ejecutarlo más o menos una vez al año para
    extender el calendario.
  - `bet_prices` (seed de dbt): el precio de la apuesta mínima a lo largo del tiempo,
    identificado por el primer concurso que se vendió a ese precio, con la fuente de
    cada cambio. La API no envía el precio, y el informe lo necesita para calcular el
    valor de una apuesta.

  Cada tabla y cada seed de bronze tiene una clave primaria, garantizada por pruebas de
  dbt: `not_null` con `unique` o, en las claves compuestas, con una pequeña prueba
  genérica propia (`unique_combination_of_columns`, en `dbt/macros/`), ya que la prueba
  `unique` que trae dbt solo cubre una columna.
  Bronze no tiene claves foráneas; silver sí (ver más abajo).
  Cada tabla y cada columna tiene una descripción en inglés en los archivos yml de dbt
  (además de una en portugués de Brasil en `config.meta.description_pt_br` y otra en
  español de Latinoamérica en `config.meta.description_es_419`), y `persist_docs`
  escribe la descripción en inglés en la base de datos como comentarios de verdad, que
  se ven con `duckdb_tables()` y `duckdb_columns()`. `transient.raw` no la administra
  dbt, así que sus comentarios se definen directamente en `sql/schema.sql`.

- **dbt (capa silver)**: un esquema estrella construido a partir de bronze, limpio y
  con los nombres del glosario de más abajo.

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

  - **Claves**: cada dimensión tiene una clave primaria `dim_*_id` y cada hecho una
    `fact_*_id`; los hechos se refieren a las dimensiones solo a través de `dim_*_id`
    (nada de fechas sueltas ni nombres repetidos). La clave natural de cada tabla sigue
    siendo única. Los ids son el número natural cuando existe (`dim_contest_id` = número
    de concurso, `dim_ball_id` = número de la bola), `yyyymmdd` para `dim_date_id`, y un
    md5 numérico y determinístico de la clave natural para `dim_location_id` y los
    `fact_*_id` (`dbt/macros/numeric_md5.sql`). A diferencia de `row_number()`, no
    cambian de una reconstrucción a otra y se mantienen por debajo de 2^53, para que
    JavaScript, Excel o las herramientas de BI no los redondeen. Cada `fact_*_id` usa en
    el hash solo la granularidad (por ejemplo, concurso + posición en el sorteo, no el
    número), así que un resultado corregido no cambia el ID de la fila.
  - **CTEs de importación**: cada modelo trae cada tabla que lee en su propia CTE al
    principio del `with` (con el nombre de la fuente y solo las columnas que usa), y
    hace los joins y las agregaciones sobre esas CTEs, nunca sobre un `{{ ref(...) }}`
    suelto dentro de un `from`/`join`. Así cada modelo documenta exactamente de qué
    columnas depende.
  - **`dim_location`** la comparten los sorteos (lugar + ciudad + estado) y las apuestas
    ganadoras (solo ciudad + estado, con el lugar `---NAO SE APLICA---`).
    **`dim_date`** tiene una fila por día del calendario, desde el primer concurso hasta
    el `next_draw_date` más reciente, con año, semestre, trimestre, bimestre, mes y
    semana ISO, nombres de días y meses en portugués, e indicadores, entre ellos el de
    feriado nacional (del seed `holidays`).
    `dim_contest` la referencia dos veces (`draw_dim_date_id`, `next_draw_dim_date_id`):
    es una dimensión de rol múltiple (role-playing).
  - **Normalización de texto** (`dbt/macros/normalize_texts.sql`): mayúsculas + trim + el
    `strip_accents()` de DuckDB, con ordinales, rayas y comillas curvas convertidos en
    caracteres simples, campos vacíos rellenados con `---NAO INFORMADO---`, ventas en
    línea (`--`/`XX`, "canal eletrônico") unificadas como `XX`, siglas de estado
    truncadas `C`/`G` corregidas a `CE`/`GO`, y errores de tipeo y variantes conocidas de
    los lugares de sorteo asignados a 5 nombres canónicos (un lugar en blanco queda como
    `---NAO INFORMADO---`; las apuestas ganadoras, que no tienen lugar, reciben `---NAO
    SE APLICA---`). Una prueba `accepted_values` sobre `dim_location.location_nm` falla
    cuando aparece un lugar nuevo sin asignar, para que se decida a conciencia qué hacer
    con él. Todos los modelos que tocan estas columnas usan las mismas macros; de lo
    contrario, los joins entre ellos dejarían de coincidir sin avisar.
  - **Glosario** (sufijos de columna): `_id` clave, `_nbr` número, `_nm` nombre, `_cd`
    código, `_dt` fecha, `_flg` indicador booleano, `_desc` descripción, `_amt` monto
    decimal, `_qtty` cantidad entera, `_pct` porcentaje (0-100), `_avg` promedio
    decimal.
  - **Tags**: permiten seleccionar grupos de modelos sin importar la carpeta: `bronze`,
    `silver`, `gold`, `dim`, `fact`, `cube`, `similarity`, `frequency`, `gap`,
    `quintet`, `dictionary` (los seeds); por ejemplo, `dbt run --select tag:dim` o
    `dbt build --select tag:silver,tag:fact`.
  - Las claves primarias, únicas y foráneas (24, 10 y 11, sumando todas las capas) las
    garantizan las pruebas de dbt, no restricciones en la base de datos: los índices que
    DuckDB crea para ellas llevarían el archivo del repositorio de 5.8 MB a 18.9 MB. Una
    clave rota hace fallar `rebuild.sh` antes de que se publique el archivo.

- **dbt (capa gold)**: tablas construidas solo a partir de silver y pensadas para quien
  va a leer los datos, no para el modelado, cada una independiente de las demás (ver el
  modelo de datos más abajo). `cube_contest` es una fila ancha por concurso, que se
  consulta sin joins; `similar_contests` es una tabla puente de pares de concursos que
  sortearon casi los mismos 15 números; `ball_frequency` tiene una fila por número, con
  su participación en los números sorteados, en porcentaje, en varias ventanas;
  `ball_gap` tiene una fila por número, con cuántos concursos lleva sin salir y cómo se
  compara eso con su propio historial; `ball_quintets` tiene una fila por cada
  combinación posible de 5 números, con cuántos concursos sortearon los 5 juntos.

Obtener los datos y construir la base son pasos independientes: `update.sh` solo se
comunica con la API de la Caixa y escribe en `data/raw/`; `rebuild.sh` solo lee
`data/raw/` y escribe los dos archivos de la base de datos. Todo se ejecuta en tu
computadora con [uv](https://docs.astral.sh/uv/), sin Docker y sin servidor.

`data/raw/` es la fuente de verdad y nada es incremental: cada ejecución reconstruye
todas las tablas desde cero. Los dos archivos de la base de datos se pueden borrar en
cualquier momento; `./rebuild.sh` los recupera.

## Estructura del proyecto

```
data/raw/               JSON crudos descargados de la API (1.json, 2.json, ...)
data/lotofacil.duckdb   La base de datos: silver y gold, escrita por lotofacil publish
src/lotofacil/          Paquete Python: cliente de la API, descarga/carga/publicación, informe, servidor MCP, CLI
sql/schema.sql          DDL de la tabla transient.raw
dbt/                    Proyecto dbt Core (modelos bronze + silver + gold, seeds, macros)
Dockerfile              Imagen con el servidor MCP y el archivo de la base de datos (docker/: sus scripts y el smoke test)
update.sh               Descarga los concursos nuevos en data/raw/
rebuild.sh              lotofacil load + dbt build + lotofacil publish: rebuild completo en un solo paso
scripts/                Generadores del diccionario de datos y de los notebooks, revisión con LanguageTool de los documentos en pt-BR y es-419
tests/                  Pruebas (pytest) de las estadísticas y el formato del informe, de los clientes de la API y de los feriados (HTTP simulado, sin red) y del servidor MCP
notebooks/              El informe de estadísticas paso a paso, un notebook de Jupyter por idioma (generados)
docs/assets/            Identidad visual (logo)
docs/DATA_DICTIONARY.md Todas las tablas y columnas, generado a partir de los yml de dbt
docs/report/            El informe de estadísticas (generado por lotofacil report, publicado por Pages)
docs/SESSION_PROMPT.md  Prompt para pegar al inicio de una sesión con un asistente de IA
CLAUDE.md               Reglas del proyecto para asistentes de IA
.claude/skills/         Skills de revisión para asistentes de IA (ponytail-review, ponytail-audit)
.pre-commit-config.yaml Revisiones que corren en cada commit y en el CI
.github/workflows/      CI (lint, text, dbt, docker), Pages, la imagen de Docker, la actualización manual de los datos
.actrc                  Fija la imagen del runner para correr el CI localmente con act
.env                    Configuración local, opcional (en el .gitignore)
```

## Requisitos

- [uv](https://docs.astral.sh/uv/) (ejecuta el pipeline en Python y dbt). DuckDB viene
  como paquete de Python, sin nada más que instalar.
- Docker, solo para usar la [imagen de Docker](#imagen-de-docker) o
  [`act`](#ejecución-local-con-act).

## Primeros pasos

La base de datos está en el repositorio, así que, apenas lo clonas,
`data/lotofacil.duckdb` ya se puede leer desde el informe, los notebooks, el servidor MCP
o cualquier cliente de DuckDB. Para traer concursos nuevos y reconstruirla:

1. Obtén los concursos nuevos:

   ```bash
   ./update.sh
   ```

   Le pregunta a la API cuál es su último concurso y descarga todos los que todavía no
   están en `data/raw/` (desde el 1, la primera vez). Un concurso que la API aún no
   publicó completo (si faltan, por ejemplo, los premios, las ciudades ganadoras o la
   fecha del próximo sorteo) queda para la próxima ejecución, y un error de la API hace
   fallar el comando en lugar de pasar por "no hay nada nuevo". Se puede volver a
   ejecutar en cualquier momento para traer los concursos sorteados después (ver
   [Cómo actualizar los datos](#cómo-actualizar-los-datos)).

2. Construye todas las capas y publica la base de datos:

   ```bash
   ./rebuild.sh
   ```

   Carga todos los archivos JSON de `data/raw/` en un archivo de trabajo nuevo, ejecuta
   `dbt build` (seeds, modelos y pruebas) y, solo si pasan todas las pruebas, escribe
   silver y gold en `data/lotofacil.duckdb`. Si algo falla, el archivo publicado queda
   como estaba. Se puede volver a ejecutar cuando quieras.

   Los bytes del archivo publicado cambian en cada ejecución, aunque las tablas no
   cambien. Si no tocaste datos, modelos ni descripciones, deshaz el cambio con
   `git restore data/lotofacil.duckdb` en lugar de hacer commit.

La configuración (rutas, direcciones de las API, idioma del servidor MCP) tiene valores
por defecto que ya funcionan. Para cambiar alguno, copia `.env.example` a `.env`, que está
en el `.gitignore`.

> [!NOTE]
> **¿Vas a actualizar a la versión 3.0.0?** DuckDB reemplazó a PostgreSQL, así que el
> proyecto ya no usa un contenedor ni un servidor de base de datos. Hay que quitar lo que
> dejó la versión anterior: ejecuta `docker compose down -v` antes de actualizar el código
> o, si ya lo actualizaste, borra a mano el contenedor `db` y el volumen `pgdata`
> (`docker ps -a` y `docker volume ls` muestran sus nombres). No se pierde nada: todo sale
> de `data/raw/`.
>
> `load.sh`, `lotofacil init-db` y el rol `lotofacil_reader` ya no existen, y las líneas
> `POSTGRES_*` y `MCP_POSTGRES_PASSWORD` del `.env` se ignoran. La imagen de Docker ya no
> ofrece un PostgreSQL en el puerto 5432: solo tiene el servidor MCP.

## Referencia de la CLI

`update.sh` y `rebuild.sh` cubren los casos habituales, pero cada paso
también se puede llamar directamente con `uv run lotofacil <command>`:

```bash
uv run lotofacil update                         # descarga los concursos nuevos + carga todo lo que hay en data/raw/
uv run lotofacil update --skip-load             # solo descarga los concursos nuevos (lo que corre update.sh)

uv run lotofacil fetch --contest 3783           # descarga un concurso específico
uv run lotofacil fetch --start 3700 --end 3783  # descarga un rango
uv run lotofacil fetch --latest                 # descarga solo el concurso más reciente

uv run lotofacil load                           # carga todos los JSON de data/raw/ en el archivo de trabajo
uv run lotofacil publish                        # escribe silver y gold, tal como las construyó dbt, en data/lotofacil.duckdb
uv run lotofacil publish --check                # no escribe nada; falla si las tablas de los dos archivos difieren

uv run lotofacil holidays                       # rehace dbt/seeds/holidays.csv a partir de la BrasilAPI

uv run lotofacil report                         # genera el informe de estadísticas a partir de gold

uv run --extra mcp lotofacil mcp                # sirve gold y silver a un host MCP por stdio
```

## Modelo de datos

| Capa    | Modelo                      | Granularidad                               | Clave primaria                       |
|---------|-----------------------------|---------------------------------------------|---------------------------------------|
| raw     | `transient.raw`             | una fila por concurso (JSON)                 | `contest_number`                      |
| bronze  | `draws`                     | una fila por concurso, solo atributos escalares, con tipos | `contest_number`        |
| bronze  | `ball_draws`                | una fila por concurso x posición en el sorteo (1-15), con tipos | `(contest_number, draw_order)` |
| bronze  | `prize_tiers`               | una fila por concurso x categoría de premio, con tipos | `(contest_number, prize_tier_number)` |
| bronze  | `winning_municipalities`    | una fila por concurso x municipio ganador, con tipos | `(contest_number, winner_index)` |
| bronze  | `ball_names` (seed)         | estática: una fila por número (1-25)         | `number`                              |
| bronze  | `ball_orders` (seed)        | estática: una fila por posición en el sorteo (1-15) | `draw_order`                   |
| bronze  | `holidays` (seed)           | estática: una fila por fecha de feriado nacional | `holiday_date`                    |
| bronze  | `bet_prices` (seed)         | estática: una fila por precio de la apuesta mínima | `first_contest_number`          |
| silver  | `dim_contest`               | una fila por concurso                        | `dim_contest_id` (= número de concurso) |
| silver  | `dim_location`              | una fila por (lugar, ciudad, estado)         | `dim_location_id` (md5 numérico)      |
| silver  | `dim_date`                  | una fila por día del calendario              | `dim_date_id` (`yyyymmdd`)            |
| silver  | `dim_ball`                  | una fila por número (1-25)                   | `dim_ball_id`                         |
| silver  | `dim_draw_position`         | una fila por posición en el sorteo (1-15)    | `dim_draw_position_id`                |
| silver  | `dim_prize_tier`            | una fila por categoría de premio (5)         | `dim_prize_tier_id` (= aciertos, 11-15) |
| silver  | `fact_contest_summary`      | una fila por concurso (medidas de dinero)    | `fact_contest_summary_id`             |
| silver  | `fact_ball_draws`           | una fila por concurso x posición en el sorteo | `fact_ball_draw_id`                  |
| silver  | `fact_prize_tiers`          | una fila por concurso x categoría de premio  | `fact_prize_tier_id`                  |
| silver  | `fact_winning_municipalities` | una fila por concurso x municipio ganador  | `fact_winning_municipality_id`        |

Gold es la capa de consumo: tablas pensadas para leerse, construidas solo a partir de
silver, sin ninguna clave propia más allá de la natural.

| Capa    | Modelo                      | Granularidad                               | Clave primaria                       |
|---------|-----------------------------|---------------------------------------------|---------------------------------------|
| gold    | `cube_contest`              | una fila por concurso, todo en un solo lugar | `contest_nbr`                         |
| gold    | `similar_contests`          | una fila por par de concursos con 13+ números en común | `(contest_a_nbr, contest_b_nbr)` |
| gold    | `ball_frequency`            | una fila por número (1-25)                   | `ball_nbr`                            |
| gold    | `ball_gap`                  | una fila por número (1-25)                   | `ball_nbr`                            |
| gold    | `ball_quintets`              | una fila por combinación posible de 5 números | `(ball_1_nbr .. ball_5_nbr)`         |

Todas las columnas de todas las tablas están descritas en el
[diccionario de datos](docs/DATA_DICTIONARY.es-419.md), generado a partir de los archivos
yml de dbt.

`cube_contest` trae la fecha y el lugar del sorteo, los números sorteados en dos arrays
de enteros (`balls_draw_order`, en el orden en que salieron, y `balls_sorted`, en orden
numérico), los ganadores y el premio de cada categoría (de `tier_15_*` a `tier_11_*`),
los municipios ganadores de la categoría de 15 aciertos (`tier_15_winning_locations`, una
lista de structs; la fuente no indica la categoría, pero la lista solo existe en los concursos
con algún ganador de 15 aciertos, y las categorías de 11 a 14 no tienen datos de lugar)
y las medidas de dinero, entre ellas el precio de una apuesta cuando se vendió el
concurso (`bet_price_amt`). Como en la fuente los ganadores de esos municipios no
siempre suman `tier_15_winner_qtty` (79 concursos no coinciden), ambos se muestran tal
como llegaron, sin conciliarlos.

`similar_contests` encuentra los concursos cuyos 15 números sorteados coinciden casi o
del todo con los de otro concurso, con `contest_a_nbr` siempre como el más antiguo. El
corte está en 13+ números en común, y no en la categoría de premio más baja (11): dos
concursos cualesquiera ya comparten unos 9 números por azar, así que 11+ ya abarca
cerca del 11% de los ~7.5 millones de pares posibles (unos 789 mil) y no indica una
similitud real, mientras que 13+ es una cola de unos 11 mil pares que vale la pena
mirar (hasta el concurso 3861, 10,819 comparten 13 y 369 comparten 14; ninguno comparte
los 15 todavía, frente a unos 2.3 que se esperarían por azar; el informe compara ambas
cifras). La prueba singular `similar_contests_no_identical_draws` avisa, sin hacer
fallar el build, cuando un par comparte los 15. La fecha del sorteo, el lugar
(`location_nm`/`city_nm`/`state_cd`) y los datos de los ganadores de 15 aciertos
(`tier_15_winner_qtty`, `tier_15_winning_municipality_qtty`,
`tier_15_winning_locations`) se despliegan por concurso (`contest_a_*`/`contest_b_*`)
igual que en `cube_contest`, así que el par se puede leer sin volver a hacer join con
esa tabla.

`ball_frequency` tiene, por número, su participación en los números sorteados (no en
los concursos) en un conjunto de ventanas acumuladas según el orden de los sorteos: el
último concurso (`last_contest_pct`, que solo puede valer 0 o 100/15 = 6.6667, ya que
cada sorteo elige 15 de los 25 números) y los últimos 2, 3, 5, 10, 15 y 25 concursos
tomados en conjunto (`last_2_contests_pct` son los 2 últimos concursos juntos, no solo
el penúltimo; lo mismo vale hasta `last_25_contests_pct`), además del último año y los
últimos 2, 3, 5 y 10 años calendario contados desde el sorteo más reciente (de
`last_1_year_pct` a `last_10_years_pct`) y el historial completo (`total_pct`). Los 25
porcentajes de cada ventana siempre suman 100.

`ball_gap` tiene, por número, `current_gap_qtty` (concursos desde su última aparición;
0 si salió en el concurso más reciente) junto a `max_gap_qtty` y `avg_gap_avg` (el
intervalo más largo y el intervalo promedio que tuvo entre dos apariciones
consecutivas). Solo describen el pasado: un intervalo largo no aumenta la probabilidad de
que el número salga en el próximo concurso.
`max_gap_qtty`/`avg_gap_avg` solo cuentan intervalos ya cerrados, así que un número
puede estar superando su propio récord (`current_gap_qtty` mayor que su
`max_gap_qtty`) hasta que ese intervalo se cierre.

`ball_quintets` tiene una fila por cada combinación posible de 5 de los 25 números
(C(25,5) = 53,130), con `together_qtty`/`together_pct`: cuántos concursos sortearon los
5 juntos y qué proporción del total representan. Son 5, y no 2, porque dos sorteos de
15 entre 25 siempre comparten al menos 15 + 15 - 25 = 5 números (un piso matemático, no
una coincidencia), y eso hace que el ~5.65% de probabilidad por concurso de un quinteto
específico sea una unidad más significativa que el ~35% de un par (casi uniforme entre
los 300 pares, ruido en su mayor parte). Están todas las combinaciones, incluso las que
nunca salieron (`together_qtty = 0`), no solo las observadas.

## Notebooks

La carpeta `notebooks/` rehace el informe de estadísticas paso a paso, un notebook
por idioma (`report.en.ipynb`, `report.pt-BR.ipynb`, `report.es-419.ipynb`). Para
cada sección del informe muestra la consulta a gold, la tabla que devuelve y los
mismos números, tablas y gráficos, calculados con las propias funciones del informe;
una celda comprueba que coinciden con `uv run lotofacil report`. Después del informe
viene una consulta para cada tabla silver y gold, con la descripción de la tabla y
de sus columnas tomada de los archivos yml de dbt. Los notebooks están en el
repositorio con sus salidas, así que se pueden leer en GitHub; lo único que no se ve
ahí son las tablas interactivas (las de itables, que necesitan Jupyter).

```bash
uv sync --group notebook
uv run jupyter lab               # luego abre notebooks/report.es-419.ipynb, .en o .pt-BR
```

Leen `data/lotofacil.duckdb`. Los notebooks los escribe
`scripts/notebooks.py`: las celdas de código están en el propio script, el Markdown en
`scripts/notebooks.es-419.toml` (y en `.en` y `.pt-BR`), y las descripciones de las
tablas salen de los archivos yml de dbt. Hay que cambiar esos archivos, no los
`.ipynb`, y luego reescribir y ejecutar los tres:

```bash
uv run python scripts/notebooks.py           # lee data/lotofacil.duckdb
uv run python scripts/notebooks.py --check   # lo que ejecuta pre-commit: no necesita base de datos
```

`pandas` e `itables` (tablas paginadas y con búsqueda) forman parte del grupo
`notebook`.

Dos trampas al explorar la base de datos desde un notebook:

- Abre el archivo con `duckdb.connect("data/lotofacil.duckdb", read_only=True)`. Varios
  procesos pueden leerlo a la vez, pero una sola conexión abierta para escribir bloquea a
  todos los demás, incluido el servidor MCP.
- `update.sh`/`rebuild.sh` sincronizan con `uv sync --inexact`, así que no quitan el grupo
  `notebook`; un `uv sync` a secas sí lo quita.

## Lint

```bash
uv run pre-commit install           # una vez: corre las revisiones en cada commit
uv run pre-commit run --all-files   # las corre en todo el repositorio
```

Los hooks usan las versiones fijadas en `uv.lock`, así que Dependabot las mantiene al
día:

- **codespell** revisa la ortografía en inglés del código, los comentarios y la
  documentación. Los archivos en portugués de Brasil (`*.pt-BR.*`) y en español de
  Latinoamérica (`*.es-419.*`) se omiten, porque su diccionario es solo en inglés.
- **Ruff** hace el lint y el formato del código Python, con líneas de hasta 100
  caracteres, incluidas las celdas de código de `notebooks/`. `data/` (JSON sin
  procesar) queda excluido.
- **sqlfluff** hace el lint de los modelos y las pruebas de dbt (dialecto DuckDB,
  templater jinja con las funciones integradas de dbt, así que no necesita base de
  datos): palabras clave en minúsculas, `as` explícito en los alias, 100 columnas.
  `uv run sqlfluff fix <file>` corrige la mayoría de los hallazgos. Los bucles de Jinja
  que no puede formatear quedan encerrados entre `-- noqa: disable=...`; `dbt/macros/`
  no pasa por el lint.

Los textos en portugués de Brasil y en español de Latinoamérica (`*.pt-BR.md`,
`*.es-419.md`, `*pt-BR.toml` y `*es-419.toml`) pasan, en cambio, por una revisión de gramática y
ortografía con [LanguageTool](https://languagetool.org), ya que codespell solo conoce
el inglés. Necesita Java 17 o posterior, así que se ejecuta en CI y cuando se necesita, no en cada commit:

```bash
scripts/languagetool.sh --background   # descarga LanguageTool 6.6 en .cache/ una vez y levanta el servidor
uv run python scripts/check_text.py    # revisa todos los .md y .toml en pt-BR y es-419
```

`scripts/text_check.toml` lista lo que LanguageTool marca mal en este proyecto (nombres
de herramientas, jerga de desarrollo como `commit` y `join`), cada caso con su motivo,
ya sea común a ambos idiomas o propio de uno. El español se revisa con el `es` genérico
de LanguageTool, que no tiene variante latinoamericana. Ahí solo se agregan falsos
positivos, nunca un error real. Si el puerto 8081 está ocupado, define
`LANGUAGETOOL_PORT` para el servidor y `LANGUAGETOOL_URL` para la revisión.

## CI

`.github/workflows/ci.yml` se ejecuta en cada pull request y en cada push a `main`.
Todos los jobs, salvo `docker`, instalan con `uv sync --locked` (`lint` y `dbt` agregan
el extra `mcp`, y `dbt`, el grupo `notebook`), así que un cambio en `pyproject.toml` sin
el `uv.lock` correspondiente falla de inmediato.

- **`lint`**: `uv run pre-commit run --all-files` (codespell, Ruff, sqlfluff, la
  revisión del diccionario de datos y la de los notebooks: sus celdas coinciden con
  `scripts/notebooks.py`, todas las celdas de código se ejecutaron sin error y
  ninguna salida tiene una ruta local) y luego `uv run pytest`.
- **`text`**: levanta LanguageTool (guardado en caché entre ejecuciones) y revisa los
  documentos en portugués de Brasil y en español de Latinoamérica con
  `scripts/check_text.py`.
- **`dbt`**: construye y prueba todas las capas a partir de los archivos JSON que ya están
  en `data/raw/` en el repositorio (sin llamar a la API de la Caixa), verifica con
  `lotofacil publish --check` que el `data/lotofacil.duckdb` del repositorio tenga las
  mismas tablas y luego ejecuta `uv run pytest -m database` (las tools y los límites del
  servidor MCP contra la base real), `lotofacil report --check`, para que el informe
  guardado en el repositorio siempre coincida con los datos, y, por último,
  `scripts/notebooks.py`, que ejecuta los tres notebooks del informe de principio a fin y
  falla ante cualquier error (sus salidas no se comparan).
- **`docker`**: construye la [imagen de Docker](#imagen-de-docker) y ejecuta
  `docker/smoke_test.sh`, una conversación MCP por stdio con el contenedor. No se publica nada.

`.github/workflows/docker.yml` publica la imagen en GitHub Packages después de un
merge a `main` que cambie los datos, el código o la imagen. También se puede ejecutar a
mano desde la pestaña Actions, pero solo en `main`: en cualquier otra branch no publica
nada.

`.github/workflows/pages.yml` publica `docs/report/` en GitHub Pages cuando cambia en
`main`.

### Cómo actualizar los datos

Los concursos nuevos se agregan a mano, desde una computadora en Brasil:

```bash
./update.sh                      # descarga los concursos nuevos en data/raw/
./rebuild.sh                     # construye, prueba y publica data/lotofacil.duckdb
uv run lotofacil report          # vuelve a generar docs/report/
uv run python scripts/notebooks.py   # vuelve a ejecutar notebooks/
```

Después hay que hacer commit de `data/raw/`, `data/lotofacil.duckdb`, `docs/report/` y
`notebooks/` en una branch y abrir un pull request; Pages publica el informe una vez que se
hace el merge. Haz un solo commit del archivo de la base de datos por actualización: cada
versión suma entre 0.2 y 0.35 MB al historial de git.

> [!NOTE]
> **La actualización programada está desactivada.** La versión 1.2.0 incluyó
> `.github/workflows/update-data.yml` para hacer todo esto en GitHub todos los días,
> pero la API de la Caixa responde a los runners alojados de GitHub con
> **`403 Forbidden`**. Una ejecución de diagnóstico mostró que el firewall de Azion
> que está delante de `caixa.gov.br` los bloquea por su origen: incluso la página
> principal del sitio devuelve 403, los encabezados de navegador no cambian nada, y la
> misma llamada desde una computadora en Brasil devuelve 200. Por eso el workflow es
> solo manual y está deshabilitado en la configuración de Actions. Un runner propio, un
> proxy en Brasil o un espejo de la API mantenido por terceros permitirían sortear el
> bloqueo; no se usa ninguno, el último porque `data/raw/` tiene que ser exactamente lo
> que envió la Caixa.

El workflow se conserva por si eso cambia. Si se habilita y se ejecuta desde la pestaña
Actions, obtiene los concursos nuevos, los procesa y corre las mismas pruebas que el job
`dbt`, vuelve a generar el informe, vuelve a ejecutar los notebooks y abre un pull request `data/contest-<number>` con
merge automático. Se detiene si todavía hay un pull request `data/*` abierto y nunca
hace push a `main`. Abre el pull request con un token de una GitHub App (los eventos
creados con `GITHUB_TOKEN` no disparan otros workflows, así que CI no se ejecutaría en
él), lo que requiere configurar, una sola vez:

- Una GitHub App con acceso de lectura y escritura a `Contents` y `Pull requests`,
  instalada solo en este repositorio, con su client ID en la variable de Actions
  `UPDATER_APP_CLIENT_ID` y una clave privada en el secreto `UPDATER_APP_PRIVATE_KEY`.
- `Allow auto-merge` (y `Automatically delete head branches`) activados en la
  configuración del repositorio.
- Un ruleset de branch en `main` que exija los checks `lint`, `text`, `dbt` y `docker`.

### Cómo publicar una versión

1. En una branch, cambia la versión en `pyproject.toml`, en `dbt/dbt_project.yml` y en
   las etiquetas de la sección [Imagen de Docker](#imagen-de-docker) de los tres README
   (`tests/test_readme.py` falla si alguna queda sin cambiar). Después ejecuta
   `uv lock`, que actualiza la versión del propio proyecto en `uv.lock`.
2. Abre un pull request solo con eso y haz el merge cuando pase el CI. Deja este paso
   para el final: una imagen `<versión>-c<concurso>` se publica una sola vez, así que lo
   que entre después solo tendrá una etiqueta fija con una versión nueva o un concurso
   nuevo.
3. Espera a que el workflow `Docker image` termine en `main`. Hasta
   entonces, los comandos del README apuntan a una etiqueta que todavía no existe.
4. Verifica en la
   [página del paquete](https://github.com/nielsencampos/lotofacil/pkgs/container/lotofacil)
   que estén `<versión>`, `<versión>-c<concurso>` y `latest`.
5. Crea un tag anotado `v<versión>` en ese commit de `main` y haz push del tag.
6. Publica el release en GitHub a partir del tag, con el título `v<versión> — <resumen>`
   y las notas en inglés, portugués y español: las novedades, qué hacer al actualizar y
   el enlace de comparación con la versión anterior.

### Ejecución local con `act`

[`act`](https://github.com/nektos/act) ejecuta workflows de GitHub Actions localmente
en Docker, así que permite validar los cambios de CI antes de hacer push:

```bash
act -l              # lista los jobs que act encuentra
act -j lint
act -j dbt
```

`.actrc` fija la imagen del runner (`catthehacker/ubuntu:act-latest`) para que `act` no
te pida elegir una. Nota: las imágenes de runner de `act` incluyen Node.js porque la
mayoría de las GitHub Actions (como `actions/checkout`) están escritas en JS; es lo
esperado, no una señal de que algo esté mal configurado.

## Dependabot

`.github/dependabot.yml` mantiene al día tres ecosistemas, con una frecuencia semanal:
`uv` (`pyproject.toml` y `uv.lock` juntos), `github-actions` (`.github/workflows/`) y
`docker` (las imágenes que usa de base el `Dockerfile`). Se ejecuta en la infraestructura
de GitHub, no en CI.

También se puede hacer una corrida de prueba local con la
[Dependabot CLI](https://github.com/dependabot/cli) (que también usa Docker, como
`act`); así se descubrió que las versiones de `actions/checkout`/`astral-sh/setup-uv`
en `ci.yml` estaban desactualizadas:

```bash
export LOCAL_GITHUB_ACCESS_TOKEN=$(gh auth token)
dependabot update github_actions <owner>/<repo> --local .
```

`--local .` la apunta al directorio de trabajo en lugar de clonar el repositorio, así
que tiene en cuenta los cambios que aún no tienen commit. Muestra qué PR *abriría*, sin
abrirlo de verdad.

## Cómo contribuir

Los issues y los pull requests son bienvenidos: consulta
[CONTRIBUTING.es-419.md](CONTRIBUTING.es-419.md) para conocer el flujo de trabajo,
[CODE_OF_CONDUCT.es-419.md](CODE_OF_CONDUCT.es-419.md) para el comportamiento esperado
y [SECURITY.es-419.md](SECURITY.es-419.md) para reportar una vulnerabilidad de forma
privada.

## Apoyo

El proyecto es libre y de código abierto. Si te resultó útil, puedes apoyarlo en GitHub:
[♥ Patrocinar en GitHub](https://github.com/sponsors/nielsencampos)

## Licencia

MIT; ver [LICENSE](LICENSE).

---

Hecho con [Claude Code](https://claude.ai/code), de [Anthropic](https://anthropic.com).
