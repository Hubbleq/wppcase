-- Campanha separada em origem_formato_objetivo_audiência_região, sem acentos.
-- Valores realizados em INT64/NUMERIC para somar sem ruído de ponto flutuante.
CREATE OR REPLACE VIEW case_dataops.realizado_split AS
WITH normalizado AS (
  SELECT
    date AS data,
    REGEXP_REPLACE(NORMALIZE(TRIM(campaign_name), NFD), r'\pM', '') AS campaign_name,
    CAST(clicks AS INT64) AS clicks,
    -- receita realizada = cost: a API não traz receita por campanha
    CAST(cost AS NUMERIC) AS receita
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
