# Dicionário de dados da gold (data warehouse)

Gerado por `warehouse/dicionario_gold.py` a partir do catálogo Hive (banco `dw`): nomes, tipos, linhas e tamanho vêm das tabelas gravadas no HDFS. Grão da fato: uma parcela paga a uma família num mês (uma linha da silver). Medidas aditivas podem ser somadas em qualquer dimensão; as não aditivas (famílias, taxas e médias) têm de ser recalculadas a partir do grão ou dos registros por família.

## `dim_tempo`

Dimensão de tempo, um mês por linha (jan/2018 a set/2026), com IPCA e piso do Auxílio Brasil. 105 linhas, 0,0 MB no HDFS.

| coluna | tipo | papel | descrição |
|---|---|---|---|
| `sk_tempo` | int | chave primária (substituta) | Chave substituta do mês (1 = jan/2018). |
| `data` | date | atributo | Primeiro dia do mês. |
| `periodo` | string | atributo | Ano e mês no formato AAAAMM. |
| `ano` | int | atributo | Ano. |
| `mes` | int | atributo | Mês (1 a 12). |
| `nome_mes` | string | atributo | Nome do mês. |
| `trimestre` | int | atributo | Trimestre do ano (1 a 4). |
| `semestre` | int | atributo | Semestre do ano (1 ou 2). |
| `fase_vigente` | string | atributo | Programa vigente no mês: Bolsa Família até out/2021, Auxílio Brasil de nov/2021 a fev/2023 e Novo Bolsa Família desde mar/2023. |
| `piso_auxilio_brasil` | int | atributo | Piso legal por família do Auxílio Brasil no mês: R$ 400 de dez/2021 a jul/2022 e R$ 600 de ago/2022 a fev/2023; nulo nos outros meses. |
| `ipca_indice` | double | atributo | Número-índice do IPCA no mês (IBGE, SIDRA 1737). |
| `fator_real` | double | atributo | Índice do IPCA de set/2026 dividido pelo do mês: multiplica um valor nominal para levá-lo a reais de set/2026. |
| `periodo_base_real` | string | atributo | Mês-base dos valores reais (202609). |

## `dim_municipio`

Dimensão geográfica: município, UF e região do IBGE, porte e renda do Censo 2022. 5.571 linhas, 0,2 MB no HDFS.

| coluna | tipo | papel | descrição |
|---|---|---|---|
| `sk_municipio` | int | chave primária (substituta) | Chave substituta do município, na ordem do código IBGE. |
| `cod_ibge` | int | atributo | Código IBGE do município (7 dígitos). |
| `municipio` | string | atributo | Nome do município (IBGE). |
| `uf` | string | atributo | Sigla da UF. |
| `nome_uf` | string | atributo | Nome da UF. |
| `cod_uf` | int | atributo | Código IBGE da UF (2 dígitos). |
| `regiao` | string | atributo | Grande região (IBGE). |
| `regiao_imediata` | string | atributo | Região geográfica imediata (IBGE, 2017). |
| `regiao_intermediaria` | string | atributo | Região geográfica intermediária (IBGE, 2017). |
| `cod_siafi` | string | atributo | Código do município no SIAFI (4 dígitos), o que vem nos arquivos do Portal. |
| `capital` | boolean | atributo | Verdadeiro para as capitais. |
| `latitude` | double | atributo | Latitude da sede do município. |
| `longitude` | double | atributo | Longitude da sede do município. |
| `populacao_censo2022` | int | atributo | População residente no Censo 2022. |
| `renda_pc_media_2022` | double | atributo | Rendimento nominal mensal domiciliar per capita médio, Censo 2022 (SIDRA 10295), em R$. |
| `renda_pc_mediana_2022` | double | atributo | Rendimento nominal mensal domiciliar per capita mediano, Censo 2022 (SIDRA 10295), em R$. |
| `pct_ate_1_4_sm_2022` | double | atributo | % dos moradores com rendimento domiciliar per capita de até 1/4 de salário mínimo ou sem rendimento, Censo 2022 (SIDRA 10296). |
| `pct_ate_1_2_sm_2022` | double | atributo | % dos moradores com rendimento domiciliar per capita de até 1/2 salário mínimo ou sem rendimento, Censo 2022 (SIDRA 10296). |
| `porte` | string | atributo | Porte pela população do Censo 2022 (até 10 mil, 10 a 50 mil, 50 a 100 mil, 100 a 500 mil, mais de 500 mil); nulo para município sem população no Censo. |

## `dim_programa`

