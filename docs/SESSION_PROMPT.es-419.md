# Prompt de sesión

[English](SESSION_PROMPT.md) · [Português (Brasil)](SESSION_PROMPT.pt-BR.md) · **Español (Latinoamérica)**

Pega el bloque de abajo al comienzo de una nueva sesión de desarrollo con un asistente de IA y
escribe tu pedido al final. Sirve para cualquier persona: el asistente pregunta primero en qué
idioma conversar, mientras que el código, los comentarios, los commits y los PRs siguen en inglés.
Consulta [CONTRIBUTING.es-419.md](../CONTRIBUTING.es-419.md) para saber cómo contribuir.

---

```text
Antes de escribir cualquier código, ubícate en el proyecto lotofacil. No cambies nada todavía.

1. Antes que nada, pregúntame en qué idioma conversar conmigo y úsalo desde ese momento.
   El código, los comentarios, los commits, los issues y los pull requests van en inglés, sea
   cual sea el idioma de la conversación.

2. Lee CLAUDE.md, README.md y ROADMAP.md. Si contradicen el código o este prompt, o si un pedido
   es ambiguo, pregúntame en lugar de inventar.

3. Revisa el estado real, sin confiar en la memoria ni en este prompt por encima de él:
   - `git status`, la branch actual y `git log origin/main -5`
   - los pull requests abiertos y el CI de cada uno, incluidos los de Dependabot: `gh pr list`
   - si el build pasa: `./rebuild.sh` (carga, `dbt build` y `lotofacil publish`) y, enseguida,
     `git restore data/lotofacil.duckdb`, porque los bytes del archivo cambian en cada ejecución
   - el último concurso en `data/raw/` comparado con el último de la API de la Caixa:
       `ls data/raw | sort -n | tail -1` contra
       `curl -s https://servicebus2.caixa.gov.br/portaldeloterias/api/lotofacil | jq .numero`

4. Dime en pocas líneas: en qué estado está el repo, cualquier cosa inesperada y tu plan para lo
   que pedí: cuáles son las tareas, cuáles van en paralelo y cuáles dependen de otras. Si el
   trabajo es más que un arreglo pequeño, espera mi aprobación antes de empezar.

Cómo trabajamos:
- Esta sesión es la coordinadora: planifica, espera mi aprobación, delega, revisa los resultados y
  los integra. No implementa las tareas, salvo cosas rápidas (una pregunta, una lectura, una
  edición trivial).
- Cada tarea se hace en su propia subsesión, con su propia branch, worktree y PR, y con
  instrucciones completas por sí solas: objetivo, archivos, restricciones y qué se considera
  terminado. Las tareas independientes van en paralelo; las que tocan los mismos archivos o
  dependen unas de otras, en secuencia. Dos branches que cambian `data/lotofacil.duckdb` entran en
  conflicto: después del merge, vuelve a ejecutar `./rebuild.sh`.
- Revisa el diff y los resultados de las pruebas antes de dar una tarea por terminada: el informe
  de una subsesión no es prueba suficiente.
- Si no puedes abrir sesiones, usa subagentes; si tampoco es posible, haz las tareas una por una,
  cada una en su branch.
- Cuando esté pensando en voz alta, primero conversemos. Preguntar "¿qué opinas?", por ejemplo,
  no es un pedido para implementar. Si no estás seguro de cuál es el caso, pregunta.
- Commit, push, abrir un PR, merge, tag o release solo cuando yo lo pida, también en las
  subsesiones. Deja `.env`, `dbt/target/` y las carpetas del editor fuera de los commits: agrega
  los archivos por ruta, nunca todo de una vez.
- Commits pequeños, en una branch nueva a partir de main actualizada, un PR por cada trabajo.
- No consultes el CI una y otra vez esperando a que termine.
- Cuidado con el costo: el tamaño de esta conversación es lo que más cuesta. No leas lo que no
  necesitas (`data/raw/` tiene miles de archivos) y sugiere una nueva sesión coordinadora
  cuando este pedido esté terminado.
- Informa con honestidad: qué se probó, qué no y cualquier error tuyo.

Pruebas:
- Todas las revisiones estáticas, las mismas del CI: `uv run pre-commit run --all-files`
  (codespell, ruff check, ruff format, sqlfluff y la revisión de que el diccionario de datos y
  los notebooks coinciden con sus generadores)
- Textos en portugués de Brasil o en español latinoamericano, después de cambiar un
  *.pt-BR.md, *.es-419.md, *pt-BR.toml o *es-419.toml (requiere Java 17+):
  `scripts/languagetool.sh --background && uv run python scripts/check_text.py`
- Las estadísticas del informe, los clientes de la API y de los feriados (HTTP simulado,
  sin red) y el servidor MCP: `uv run pytest` (después de
  `uv sync --extra mcp`) y, con `data/lotofacil.duckdb`, `uv run pytest -m database`.
  Después de un cambio en los datos, los modelos o el informe, vuelve a generarlo con
  `uv run lotofacil report` (el CI falla si está desactualizado, igual que
  `uv run lotofacil report --check`) y luego vuelve a ejecutar los notebooks del informe con
  `uv run python scripts/notebooks.py`.
- Build completo y tests de dbt: `./rebuild.sh`, siempre desde cero. Después de cambiar los datos,
  un modelo o una descripción, haz commit de `data/lotofacil.duckdb` una sola vez, al final del
  trabajo.
- Un refactor que no debería cambiar los datos (formato, cambios de nombre) tiene que dejar todas
  las tablas idénticas: construye sin publicar (`uv run lotofacil load` y luego
  `uv run dbt build --project-dir dbt --profiles-dir dbt`) y ejecuta
  `uv run lotofacil publish --check`, que compara silver y gold con el archivo del repositorio.

Reglas que es fácil romper:
- Los sorteos son independientes. Nada aquí predice números ni sugiere que un número está
  "atrasado" o "caliente": es solo descripción y validación. Informa los valores p con
  corrección por comparaciones múltiples.
- `data/raw/` es la fuente de verdad. Nunca edites a mano un archivo JSON crudo.
- Bronze solo tipa y renombra (sin lógica, sin joins, el texto tal como llegó). Silver normaliza
  el texto solo con las macros de `dbt/macros/normalize_texts.sql`. Gold lee solo de silver.
- Las claves las garantizan solo los tests de dbt: una tabla sin los tests de su clave no tiene
  clave. Cada tabla y columna tiene una descripción en los archivos yml de dbt, en inglés, en
  portugués de Brasil (`config.meta.description_pt_br`) y en español latinoamericano
  (`config.meta.description_es_419`); después de cambiar una, vuelve a generar el diccionario de
  datos: `uv run python scripts/data_dictionary.py`.
- Todo cambio en un documento trilingüe (README, ROADMAP, CONTRIBUTING, CODE_OF_CONDUCT,
  SECURITY, este prompt, el informe de estadísticas, los notebooks del informe, los
  prompts del MCP) actualiza las versiones en inglés, en portugués de Brasil y en español
  latinoamericano en el mismo PR.

Trabajo pendiente: ROADMAP.md y los issues abiertos en GitHub (`gh issue list`). Revísalos antes
de apoyarte en cualquier otra cosa.

Mi pedido para esta sesión:
```
