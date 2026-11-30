# Modelo dimensional da gold

Esquema estrela gerado por `warehouse/dicionario_gold.py` a partir do catálogo. Processo de negócio: o pagamento mensal do benefício. Grão da fato: uma parcela paga a uma família num mês. A `dim_tempo` aparece em dois papéis (mês do pagamento e mês de referência); `sk_municipio` pode ser nulo na fato (código SIAFI sem correspondente no IBGE); `id_familia` é dimensão degenerada.

```mermaid
erDiagram
    dim_tempo ||--o{ fato_pagamento : "mês do pagamento"
    dim_tempo ||--o{ fato_pagamento : "mês de referência"
    dim_municipio |o--o{ fato_pagamento : "município"
    dim_programa ||--o{ fato_pagamento : "programa"
    dim_situacao ||--o{ fato_pagamento : "situação"
    dim_faixa_valor ||--o{ fato_pagamento : "faixa de valor"
    dim_tempo {
        int sk_tempo PK
        date data
        string periodo
        int ano
        int mes
        string nome_mes
        int trimestre
        int semestre
        string fase_vigente
        int piso_auxilio_brasil
        double ipca_indice
        double fator_real
        string periodo_base_real
    }
    dim_municipio {
        int sk_municipio PK
        int cod_ibge
        string municipio
        string uf
        string nome_uf
        int cod_uf
        string regiao
        string regiao_imediata
        string regiao_intermediaria
        string cod_siafi
        boolean capital
        double latitude
        double longitude
        int populacao_censo2022
        double renda_pc_media_2022
        double renda_pc_mediana_2022
        double pct_ate_1_4_sm_2022
        double pct_ate_1_2_sm_2022
        string porte
    }
    dim_programa {
        int sk_programa PK
        string programa
        string base_portal
        date inicio
        date fim
        string lei
        string piso_legal
    }
    dim_situacao {
        int sk_situacao PK
        boolean retroativo
        boolean chave_repetida
        boolean valor_extremo
        boolean cpf_ausente
        boolean nis_ausente
        string descricao
    }
    dim_faixa_valor {
        int sk_faixa_valor PK
        string faixa
        int valor_min
        int valor_max
    }
    fato_pagamento {
        int sk_tempo_pagamento FK
        int sk_tempo_referencia FK
        int sk_municipio FK
        int sk_programa FK
        tinyint sk_situacao FK
        tinyint sk_faixa_valor FK
        bigint id_familia
        decimal valor
        decimal valor_real
        smallint meses_atraso
        int ano
        int mes
    }
```

Agregados (mesmas dimensões, grão mais grosso): `agg_municipio_mes` (sk_municipio × sk_tempo), `agg_uf_mes` (UF × sk_tempo), `agg_brasil_mes` (sk_tempo), `agg_dinamica_mes` e `agg_saidas_perfil` (UF × sk_tempo, a partir das janelas por família), `agg_municipio_ano` e `agg_uf_ano` (por ano, com os indicadores de pobreza). Detalhes de cada coluna em `docs/dicionario_gold.md`.
