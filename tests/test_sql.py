"""Valida o SQL de BigQuery no DuckDB com dados mínimos, cobrindo os casos de borda."""
from pathlib import Path

import duckdb
import pandas as pd
import pytest

from scripts.validate_sql import (CHECK_STEP, QUALITY_STEP, blocking_failures, build, discard_stale,
                                  run_file, to_duckdb)

REALIZADO = """date,platform,campaign_name,clicks,impressions,cost
2026-11-01,Meta,Meta_Video_Conversão_Homem-28_PR,10,100,5.5
2026-11-01,Meta,Meta_Video_Conversao_Mulher-35_SP,20,100,4.5
2026-11-02,Meta,Meta_Video_Conversao_Homem-28_PR,30,100,1.0
2026-12-01,TikTok,TikTok_Search_Leads_Jovem-18_BR,7,10,2.0
"""
PLANEJADO = """origem,formato,objetivo,periodo_inicio,periodo_fim,clicks_planejado,receita_planejado
Meta,Video,Conversao,2026-11-01,2026-11-03,100,10
GoogleAds,Search,Leads,2026-11-01,2026-11-02,5,1
"""


@pytest.fixture
def con(tmp_path: Path) -> duckdb.DuckDBPyConnection:
    realizado, planejado = tmp_path / "r.csv", tmp_path / "p.csv"
    realizado.write_text(REALIZADO, encoding="utf-8")
    planejado.write_text(PLANEJADO, encoding="utf-8")
    connection = duckdb.connect()
    build(connection, realizado, planejado)
    return connection


@pytest.fixture
def checagem(con: duckdb.DuckDBPyConnection) -> pd.DataFrame:
    return run_file(con, CHECK_STEP).df()


def test_translation_of_bigquery_constructs() -> None:
    sql = "SPLIT(c, '_')[SAFE_OFFSET(2)], CAST(x AS FLOAT64)"
    assert to_duckdb(sql) == "NULLIF(split_part(c, '_', 3), ''), CAST(x AS DOUBLE)"


def test_split_normalizes_accents(con) -> None:
    objetivos = con.sql("SELECT DISTINCT objetivo FROM case_dataops.realizado_split "
                        "WHERE origem = 'Meta'").fetchall()
    assert objetivos == [("Conversao",)]


def test_planejado_daily_split_without_rounding(con) -> None:
    rows = con.sql("SELECT clicks_planejado FROM case_dataops.planejado_diario "
                   "WHERE origem = 'Meta'").fetchall()
    assert len(rows) == 3
    assert rows[0][0] == pytest.approx(100 / 3)


def test_realizado_is_aggregated_before_join(con) -> None:
    row = con.sql("SELECT clicks_realizado, clicks_planejado FROM case_dataops.consolidado "
                  "WHERE origem = 'Meta' AND data = DATE '2026-11-01'").fetchall()
    assert row == [(30.0, pytest.approx(100 / 3))]


def test_full_outer_join_keeps_both_sides(con) -> None:
    only_real = con.sql("SELECT COUNT(*) FROM case_dataops.consolidado "
                        "WHERE clicks_planejado IS NULL").fetchall()[0][0]
    only_plan = con.sql("SELECT COUNT(*) FROM case_dataops.consolidado "
                        "WHERE clicks_realizado IS NULL").fetchall()[0][0]
    assert only_real == 1  # TikTok fora do plano
    assert only_plan == 3  # Meta 03/11 + GoogleAds 2 dias


def test_totals_match(checagem) -> None:
    assert checagem["ok"].all()


def test_quality_counts(con) -> None:
    quality = {name: qtd for name, qtd, _ in run_file(con, QUALITY_STEP).fetchall()}
    assert quality["pares_data_campanha_repetidos"] == 0
    assert quality["campanhas_fora_do_padrao"] == 0
    assert quality["chaves_nulas_no_consolidado"] == 0
    assert quality["clicks_maior_que_impressions"] == 0
    assert quality["valores_fora_do_dominio_do_plano"] == 1  # TikTok não está no plano


def test_quality_flags_key_outside_plan_domain(con) -> None:
    con.execute("INSERT INTO case_dataops.media_performance VALUES "
                "(DATE '2026-11-01', 'Meta', 'meta_Video_Conversao_Homem-28_PR', 1, 1, 1.0)")
    quality = {name: qtd for name, qtd, _ in run_file(con, QUALITY_STEP).fetchall()}
    assert quality["valores_fora_do_dominio_do_plano"] == 2  # TikTok + meta minúsculo


def test_null_total_fails_check(con) -> None:
    con.execute("DELETE FROM case_dataops.consolidado")
    checks = run_file(con, CHECK_STEP).df()
    assert not checks["ok"].any()


def test_blocked_export_removes_stale_csv(con, tmp_path: Path) -> None:
    con.execute("DELETE FROM case_dataops.consolidado")
    checks = run_file(con, CHECK_STEP).df()
    quality = run_file(con, QUALITY_STEP).df()
    stale = tmp_path / "consolidado.csv"
    stale.write_text("antigo", encoding="utf-8")
    assert blocking_failures(checks, quality)
    discard_stale(stale)
    assert not stale.exists()
