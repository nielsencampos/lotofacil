<p align="center">
  <img src="docs/assets/logo-wordmark.svg" alt="Logo de lotofacil: una cuadrícula de 5x5 con 25 bolas, 15 de ellas encendidas, junto al nombre, el lema Data pipeline and statistics, Lotofácil, y Python, dbt, PostgreSQL y MCP" width="480">
</p>

# lotofacil

[English](README.md) · [Português (Brasil)](README.pt-BR.md) · **Español (Latinoamérica)**

[![CI](https://github.com/nielsencampos/lotofacil/actions/workflows/ci.yml/badge.svg)](https://github.com/nielsencampos/lotofacil/actions/workflows/ci.yml)
![Python 3.12+](https://img.shields.io/badge/python-3.12+-blue.svg)
![dbt](https://img.shields.io/badge/dbt-1.12+-FF694B.svg?logo=dbt&logoColor=white)
![PostgreSQL 19](https://img.shields.io/badge/PostgreSQL-19-4169E1.svg?logo=postgresql&logoColor=white)
[![Ruff](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/astral-sh/ruff/main/assets/badge/v2.json)](https://github.com/astral-sh/ruff)
[![uv](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/astral-sh/uv/main/assets/badge/v0.json)](https://github.com/astral-sh/uv)
![Claude](https://img.shields.io/badge/Claude-claude--code-D97757?logo=anthropic&logoColor=white)

Estadística descriptiva de la Lotofácil, una lotería brasileña: pipeline dbt medallion en PostgreSQL, informe trilingüe y servidor MCP de solo lectura.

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
las respuestas sin procesar en JSON, las carga en PostgreSQL y las modela con dbt: una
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
que no deja ningún puerto escuchando, y necesita el extra `mcp` y la base de datos ya
construida:

```bash
uv sync --extra mcp
./rebuild.sh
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

Sin clonar el repositorio ni construir nada, la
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

Se conecta como `lotofacil_reader`, un rol que crea `lotofacil init-db` y que solo puede
leer gold y silver (dbt vuelve a otorgarle los permisos después de cada ejecución), en
transacciones de solo lectura con un límite de 5 segundos. `query_sql` no revisa el texto
del SQL; quien impone las reglas es PostgreSQL. El texto va a un cursor
(`declare ... cursor for`), que acepta una sola consulta y nada más, y las filas salen
del `fetch`, así que el límite de 500 filas no depende del texto. El límite de tiempo
se fija antes del inicio de la consulta, y el rol no puede llamar a `set_config()` ni
cambiar su propio `temp_file_limit` (256 MB de disco temporal), así que una consulta no
puede aflojar nada de eso. `tests/test_mcp_server.py` intenta contra la base real todos
los desvíos que conoce. Con SQL libre, el modelo del host puede calcular cualquier cosa,
así que ahí las reglas básicas son un consejo para el host, no algo que el servidor
garantice. Su contraseña es
`MCP_POSTGRES_PASSWORD` en el `.env`, y `MCP_LANGUAGE` (`en`, `pt-BR` o `es-419`) define
el idioma de las descripciones de tablas y columnas. Los textos que lee el modelo del
host incluyen las reglas básicas: las frecuencias y las ausencias describen el pasado y
no dicen nada sobre el próximo sorteo. El código está en `src/lotofacil/mcp_server/` y
las pruebas en `tests/test_mcp_server.py` y en `tests/test_mcp_contract.py`, que revisa
solo lo que ve un host MCP, sea cual sea el motor de base de datos; los próximos pasos están en el
[ROADMAP](ROADMAP.es-419.md).

## Imagen de Docker

La imagen `ghcr.io/nielsencampos/lotofacil` contiene todo el proyecto: PostgreSQL 19
con la base de datos ya construida a partir de `data/raw/` (todas las capas de dbt,
con sus pruebas aprobadas, y el rol de solo lectura) y el servidor MCP. No hay nada
que instalar ni construir después del pull; solo hace falta Docker.

Como servidor MCP, por stdio. El `-i` es obligatorio: sin él, el contenedor no
recibe stdin y el servidor no escucha al host.

```bash
docker run -i --rm ghcr.io/nielsencampos/lotofacil:2.1.2 mcp
```

En Claude Code:

```bash
claude mcp add lotofacil -- docker run -i --rm ghcr.io/nielsencampos/lotofacil:2.1.2 mcp
```

En Claude Desktop (`claude_desktop_config.json`):

```json
{
  "mcpServers": {
    "lotofacil": {
      "command": "docker",
      "args": ["run", "-i", "--rm", "ghcr.io/nielsencampos/lotofacil:2.1.2", "mcp"]
    }
  }
}
```

Un `-e MCP_LANGUAGE=es-419` (o `pt-BR`) antes del nombre de la imagen define el
idioma de las descripciones. Dentro del contenedor, PostgreSQL solo escucha en
localhost, y `--rm` descarta el contenedor cuando el host lo cierra.

Como un PostgreSQL común, para consultar las tablas con tus propias herramientas,
publica el puerto solo en `127.0.0.1`: las contraseñas son los valores
públicos por defecto de `.env.example` (`lotofacil` para el dueño y
`lotofacil_reader` para el rol de solo lectura).

```bash
docker run --rm -p 127.0.0.1:5432:5432 ghcr.io/nielsencampos/lotofacil:2.1.2
```

Etiquetas:

| Etiqueta | Qué es |
|---|---|
| `2.1.2` | La versión 2.1.2 con los datos más recientes publicados para ella: es la de los comandos de arriba. |
| `2.1.2-c<concurso>` | La versión 2.1.2 con los datos hasta ese concurso. Se publica una sola vez y nunca cambia: sirve para fijar también los datos. |
| `latest` | La versión y los datos más recientes. |

La [página del paquete](https://github.com/nielsencampos/lotofacil/pkgs/container/lotofacil)
muestra las etiquetas publicadas. Docker sigue usando la copia que ya descargó, así
que ejecuta `docker pull` con la misma etiqueta para recibir datos más nuevos.

El `Dockerfile` fija todas las versiones que usa (`postgres:19.0-trixie`, `uv`
0.13.15, el `uv.lock` para Python), y Dependabot propone sus actualizaciones.
Durante el build de la imagen, `rebuild.sh` se ejecuta contra un PostgreSQL
iniciado dentro de ese paso del build, con las pruebas de dbt, así que un build con
errores nunca llega a ser imagen. CI construye la imagen en cada pull request, y
`docker/smoke_test.sh` se comunica con ella como lo haría un host MCP (el job
`docker`). `.github/workflows/docker.yml` publica la imagen después de cada merge a
`main` que cambie los datos, el código o la imagen, así que una actualización de
los datos la vuelve a publicar en el mismo flujo. La imagen ocupa cerca de 1.6 GB
descomprimida, en su mayor parte PostgreSQL y el entorno de Python (dbt construye
la base de datos).

## Arquitectura

```
Caixa API  -->  data/raw/*.json  -->  transient.raw (Postgres)  -->  bronze  -->  silver  -->  gold
   (update.sh)                          (load.sh)                       (dbt)      (dbt)     (dbt)
```

- **Fuente**: `https://servicebus2.caixa.gov.br/portaldeloterias/api/lotofacil/{contest_number}`
  (sin el número de concurso devuelve el último sorteo; un número de concurso que no
  existe devuelve un error HTTP).
- **`data/raw/`**: un archivo JSON por concurso (por ejemplo, `data/raw/1.json`,
  `data/raw/2.json`, ...), que se conserva como la fuente de verdad, sin procesar y
  versionada. No hay un endpoint que liste todos los concursos, así que el actualizador
  le pide a la API el último concurso y descarga los que faltan, desde el primero que
  aún no está guardado hasta ese. Un error de la API es una falla, no el final de la lista.
- **PostgreSQL**: corre en Docker. `transient.raw` guarda el JSON de cada concurso tal
  como llegó, en una columna `JSONB`, con el número de concurso como clave.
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

  Cada tabla y cada seed de bronze tiene una clave primaria garantizada en PostgreSQL
  (un post-hook `alter table` después de cada build; ver `dbt/dbt_project.yml` y el
  `config(post_hook=...)` de cada modelo). Las claves compuestas se verifican con una
  pequeña prueba genérica propia (`unique_combination_of_columns`, en `dbt/macros/`),
  ya que la prueba `unique` que trae dbt solo cubre una columna.
  Bronze no tiene claves foráneas; silver sí (ver más abajo).
  Cada tabla y cada columna tiene una descripción en inglés en los archivos yml de dbt
  (además de una en portugués de Brasil en `config.meta.description_pt_br` y otra en
  español de Latinoamérica en `config.meta.description_es_419`), y `persist_docs`
  escribe la descripción en inglés en PostgreSQL como `COMMENT ON TABLE`/`COMMENT ON COLUMN`
  de verdad (visible con `\d+` en psql). `transient.raw` no la administra dbt, así que
  sus comentarios se definen directamente en `sql/schema.sql`.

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
    garantizada como `UNIQUE`. Los ids son el número natural cuando existe
    (`dim_contest_id` = número de concurso, `dim_ball_id` = número de la bola),
    `yyyymmdd` para `dim_date_id`, y un md5 numérico y determinístico de la clave
    natural para `dim_location_id` y los `fact_*_id` (`dbt/macros/numeric_md5.sql`). A
    diferencia de `row_number()`, no cambian de una reconstrucción a otra y se mantienen
    por debajo de 2^53, para que JavaScript, Excel o las herramientas de BI no los
    redondeen. Cada `fact_*_id` usa en el hash solo la granularidad (por ejemplo,
    concurso + posición en el sorteo, no el número), así que un resultado corregido no
    cambia el ID de la fila.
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
  - **Normalización de texto** (`dbt/macros/normalize_texts.sql`): mayúsculas + trim +
    unaccent (el `unaccent` de Postgres, creado por un hook `on-run-start`), campos
    vacíos rellenados con `---NAO INFORMADO---`, ventas en línea (`--`/`XX`, "canal
    eletrônico") unificadas como `XX`, siglas de estado truncadas `C`/`G` corregidas a
    `CE`/`GO`, y errores de tipeo y variantes conocidas de los lugares de sorteo
    asignados a 5 nombres canónicos (un lugar en blanco queda como
    `---NAO INFORMADO---`; las apuestas ganadoras, que no tienen lugar, reciben
    `---NAO SE APLICA---`). Una prueba `accepted_values` sobre `dim_location.location_nm`
    falla cuando aparece un lugar nuevo sin asignar, para que se decida a conciencia qué
    hacer con él. Todos los modelos que tocan estas columnas usan las mismas macros; de
    lo contrario, los joins entre ellos dejarían de coincidir sin avisar.
  - **Glosario** (sufijos de columna): `_id` clave, `_nbr` número, `_nm` nombre, `_cd`
    código, `_dt` fecha, `_flg` indicador booleano, `_desc` descripción, `_amt` monto
    decimal, `_qtty` cantidad entera, `_pct` porcentaje (0-100), `_avg` promedio
    decimal.
  - **Tags**: permiten seleccionar grupos de modelos sin importar la carpeta: `bronze`,
    `silver`, `gold`, `dim`, `fact`, `cube`, `similarity`, `frequency`, `gap`,
    `quintet`, `dictionary` (los seeds); por ejemplo, `dbt run --select tag:dim` o
    `dbt build --select tag:silver,tag:fact`.
  - Las claves primarias, únicas y foráneas se garantizan todas en PostgreSQL mediante
    post-hooks. Las restricciones que crean un índice quedan sin nombre a propósito: dbt
    reconstruye la tabla al lado de la anterior y el hook se ejecuta antes de que se
    borre la anterior, así que un índice con nombre fijo choca (los nombres de índice
    son únicos por schema).

- **dbt (capa gold)**: tablas construidas solo a partir de silver y pensadas para quien
  va a leer los datos, no para el modelado, cada una independiente de las demás (ver el
  modelo de datos más abajo). `cube_contest` es una fila ancha por concurso, que se
  consulta sin joins; `similar_contests` es una tabla puente de pares de concursos que
  sortearon casi los mismos 15 números; `ball_frequency` tiene una fila por número, con
  su participación en los números sorteados, en porcentaje, en varias ventanas;
  `ball_gap` tiene una fila por número, con cuántos concursos lleva sin salir y cómo se
  compara eso con su propio historial; `ball_quintets` tiene una fila por cada
  combinación posible de 5 números, con cuántos concursos sortearon los 5 juntos.

Obtener y cargar los datos son dos servicios independientes: `update.sh` solo se
comunica con la API de la Caixa y escribe en `data/raw/` (no necesita Docker ni
PostgreSQL); `load.sh` solo lee `data/raw/` y escribe en PostgreSQL. Solo PostgreSQL
corre en Docker: el pipeline en Python y dbt se ejecutan localmente con
[uv](https://docs.astral.sh/uv/) y se conectan a la base de datos por el puerto que
Docker publica en `localhost`.

Como `data/raw/` es la fuente de verdad y nada en Postgres es incremental (cada tabla y
cada seed de bronze se reconstruye por completo en cada ejecución), se puede apagar
PostgreSQL siempre que no se necesite (`docker compose down -v` lo borra, volumen
incluido) y levantarlo de nuevo con `./rebuild.sh`, sin perder ningún estado.

## Estructura del proyecto

```
data/raw/               JSON crudos descargados de la API (1.json, 2.json, ...)
src/lotofacil/          Paquete Python: cliente de la API, descarga/carga, CLI
sql/schema.sql          DDL de la tabla transient.raw
dbt/                    Proyecto dbt Core (modelos bronze + silver + gold, seeds, macros)
docker-compose.yml      Servicio de PostgreSQL
Dockerfile              Imagen con la base de datos construida y el servidor MCP (docker/: punto de entrada, smoke test)
update.sh               Descarga los concursos nuevos en data/raw/ (sin Docker)
load.sh                 Carga data/raw/ en la transient.raw de PostgreSQL
rebuild.sh              load.sh + dbt seed/run/test: rebuild completo en un solo paso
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
.env                    Credenciales y host locales (en el .gitignore)
```

## Requisitos

- Docker y Docker Compose (para PostgreSQL)
- [uv](https://docs.astral.sh/uv/) (ejecuta el pipeline en Python y dbt)

## Primeros pasos

1. Copia el archivo de entorno y ajústalo si hace falta:

   ```bash
   cp .env.example .env
   ```

   `.env` guarda las credenciales y el host de la base de datos, y está en el
   `.gitignore`: nunca hagas commit de él.

2. Obtén los concursos nuevos:

   ```bash
   ./update.sh
   ```

   Le pregunta a la API cuál es su último concurso y descarga todos los que todavía no
   están en `data/raw/` (desde el 1, la primera vez). Un concurso que la API aún no
   publicó completo (si faltan, por ejemplo, los premios, las ciudades ganadoras o la
   fecha del próximo sorteo) queda para la próxima ejecución, y un error de la API hace
   fallar el comando en lugar de pasar por "no hay nada nuevo". Se puede volver a
   ejecutar en cualquier momento para traer los concursos sorteados después (ver
   [Cómo actualizar los datos](#cómo-actualizar-los-datos)). No necesita PostgreSQL.

3. Cárgalos en PostgreSQL y construye los modelos:

   ```bash
   ./rebuild.sh
   ```

   Levanta el contenedor `db` (si no está corriendo), crea el schema y la tabla
   `transient.raw`, (re)carga todos los archivos JSON de `data/raw/` y luego ejecuta
   `dbt seed`, `dbt run` y `dbt test`. Se puede volver a ejecutar cuando quieras,
   incluso justo después de eliminar PostgreSQL por completo (ver más abajo).

> [!NOTE]
> **¿Vas a actualizar a la versión 2.0.0?** La base de datos ahora es PostgreSQL 19,
> que no puede abrir la carpeta de datos que una versión anterior dejó en el volumen
> `pgdata`, así que `./rebuild.sh` se detiene al levantar el contenedor. Hay que borrar el
> volumen con `docker compose down -v` y volver a ejecutar `./rebuild.sh`: no se pierde nada,
> porque todo vuelve a salir de `data/raw/`.
>
> Además, el puerto ahora se publica solo en `127.0.0.1`, así que no se puede acceder a la
> base de datos desde otra máquina. `./rebuild.sh` (a través de `lotofacil init-db`) también
> crea el rol `lotofacil_reader`, que usa el servidor MCP. La carpeta `workspace/` y su
> notebook de pruebas ya no existen: los notebooks del informe, en `notebooks/`, los
> reemplazan.

## Referencia de la CLI

`update.sh`, `load.sh` y `rebuild.sh` cubren los casos habituales, pero cada paso
también se puede llamar directamente con `uv run lotofacil <command>`:

```bash
uv run lotofacil init-db                        # crea el schema/tabla transient.raw
uv run lotofacil update                         # descarga los concursos nuevos + carga todo lo que hay en data/raw/
uv run lotofacil update --skip-load             # solo descarga los concursos nuevos (lo que corre update.sh)

uv run lotofacil fetch --contest 3783           # descarga un concurso específico
uv run lotofacil fetch --start 3700 --end 3783  # descarga un rango
uv run lotofacil fetch --latest                 # descarga solo el concurso más reciente

uv run lotofacil load                           # (re)carga todos los JSON de data/raw/ (lo que corre load.sh)

uv run lotofacil holidays                       # rehace dbt/seeds/holidays.csv a partir de la BrasilAPI

uv run lotofacil report                         # genera el informe de estadísticas a partir de gold

uv run --extra mcp lotofacil mcp                # sirve gold y silver a un host MCP por stdio
```

## Modelo de datos

| Capa    | Modelo                      | Granularidad                               | Clave primaria                       |
|---------|-----------------------------|---------------------------------------------|---------------------------------------|
| raw     | `transient.raw`             | una fila por concurso (JSONB)                | `contest_number`                      |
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
los municipios ganadores de la categoría de 15 aciertos (`tier_15_winning_locations`, un
array JSON; la fuente no indica la categoría, pero la lista solo existe en los concursos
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
consecutivas), para que se pueda ver si la ausencia actual es inusual para ese número.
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

La configuración de la conexión sale del `.env`. Los notebooks los escribe
`scripts/notebooks.py`: las celdas de código están en el propio script, el Markdown en
`scripts/notebooks.es-419.toml` (y en `.en` y `.pt-BR`), y las descripciones de las
tablas salen de los archivos yml de dbt. Hay que cambiar esos archivos, no los
`.ipynb`, y luego reescribir y ejecutar los tres contra la base de datos construida:

```bash
uv run python scripts/notebooks.py           # necesita la base de datos (./rebuild.sh)
uv run python scripts/notebooks.py --check   # lo que ejecuta pre-commit: no necesita base de datos
```

`pandas` e `itables` (tablas paginadas y con búsqueda) forman parte del grupo
`notebook`.

Dos trampas al explorar la base de datos desde un notebook:

- `psycopg` abre una transacción con la primera consulta, y una transacción abierta
  mantiene un lock sobre las tablas que leyó. Eso bloquea `dbt run`, que necesita un
  lock exclusivo para reemplazar una tabla. Usa `psycopg.connect(..., autocommit=True)`
  o llama a `conn.commit()` después de tus consultas.
- `load.sh`/`update.sh` sincronizan con `uv sync --inexact`, así que no quitan el grupo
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
- **sqlfluff** hace el lint de los modelos y las pruebas de dbt (dialecto PostgreSQL,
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
- **`dbt`**: levanta un contenedor de servicio `postgres:19-alpine` y ejecuta
  `lotofacil init-db` + `lotofacil load` (carga los archivos JSON que ya están en
  `data/raw/` en el repositorio, sin llamar a la API de la Caixa), seguidos de
  `dbt seed`, `dbt run` y `dbt test`, luego `uv run pytest -m database` (el rol de solo
  lectura y las tools del servidor MCP contra la base de datos construida),
  `lotofacil report --check`, para que el informe guardado en el repositorio
  siempre coincida con los datos, y, por último, `scripts/notebooks.py`, que ejecuta
  los tres notebooks del informe de principio a fin y falla ante cualquier error
  (sus salidas no se comparan).
- **`docker`**: construye la [imagen de Docker](#imagen-de-docker) (que ejecuta
  `rebuild.sh` y todas las pruebas de dbt adentro) y ejecuta `docker/smoke_test.sh`,
  una conversación MCP por stdio con el contenedor. No se publica nada.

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
./rebuild.sh                     # carga, construye y prueba todo
uv run lotofacil report          # vuelve a generar docs/report/
uv run python scripts/notebooks.py   # vuelve a ejecutar notebooks/
```

Después hay que hacer commit de `data/raw/`, `docs/report/` y `notebooks/` en una branch y abrir un
pull request; Pages publica el informe una vez que se hace el merge.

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
3. Espera a que el workflow `Docker image` termine en `main` (de 20 a 35 minutos). Hasta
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

El servicio de Postgres del job `dbt` usa el puerto 5432 del host, el mismo que
nuestro contenedor `db`: detenlo antes (`docker compose stop db`) o `act` fallará con
"port is already allocated". Después se levanta de nuevo con
`docker compose up -d db`.

## Dependabot

`.github/dependabot.yml` mantiene al día cuatro ecosistemas, con una frecuencia semanal:
`uv` (`pyproject.toml` y `uv.lock` juntos), `github-actions` (`.github/workflows/`),
`docker-compose` (la imagen de Postgres) y `docker` (las imágenes que usa de base el
`Dockerfile`). Se ejecuta en la infraestructura de GitHub,
no en CI.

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
