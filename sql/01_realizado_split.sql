-- Campanha separada em origem_formato_objetivo_audiência_região, sem acentos.
-- A API não traz receita: cost é usado como receita realizada.
CREATE OR REPLACE VIEW case_dataops.realizado_split AS
WITH normalizado AS (
  SELECT
    date AS data,
    REGEXP_REPLACE(NORMALIZE(TRIM(campaign_name), NFD), r'\pM', '') AS campaign_name,
    CAST(clicks AS FLOAT64) AS clicks,
    CAST(cost AS FLOAT64) AS receita
  FROM case_dataops.media_performance
)
SELECT
  SPLIT(campaign_name, '_')[SAFE_OFFSET(0)] AS origem,
  SPLIT(campaign_name, '_')[SAFE_OFFSET(1)] AS formato,
  SPLIT(campaign_name, '_')[SAFE_OFFSET(2)] AS objetivo,
  SPLIT(campaign_name, '_')[SAFE_OFFSET(3)] AS audiencia,
  SPLIT(campaign_name, '_')[SAFE_OFFSET(4)] AS regiao,
  data,
  clicks,
  receita
FROM normalizado;
