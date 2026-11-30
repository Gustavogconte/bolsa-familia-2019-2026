-- Experimento E7: consultas do data warehouse calculadas direto na silver (tabela temporária `silver`, com a silver
-- inteira do HDFS), para comparar com as mesmas consultas na gold (warehouse/consultas.sql). Cada uma tem de dar o
-- mesmo resultado que a versão da gold. Ficam de fora as que dependem dos agregados anuais com população e pobreza
-- (C03, C04, C05 e C08) e a dinâmica das famílias (C06): na silver elas exigiriam refazer os agregados, que a gold
-- levou 141 min (agregados por município, UF e Brasil) e 40 min (dinâmica) para construir.

-- C01 | Famílias por 100 mil habitantes por ano e fase
WITH mensal AS (
    SELECT ano, mes, COUNT(DISTINCT nis) AS familias
    FROM silver
    GROUP BY ano, mes
), pop AS (
    SELECT p.ano, SUM(p.populacao) AS populacao
    FROM dw.populacao_municipio_ano p
    JOIN dw.dim_municipio m ON m.cod_ibge = p.cod_ibge
    GROUP BY p.ano
)
SELECT m.ano,
       t.fase_vigente AS fase,
       COUNT(*) AS meses,
       ROUND(AVG(m.familias)) AS familias_media_mensal,
       ROUND(AVG(1e5 * m.familias / p.populacao), 1) AS familias_100mil_hab
FROM mensal m
JOIN dw.dim_tempo t ON t.ano = m.ano AND t.mes = m.mes
LEFT JOIN pop p ON p.ano = m.ano
GROUP BY m.ano, t.fase_vigente
ORDER BY m.ano, MIN(t.sk_tempo);

-- C02 | Valor médio por família no mês, nominal e real, por fase
WITH mensal AS (
    SELECT s.ano, s.mes,
           SUM(CASE WHEN s.meses_atraso = 0 THEN s.valor END) AS valor_mes_corrente,
           SUM(CASE WHEN s.meses_atraso = 0 THEN CAST(s.valor * t.fator_real AS DECIMAL(12, 2)) END)
               AS valor_real_mes_corrente,
           COUNT(DISTINCT CASE WHEN s.meses_atraso = 0 THEN s.nis END) AS familias_mes_corrente
    FROM silver s
    JOIN dw.dim_tempo t ON t.data = s.mes_pagamento
    GROUP BY s.ano, s.mes
)
SELECT t.fase_vigente AS fase,
       MIN(m.ano * 100 + m.mes) AS de,
       MAX(m.ano * 100 + m.mes) AS ate,
       COUNT(*) AS meses,
       ROUND(SUM(m.valor_mes_corrente) / SUM(m.familias_mes_corrente), 2) AS valor_por_familia,
       ROUND(SUM(m.valor_real_mes_corrente) / SUM(m.familias_mes_corrente), 2) AS valor_real_por_familia
FROM mensal m
JOIN dw.dim_tempo t ON t.ano = m.ano AND t.mes = m.mes
GROUP BY t.fase_vigente
ORDER BY de;

-- C07 | Perfil das famílias que saíram em jul/2025
WITH junho AS (
    SELECT nis, SUM(valor) AS valor_junho
    FROM silver
    WHERE ano = 2025 AND mes = 6 AND nis IS NOT NULL
    GROUP BY nis
), julho AS (
    SELECT DISTINCT nis
    FROM silver
    WHERE ano = 2025 AND mes = 7 AND nis IS NOT NULL
), marcadas AS (
    SELECT j.valor_junho, CASE WHEN l.nis IS NULL THEN 1 ELSE 0 END AS saiu
    FROM junho j
    LEFT JOIN julho l ON l.nis = j.nis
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

-- C09 | Auxílio Brasil: total na base do Portal × piso legal e totais oficiais, por mês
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
), mensal AS (
    SELECT ano, mes,
           SUM(valor) AS valor_total,
           SUM(CASE WHEN meses_atraso = 0 THEN valor END) AS valor_mes_corrente,
           COUNT(DISTINCT CASE WHEN meses_atraso = 0 THEN nis END) AS familias_mes_corrente
    FROM silver
    WHERE ano * 100 + mes BETWEEN 202111 AND 202302
    GROUP BY ano, mes
), por_familia AS (
    SELECT ano, mes, nis, SUM(valor) AS valor_corrente
    FROM silver
    WHERE ano * 100 + mes BETWEEN 202111 AND 202302
      AND fase = 'Auxílio Brasil' AND meses_atraso = 0 AND nis IS NOT NULL
    GROUP BY ano, mes, nis
), abaixo AS (
    SELECT p.ano, p.mes,
           COUNT(*) AS familias_na_fato,
           SUM(CASE WHEN t.piso_auxilio_brasil IS NULL THEN NULL
                    WHEN p.valor_corrente < t.piso_auxilio_brasil THEN 1 ELSE 0 END) AS familias_abaixo_do_piso
    FROM por_familia p
    JOIN dw.dim_tempo t ON t.ano = p.ano AND t.mes = p.mes
    GROUP BY p.ano, p.mes
)
SELECT b.ano * 100 + b.mes AS periodo,
       t.piso_auxilio_brasil AS piso,
       b.familias_mes_corrente AS familias,
       ROUND(b.valor_total / 1e9, 3) AS valor_base_bi,
       ROUND(b.valor_mes_corrente / b.familias_mes_corrente, 2) AS valor_por_familia,
       a.familias_abaixo_do_piso,
       ROUND(100.0 * a.familias_abaixo_do_piso / a.familias_na_fato, 1) AS pct_abaixo_do_piso,
       ROUND(o.valor_oficial / 1e9, 1) AS valor_oficial_bi,
       o.familias_oficial,
       ROUND(100 * (o.valor_oficial - b.valor_total) / o.valor_oficial, 1) AS pct_fora_da_base,
       o.fonte
FROM mensal b
JOIN dw.dim_tempo t ON t.ano = b.ano AND t.mes = b.mes
LEFT JOIN abaixo a ON a.ano = b.ano AND a.mes = b.mes
LEFT JOIN oficiais o ON o.ano = b.ano AND o.mes = b.mes
WHERE t.fase_vigente = 'Auxílio Brasil'
ORDER BY periodo;

-- C10 | Peso dos pagamentos retroativos e dos valores extremos por fase e UF
-- Na silver a fase, a UF e as marcas já estão em cada linha: não há junção nenhuma.
SELECT fase,
       uf,
       COUNT(*) AS parcelas,
       ROUND(SUM(valor) / 1e6, 1) AS valor_total_mi,
       ROUND(100 * AVG(CASE WHEN retroativo THEN 1 ELSE 0 END), 2) AS pct_parcelas_retroativas,
       ROUND(100 * SUM(CASE WHEN retroativo THEN valor ELSE 0 END) / SUM(valor), 2) AS pct_valor_retroativo,
       ROUND(100 * AVG(CASE WHEN valor_extremo THEN 1 ELSE 0 END), 3) AS pct_parcelas_valor_extremo,
       ROUND(100 * SUM(CASE WHEN valor_extremo THEN valor ELSE 0 END) / SUM(valor), 3) AS pct_valor_extremo
FROM silver
GROUP BY fase, uf
ORDER BY CASE fase WHEN 'Bolsa Família' THEN 1 WHEN 'Auxílio Brasil' THEN 2 ELSE 3 END, uf;