Dimensão do programa: Bolsa Família, Auxílio Brasil e Novo Bolsa Família. 3 linhas, 0,0 MB no HDFS.

| coluna | tipo | papel | descrição |
|---|---|---|---|
| `sk_programa` | int | chave primária (substituta) | Chave substituta do programa: 1 Bolsa Família, 2 Auxílio Brasil, 3 Novo Bolsa Família. |
| `programa` | string | atributo | Nome do programa. |
| `base_portal` | string | atributo | Nome da base no Portal da Transparência. |
| `inicio` | date | atributo | Início do programa. |
| `fim` | date | atributo | Fim do programa (nulo se vigente). |
| `lei` | string | atributo | Lei que criou o programa. |
| `piso_legal` | string | atributo | Piso legal por família, em texto. |

## `dim_situacao`

Dimensão de marcas da limpeza (junk dimension): 5 marcas, 32 combinações. 32 linhas, 0,0 MB no HDFS.

| coluna | tipo | papel | descrição |
|---|---|---|---|
| `sk_situacao` | int | chave primária (substituta) | Chave substituta da combinação de marcas: 1 + soma dos bits (retroativo 16, chave repetida 8, valor extremo 4, CPF ausente 2, NIS ausente 1). |
| `retroativo` | boolean | atributo | Parcela paga numa folha posterior ao mês a que se refere (meses_atraso > 0). |
| `chave_repetida` | boolean | atributo | Mais de uma parcela do mesmo NIS com o mesmo mês de referência na mesma folha (depois de tirar os duplicados exatos). |
| `valor_extremo` | boolean | atributo | Parcela abaixo de R$ 20 ou de R$ 3.000 ou mais (fica na base, só marcada). |
| `cpf_ausente` | boolean | atributo | CPF do favorecido vazio no arquivo. |
| `nis_ausente` | boolean | atributo | NIS do favorecido vazio no arquivo (a parcela fica sem id_familia). |
| `descricao` | string | atributo | Marcas da combinação, em texto ('regular' quando não há nenhuma). |

## `dim_faixa_valor`

Dimensão de faixas do valor da parcela. 9 linhas, 0,0 MB no HDFS.

| coluna | tipo | papel | descrição |
|---|---|---|---|
| `sk_faixa_valor` | int | chave primária (substituta) | Chave substituta da faixa de valor da parcela (1 a 9). |
| `faixa` | string | atributo | Faixa do valor, em texto. |
| `valor_min` | int | atributo | Limite inferior da faixa, inclusive (nulo na primeira). |
| `valor_max` | int | atributo | Limite superior da faixa, exclusive (nulo na última). |

## `fato_pagamento`

Fato: uma parcela paga a uma família num mês (grão da silver), particionada por ano e mês. 1.633.465.096 linhas, 17.985,2 MB no HDFS.

| coluna | tipo | papel | descrição |
|---|---|---|---|
| `sk_tempo_pagamento` | int | chave estrangeira | Mês da folha em que a parcela foi paga (dim_tempo). |
| `sk_tempo_referencia` | int | chave estrangeira | Mês a que a parcela se refere (dim_tempo); anterior ao pagamento nas parcelas retroativas. |
| `sk_municipio` | int | chave estrangeira | Município do pagamento (dim_municipio); nulo quando o código SIAFI não tem correspondente no IBGE. |
| `sk_programa` | int | chave estrangeira | Programa da base do Portal que trouxe a parcela. |
| `sk_situacao` | tinyint | chave estrangeira | Marcas da limpeza da parcela (dim_situacao). |
| `sk_faixa_valor` | tinyint | chave estrangeira | Faixa do valor da parcela (dim_faixa_valor). |
| `id_familia` | bigint | dimensão degenerada | Família: hash xxhash64 do sal (SAL_ID_FAMILIA, no .env) com o NIS do responsável. Nulo quando o NIS falta. O NIS não vai para a nuvem. |
| `valor` | decimal(10,2) | medida aditiva | Valor nominal da parcela, em R$. |
| `valor_real` | decimal(12,2) | medida aditiva | Valor da parcela em R$ de set/2026 (valor × fator_real do mês do pagamento). |
| `meses_atraso` | smallint | medida não aditiva | Meses entre o mês de referência e o mês do pagamento (0 no mês corrente). |
| `ano` | int | partição | Ano do pagamento (pasta ano= no HDFS). |
| `mes` | int | partição | Mês do pagamento (pasta mes= no HDFS). |

## `fato_pagamento_recorte`

Recorte da fato para a camada de serviço: amostra de famílias pelo hash do id_familia. 550.294 linhas, 3,2 MB no HDFS.

