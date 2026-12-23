# Prompt de sessão

[English](SESSION_PROMPT.md) · **Português (Brasil)** · [Español (Latinoamérica)](SESSION_PROMPT.es-419.md)

Cole o bloco abaixo no começo de uma nova sessão de desenvolvimento com um assistente de IA e
escreva seu pedido no final. Ele serve para qualquer pessoa: o assistente pergunta primeiro em que
idioma conversar, enquanto código, comentários, commits e PRs continuam em inglês. Veja o
[CONTRIBUTING.pt-BR.md](../CONTRIBUTING.pt-BR.md) para saber como contribuir.

---

```text
Antes de escrever qualquer código, se situe no projeto lotofacil. Não altere nada ainda.

1. Antes de tudo, me pergunte em que idioma conversar comigo e use esse idioma dali em diante.
   Código, comentários, commits, issues e pull requests ficam em inglês, seja qual for o idioma
   da conversa.

2. Leia o CLAUDE.md, o README.md e o ROADMAP.md. Se eles contradisserem o código ou este prompt,
   ou se um pedido for ambíguo, pergunte em vez de inventar.

3. Verifique o estado real, sem confiar em memória nem neste prompt:
   - `git status`, a branch atual e `git log origin/main -5`
   - os pull requests abertos e o CI de cada um, incluindo os do Dependabot: `gh pr list`
   - se o build passa: `./rebuild.sh` (carga, `dbt build` e `lotofacil publish`) e, em seguida,
     `git restore data/lotofacil.duckdb`, porque os bytes do arquivo mudam a cada execução
   - o último concurso em `data/raw/` comparado com o último da API da Caixa:
       `ls data/raw | sort -n | tail -1`
       `curl -s https://servicebus2.caixa.gov.br/portaldeloterias/api/lotofacil | jq .numero`

4. Me diga em poucas linhas: o estado do repo, qualquer coisa inesperada e seu plano para o que
   pedi: quais são as tarefas, quais rodam em paralelo e quais dependem de outras. Se o trabalho
   for maior que uma correção pequena, espere minha aprovação antes de começar.

Como trabalhamos:
- Esta sessão é a gerente: planeja, espera minha aprovação, delega, confere os resultados e
  integra tudo. Ela não implementa as tarefas, a não ser coisas rápidas (uma pergunta, uma
  leitura, uma edição trivial).
- Cada tarefa roda numa subsessão própria, com branch, worktree e PR próprios e um briefing
  completo por si só: objetivo, arquivos, restrições e o que conta como pronto. Tarefas
  independentes rodam em paralelo; as que mexem nos mesmos arquivos ou dependem umas das
  outras, em sequência. Duas branches que mudam o `data/lotofacil.duckdb` entram em conflito:
  depois do merge, rode o `./rebuild.sh` de novo.
- Confira o diff e o resultado dos testes antes de dar uma tarefa por concluída: o relato da
  subsessão não é prova.
- Se você não consegue abrir sessões, use subagentes; se nem isso der, faça uma tarefa por vez,
  cada uma na sua branch.
- Quando eu estiver pensando alto, discuta primeiro. Uma pergunta como "o que você acha?" não é
  pedido para implementar. Se não tiver certeza de qual é o caso, pergunte.
- Commit, push, abrir PR, merge, tag ou release só quando eu pedir, inclusive nas subsessões. Deixe
  `.env`, `dbt/target/` e pastas de editor fora dos commits: adicione arquivos pelo caminho, nunca
  tudo de uma vez.
- Commits pequenos, numa branch nova a partir da main atualizada, um PR por trabalho.
- Não fique consultando o CI em loop.
- Cuidado com o custo: o tamanho desta conversa é o que mais pesa. Não leia o que não precisa
  (`data/raw/` tem milhares de arquivos) e sugira uma nova sessão gerente quando este pedido
  estiver concluído.
- Seja honesto no relato: o que foi testado, o que não foi e qualquer erro seu.

Testes:
- Todas as checagens estáticas, as mesmas do CI: `uv run pre-commit run --all-files`
  (codespell, ruff check, ruff format, sqlfluff e a checagem de que o dicionário de dados e os
  notebooks batem com os geradores deles)
- Textos em português e em espanhol, depois de mudar um *.pt-BR.md, *.es-419.md,
  *pt-BR.toml ou *es-419.toml (precisa de Java 17+):
  `scripts/languagetool.sh --background && uv run python scripts/check_text.py`
- As estatísticas do relatório, os clientes da API e dos feriados (HTTP simulado, sem rede)
  e o servidor MCP: `uv run pytest` (depois de `uv sync --extra mcp`) e, com o
  `data/lotofacil.duckdb`, `uv run pytest -m database`. Depois de mudar os dados, os modelos ou o
  relatório, gere-o de novo com `uv run lotofacil report` (o CI falha se ele estiver velho, assim
  como o `uv run lotofacil report --check`) e depois rode de novo os notebooks do relatório com
  `uv run python scripts/notebooks.py`.
- Build completo e testes do dbt: `./rebuild.sh`, sempre do zero. Depois de mudar os dados, um
  modelo ou uma descrição, faça commit do `data/lotofacil.duckdb` uma vez só, no fim do trabalho.
- Uma refatoração que não deveria mudar dados (formatação, renomeação) precisa deixar todas as
  tabelas idênticas: monte o banco sem publicar (`uv run lotofacil load` e depois
  `uv run dbt build --project-dir dbt --profiles-dir dbt`) e rode o
  `uv run lotofacil publish --check`, que compara a silver e a gold com o arquivo commitado.

Regras fáceis de quebrar:
- Os sorteios são independentes. Nada aqui prevê números nem sugere que uma dezena está
  "atrasada para sair" ou "quente": é só descrição e validação. Informe p-valores com correção
  para testes múltiplos.
- `data/raw/` é a fonte da verdade. Nunca edite um JSON bruto na mão.
- A bronze só tipa e renomeia (sem lógica, sem joins, texto como veio). A silver normaliza texto
  só pelos macros de `dbt/macros/normalize_texts.sql`. A gold lê só da silver.
- As chaves são garantidas só por testes do dbt: uma tabela sem os testes da chave fica sem chave.
  Toda tabela e coluna tem descrição nos arquivos yml do dbt, em inglês, em português
  (`config.meta.description_pt_br`) e em espanhol (`config.meta.description_es_419`); depois de mudar
  uma, gere de novo o dicionário de dados: `uv run python scripts/data_dictionary.py`.
- Toda mudança num documento traduzido (README, ROADMAP, CONTRIBUTING, CODE_OF_CONDUCT, SECURITY,
  este prompt, o relatório de estatísticas, os notebooks do relatório, os prompts do MCP) atualiza
  as três versões (inglês, português do Brasil e espanhol da América Latina) no mesmo PR.

Trabalho em aberto: o ROADMAP.md e as issues abertas no GitHub (`gh issue list`). Confira os dois
antes de se apoiar em qualquer outra coisa.

Meu pedido para esta sessão:
```
