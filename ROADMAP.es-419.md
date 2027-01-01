# Roadmap

[English](ROADMAP.md) · [Português (Brasil)](ROADMAP.pt-BR.md) · **Español (Latinoamérica)**

Hacia dónde va el proyecto. El [README](README.es-419.md) describe lo que ya existe; este
archivo trata de lo que todavía no existe y de las preguntas abiertas que ya conocemos.

## Dónde estamos

`Caixa API -> data/raw -> transient.raw -> bronze -> silver -> gold`, todo reconstruido a
partir de `data/raw/` con `./rebuild.sh`. El modelado está cerrado, y el informe de
estadísticas lee de él: una capa bronze tipada, un esquema estrella en silver,
`gold.cube_contest` (una fila ancha por concurso, números en arrays, ganadores por
categoría), `gold.similar_contests` (pares de concursos que comparten 13 o más de los
mismos 15 números), `gold.ball_frequency` (por número, con qué frecuencia salió, en
porcentaje, en varias ventanas), `gold.ball_gap` (por número, cuántos concursos pasaron
desde la última vez que salió y cómo se compara eso con su propio historial) y
`gold.ball_quintets` (cada combinación posible de 5 números, con cuántos concursos
sortearon los 5 juntos; 5 porque ese es el piso matemático que dos sorteos siempre
comparten). No hay más tablas gold planeadas; lo que queda es *usar* lo que ya existe. La
base de datos es un archivo DuckDB guardado en el repositorio. Además del informe, los
notebooks y un servidor MCP de solo lectura también leen de ella, una imagen de Docker trae
ese servidor listo para usar, y la documentación está en inglés, portugués de Brasil y
español de Latinoamérica.

## Hecho en la versión 1.1.0: el informe de estadísticas