| coluna | tipo | papel | descrição |
|---|---|---|---|
| `sk_tempo_pagamento` | int | chave estrangeira | Mês da folha em que a parcela foi paga (dim_tempo). |
| `sk_tempo_referencia` | int | chave estrangeira | Mês a que a parcela se refere (dim_tempo); anterior ao pagamento nas parcelas retroativas. |
| `sk_municipio` | int | chave estrangeira | Chave substituta do município, na ordem do código IBGE. |
| `sk_programa` | int | chave estrangeira | Chave substituta do programa: 1 Bolsa Família, 2 Auxílio Brasil, 3 Novo Bolsa Família. |
| `sk_situacao` | tinyint | chave estrangeira | Chave substituta da combinação de marcas: 1 + soma dos bits (retroativo 16, chave repetida 8, valor extremo 4, CPF ausente 2, NIS ausente 1). |
| `sk_faixa_valor` | tinyint | chave estrangeira | Chave substituta da faixa de valor da parcela (1 a 9). |
| `id_familia` | bigint | dimensão degenerada | Família: hash xxhash64 do sal (SAL_ID_FAMILIA, no .env) com o NIS do responsável. Nulo quando o NIS falta. O NIS não vai para a nuvem. |
| `valor` | decimal(10,2) | medida aditiva | Valor nominal da parcela, em R$. |
| `valor_real` | decimal(12,2) | medida aditiva | Valor da parcela em R$ de set/2026 (valor × fator_real do mês do pagamento). |
| `meses_atraso` | smallint | medida não aditiva | Meses entre o mês de referência e o mês do pagamento (0 no mês corrente). |
| `ano` | int | partição | Ano do pagamento. |
| `mes` | int | partição | Mês do pagamento. |

## `agg_brasil_mes`

Agregado: famílias e valores nominais e reais por mês, Brasil. 93 linhas, 0,5 MB no HDFS.

| coluna | tipo | papel | descrição |
|---|---|---|---|
| `sk_tempo` | int | chave | Chave substituta do mês (1 = jan/2018). |
| `parcelas` | bigint | medida aditiva | Número de parcelas pagas. |
| `valor_total` | decimal(38,2) | medida aditiva | Soma dos valores pagos, em R$ nominais (inclui retroativos). |
| `valor_mes_corrente` | decimal(38,2) | medida aditiva | Soma das parcelas do mês corrente (meses_atraso = 0), em R$. |
| `valor_retroativo` | decimal(38,2) | medida aditiva | Soma das parcelas retroativas (meses_atraso > 0), em R$. |
| `valor_real_total` | decimal(38,2) | medida aditiva | valor_total em R$ de set/2026. |
| `valor_real_mes_corrente` | decimal(38,2) | medida aditiva | valor_mes_corrente em R$ de set/2026. |
| `familias` | bigint | medida não aditiva | Famílias distintas (id_familia não nulo) com pelo menos uma parcela. |
| `familias_mes_corrente` | bigint | medida não aditiva | Famílias com parcela do mês corrente. |
| `fase_vigente` | string | atributo | Programa vigente no mês: Bolsa Família até out/2021, Auxílio Brasil de nov/2021 a fev/2023 e Novo Bolsa Família desde mar/2023. |
| `populacao` | bigint | atributo | População do ano (estimativa do IBGE; 2022 e 2023 interpolados entre 2021 e 2024). |
| `familias_100mil_hab` | double | medida não aditiva | Cobertura: famílias por 100 mil habitantes. |
| `valor_por_familia` | decimal(38,6) | medida não aditiva | valor_mes_corrente / familias_mes_corrente, em R$. |
| `valor_real_por_familia` | decimal(38,6) | medida não aditiva | valor_real_mes_corrente / familias_mes_corrente, em R$ de set/2026. |
| `ano` | int | partição | Ano do pagamento. |
| `mes` | int | partição | Mês do pagamento. |

## `agg_uf_mes`

Agregado: famílias, valores e taxa por 100 mil habitantes, por UF e mês. 2.511 linhas, 0,6 MB no HDFS.

