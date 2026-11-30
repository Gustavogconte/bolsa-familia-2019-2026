-- As 10 consultas do data warehouse (camada gold, banco `dw` do catálogo Hive), em Spark SQL.
-- Rodar todas: docker compose exec jupyter spark-submit warehouse/executar_consultas.py
-- Cada consulta começa com uma linha "-- Cnn | título"; o script separa as consultas por essas linhas.
-- Cobertura = famílias por 100 mil habitantes. Valores reais em R$ de set/2026 (IPCA, dim_tempo.fator_real).

-- C01 | Famílias por 100 mil habitantes por ano e fase
SELECT ano,
       fase_vigente AS fase,
       COUNT(*) AS meses,
       ROUND(AVG(familias)) AS familias_media_mensal,
       ROUND(AVG(familias_100mil_hab), 1) AS familias_100mil_hab
FROM dw.agg_brasil_mes
GROUP BY ano, fase_vigente
ORDER BY ano, MIN(sk_tempo);

-- C02 | Valor médio por família no mês, nominal e real, por fase
-- Média ponderada pelas famílias: valor do mês corrente (sem retroativos) dividido pelas famílias que o receberam.
SELECT fase_vigente AS fase,
       MIN(ano * 100 + mes) AS de,
       MAX(ano * 100 + mes) AS ate,
       COUNT(*) AS meses,
       ROUND(SUM(valor_mes_corrente) / SUM(familias_mes_corrente), 2) AS valor_por_familia,
       ROUND(SUM(valor_real_mes_corrente) / SUM(familias_mes_corrente), 2) AS valor_real_por_familia
FROM dw.agg_brasil_mes
GROUP BY fase_vigente
ORDER BY de;

-- C03 | Ranking das UFs por cobertura em 2025 e posição em 2019
WITH ranking AS (
    SELECT uf, ano, familias_100mil_hab,
           RANK() OVER (PARTITION BY ano ORDER BY familias_100mil_hab DESC) AS posicao
    FROM dw.agg_uf_ano
    WHERE ano IN (2019, 2025)
)
SELECT a.uf,
       ROUND(a.familias_100mil_hab) AS cobertura_2025,
       a.posicao AS posicao_2025,
       ROUND(b.familias_100mil_hab) AS cobertura_2019,
       b.posicao AS posicao_2019,
       b.posicao - a.posicao AS posicoes_ganhas
FROM ranking a
JOIN ranking b ON b.uf = a.uf AND b.ano = 2019
WHERE a.ano = 2025
ORDER BY a.posicao;

-- C04 | Cobertura mediana por porte do município e região em 2025
SELECT m.regiao,
       m.porte,
       COUNT(*) AS municipios,
       ROUND(PERCENTILE_CONT(0.25) WITHIN GROUP (ORDER BY a.familias_100mil_hab)) AS cobertura_p25,
       ROUND(PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY a.familias_100mil_hab)) AS cobertura_mediana,
       ROUND(PERCENTILE_CONT(0.75) WITHIN GROUP (ORDER BY a.familias_100mil_hab)) AS cobertura_p75
FROM dw.agg_municipio_ano a
JOIN dw.dim_municipio m ON m.sk_municipio = a.sk_municipio
WHERE a.ano = 2025 AND m.porte IS NOT NULL AND a.familias_100mil_hab IS NOT NULL
GROUP BY m.regiao, m.porte
ORDER BY m.regiao, MIN(m.populacao_censo2022);

-- C05 | Variação da cobertura por região em 2019, 2022 e 2025
-- Cobertura da região = soma das famílias (média mensal do ano) sobre a soma da população das UFs.
WITH regiao_ano AS (
    SELECT COALESCE(regiao, 'Brasil') AS regiao, ano,
           1e5 * SUM(familias_media_mensal) / SUM(populacao) AS cobertura
    FROM dw.agg_uf_ano
    WHERE ano IN (2019, 2022, 2025)
    GROUP BY GROUPING SETS ((regiao, ano), (ano))
)
SELECT regiao,
       ROUND(MAX(CASE WHEN ano = 2019 THEN cobertura END)) AS cobertura_2019,
       ROUND(MAX(CASE WHEN ano = 2022 THEN cobertura END)) AS cobertura_2022,
       ROUND(MAX(CASE WHEN ano = 2025 THEN cobertura END)) AS cobertura_2025,
       ROUND(100 * (MAX(CASE WHEN ano = 2025 THEN cobertura END)
                    / MAX(CASE WHEN ano = 2019 THEN cobertura END) - 1), 1) AS variacao_2019_2025_pct