Las tres primeras ideas del roadmap anterior ahora son el
[informe de estadísticas](https://nielsencampos.github.io/lotofacil/es-419/)
(`uv run lotofacil report`; consulta el [README](README.es-419.md#informe-de-estadísticas)):

1. **¿Los sorteos parecen justos?** Frecuencia de los números (con la varianza de sorteos
   sin reposición), pares e impares, la suma de los números y las rachas, con la
   corrección de Holm.
2. **Lo que predice la teoría frente a lo observado.** Las probabilidades hipergeométricas
   de cada categoría comparadas con los ganadores informados, usando las apuestas que se
   desprenden de `collected_amt` y del nuevo seed `bet_prices`.
3. **Premios y valor esperado.** La parte de la recaudación pagada en premios, por año, y
   cuánto devuelve una apuesta al precio actual.

Los concursos parecidos se comparan con los conteos que predice el azar, y un test de dbt
avisa si dos concursos llegan a repetir los 15 números.

## Intentado en la versión 1.2.0: la actualización programada de los datos

Un workflow de GitHub Actions iba a buscar los concursos nuevos todos los días y abrir un
pull request que se fusionara solo cuando pasara el CI. La API de la Caixa bloquea los
runners alojados de GitHub (ver la limitación más abajo), así que el workflow está
desactivado y los datos se actualizan a mano (consulta el
[README](README.es-419.md#cómo-actualizar-los-datos)). Lo que salió de ese trabajo se queda:
`lotofacil update` ahora falla cuando la API da error y espera a que los concursos se
publiquen completos, y `main` exige los checks del CI antes de un merge.

## Hecho en la versión 2.0.0: el servidor MCP, el español y los notebooks

- **Un servidor MCP.** `lotofacil mcp` sirve las tablas de gold y silver, solo para
  lectura, a un host MCP (Claude Desktop, Claude Code, un IDE), para que se pueda preguntar
  sobre los datos en lenguaje natural (consulta el [README](README.es-419.md#servidor-mcp)):
  un rol de base de datos que solo puede leer gold y silver, siete tools fijas, las
  descripciones de todas las tablas y columnas en inglés, portugués o español, y las reglas
  básicas enviadas junto con ellas.
- **Español de Latinoamérica** como tercer idioma de la documentación, del informe, del
  diccionario de datos y de las descripciones del MCP.
- **Los notebooks del informe** (`notebooks/`, uno por idioma; consulta el
  [README](README.es-419.md#notebooks)): el informe rehecho paso a paso y, después, una
  consulta para cada tabla silver y gold.

## Hecho en la versión 2.1.0: consultas libres, prompts y una imagen de Docker

La versión 3.0.0 reemplazó las partes de los puntos 1 y 3 que dependían de PostgreSQL (ver más
abajo).

1. **Consultas libres.** `query_sql` ejecuta un `select` propio del host sobre gold y
   silver, protegida por PostgreSQL, no por una revisión del texto del SQL. Los valores por
   defecto del rol (solo lectura y límite de tiempo) no alcanzaban por sí solos (la sesión
   puede cambiarlos), así que el texto va a un cursor, que acepta una sola consulta, por el
   protocolo extendido, que rechaza una segunda sentencia; las filas salen del `fetch`; el
   límite de tiempo se fija antes; y el rol perdió `set_config()` y recibió un
   `temp_file_limit` que solo un superusuario puede cambiar. Las pruebas intentan contra la
   base real todos los desvíos conocidos.
2. **Prompts.** `describe_contest`, `explain_report_section`, `sales_vs_prize` y
   `check_a_claim`, en inglés, portugués o español.
3. **Una imagen de Docker.** `ghcr.io/nielsencampos/lotofacil` trae PostgreSQL con la base
   de datos ya construida y el servidor MCP por stdio, así que solo hace falta Docker para
   usar los datos (consulta el [README](README.es-419.md#imagen-de-docker)).

Los textos de las tools y de los prompts nunca dicen que un número está "atrasado" o
"caliente" (un test revisa las palabras), y los únicos valores p que dan las tools fijas
vienen del informe, ya corregidos. Con SQL libre, un modelo puede calcular cualquier cosa,
así que ahí las reglas pasan a ser un consejo para el host, no algo que el servidor pueda
imponer.

## Hecho en la versión 3.0.0: DuckDB en lugar de PostgreSQL

DuckDB reemplazó a PostgreSQL por completo. Primero hubo un prototipo, en el que las 24 tablas
salieron idénticas a las de PostgreSQL, hasta el concurso 3861. Qué se decidió y por qué:

- **La base de datos es un solo archivo, guardado en el repositorio.** `data/lotofacil.duckdb`
  solo tiene silver y gold (5.8 MB). dbt construye todas las capas en
  `dbt/target/build.duckdb`, que git ignora, y `lotofacil publish` escribe el archivo del
  repositorio solo después de que pasan las pruebas. `data/raw/` sigue siendo la fuente de
  verdad. Cada actualización de los datos suma entre 0.2 y 0.35 MB al historial de git.
- **Las claves las garantizan solo las pruebas de dbt**: 24 primarias, 10 únicas y 11
  foráneas. Declaradas en la base de datos, crearían índices que llevarían el archivo a
  18.9 MB.
- **Nada es incremental.** Se probó con `gold.similar_contests`: con 7 concursos nuevos tardó
  0.14 s, frente a 0.16 s de la construcción completa, y una corrección en un concurso
  antiguo dejó 9 filas desactualizadas.
- **`query_sql` se ejecuta en un proceso aparte**, con límites del sistema operativo, porque
  la configuración de DuckDB no contiene el tiempo ni la memoria en todos los casos. En macOS
  y en Windows, el límite de memoria es más débil.
- **El proyecto se ejecuta sin Docker.** La imagen de Docker solo tiene el servidor MCP y
  copia el archivo ya listo.

La construcción quedó más rápida, medida en una máquina en la nube con 4 núcleos:

| | PostgreSQL | DuckDB |
|---|---:|---:|
| `dbt run` | 46.9 s | 6.5 s |
| `gold.similar_contests` | 43.2 s | 0.16 s |

La mayor parte de la mejora en `gold.similar_contests` viene de la consulta nueva, que compara
los concursos como números de 25 bits: solo con ella, PostgreSQL ya tarda 1.0 s.

## Próximos pasos

1. **Comportamiento de las ventas.** Cómo varía `collected_amt` con el premio acumulado,
   el día de la semana, los feriados y los sorteos de la Independencia. Aquí es donde
   existe un efecto real.
2. **El resultado de la frecuencia de los números.** El test de frecuencia del informe
   rechaza un sorteo justo (valor p ajustado de alrededor de 0.001 hasta el concurso
   3867), mientras que pares e impares, sumas y rachas parecen justos. Mirando
   después, la desviación está casi toda en la segunda mitad del historial. Esa división
   se eligió después de ver los datos, así que es una pista, no un resultado. Un estudio
   posterior debería decir de antemano qué va a probar (por ejemplo, cambios de equipo o
   de lugar, a partir de `location_nm` y de las fechas) y corregir por ello. Nada de eso
   haría que un número esté "atrasado".
3. **Intervalos.** Ya cubierto por `gold.ball_gap` (intervalo actual, máximo y promedio
   por número); es solo descriptivo, no queda nada por calcular aquí.

### Reglas básicas

- Los sorteos son independientes: los resultados pasados no dicen nada sobre el próximo,
  así que nada de esto predice los números. Hay que presentarlo como descripción y
  validación, nunca como método.
- Con 25 números y miles de sorteos, algún patrón va a parecer significativo por puro
  azar. Hay que informar los valores p con corrección por comparaciones múltiples y decir
  cuántas cosas se probaron.
- El aprendizaje automático modela el *dinero* (`collected_amt` a partir del premio
  acumulado, el día de la semana y los feriados), no el sorteo. Un modelo que "predice"
  los números debería acertar exactamente lo que acierta el azar, lo cual ya es en sí una
  buena prueba de cordura.

### Herramientas

- `matplotlib` es una dependencia de ejecución (los gráficos del informe); los valores p
  del chi cuadrado salen de una función exacta corta, así que `scipy` no hace falta. Agrega `statsmodels` al grupo `notebook` cuando un notebook lo necesite
  (`uv add --group notebook ...`).
- Seguir con pandas y SQL en DuckDB. PySpark solo agregaría una JVM para unos pocos miles de
  concursos.
- [CLAUDE.md](CLAUDE.md) registra estas reglas y las limitaciones de los datos de abajo,
  para que cada sesión con un asistente de IA parta de ellas.

## Limitaciones conocidas de los datos

- **La API de la Caixa no responde a los runners alojados de GitHub.** El firewall de
  Azion delante de `caixa.gov.br` les responde con 403, incluso para la página de inicio
  del sitio, con o sin encabezados de navegador, mientras que una máquina en Brasil recibe
  200. La descarga tiene que ejecutarse desde Brasil, así que la actualización de los
  datos es manual. Un runner propio o un proxy en Brasil permitirían sortear el bloqueo;
  un espejo mantenido por terceros no sirve, porque `data/raw/` guarda exactamente lo que
  envió la Caixa.

- **Solo hay ubicaciones para la categoría principal.** La lista de municipios ganadores
  no indica la categoría en la fuente. Existe para todo concurso con un ganador de 15
  aciertos (3,367 de 3,867, hasta el concurso 3867) y para ninguno sin él, por eso el
  cubo la llama `tier_15_*`. Es una inferencia, no algo que documente la Caixa. Las
  categorías de 11 a 14 no tienen ningún dato de ubicación.
- **Los ganadores por municipio no siempre cuadran.** Su suma difiere de
  `tier_15_winner_qtty` en 79 concursos (hasta el concurso 3867), casi siempre por pocas
  unidades. La mayor diferencia es la del concurso 2034: la fuente informa 103 ganadores,
  pero sus municipios suman 43. Ambos números se guardan tal como los envió la fuente.
- **Algunas fechas del próximo concurso son incorrectas en la fuente.** `next_draw_dt` se
  guarda tal como llegó. El concurso 2581 (de 2022) trae una fecha de 2008, el 845 una fecha
  una semana anterior a la de su propio sorteo y el 3715 el día de su propio sorteo. En 13
  concursos (hasta el concurso 3867) no es la fecha en que se sorteó el concurso siguiente.
- **El precio de la apuesta no viene en la API.** Viene del seed `bet_prices`, armado a
  partir de actos oficiales y anuncios de la Caixa. Para 2009, 2014 y 2015 la fuente da
  solo una fecha, así que el primer concurso con el precio nuevo es el primero sorteado
  después de ella; la fecha de 2009 es la que tiene la fuente más débil. El número de
  apuestas se estima como `collected_amt / bet_price_amt`, en equivalentes de apuesta
  simple.
- **El concurso 3780 tiene la mitad de los premios fijos.** Los premios de 11, 12 y 13
  aciertos equivalen a 2, 4 y 10 veces el precio de la apuesta simple, pero en este concurso
  de la Independencia (15/09/2026) la fuente trae R$ 3.50, R$ 7.00 y R$ 17.50 en lugar de
  R$ 7.00, R$ 14.00 y R$ 35.00. El motivo no está confirmado, así que los valores se guardan
  tal como llegaron. Reducen el retorno promedio de una apuesta al precio actual en el
  informe: hasta el concurso 3867 es de R$ 1.37 y sería de alrededor de R$ 1.39 con los
  premios habituales.
- **La recaudación empieza en el concurso 429.** Antes de él, `collected_amt` (y las
  columnas del concurso especial y de la reserva) vienen en 0 en la fuente, aunque el premio
  de cada categoría sí está, así que las secciones de dinero del informe empiezan ahí.
- **Los feriados vienen de BrasilAPI**, que lista todo como nacional, incluidos Carnaval,
  Sexta-feira Santa, Páscoa y Corpus Christi. El seed está en el repositorio;
  `uv run lotofacil holidays` lo extiende (más o menos una vez al año), y el test
  `dim_date_years_have_holidays` falla cuando falta un año (la próxima vez será en 2028).
  Una columna con el tipo de feriado o un `business_day_flg` exigiría decidir qué cuenta
  como día hábil.
- **El texto de bronze se queda tal como lo envió la fuente.** El paso a mayúsculas y la
  eliminación de acentos ocurren en silver, así que las columnas de texto de bronze y
  silver son distintas a propósito.