| coluna | tipo | papel | descrição |
|---|---|---|---|
| `uf` | string | atributo | Sigla da UF. |
| `sk_tempo` | int | chave | Chave substituta do mês (1 = jan/2018). |
| `parcelas` | bigint | medida aditiva | Número de parcelas pagas. |
| `valor_total` | decimal(38,2) | medida aditiva | Soma dos valores pagos, em R$ nominais (inclui retroativos). |
| `valor_mes_corrente` | decimal(38,2) | medida aditiva | Soma das parcelas do mês corrente (meses_atraso = 0), em R$. |
| `valor_retroativo` | decimal(38,2) | medida aditiva | Soma das parcelas retroativas (meses_atraso > 0), em R$. |
| `valor_real_total` | decimal(38,2) | medida aditiva | valor_total em R$ de set/2026. |
| `valor_real_mes_corrente` | decimal(38,2) | medida aditiva | valor_mes_corrente em R$ de set/2026. |
| `familias` | bigint | medida não aditiva | Famílias distintas (id_familia não nulo) com pelo menos uma parcela. |
| `familias_mes_corrente` | bigint | medida não aditiva | Famílias com parcela do mês corrente. |
| `fase_vigente` | string | atributo | Programa vigente no mês: Bolsa Família até out/2021, Auxílio Brasil de nov/2021 a fev/2023 e Novo Bolsa Família desde mar/2023. |
| `populacao` | bigint | atributo | População do ano (estimativa do IBGE; 2022 e 2023 interpolados entre 2021 e 2024). |
| `familias_100mil_hab` | double | medida não aditiva | Cobertura: famílias por 100 mil habitantes. |
| `valor_por_familia` | decimal(38,6) | medida não aditiva | valor_mes_corrente / familias_mes_corrente, em R$. |
| `valor_real_por_familia` | decimal(38,6) | medida não aditiva | valor_real_mes_corrente / familias_mes_corrente, em R$ de set/2026. |
| `ano` | int | partição | Ano do pagamento. |
| `mes` | int | partição | Mês do pagamento. |

## `agg_municipio_mes`

Agregado: famílias, valores e taxa por 100 mil habitantes, por município e mês. 518.022 linhas, 26,9 MB no HDFS.

| coluna | tipo | papel | descrição |
|---|---|---|---|
| `cod_ibge` | int | atributo | Código IBGE do município (7 dígitos). |
| `sk_municipio` | int | chave | Chave substituta do município, na ordem do código IBGE. |
| `sk_tempo` | int | chave | Chave substituta do mês (1 = jan/2018). |
| `parcelas` | bigint | medida aditiva | Número de parcelas pagas. |
| `valor_total` | decimal(30,2) | medida aditiva | Soma dos valores pagos, em R$ nominais (inclui retroativos). |
| `valor_mes_corrente` | decimal(30,2) | medida aditiva | Soma das parcelas do mês corrente (meses_atraso = 0), em R$. |
| `valor_retroativo` | decimal(30,2) | medida aditiva | Soma das parcelas retroativas (meses_atraso > 0), em R$. |
| `valor_real_total` | decimal(32,2) | medida aditiva | valor_total em R$ de set/2026. |
| `valor_real_mes_corrente` | decimal(32,2) | medida aditiva | valor_mes_corrente em R$ de set/2026. |
| `familias` | bigint | medida não aditiva | Famílias distintas (id_familia não nulo) com pelo menos uma parcela. |
| `familias_mes_corrente` | bigint | medida não aditiva | Famílias com parcela do mês corrente. |
| `fase_vigente` | string | atributo | Programa vigente no mês: Bolsa Família até out/2021, Auxílio Brasil de nov/2021 a fev/2023 e Novo Bolsa Família desde mar/2023. |
| `uf` | string | atributo | Sigla da UF. |
| `regiao` | string | atributo | Grande região (IBGE). |
| `populacao` | bigint | atributo | População do ano (estimativa do IBGE; 2022 e 2023 interpolados entre 2021 e 2024). |
| `familias_100mil_hab` | double | medida não aditiva | Cobertura: famílias por 100 mil habitantes. |
| `valor_por_familia` | decimal(38,10) | medida não aditiva | valor_mes_corrente / familias_mes_corrente, em R$. |
| `valor_real_por_familia` | decimal(38,8) | medida não aditiva | valor_real_mes_corrente / familias_mes_corrente, em R$ de set/2026. |
| `ano` | int | partição | Ano do pagamento. |
| `mes` | int | partição | Mês do pagamento. |

## `agg_dinamica_mes`

Agregado: famílias que entram, voltam, permanecem e saem, por UF e mês. 2.511 linhas, 0,0 MB no HDFS.

| coluna | tipo | papel | descrição |
|---|---|---|---|
| `sk_tempo` | bigint | chave | Chave substituta do mês (1 = jan/2018). |
| `uf` | string | atributo | Sigla da UF. |
| `regiao` | string | atributo | Grande região (IBGE). |
| `familias` | bigint | medida aditiva | Famílias com pagamento no mês (cada família conta numa UF só, a do menor sk_municipio). |
| `novas` | bigint | medida aditiva | Famílias sem nenhum pagamento antes no recorte (em jan/2019, todas). |
| `retornos` | bigint | medida aditiva | Famílias que voltam depois de pelo menos um mês sem pagamento. |
| `permanecem` | bigint | medida aditiva | Famílias que também receberam no mês anterior. |
| `saidas` | bigint | medida aditiva | Famílias que receberam no mês anterior e não neste. |

