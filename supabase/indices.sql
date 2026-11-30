-- Depois da carga: chaves estrangeiras, índices secundários, a visão materializada e as estatísticas.
-- Rodado por `supabase/carga.py indices`. Os índices secundários começam com "ix_": o experimento E11 apaga e recria
-- esses índices para medir as consultas com e sem eles.

-- Chaves estrangeiras (a integridade do esquema estrela, conferida pelo próprio banco na criação) ----------------------

ALTER TABLE dw.fato_pagamento
    ADD CONSTRAINT fk_fato_tempo_pagamento  FOREIGN KEY (sk_tempo_pagamento)  REFERENCES dw.dim_tempo (sk_tempo),
    ADD CONSTRAINT fk_fato_tempo_referencia FOREIGN KEY (sk_tempo_referencia) REFERENCES dw.dim_tempo (sk_tempo),
    ADD CONSTRAINT fk_fato_municipio        FOREIGN KEY (sk_municipio)        REFERENCES dw.dim_municipio (sk_municipio),
    ADD CONSTRAINT fk_fato_programa         FOREIGN KEY (sk_programa)         REFERENCES dw.dim_programa (sk_programa),
    ADD CONSTRAINT fk_fato_situacao         FOREIGN KEY (sk_situacao)         REFERENCES dw.dim_situacao (sk_situacao),
    ADD CONSTRAINT fk_fato_faixa_valor      FOREIGN KEY (sk_faixa_valor)      REFERENCES dw.dim_faixa_valor (sk_faixa_valor);
ALTER TABLE dw.agg_brasil_mes    ADD CONSTRAINT fk_brasil_mes_tempo FOREIGN KEY (sk_tempo) REFERENCES dw.dim_tempo (sk_tempo);
ALTER TABLE dw.agg_uf_mes        ADD CONSTRAINT fk_uf_mes_tempo     FOREIGN KEY (sk_tempo) REFERENCES dw.dim_tempo (sk_tempo);
ALTER TABLE dw.agg_dinamica_mes  ADD CONSTRAINT fk_dinamica_tempo   FOREIGN KEY (sk_tempo) REFERENCES dw.dim_tempo (sk_tempo);
ALTER TABLE dw.agg_saidas_perfil ADD CONSTRAINT fk_saidas_tempo     FOREIGN KEY (sk_tempo) REFERENCES dw.dim_tempo (sk_tempo);
ALTER TABLE dw.agg_municipio_mes
    ADD CONSTRAINT fk_municipio_mes_tempo     FOREIGN KEY (sk_tempo)     REFERENCES dw.dim_tempo (sk_tempo),
    ADD CONSTRAINT fk_municipio_mes_municipio FOREIGN KEY (sk_municipio) REFERENCES dw.dim_municipio (sk_municipio);
ALTER TABLE dw.agg_municipio_ano
    ADD CONSTRAINT fk_municipio_ano_municipio FOREIGN KEY (sk_municipio) REFERENCES dw.dim_municipio (sk_municipio);

-- Índices secundários -----------------------------------------------------------------------------------------------
-- Fato: mês do pagamento (C07, C09 e os filtros de período do painel), família no tempo (C07 e C09, que agrupam por
-- família dentro do mês) e município (junção com a dimensão e filtro por UF).
CREATE INDEX ix_fato_ano_mes   ON dw.fato_pagamento (ano, mes);
CREATE INDEX ix_fato_familia   ON dw.fato_pagamento (id_familia, ano, mes);
CREATE INDEX ix_fato_municipio ON dw.fato_pagamento (sk_municipio);
-- Agregados: filtros do painel por período, UF e região
CREATE INDEX ix_municipio_mes_uf      ON dw.agg_municipio_mes (uf, ano, mes);
CREATE INDEX ix_municipio_mes_periodo ON dw.agg_municipio_mes (ano, mes);
CREATE INDEX ix_municipio_ano_ano     ON dw.agg_municipio_ano (ano);
CREATE INDEX ix_uf_mes_periodo        ON dw.agg_uf_mes (ano, mes);
CREATE INDEX ix_brasil_mes_periodo    ON dw.agg_brasil_mes (ano, mes);

-- Visão materializada (experimento E12) ---------------------------------------------------------------------------
-- O mesmo resumo que a C10 calcula na fato (parcelas e valor por fase, UF, marca de situação e ano), pronto.
CREATE MATERIALIZED VIEW dw.mv_fase_uf_situacao AS
SELECT f.sk_programa, m.uf, f.sk_situacao, f.ano,
       COUNT(*) AS parcelas,
       SUM(f.valor) AS valor
FROM dw.fato_pagamento f
LEFT JOIN dw.dim_municipio m ON m.sk_municipio = f.sk_municipio
GROUP BY f.sk_programa, m.uf, f.sk_situacao, f.ano;
COMMENT ON MATERIALIZED VIEW dw.mv_fase_uf_situacao IS
    'Parcelas e valor do recorte por programa, UF, situação e ano (a C10 pronta, para o experimento E12)';

ANALYZE dw.dim_tempo, dw.dim_municipio, dw.dim_programa, dw.dim_situacao, dw.dim_faixa_valor, dw.fato_pagamento,
    dw.agg_brasil_mes, dw.agg_uf_mes, dw.agg_municipio_mes, dw.agg_dinamica_mes, dw.agg_saidas_perfil, dw.agg_uf_ano,
    dw.agg_municipio_ano, dw.mv_fase_uf_situacao;
