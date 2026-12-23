# Como contribuir

[English](CONTRIBUTING.md) · **Português (Brasil)** · [Español (Latinoamérica)](CONTRIBUTING.es-419.md)

Obrigado pelo interesse em contribuir com o projeto!

## Primeiros passos

1. Faça um fork do repositório
2. Clone o seu fork:
   ```bash
   git clone https://github.com/<seu-usuario>/lotofacil.git
   cd lotofacil
   ```
3. Instale o [uv](https://docs.astral.sh/uv/) e sincronize as dependências, com o extra `mcp` e
   o grupo `notebook`, para que os testes do servidor MCP e os notebooks também rodem:
   ```bash
   uv sync --extra mcp --group notebook
   ```
4. Instale os hooks do pre-commit, uma vez só:
   ```bash
   uv run pre-commit install
   ```
5. Copie o arquivo de ambiente e suba o projeto:
   ```bash
   cp .env.example .env
   ./rebuild.sh
   ```
   O [README](README.pt-BR.md) tem a instalação completa e a referência da CLI.

## Trabalhando com um assistente de IA

Se você usa um assistente de IA para programar (Claude Code ou outro), cole o bloco do
[docs/SESSION_PROMPT.pt-BR.md](docs/SESSION_PROMPT.pt-BR.md) ao começar um trabalho novo. Essa
sessão vira a gerente: pergunta em que idioma você quer conversar, confere o estado real do
repositório, planeja e passa cada tarefa para uma subsessão com branch e PR próprios. Não cole o
bloco nas subsessões: quem escreve o briefing delas é a gerente. O bloco também lista as regras
fáceis de quebrar. O [CLAUDE.md](CLAUDE.md) reúne as regras do projeto que o assistente segue.
Para revisões, as skills `ponytail-review` e `ponytail-audit`, em `.claude/skills/`, estão
ajustadas para este pipeline.

## Fazendo mudanças

- Crie uma branch a partir da `main` para a sua mudança; mantenha cada commit focado em uma
  única mudança lógica.
- Os hooks do pre-commit rodam a cada commit: codespell (ortografia em inglês), Ruff (lint e
  formatação), sqlfluff (modelos e testes do dbt) e duas checagens de que o dicionário de dados
  e os notebooks batem com os geradores deles. Para rodar em tudo, use
  `uv run pre-commit run --all-files`. O CI roda os mesmos hooks.
- Todo módulo, classe e função em `src/` e `scripts/` tem uma docstring em inglês, no estilo do
  Google: uma frase dizendo o que faz e depois `Args:`, `Returns:`, `Raises:` ou `Attributes:`
  com o que a assinatura não diz (unidades, formatos, casos especiais, arquivos ou banco de
  dados afetados). Uma função auxiliar pequena e privada só precisa da frase. O Ruff confere as
  públicas. As docstrings dos comandos da CLI e das ferramentas do MCP aparecem para o usuário
  ou vão para o modelo, então escreva-as em texto corrido, sem seções.
- Se mudar um texto em português ou espanhol (`*.pt-BR.md`, `*.es-419.md`, `*pt-BR.toml` ou
  `*es-419.toml`), confira com o LanguageTool (precisa de Java 17+):
  `scripts/languagetool.sh --background && uv run python scripts/check_text.py`.
  O CI também roda essa checagem.
- Se mexer no relatório (`src/lotofacil/report/`), no cliente da API ou no dos feriados
  (testados com HTTP simulado, sem rede) ou no servidor MCP, rode `uv run pytest` e,
  com o banco construído, `uv run pytest -m database`. Depois de qualquer
  mudança nos dados, nos modelos ou no relatório, gere-o de novo com `uv run lotofacil report`
  e faça commit do `docs/report/`; o CI falha quando ele está desatualizado
  (`uv run lotofacil report --check`). Depois, rode de
  novo os notebooks do relatório com `uv run python scripts/notebooks.py` e faça commit de
  `notebooks/`; para mudar um notebook, edite o `scripts/notebooks.py` ou os
  `scripts/notebooks.*.toml`, nunca o `.ipynb`.
- Se mexer num modelo dbt, rode o `./rebuild.sh` duas vezes (uma depois de
  `docker compose down -v` e outra com o banco já populado), para que o build e os testes do
  `dbt test` passem nos dois cenários. Uma mudança que não deveria alterar os dados, como
  formatação, precisa deixar todas as tabelas idênticas.
- Toda tabela e coluna nos yml do dbt precisa de uma `description` em inglês, de uma
  `config.meta.description_pt_br` em português e de uma `config.meta.description_es_419` em
  espanhol. Depois de mudar alguma, rode
  `uv run python scripts/data_dictionary.py` para atualizar o `docs/DATA_DICTIONARY*.md`; o
  hook do pre-commit falha se você esquecer.
- A documentação existe em três línguas: `README.md` (inglês, a principal), `README.pt-BR.md`
  e `README.es-419.md`, e o mesmo vale para ROADMAP, CONTRIBUTING, CODE_OF_CONDUCT, SECURITY, o
  prompt de sessão, os textos do relatório, os prompts do MCP
  (`src/lotofacil/mcp_server/texts/*.toml`) e os textos dos notebooks
  (`scripts/notebooks.*.toml`); o dicionário de dados e as descrições do MCP saem das descrições
  dos yml citadas acima. Altere as três versões no mesmo pull request.
- Se quiser, valide o CI localmente com o [`act`](https://github.com/nektos/act) (veja a
  seção "Rodando localmente com o act" do README). Pare o contêiner `db` antes
  (`docker compose stop db`) para que o Postgres do próprio `act` consiga usar a porta 5432,
  e suba de novo depois (`docker compose up -d db`).

## Enviando um pull request

1. Faça push da sua branch e abra um pull request contra a `main`.
2. Descreva o que mudou, o motivo e como você testou.
3. O CI (as verificações `lint`, `text`, `dbt` e `docker`) precisa passar antes do merge.

Código, comentários, commits, issues e pull requests ficam em inglês. A conversa nas issues
e nos PRs pode ser em português, sem problema.

## Relatando bugs ou sugerindo recursos

Use os modelos de issue (Bug report ou Feature request) ao abrir uma issue.
