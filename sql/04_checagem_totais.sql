-- Total na origem x total no consolidado. A tolerância cobre só o ruído da divisão em FLOAT64.
WITH totais AS (
  SELECT 'clicks_realizado' AS metrica,
    (SELECT CAST(SUM(clicks) AS FLOAT64) FROM case_dataops.media_performance) AS total_origem,
    (SELECT CAST(SUM(clicks_realizado) AS FLOAT64) FROM case_dataops.consolidado) AS total_consolidado
  UNION ALL
  SELECT 'receita_realizado',
    (SELECT CAST(SUM(CAST(cost AS NUMERIC)) AS FLOAT64) FROM case_dataops.media_performance),
    (SELECT CAST(SUM(receita_realizado) AS FLOAT64) FROM case_dataops.consolidado)
  UNION ALL
  SELECT 'clicks_planejado',
    (SELECT SUM(CAST(clicks_planejado AS FLOAT64)) FROM case_dataops.planejado),
    (SELECT SUM(clicks_planejado) FROM case_dataops.consolidado)
  UNION ALL
  SELECT 'receita_planejado',
    (SELECT SUM(CAST(receita_planejado AS FLOAT64)) FROM case_dataops.planejado),
    (SELECT SUM(receita_planejado) FROM case_dataops.consolidado)
)
SELECT
  metrica,
  total_origem,
  total_consolidado,
  total_consolidado - total_origem AS diferenca,
  -- total NULL (tabela vazia, coluna toda nula) tem que reprovar, não passar em branco
  COALESCE(ABS(total_consolidado - total_origem) < 1e-6, FALSE) AS ok
FROM totais
ORDER BY metrica;
