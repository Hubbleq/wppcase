# Case DataOps: integração com API e cruzamento SQL

Pipeline em Python que autentica na API de relatórios, gera e baixa `transactions`, `products`
e `media_performance`, cruza transações com produtos e salva tudo em `output/`. O cruzamento
Realizado x Planejado está em SQL padrão BigQuery, validado localmente com DuckDB.

## process_id

```
e3acc274-139e-4c86-be29-ec19e46c5b1e   (período 2026-10-11 a 2026-12-09)
```

Cada execução grava o process_id e o período em `output/process_id.txt`.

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

# Parte 2: roda o SQL no DuckDB, imprime a checagem de totais e exporta o consolidado
python scripts/validate_sql.py

# Testes (sem rede)
pytest -q
```

## Estrutura

| Caminho | Conteúdo |
|---|---|
| `src/config.py` | Leitura do `.env`; segredos fora do `repr` |
| `src/api_client.py` | POST com retry e backoff exponencial |
| `src/auth.py` | Token com cache, renovação por `expires_in` e no 401 |
| `src/extract.py` | `generate_report`, polling do `check_report` e `get_data` |
| `src/transform.py` | Join transactions x products e flatten do media_performance |
| `src/export.py` | Escrita de JSON bruto, CSVs e process_id |
| `src/main.py` | Orquestração e CLI |
| `sql/01..03_*.sql` | Split da taxonomia, planejado diário e consolidado |
| `sql/04_checagem_totais.sql` | Totais de origem x consolidado |
| `scripts/validate_sql.py` | Executa o SQL BigQuery no DuckDB |

## Saídas

| Arquivo | Conteúdo |
|---|---|
| `output/transactions_products.csv` | Uma linha por produto, no formato final pedido |
| `output/media_performance.csv` | Realizado de mídia, base da Parte 2 |
| `output/consolidado_planejado_realizado.csv` | Cruzamento final por origem, formato, objetivo e data |
| `output/raw/*.json` | Respostas brutas da API (fora do git) |

## Tratamento de erros

- 5xx, 429 e erros de rede: até 5 novas tentativas com backoff exponencial (1, 2, 4, 8, 16 s); o `Retry-After` do 429 tem prioridade.
- 400 e 404: falha imediata, sem retry, com a mensagem da API no log.
- 401: o token é descartado e renovado uma vez; se persistir, o erro sobe.
- Relatório que não fica pronto em 10 min: `ReportTimeoutError`.
- O `main` encerra com código 1 e mensagem clara em erro de configuração ou de API.

## Suposições e decisões

- **Validade do token:** a doc diz 1 h, mas a API já devolveu `expires_in` de 600 s e de 3600 s. O código usa o valor retornado, com margem de 30 s.
- **Período:** 60 dias corridos terminando hoje, inclusive, pela data local da máquina.
- **Join transactions x products:** a base é `products`, com `left join` e `validate="many_to_one"`, para garantir uma linha por produto sem duplicar. Órfãos dos dois lados são logados. Na execução atual: 213 transações, 449 produtos, nenhum órfão.
- **Data:** `DD/MM/AAAA` no arquivo final de transações; ISO no media_performance para facilitar o SQL.
- **Receita realizada:** o `media_performance` não traz receita, só `clicks`, `impressions` e `cost`. Usei `cost` como receita realizada para comparar com `receita_planejado`.
- **Acentos:** taxonomia e chaves do planejado passam por `NORMALIZE(..., NFD)` com remoção de marcas, então `Conversão` e `Conversao` viram a mesma chave.
- **Planejado diário:** período com início e fim inclusivos, divisão igual em `FLOAT64`, sem arredondamento.
- **Agregação antes do join:** o realizado tem audiência e região e o planejado não. Juntar sem agregar repetiria o planejado em cada combinação e inflaria os totais.
- **FULL OUTER JOIN** com `COALESCE` nas chaves preserva dias e dimensões que só existem de um lado.
- **DuckDB:** o SQL versionado é BigQuery. O `validate_sql.py` traduz `NORMALIZE`, `SPLIT(...)[SAFE_OFFSET()]` e `FLOAT64`, e emula `GENERATE_DATE_ARRAY` com uma macro.

## Checagem de totais (execução atual)

| métrica | origem | consolidado | ok |
|---|---|---|---|
| clicks_planejado | 37.806,00 | 37.806,00 | sim |
| clicks_realizado | 152.833,00 | 152.833,00 | sim |
| receita_planejado | 391.349,91 | 391.349,91 | sim |
| receita_realizado | 457.507,50 | 457.507,50 | sim |
