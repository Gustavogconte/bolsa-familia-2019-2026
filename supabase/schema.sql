-- Camada de serviço no Supabase (PostgreSQL 17): o esquema estrela da gold, com as dimensões e os agregados completos
-- e, da fato, o recorte de famílias sorteadas pelo hash do id_familia (spark/gold.py recorte).
-- Rodado por `supabase/carga.py esquema` antes da carga. As chaves primárias entram aqui; os índices secundários, as
-- chaves estrangeiras e a visão materializada ficam em `supabase/indices.sql`, que roda depois da carga (carregar sem
-- índice é mais rápido, e o experimento E11 mede as consultas com e sem eles).
-- Os nomes e tipos seguem a gold (docs/dicionario_gold.md): int → integer, bigint → bigint, double → double precision,
-- decimal → numeric, string → text, tinyint → smallint.

CREATE SCHEMA IF NOT EXISTS dw;
COMMENT ON SCHEMA dw IS 'Data warehouse do Bolsa Família (2019 a 2026): camada de serviço da gold';

DROP MATERIALIZED VIEW IF EXISTS dw.mv_fase_uf_situacao;
DROP TABLE IF EXISTS dw.fato_pagamento, dw.agg_brasil_mes, dw.agg_uf_mes, dw.agg_municipio_mes, dw.agg_dinamica_mes,
    dw.agg_saidas_perfil, dw.agg_uf_ano, dw.agg_municipio_ano, dw.dim_tempo, dw.dim_municipio, dw.dim_programa,
    dw.dim_situacao, dw.dim_faixa_valor CASCADE;

-- Dimensões ---------------------------------------------------------------------------------------------------------

CREATE TABLE dw.dim_tempo (
    sk_tempo            integer PRIMARY KEY,
    data                date NOT NULL,
    periodo             text NOT NULL UNIQUE,
    ano                 integer NOT NULL,
    mes                 integer NOT NULL,
    nome_mes            text NOT NULL,
    trimestre           integer NOT NULL,
    semestre            integer NOT NULL,
    fase_vigente        text,
    piso_auxilio_brasil integer,
    ipca_indice         double precision,
    fator_real          double precision,
    periodo_base_real   text,
    UNIQUE (ano, mes)
);
COMMENT ON TABLE dw.dim_tempo IS 'Dimensão de tempo, um mês por linha (jan/2018 a set/2026), com IPCA e piso do Auxílio Brasil';

CREATE TABLE dw.dim_municipio (
    sk_municipio          integer PRIMARY KEY,
    cod_ibge              integer NOT NULL UNIQUE,
    municipio             text NOT NULL,
    uf                    text NOT NULL,
    nome_uf               text NOT NULL,
    cod_uf                integer NOT NULL,
    regiao                text NOT NULL,
    regiao_imediata       text,
    regiao_intermediaria  text,
    cod_siafi             text,
    capital               boolean,
    latitude              double precision,
    longitude             double precision,
    populacao_censo2022   integer,
    renda_pc_media_2022   double precision,
    renda_pc_mediana_2022 double precision,
    pct_ate_1_4_sm_2022   double precision,
    pct_ate_1_2_sm_2022   double precision,
    porte                 text
);
COMMENT ON TABLE dw.dim_municipio IS 'Dimensão geográfica: município, UF e região do IBGE, porte e renda do Censo 2022';

CREATE TABLE dw.dim_programa (
    sk_programa integer PRIMARY KEY,
    programa    text NOT NULL,
    base_portal text NOT NULL,
    inicio      date,
    fim         date,
    lei         text,
    piso_legal  text
);
COMMENT ON TABLE dw.dim_programa IS 'Dimensão do programa: Bolsa Família, Auxílio Brasil e Novo Bolsa Família';

CREATE TABLE dw.dim_situacao (
    sk_situacao    smallint PRIMARY KEY,
    retroativo     boolean NOT NULL,
    chave_repetida boolean NOT NULL,
    valor_extremo  boolean NOT NULL,
    cpf_ausente    boolean NOT NULL,
    nis_ausente    boolean NOT NULL,
    descricao      text
);
COMMENT ON TABLE dw.dim_situacao IS 'Dimensão de marcas da limpeza (junk dimension): 5 marcas, 32 combinações';

CREATE TABLE dw.dim_faixa_valor (
    sk_faixa_valor smallint PRIMARY KEY,
    faixa          text NOT NULL,
    valor_min      integer,
    valor_max      integer
);
COMMENT ON TABLE dw.dim_faixa_valor IS 'Dimensão de faixas do valor da parcela';

-- Fato (recorte) ----------------------------------------------------------------------------------------------------
-- Sem chave primária: a mesma família pode ter mais de uma parcela no mês (retroativos), e a fato da gold também não
-- tem. `ano` e `mes` são as partições da gold (mês do pagamento), mantidas como colunas.

CREATE TABLE dw.fato_pagamento (
    sk_tempo_pagamento  integer NOT NULL,
    sk_tempo_referencia integer,
    sk_municipio        integer,
    sk_programa         integer NOT NULL,
    sk_situacao         smallint NOT NULL,
    sk_faixa_valor      smallint,
    id_familia          bigint,
    valor               numeric(10, 2) NOT NULL,
    valor_real          numeric(12, 2),
    meses_atraso        smallint,
    ano                 integer NOT NULL,
    mes                 integer NOT NULL
);
COMMENT ON TABLE dw.fato_pagamento IS
    'Fato no grão da parcela, recorte da camada de serviço: as famílias com id_familia múltiplo de 3000 (1 em 3.000)';

