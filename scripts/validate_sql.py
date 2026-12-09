"""Roda o SQL de sql/ (padrão BigQuery) localmente no DuckDB e exporta o consolidado.

O SQL versionado é o de BigQuery. Aqui só traduzimos as poucas construções que o DuckDB
não entende, para validar a lógica e os totais sem depender de cloud.

Uso: python scripts/validate_sql.py
"""
import re
import sys
from pathlib import Path
from typing import Callable

import duckdb
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
SQL_DIR = ROOT / "sql"
REALIZADO_CSV = ROOT / "output" / "media_performance.csv"
PLANEJADO_CSV = ROOT / "data" / "planejado.csv"
CONSOLIDADO_CSV = ROOT / "output" / "consolidado_planejado_realizado.csv"
BUILD_STEPS = ["01_realizado_split.sql", "02_planejado_diario.sql", "03_consolidado.sql"]
CHECK_STEP = "04_checagem_totais.sql"
QUALITY_STEP = "05_qualidade.sql"

# Pares (regex BigQuery, substituto DuckDB), aplicados em ordem.
TRANSLATIONS: list[tuple[str, str | Callable[[re.Match[str]], str]]] = [
    # remoção de acento: NORMALIZE + REGEXP_REPLACE -> strip_accents
    (r"REGEXP_REPLACE\(NORMALIZE\((.+?), NFD\), r'\\pM', ''\)", r"strip_accents(\1)"),
    # SPLIT(x)[SAFE_OFFSET(n)] -> split_part (índice 1-based); NULLIF mantém o NULL do SAFE_OFFSET
    (r"SPLIT\(([\w.]+), '(.)'\)\[SAFE_OFFSET\((\d+)\)\]",
     lambda m: f"NULLIF(split_part({m[1]}, '{m[2]}', {int(m[3]) + 1}), '')"),
    # tipos com nome diferente; cost vem com 2 casas, então DECIMAL(18,2) é exato
    (r"\bFLOAT64\b", "DOUBLE"),
    (r"\bINT64\b", "BIGINT"),
    (r"\bNUMERIC\b", "DECIMAL(18,2)"),
]

# GENERATE_DATE_ARRAY não existe no DuckDB: emulado com macro de mesmo nome e semântica.
DUCKDB_MACROS = """
CREATE OR REPLACE MACRO GENERATE_DATE_ARRAY(a, b) AS list_transform(
  generate_series(CAST(a AS TIMESTAMP), CAST(b AS TIMESTAMP), INTERVAL 1 DAY),
  lambda x: CAST(x AS DATE)
);
"""


def to_duckdb(sql: str) -> str:
    for pattern, replacement in TRANSLATIONS:
        sql = re.sub(pattern, replacement, sql)
    return sql


def load_sources(con: duckdb.DuckDBPyConnection, realizado: Path = REALIZADO_CSV,
                 planejado: Path = PLANEJADO_CSV) -> None:
    con.execute("CREATE SCHEMA IF NOT EXISTS case_dataops")
    con.execute(DUCKDB_MACROS)
    con.execute(
        "CREATE OR REPLACE TABLE case_dataops.media_performance AS "
        "SELECT * FROM read_csv(?, header = true, types = {'date': 'DATE'})",
        [str(realizado)],
    )
    con.execute(
        "CREATE OR REPLACE TABLE case_dataops.planejado AS "
        "SELECT * FROM read_csv(?, header = true, "
        "types = {'periodo_inicio': 'DATE', 'periodo_fim': 'DATE'})",
        [str(planejado)],
    )


def run_file(con: duckdb.DuckDBPyConnection, name: str) -> duckdb.DuckDBPyRelation | None:
    return con.sql(to_duckdb((SQL_DIR / name).read_text(encoding="utf-8")))


def build(con: duckdb.DuckDBPyConnection, realizado: Path = REALIZADO_CSV,
          planejado: Path = PLANEJADO_CSV) -> pd.DataFrame:
    """Carrega as fontes, cria as views/tabela e devolve a checagem de totais."""
    load_sources(con, realizado, planejado)
    for step in BUILD_STEPS:
        run_file(con, step)
    return run_file(con, CHECK_STEP).df()


def blocking_failures(checks: pd.DataFrame, quality: pd.DataFrame) -> list[str]:
    failures = checks.loc[~checks["ok"], "metrica"].tolist()
    failures += quality.loc[quality["bloqueia"] & (quality["qtd"] > 0), "verificacao"].tolist()
    return failures


def discard_stale(path: Path) -> None:
    # export bloqueado: o CSV da execução anterior não pode ficar parecendo válido
    path.unlink(missing_ok=True)


def export_consolidado(con: duckdb.DuckDBPyConnection) -> int:
    # COPY direto do DuckDB mantém inteiro como inteiro (o pandas viraria float por causa dos NULL)
    con.execute(
        "COPY (SELECT * FROM case_dataops.consolidado ORDER BY data, origem, formato, objetivo) "
        "TO ? (HEADER, DELIMITER ',')",
        [str(CONSOLIDADO_CSV)],
    )
    return con.sql("SELECT COUNT(*) FROM case_dataops.consolidado").fetchall()[0][0]


def main() -> int:
    if not REALIZADO_CSV.exists():
        print(f"{REALIZADO_CSV} não encontrado. Rode antes: python -m src.main")
        return 1
    con = duckdb.connect()
    checks = build(con)
    quality = run_file(con, QUALITY_STEP).df()
    print(checks.to_string(index=False), end="\n\n")
    print(quality.to_string(index=False), end="\n\n")
    failures = blocking_failures(checks, quality)
    if failures:
        discard_stale(CONSOLIDADO_CSV)
        print(f"Consolidado não exportado, falhas em: {failures}")
        return 2
    rows = export_consolidado(con)
    print(f"{rows} linhas exportadas em {CONSOLIDADO_CSV.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
