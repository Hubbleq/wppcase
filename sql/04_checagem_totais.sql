-- Confere que nenhuma etapa criou ou perdeu volume: total na origem x total no consolidado.
-- Tolerância de 1e-6 só para absorver ruído de ponto flutuante da divisão do planejado.
WITH totais AS (
  SELECT 'clicks_realizado' AS metrica,
    (SELECT SUM(CAST(clicks AS FLOAT64)) FROM case_dataops.media_performance) AS total_origem,
    (SELECT SUM(clicks_realizado) FROM case_dataops.consolidado) AS total_consolidado
  UNION ALL
  SELECT 'receita_realizado',
    (SELECT SUM(CAST(cost AS FLOAT64)) FROM case_dataops.media_performance),
    (SELECT SUM(receita_realizado) FROM case_dataops.consolidado)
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
  ABS(total_consolidado - total_origem) < 1e-6 AS ok
FROM totais
ORDER BY metrica;