-- Agregados ---------------------------------------------------------------------------------------------------------

CREATE TABLE dw.agg_brasil_mes (
    sk_tempo                integer PRIMARY KEY,
    parcelas                bigint,
    valor_total             numeric(16, 2),
    valor_mes_corrente      numeric(16, 2),
    valor_retroativo        numeric(16, 2),
    valor_real_total        numeric(16, 2),
    valor_real_mes_corrente numeric(16, 2),
    familias                bigint,
    familias_mes_corrente   bigint,
    fase_vigente            text,
    populacao               bigint,
    familias_100mil_hab     double precision,
    valor_por_familia       numeric,
    valor_real_por_familia  numeric,
    ano                     integer NOT NULL,
    mes                     integer NOT NULL
);
COMMENT ON TABLE dw.agg_brasil_mes IS 'Agregado: famílias e valores nominais e reais por mês, Brasil';

CREATE TABLE dw.agg_uf_mes (
    uf                      text NOT NULL,
    sk_tempo                integer NOT NULL,
    parcelas                bigint,
    valor_total             numeric(16, 2),
    valor_mes_corrente      numeric(16, 2),
    valor_retroativo        numeric(16, 2),
    valor_real_total        numeric(16, 2),
    valor_real_mes_corrente numeric(16, 2),
    familias                bigint,
    familias_mes_corrente   bigint,
    fase_vigente            text,
    populacao               bigint,
    familias_100mil_hab     double precision,
    valor_por_familia       numeric,
    valor_real_por_familia  numeric,
    ano                     integer NOT NULL,
    mes                     integer NOT NULL,
    PRIMARY KEY (uf, sk_tempo)
);
COMMENT ON TABLE dw.agg_uf_mes IS 'Agregado: famílias, valores e taxa por 100 mil habitantes, por UF e mês';

CREATE TABLE dw.agg_municipio_mes (
    cod_ibge                integer,
    sk_municipio            integer NOT NULL,
    sk_tempo                integer NOT NULL,
    parcelas                bigint,
    valor_total             numeric(14, 2),
    valor_mes_corrente      numeric(14, 2),
    valor_retroativo        numeric(14, 2),
    valor_real_total        numeric(14, 2),
    valor_real_mes_corrente numeric(14, 2),
    familias                bigint,
    familias_mes_corrente   bigint,
    fase_vigente            text,
    uf                      text,
    regiao                  text,
    populacao               bigint,
    familias_100mil_hab     double precision,
    valor_por_familia       numeric,
    valor_real_por_familia  numeric,
    ano                     integer NOT NULL,
    mes                     integer NOT NULL,
    PRIMARY KEY (sk_municipio, sk_tempo)
);
COMMENT ON TABLE dw.agg_municipio_mes IS
    'Agregado: famílias, valores e taxa por 100 mil habitantes, por município e mês (igual à gold da Parte 1)';

CREATE TABLE dw.agg_dinamica_mes (
    sk_tempo   integer NOT NULL,
    uf         text NOT NULL,
    regiao     text,
    familias   bigint,
    novas      bigint,
    retornos   bigint,
    permanecem bigint,
    saidas     bigint,
    PRIMARY KEY (sk_tempo, uf)
);
COMMENT ON TABLE dw.agg_dinamica_mes IS 'Agregado: famílias que entram, voltam, permanecem e saem, por UF e mês';

CREATE TABLE dw.agg_saidas_perfil (
    sk_tempo          integer NOT NULL,
    uf                text NOT NULL,
    regiao            text,
    tempo_no_programa text NOT NULL,
    valor_ultimo_mes  text NOT NULL,
    familias          bigint,
    PRIMARY KEY (sk_tempo, uf, tempo_no_programa, valor_ultimo_mes)
);
COMMENT ON TABLE dw.agg_saidas_perfil IS
    'Agregado: perfil das famílias que saem (tempo no programa e valor), por UF e mês da saída';

CREATE TABLE dw.agg_uf_ano (
    cod_uf                          integer,
    ano                             integer NOT NULL,
    uf                              text NOT NULL,
    familias_media_mensal           double precision,
    populacao                       double precision,
    familias_100mil_hab             double precision,
    valor_total                     numeric(16, 2),
    valor_real_total                numeric(16, 2),
    valor_real_por_familia          numeric,
    meses                           bigint,
    nome_uf                         text,
    regiao                          text,
    pct_pobreza_linha_nacional      double precision,
    pct_pobreza_linha_internacional double precision,
    PRIMARY KEY (uf, ano)
);
COMMENT ON TABLE dw.agg_uf_ano IS
    'Agregado: cobertura média anual por UF com a pobreza da PNAD Contínua (ODS 1.1.1 e 1.2.1)';

CREATE TABLE dw.agg_municipio_ano (
    sk_municipio           integer NOT NULL,
    cod_ibge               integer,
    uf                     text,
    regiao                 text,
    ano                    integer NOT NULL,
    familias_media_mensal  double precision,
    populacao              bigint,
    familias_100mil_hab    double precision,
    valor_real_total       numeric(16, 2),
    valor_real_por_familia numeric,
    meses                  bigint,
    PRIMARY KEY (sk_municipio, ano)
);
COMMENT ON TABLE dw.agg_municipio_ano IS 'Agregado: cobertura e valores médios anuais por município';