FROM regiao_ano
GROUP BY regiao
ORDER BY CASE WHEN regiao = 'Brasil' THEN 1 ELSE 0 END, regiao;

-- C06 | Entradas, saídas e retornos de famílias por mês
-- Saída no mês M: a família recebeu em M-1 e não recebeu em M. Jan/2019 fica de fora (sem histórico anterior).
SELECT t.periodo,
       SUM(d.familias) AS familias,
       SUM(d.novas) AS novas,
       SUM(d.retornos) AS retornos,
       SUM(d.permanecem) AS permanecem,
       SUM(d.saidas) AS saidas,
       SUM(d.novas) + SUM(d.retornos) - SUM(d.saidas) AS saldo
FROM dw.agg_dinamica_mes d
JOIN dw.dim_tempo t ON t.sk_tempo = d.sk_tempo
WHERE t.periodo >= '201902'
GROUP BY t.periodo
ORDER BY t.periodo;

-- C07 | Perfil das famílias que saíram em jul/2025
-- Famílias com pagamento em jun/2025 e nenhum em jul/2025 (a nova Regra de Proteção valeu a partir da folha de
-- julho), pela faixa do valor recebido em junho. A faixa vem de dim_faixa_valor numa junção por intervalo.
WITH junho AS (
    SELECT id_familia, SUM(valor) AS valor_junho
    FROM dw.fato_pagamento
    WHERE ano = 2025 AND mes = 6 AND id_familia IS NOT NULL
    GROUP BY id_familia
), julho AS (
    SELECT DISTINCT id_familia
    FROM dw.fato_pagamento
    WHERE ano = 2025 AND mes = 7 AND id_familia IS NOT NULL
), marcadas AS (
    SELECT j.valor_junho, CASE WHEN l.id_familia IS NULL THEN 1 ELSE 0 END AS saiu
    FROM junho j
    LEFT JOIN julho l ON l.id_familia = j.id_familia
)
SELECT f.sk_faixa_valor,
       f.faixa AS valor_em_junho,
       COUNT(*) AS familias_em_junho,
       SUM(m.saiu) AS sairam_em_julho,
       ROUND(100 * AVG(m.saiu), 1) AS pct_da_faixa_que_saiu,
       ROUND(100 * SUM(m.saiu) / SUM(SUM(m.saiu)) OVER (), 1) AS pct_das_saidas
FROM marcadas m
JOIN dw.dim_faixa_valor f
  ON (f.valor_min IS NULL OR m.valor_junho >= f.valor_min)
 AND (f.valor_max IS NULL OR m.valor_junho < f.valor_max)
GROUP BY f.sk_faixa_valor, f.faixa
ORDER BY f.sk_faixa_valor;

-- C08 | Cobertura × pobreza por UF em 2024, com o total de cada região (Sul × Nordeste)
-- Pobreza: PNAD Contínua (ODS 1.2.1, linha nacional), 2024. Famílias por 100 pobres mistura famílias e pessoas, de
-- propósito: mede quantas famílias o programa atende para cada 100 moradores abaixo da linha.
WITH uf_e_regiao AS (
    SELECT regiao, uf,
           GROUPING(uf) AS total_da_regiao,
           1e5 * SUM(familias_media_mensal) / SUM(populacao) AS cobertura,
           100 * SUM(populacao * pct_pobreza_linha_nacional / 100) / SUM(populacao) AS pct_pobres,
           100 * SUM(familias_media_mensal) / SUM(populacao * pct_pobreza_linha_nacional / 100)
               AS familias_por_100_pobres
    FROM dw.agg_uf_ano
    WHERE ano = 2024
    GROUP BY GROUPING SETS ((regiao, uf), (regiao))
)
SELECT regiao,
       COALESCE(uf, 'total') AS uf_ou_total,
       ROUND(cobertura) AS cobertura,
       ROUND(pct_pobres, 1) AS pct_pobres,
       ROUND(familias_por_100_pobres, 1) AS familias_por_100_pobres
FROM uf_e_regiao
ORDER BY regiao, total_da_regiao, cobertura DESC;

