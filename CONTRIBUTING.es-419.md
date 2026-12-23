# Cómo contribuir

[English](CONTRIBUTING.md) · [Português (Brasil)](CONTRIBUTING.pt-BR.md) · **Español (Latinoamérica)**

¡Gracias por tu interés en contribuir con este proyecto!

## Primeros pasos

1. Haz un fork del repositorio
2. Clona tu fork:
   ```bash
   git clone https://github.com/<your-username>/lotofacil.git
   cd lotofacil
   ```
3. Instala [uv](https://docs.astral.sh/uv/) y sincroniza las dependencias, con el extra `mcp` y
   el grupo `notebook`, para que también se ejecuten los tests del servidor MCP y los notebooks:
   ```bash
   uv sync --extra mcp --group notebook
   ```
4. Instala los hooks de pre-commit, una sola vez:
   ```bash
   uv run pre-commit install
   ```
5. Construye la base de datos una vez, para comprobar que todo funciona, y luego descarta la copia
   nueva del archivo:
   ```bash
   ./rebuild.sh
   git restore data/lotofacil.duckdb
   ```
   El [README](README.es-419.md) tiene la instalación completa y la referencia de la CLI.

## Trabajar con un asistente de IA

Si usas un asistente de IA para programar (Claude Code u otro), pega el bloque de
[docs/SESSION_PROMPT.es-419.md](docs/SESSION_PROMPT.es-419.md) al comenzar un trabajo nuevo.
Esa sesión pasa a ser la coordinadora: pregunta en qué idioma quieres conversar, revisa el estado
real del repositorio, planifica y asigna cada tarea a una subsesión con su propia branch y su
propio PR. No pegues el bloque en las subsesiones: la coordinadora les da las instrucciones. El
bloque también enumera las reglas que es fácil romper. [CLAUDE.md](CLAUDE.md) reúne las reglas del
proyecto que sigue el asistente. Para revisiones, las skills `ponytail-review` y `ponytail-audit`,
en `.claude/skills/`, están ajustadas para este pipeline.

## Hacer cambios

- Crea una branch a partir de `main` para tu cambio; mantén cada commit enfocado en un solo
  cambio lógico.
- Los hooks de pre-commit se ejecutan en cada commit: codespell (ortografía en inglés), Ruff
  (lint y formato), sqlfluff (modelos y tests de dbt) y dos revisiones de que el diccionario
  de datos y los notebooks coinciden con sus generadores. Para ejecutarlos sobre todo, usa
  `uv run pre-commit run --all-files`. El CI ejecuta los mismos hooks.
- Cada módulo, clase y función de `src/` y `scripts/` tiene una docstring en inglés, al estilo
  de Google: una oración que dice qué hace y luego `Args:`, `Returns:`, `Raises:` o
  `Attributes:` con lo que la firma no dice (unidades, formatos, casos especiales, archivos o
  base de datos que toca). A una función auxiliar pequeña y privada le basta con la oración.
  Ruff revisa las públicas. Las docstrings de los comandos de la CLI y de las herramientas del
  MCP se le muestran al usuario o se envían al modelo, así que son texto corrido, sin secciones.
- Si cambias un texto en portugués o español (`*.pt-BR.md`, `*.es-419.md`, `*pt-BR.toml` o
  `*es-419.toml`), revísalo con LanguageTool (requiere Java 17+):
  `scripts/languagetool.sh --background && uv run python scripts/check_text.py`.
  El CI también lo ejecuta.
- Si tocas el informe (`src/lotofacil/report/`), el cliente de la API o el de los feriados
  (probados con HTTP simulado, sin red) o el servidor MCP, ejecuta `uv run pytest` y,
  con `data/lotofacil.duckdb`, `uv run pytest -m database`. Después de
  cualquier cambio en los datos, los modelos o el informe, vuelve a generarlo con
  `uv run lotofacil report` y haz commit de `docs/report/`; el CI falla cuando está
  desactualizado (`uv run lotofacil report --check`). Luego vuelve a ejecutar los notebooks del informe con
  `uv run python scripts/notebooks.py` y haz commit de `notebooks/`; para cambiar un
  notebook, edita `scripts/notebooks.py` o los `scripts/notebooks.*.toml`, nunca el `.ipynb`.
- Si tocas un modelo dbt, un seed o una descripción, ejecuta `./rebuild.sh`, que construye y prueba
  todo desde cero, y haz commit de `data/lotofacil.duckdb` una sola vez, al final del trabajo: cada
  versión del archivo queda en el historial de git. Si nada de eso cambió, deja el archivo fuera
  del commit (`git restore data/lotofacil.duckdb`): sus bytes cambian en cada ejecución.
- Un cambio que no debería alterar los datos, como el formato, tiene que dejar todas las tablas
  idénticas. Para comprobar silver y gold, construye sin publicar y compara con el archivo del
  repositorio:
  `uv run lotofacil load`, `uv run dbt build --project-dir dbt --profiles-dir dbt` y
  `uv run lotofacil publish --check`.
- Cada tabla y columna en los archivos yml de dbt necesita una `description` en inglés, una
  `config.meta.description_pt_br` en portugués de Brasil y una
  `config.meta.description_es_419` en español latinoamericano. Después de cambiarlas,
  ejecuta `uv run python scripts/data_dictionary.py` para actualizar
  `docs/DATA_DICTIONARY*.md`; el hook de pre-commit falla si te olvidas.
- La documentación existe en tres idiomas: el inglés es el principal (`README.md`) y al
  lado están el portugués de Brasil (`README.pt-BR.md`) y el español latinoamericano
  (`README.es-419.md`); lo mismo vale para ROADMAP, CONTRIBUTING, CODE_OF_CONDUCT, SECURITY
  y el prompt de sesión, además de los textos del informe, los prompts del MCP
  (`src/lotofacil/mcp_server/texts/*.toml`) y los textos de los notebooks
  (`scripts/notebooks.*.toml`); el diccionario de datos y las descripciones del MCP salen de
  las descripciones de los yml mencionadas arriba. Cada cambio en la documentación
  actualiza las tres versiones en el mismo pull request.
- Si quieres, valida el CI localmente con [`act`](https://github.com/nektos/act) (consulta
  la sección "Ejecución local con `act`" del README).

## Enviar un pull request

1. Haz push de tu branch y abre un pull request contra `main`.
2. Describe qué cambió, por qué y cómo lo probaste.
3. El CI (los checks `lint`, `text`, `dbt` y `docker`) tiene que pasar antes del merge.

El código, los comentarios, los commits, los issues y los pull requests van en inglés. La
conversación en los issues y los PRs puede ser en español, sin problema.

## Reportar bugs o sugerir funcionalidades

Usa las plantillas de issue (Bug report o Feature request) al abrir un issue.
