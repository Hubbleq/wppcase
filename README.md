# Case DataOps: integração com API e cruzamento SQL

Pipeline em Python que autentica na API de relatórios, gera e baixa `transactions`, `products`
e `media_performance`, cruza transações com produtos e salva tudo em `output/`. O cruzamento
Realizado x Planejado está em SQL padrão BigQuery, validado no DuckDB e no BigQuery Sandbox.

## Fluxo

1. `auth`: obtém o token e reaproveita enquanto for válido.
2. `extract`: chama `generate_report` com os últimos 60 dias e guarda o process_id.
3. `extract`: faz polling do `check_report` até `ready=true`.
4. `extract`: baixa `transactions`, `products` e `media_performance` com `get_data`.
5. `transform` e `export`: cruza transactions x products e grava os CSVs em `output/`.
6. `scripts/validate_sql.py`: roda o SQL sobre o media_performance e o planejado e exporta o consolidado.

## process_id

```
e3acc274-139e-4c86-be29-ec19e46c5b1e   (período 2026-10-11 a 2026-12-09)
```

A execução que gera o relatório grava o process_id e o período em `output/process_id.txt` (com `--process-id` o arquivo não muda).

## Como rodar

Requer Python 3.10+.

```bash
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt

# Gera o .env a partir do credenciais.json (só os nomes das chaves são exibidos)
python scripts/make_env.py caminho/para/credenciais.json

# Parte 1: API -> output/
python -m src.main
python -m src.main --process-id <id>   # reaproveita um relatório já gerado

# Parte 2: roda o SQL no DuckDB, imprime as checagens e exporta o consolidado se estiver tudo ok
python scripts/validate_sql.py

# Testes (sem rede)
pytest -q
```

## Configuração

- `.env`: `API_URL`, `CLIENT_ID`, `CLIENT_SECRET`, `JWT_KEY` e `REPORT_DAYS` (padrão 60, máximo 60).
- `src/config.py`: timeout HTTP, número de retries, backoff, intervalo e timeout do polling.

## Saídas

| Arquivo | Conteúdo |
|---|---|
| `output/transactions_products.csv` | Uma linha por produto, no formato final pedido |
| `output/media_performance.csv` | Realizado de mídia, base da Parte 2 |
| `output/consolidado_planejado_realizado.csv` | Cruzamento final por origem, formato, objetivo e data |
| `output/raw/*.json` | Respostas brutas da API (fora do git) |

Colunas do consolidado:

| Coluna | Descrição |
|---|---|
| `origem`, `formato`, `objetivo`, `data` | Chave do cruzamento |
| `clicks_realizado`, `receita_realizado` | Soma do realizado no dia; vazio quando não há linha de realizado |
| `clicks_planejado`, `receita_planejado` | Cota diária do plano; vazio quando o dia não tem plano |

Vazio é NULL, não zero: um dia sem linha pode ser falta de entrega ou um dia fora da janela extraída. O dia corrente entra no período, mas a API ainda não tem dados dele. Em BI, `realizado - planejado` com NULL dá NULL, então trate com `COALESCE(..., 0)` só onde zero fizer sentido.

## Tratamento de erros

- 500, 502, 503, 504, 429 e erros de rede: até 5 novas tentativas com backoff exponencial (1, 2, 4, 8, 16 s); o `Retry-After` do 429 tem prioridade, com teto de 60 s.
- 400 e 404: falha imediata, sem retry, com a mensagem da API no log.
- 401: o token é descartado e renovado uma vez; se persistir, o erro sobe.
- Relatório que não fica pronto em 10 min: `ReportTimeoutError`.
- O `main` encerra com código 1 e mensagem clara em erro de configuração, de API ou de dado inválido (JSON quebrado, transação duplicada).

## Suposições e decisões

