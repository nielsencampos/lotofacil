# Roadmap

[English](ROADMAP.md) · **Português (Brasil)**

Para onde o projeto vai daqui. O [README](README.pt-BR.md) descreve o que já existe; este
arquivo trata do que ainda não existe e das questões em aberto que já conhecemos.

## Onde estamos

`Caixa API -> data/raw -> transient.raw -> bronze -> silver -> gold`, tudo reconstruído a
partir de `data/raw/` com `./rebuild.sh`. A modelagem está fechada: uma camada bronze
tipada, um esquema estrela na silver, `gold.cube_contest` (uma linha larga por concurso,
dezenas em arrays, ganhadores por faixa), `gold.similar_contests` (pares de concursos com
13 ou mais das mesmas 15 dezenas), `gold.ball_frequency` (por dezena, com que frequência
ela saiu, em percentual, em várias janelas), `gold.ball_gap` (por dezena, quantos
concursos desde a última vez que saiu e como isso se compara com o próprio histórico) e
`gold.ball_quintets` (toda combinação possível de 5 dezenas, com quantos concursos
sortearam as 5 juntas; 5 porque esse é o piso matemático que dois sorteios sempre têm em
comum). Não há mais tabelas gold planejadas; o que falta é *usar* o que já existe.

## Próximo passo: estatística e probabilidade

Ideias para notebooks em `workspace/`, mais ou menos na ordem em que vale a pena fazer.

1. **Os sorteios parecem justos?** Testar se as 25 dezenas saem com a mesma frequência
   (qui-quadrado) e olhar pares, sequências, a soma das 15 dezenas e a divisão entre pares
   e ímpares. O esperado é que tudo pareça um sorteio justo; o valor está em confirmar
   isso e em saber que os dados estão consistentes.
2. **O que a teoria prevê e o que se observa.** A chance de cada faixa é hipergeométrica,
   `C(15, k) * C(10, 15 - k) / C(25, 15)` para `k` acertos. Comparar com os ganhadores
   de fato informados por faixa em `tier_*_winner_qtty`.
3. **Prêmio e valor esperado.** O `collected_amt` comparado com a soma de
   `ganhadores * prêmio` em todas as faixas dá a parcela da arrecadação que volta em
   prêmios e, a partir dela, o valor esperado de uma aposta. Não precisa de nenhum dado de
   fora.
4. **Comportamento das vendas.** Como o `collected_amt` varia com o prêmio acumulado, o
   dia da semana, os feriados e os sorteios da Independência. É aqui que existe um efeito
   de verdade.
5. **Atrasos.** Já atendido pela `gold.ball_gap` (atraso atual, máximo e médio por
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

- Adicionar `scipy`, `statsmodels` e `matplotlib` ao grupo de dependências `notebook`
  (`uv add --group notebook ...`).
- Ficar com pandas, SQL ou DuckDB. O PySpark só acrescentaria uma JVM para alguns
  milhares de concursos.
- O [CLAUDE.md](CLAUDE.md) registra essas regras e as limitações dos dados abaixo, para
  que toda sessão com um assistente de IA comece a partir delas.

## Limitações conhecidas dos dados

- **Só existem locais para a faixa principal.** A lista de municípios ganhadores não diz
  a faixa na fonte. Ela existe para todo concurso com ganhador de 15 acertos (3.353 de
  3.852, até o concurso 3852) e para nenhum sem, por isso o cubo a chama de `tier_15_*`.
  Isso é uma inferência, não algo que a Caixa documente. As faixas de 11 a 14 não têm
  nenhum dado de local.
- **Os ganhadores por município nem sempre fecham.** A soma deles difere do
  `tier_15_winner_qtty` em 79 concursos (até o concurso 3852), quase sempre por poucas
  unidades. A maior diferença é a do concurso 2034: a fonte informa 103 ganhadores, mas
  os municípios somam 43. Os dois números ficam como a fonte mandou.
- **O preço da aposta não está nos dados**, e ele mudou ao longo dos anos. Estimar o
  número de apostas por concurso exige um seed com o preço por período.
- **Os feriados vêm da BrasilAPI**, que lista tudo como nacional, inclusive Carnaval,
  Sexta-feira Santa, Páscoa e Corpus Christi. O seed fica commitado;
  `uv run lotofacil holidays` o estende (mais ou menos uma vez por ano), e o teste
  `dim_date_years_have_holidays` falha quando falta um ano. Uma coluna com o tipo de
  feriado ou um `business_day_flg` exigiria decidir o que conta como dia útil.
- **O texto da camada bronze fica como a fonte mandou.** Maiúsculas e remoção de acentos
  acontecem na silver, então as colunas de texto das camadas bronze e silver são diferentes de
  propósito.
