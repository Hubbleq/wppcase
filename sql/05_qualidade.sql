-- Qualidade do realizado. "bloqueia" = problema que invalida o consolidado; o resto é só registro.
SELECT 'campanhas_fora_do_padrao' AS verificacao, COUNT(*) AS qtd, TRUE AS bloqueia
FROM case_dataops.media_performance
WHERE ARRAY_LENGTH(SPLIT(campaign_name, '_')) != 5
UNION ALL
SELECT 'chaves_nulas_no_consolidado', COUNT(*), TRUE
FROM case_dataops.consolidado
WHERE origem IS NULL OR formato IS NULL OR objetivo IS NULL OR data IS NULL
UNION ALL
-- o DuckDB local usa DECIMAL(18,2) para NUMERIC; mais casas seriam arredondadas no teste
SELECT 'cost_com_mais_de_2_casas', COUNT(*), TRUE
FROM case_dataops.media_performance
WHERE cost != ROUND(cost, 2)
UNION ALL
-- chave que parseia mas não cruza com o plano (ex.: meta x Meta, Google Ads x GoogleAds)
SELECT 'valores_fora_do_dominio_do_plano', COUNT(*), FALSE
FROM (SELECT DISTINCT origem, formato, objetivo FROM case_dataops.realizado_split)
WHERE origem NOT IN (SELECT origem FROM case_dataops.planejado_diario)
  OR formato NOT IN (SELECT formato FROM case_dataops.planejado_diario)
  OR objetivo NOT IN (SELECT objetivo FROM case_dataops.planejado_diario)
UNION ALL
-- mesma data e campanha com valores diferentes: tratadas como entregas distintas e somadas
SELECT 'pares_data_campanha_repetidos', COUNT(*), FALSE
FROM (
  SELECT date, campaign_name
  FROM case_dataops.media_performance
  GROUP BY date, campaign_name
  HAVING COUNT(*) > 1
)
UNION ALL
-- impossível em dado real; aqui o dado é sintético, então só registra
SELECT 'clicks_maior_que_impressions', COUNT(*), FALSE
FROM case_dataops.media_performance
WHERE clicks > impressions
ORDER BY bloqueia DESC, verificacao;
