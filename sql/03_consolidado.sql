-- Realizado x planejado por origem, formato, objetivo e data.
-- Os dois lados são agregados antes do join para nenhuma linha ser contada duas vezes.
CREATE OR REPLACE TABLE case_dataops.consolidado AS
WITH realizado AS (
  SELECT
    origem,
    formato,
    objetivo,
    data,
    SUM(clicks) AS clicks_realizado,
    SUM(receita) AS receita_realizado
  FROM case_dataops.realizado_split
  GROUP BY origem, formato, objetivo, data
),
planejado AS (
  SELECT
    origem,
    formato,
    objetivo,
    data,
    SUM(clicks_planejado) AS clicks_planejado,
    SUM(receita_planejado) AS receita_planejado
  FROM case_dataops.planejado_diario
  GROUP BY origem, formato, objetivo, data
)
SELECT
  COALESCE(r.origem, p.origem) AS origem,
  COALESCE(r.formato, p.formato) AS formato,
  COALESCE(r.objetivo, p.objetivo) AS objetivo,
  COALESCE(r.data, p.data) AS data,
  r.clicks_realizado,
  p.clicks_planejado,
  r.receita_realizado,
  p.receita_planejado
FROM realizado AS r
FULL OUTER JOIN planejado AS p
  ON r.origem = p.origem
  AND r.formato = p.formato
  AND r.objetivo = p.objetivo
  AND r.data = p.data;