- **Validade do token:** a doc diz 1 h, mas a API já devolveu `expires_in` de 600 s e de 3600 s. O código usa o valor retornado, com margem de 30 s.
- **Período:** 60 dias corridos terminando hoje, inclusive, como o enunciado pede. O dia corrente volta vazio da API.
- **Linhas repetidas no realizado:** 7 pares (data, campanha) aparecem duas vezes com valores diferentes. Não são duplicatas exatas, então tratei como entregas distintas e somei. Se fossem reprocessamento, deduplicaria pela versão mais recente.
- **Join transactions x products:** a base é `products`, com `left join` e `validate="many_to_one"`, para garantir uma linha por produto sem duplicar. Órfãos dos dois lados são logados. Na execução atual: 213 transações, 449 produtos, nenhum órfão.
- **Data:** `DD/MM/AAAA` no arquivo final de transações; ISO no media_performance para facilitar o SQL.
- **Receita realizada:** nenhum campo de receita cruza com o planejado. O `media_performance` só tem `clicks`, `impressions` e `cost`, então `cost` foi usado como proxy de `receita_realizado`.
  A receita das transações não serve: não tem campanha, origem nem formato para cruzar. Com um campo de receita por campanha, a troca é de uma linha no `01_realizado_split.sql`.
- **Acentos:** taxonomia e chaves do planejado passam por `NORMALIZE(..., NFD)` com remoção de marcas, então `Conversão` e `Conversao` viram a mesma chave.
- **Planejado diário:** período com início e fim inclusivos, divisão igual em `FLOAT64`, sem arredondamento.
- **Tipos do realizado:** `INT64` para clicks e `NUMERIC` para receita, somas exatas sem ruído de float.
- **Agregação antes do join:** o realizado tem audiência e região e o planejado não. Juntar sem agregar repetiria o planejado em cada combinação e inflaria os totais.
- **FULL OUTER JOIN** com `COALESCE` nas chaves preserva dias e dimensões que só existem de um lado.
- **DuckDB:** o SQL versionado é BigQuery. O `validate_sql.py` traduz `NORMALIZE`, `SPLIT(...)[SAFE_OFFSET()]` e os tipos, e emula `GENERATE_DATE_ARRAY` com uma macro.

## Limitações conhecidas

- `generate_report` passa pelo mesmo retry das outras chamadas. Se der timeout depois de o servidor criar o relatório, o retry gera um segundo process_id. Não quebra nada, mas sobra um relatório órfão.
- O dado é sintético: 149 linhas têm mais clicks que impressions. Registrei na checagem de qualidade e não filtrei.

## Rodar o SQL no BigQuery

1. No [BigQuery Sandbox](https://console.cloud.google.com/bigquery), crie um projeto e um dataset `case_dataops`.
2. Crie a tabela `media_performance` a partir de `output/media_performance.csv` (upload, schema automático, `date` como DATE).
3. Crie a tabela `planejado` a partir de `data/planejado.csv` (`periodo_inicio` e `periodo_fim` como DATE).
4. Rode os arquivos de `sql/` em ordem, de `01` a `05`.

No BigQuery Sandbox, a `04` e a `05` deram os mesmos resultados do DuckDB (tabelas abaixo).

![Checagem de totais no BigQuery](docs/img/bigquery_04_checagem_totais.png)

![Checagem de qualidade no BigQuery](docs/img/bigquery_05_qualidade.png)

No Sandbox, `CREATE OR REPLACE TABLE` funciona, mas a tabela expira em 60 dias.

## Checagem de totais (execução atual)

Saída do `validate_sql.py` no DuckDB. No BigQuery os números são os mesmos (prints acima).

| métrica | origem | consolidado | ok |
|---|---|---|---|
| clicks_planejado | 37.806,00 | 37.806,00 | sim |
| clicks_realizado | 152.833,00 | 152.833,00 | sim |
| receita_planejado | 391.349,91 | 391.349,91 | sim |
| receita_realizado | 457.507,50 | 457.507,50 | sim |

## Checagem de qualidade (execução atual)

| verificação | qtd | bloqueia |
|---|---|---|
| campanhas_fora_do_padrao | 0 | sim |
| chaves_nulas_no_consolidado | 0 | sim |
| cost_com_mais_de_2_casas | 0 | sim |
| clicks_maior_que_impressions | 149 | não |
| pares_data_campanha_repetidos | 7 | não |
| valores_fora_do_dominio_do_plano | 0 | não |