## `agg_saidas_perfil`

Agregado: perfil das famílias que saem (tempo no programa e valor), por UF e mês da saída. 32.166 linhas, 0,1 MB no HDFS.

| coluna | tipo | papel | descrição |
|---|---|---|---|
| `sk_tempo` | bigint | chave | Chave substituta do mês (1 = jan/2018). |
| `uf` | string | atributo | Sigla da UF. |
| `regiao` | string | atributo | Grande região (IBGE). |
| `tempo_no_programa` | string | atributo | Meses com pagamento até a saída, em faixas. |
| `valor_ultimo_mes` | string | atributo | Valor recebido no último mês antes da saída, em faixas. |
| `familias` | bigint | medida aditiva | Famílias que saíram no mês, no perfil da linha. |

## `agg_uf_ano`

Agregado: cobertura média anual por UF com a pobreza da PNAD Contínua (ODS 1.1.1 e 1.2.1). 216 linhas, 0,0 MB no HDFS.

| coluna | tipo | papel | descrição |
|---|---|---|---|
| `cod_uf` | int | atributo | Código IBGE da UF (2 dígitos). |
| `ano` | int | atributo | Ano. |
| `uf` | string | atributo | Sigla da UF. |
| `familias_media_mensal` | double | medida não aditiva | Média das famílias por mês no ano. |
| `populacao` | double | atributo | População da UF no ano. |
| `familias_100mil_hab` | double | medida não aditiva | Média da cobertura mensal no ano. |
| `valor_total` | decimal(38,2) | medida aditiva | Soma dos valores pagos, em R$ nominais (inclui retroativos). |
| `valor_real_total` | decimal(38,2) | medida aditiva | valor_total em R$ de set/2026. |
| `valor_real_por_familia` | decimal(38,10) | medida não aditiva | Média mensal do valor real por família no ano. |
| `meses` | bigint | atributo | Meses com dado no ano (2026 vai até setembro). |
| `nome_uf` | string | atributo | Nome da UF. |
| `regiao` | string | atributo | Grande região (IBGE). |
| `pct_pobreza_linha_nacional` | double | atributo | % da população abaixo da linha de pobreza nacional, PNAD Contínua (ODS 1.2.1, SIDRA 5877). |
| `pct_pobreza_linha_internacional` | double | atributo | % da população abaixo da linha de pobreza internacional, PNAD Contínua (ODS 1.1.1, SIDRA 5817). |

## `agg_municipio_ano`

Agregado: cobertura e valores médios anuais por município. 44.562 linhas, 1,3 MB no HDFS.

| coluna | tipo | papel | descrição |
|---|---|---|---|
| `sk_municipio` | int | chave | Chave substituta do município, na ordem do código IBGE. |
| `cod_ibge` | int | atributo | Código IBGE do município (7 dígitos). |
| `uf` | string | atributo | Sigla da UF. |
| `regiao` | string | atributo | Grande região (IBGE). |
| `ano` | int | atributo | Ano. |
| `familias_media_mensal` | double | medida não aditiva | Média das famílias por mês no ano. |
| `populacao` | bigint | atributo | População do município no ano. |
| `familias_100mil_hab` | double | medida não aditiva | Média da cobertura mensal no ano. |
| `valor_real_total` | decimal(38,2) | medida aditiva | valor_total em R$ de set/2026. |
| `valor_real_por_familia` | decimal(38,12) | medida não aditiva | Média mensal do valor real por família no ano. |
| `meses` | bigint | atributo | Meses com dado no ano (2026 vai até setembro). |

## `populacao_municipio_ano`

População por município e ano (2022 e 2023 interpolados entre 2021 e 2024). 44.562 linhas, 0,2 MB no HDFS.

| coluna | tipo | papel | descrição |
|---|---|---|---|
| `cod_ibge` | int | atributo | Código IBGE do município (7 dígitos). |
| `ano` | int | atributo | Ano. |
| `populacao` | bigint | atributo | População do ano (estimativa do IBGE; 2022 e 2023 interpolados entre 2021 e 2024). |
| `fonte` | string | atributo | Origem do número: estimativa do IBGE ou interpolação entre 2021 e 2024. |

