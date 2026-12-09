-- Planejado aberto em uma linha por dia do período (início e fim inclusivos).
-- Clicks e receita divididos igualmente pelos dias, em FLOAT64 e sem arredondamento,
-- para a soma diária reconstituir o total planejado.
CREATE OR REPLACE VIEW case_dataops.planejado_diario AS
WITH periodo AS (
  SELECT
    REGEXP_REPLACE(NORMALIZE(TRIM(origem), NFD), r'\pM', '') AS origem,
    REGEXP_REPLACE(NORMALIZE(TRIM(formato), NFD), r'\pM', '') AS formato,
    REGEXP_REPLACE(NORMALIZE(TRIM(objetivo), NFD), r'\pM', '') AS objetivo,
    GENERATE_DATE_ARRAY(periodo_inicio, periodo_fim) AS dias,
    CAST(clicks_planejado AS FLOAT64) AS clicks_planejado,
    CAST(receita_planejado AS FLOAT64) AS receita_planejado
  FROM case_dataops.planejado
)
SELECT
  origem,
  formato,
  objetivo,
  data,
  clicks_planejado / ARRAY_LENGTH(dias) AS clicks_planejado,
  receita_planejado / ARRAY_LENGTH(dias) AS receita_planejado
FROM periodo
CROSS JOIN UNNEST(dias) AS data;