-- C09 | Auxílio Brasil: total na base do Portal × piso legal e totais oficiais, por mês
-- Totais oficiais: docs/totais_oficiais_auxilio_brasil.csv, com a fonte e o trecho de cada número (7 dos 16 meses; os
-- demais ficam nulos). Os números divulgados são arredondados e quase sempre "mais de", então o percentual fora da base
-- é aproximado. Abaixo do piso: famílias cujo valor do mês corrente ficou abaixo do piso.
WITH oficiais AS (
    SELECT * FROM (VALUES
        (2021, 11,  3.25e9, 14.5e6, 'Ministério da Cidadania (Correio Braziliense)'),
        (2022,  1,  7.1e9,  17.5e6, 'Ministério da Cidadania (Brasil 61)'),
        (2022,  2,  7.2e9,  18.0e6, 'Ministério da Cidadania (BP Money)'),
        (2022,  8, 12.1e9,  20.2e6, 'Ministério da Cidadania (Agência Brasil)'),
        (2022,  9, 12.4e9,  20.6e6, 'ABC do ABC'),
        (2022, 12, 13.0e9,  21.6e6, 'Ministério da Cidadania (Brasil 61)'),
        (2023,  1, 13.0e9,  21.9e6, 'MDS (Brasil de Fato)')
    ) AS o(ano, mes, valor_oficial, familias_oficial, fonte)
), por_familia AS (
    SELECT ano, mes, id_familia, SUM(valor) AS valor_corrente
    FROM dw.fato_pagamento
    WHERE ano * 100 + mes BETWEEN 202111 AND 202302
      AND sk_programa = 2 AND meses_atraso = 0 AND id_familia IS NOT NULL
    GROUP BY ano, mes, id_familia
), abaixo AS (
    SELECT p.ano, p.mes,
           COUNT(*) AS familias_na_fato,
           -- sem piso no mês (nov/2021), fica nulo em vez de zero
           SUM(CASE WHEN t.piso_auxilio_brasil IS NULL THEN NULL
                    WHEN p.valor_corrente < t.piso_auxilio_brasil THEN 1 ELSE 0 END) AS familias_abaixo_do_piso
    FROM por_familia p
    JOIN dw.dim_tempo t ON t.ano = p.ano AND t.mes = p.mes
    GROUP BY p.ano, p.mes
)
-- As colunas de famílias e valores vêm do agregado (base inteira); o percentual abaixo do piso usa as famílias da
-- própria fato, para valer também no recorte da camada de serviço.
SELECT b.ano * 100 + b.mes AS periodo,
       t.piso_auxilio_brasil AS piso,
       b.familias_mes_corrente AS familias,
       ROUND(b.valor_total / 1e9, 3) AS valor_base_bi,
       ROUND(b.valor_por_familia, 2) AS valor_por_familia,
       a.familias_abaixo_do_piso,
       ROUND(100.0 * a.familias_abaixo_do_piso / a.familias_na_fato, 1) AS pct_abaixo_do_piso,
       ROUND(o.valor_oficial / 1e9, 1) AS valor_oficial_bi,
       o.familias_oficial,
       ROUND(100 * (o.valor_oficial - b.valor_total) / o.valor_oficial, 1) AS pct_fora_da_base,
       o.fonte
FROM dw.agg_brasil_mes b
JOIN dw.dim_tempo t ON t.sk_tempo = b.sk_tempo
LEFT JOIN abaixo a ON a.ano = b.ano AND a.mes = b.mes
LEFT JOIN oficiais o ON o.ano = b.ano AND o.mes = b.mes
WHERE b.fase_vigente = 'Auxílio Brasil'
ORDER BY periodo;

-- C10 | Peso dos pagamentos retroativos e dos valores extremos por fase e UF
-- Lê a fato inteira (1,63 bilhão de parcelas): é a consulta mais pesada e a referência do experimento E7.
SELECT p.programa AS fase,
       m.uf,
       COUNT(*) AS parcelas,
       ROUND(SUM(f.valor) / 1e6, 1) AS valor_total_mi,
       ROUND(100 * AVG(CASE WHEN s.retroativo THEN 1 ELSE 0 END), 2) AS pct_parcelas_retroativas,
       ROUND(100 * SUM(CASE WHEN s.retroativo THEN f.valor ELSE 0 END) / SUM(f.valor), 2) AS pct_valor_retroativo,
       ROUND(100 * AVG(CASE WHEN s.valor_extremo THEN 1 ELSE 0 END), 3) AS pct_parcelas_valor_extremo,
       ROUND(100 * SUM(CASE WHEN s.valor_extremo THEN f.valor ELSE 0 END) / SUM(f.valor), 3) AS pct_valor_extremo
FROM dw.fato_pagamento f
JOIN dw.dim_programa p ON p.sk_programa = f.sk_programa
JOIN dw.dim_situacao s ON s.sk_situacao = f.sk_situacao
LEFT JOIN dw.dim_municipio m ON m.sk_municipio = f.sk_municipio
GROUP BY p.sk_programa, p.programa, m.uf
ORDER BY p.sk_programa, m.uf;
