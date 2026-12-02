"""Texto do relatório final (Partes 1 e 2). A seção de desempenho vem de desempenho.py."""

FONTE_DADOS = "Fonte: Elaborado pelo autor (2026), com dados do Portal da Transparência (CGU) e do IBGE."
FONTE_AUTOR = "Fonte: Elaborado pelo autor (2026)."

REFERENCIAS = [
    """BRASIL. Controladoria-Geral da União. **Portal da Transparência do Governo Federal**: download de dados (Bolsa
    Família - Pagamentos, Auxílio Brasil e Novo Bolsa Família). Disponível em:
    https://portaldatransparencia.gov.br/download-de-dados. Acesso em: nov. 2026.""",
    """BRASIL. Lei nº 14.284, de 29 de dezembro de 2021. Institui o Programa Auxílio Brasil. **Diário Oficial da
    União**, Brasília, 30 dez. 2021.""",
    """BRASIL. Lei nº 14.601, de 19 de junho de 2023. Institui o Programa Bolsa Família. **Diário Oficial da União**,
    Brasília, 20 jun. 2023.""",
    """BRASIL. Medida Provisória nº 1.076, de 7 de dezembro de 2021. Institui o Benefício Extraordinário destinado às
    famílias beneficiárias do Programa Auxílio Brasil. Exposição de motivos. Disponível em:
    https://www2.camara.leg.br/legin/fed/medpro/2021/medidaprovisoria-1076-7-dezembro-2021-792067-exposicaodemotivos-164359-pe.html.
    Acesso em: dez. 2026.""",
    """IBGE. **Sistema IBGE de Recuperação Automática (SIDRA)**: tabelas 6579 (estimativas da população), 4709 (Censo
    2022, população residente), 10295 e 10296 (Censo 2022, rendimento domiciliar per capita), 5877 (proporção da
    população abaixo da linha de pobreza nacional) e 1737 (IPCA). Disponível em: https://sidra.ibge.gov.br. Acesso
    em: nov. 2026.""",
    """IBGE. **API de Localidades** e **Malhas municipais 2025**. Disponível em:
    https://servicodados.ibge.gov.br/api/v1/localidades e https://geoftp.ibge.gov.br. Acesso em: nov. 2026.""",
    """KELVINS. **municipios-brasileiros**: códigos IBGE e SIAFI dos municípios (licença MIT). Disponível em:
    https://github.com/kelvins/municipios-brasileiros. Acesso em: nov. 2026.""",
    """BRASIL. Ministério do Desenvolvimento e Assistência Social, Família e Combate à Fome. **Informe Bolsa Família
    nº 80**: Programa Bolsa Família e a nova Regra de Proteção. Brasília, 16 maio 2025. Disponível em:
    https://www.gov.br/mds/pt-br/acoes-e-programas/bolsa-familia/informes/informe-bolsa-familia-80. Acesso em: dez. 2026.""",
    """AGÊNCIA GOV. **Cerca de 1 milhão de famílias deixam o Bolsa Família em julho por aumentarem a renda**. Brasília,
    18 jul. 2025. Disponível em: https://agenciagov.ebc.com.br/noticias/202507/cerca-de-1-milhao-de-familias-deixam-o-bolsa-familia-em-julho-por-aumentarem-a-renda.
    Acesso em: dez. 2026.""",
    """Totais do Auxílio Brasil divulgados pelo Ministério da Cidadania e publicados pela Agência Brasil, pelo Correio
    Braziliense, pelo Brasil 61 e pelo BP Money (endereços em docs/totais_oficiais_auxilio_brasil.csv).""",
    """KIMBALL, R.; ROSS, M. **The Data Warehouse Toolkit**: the definitive guide to dimensional modeling. 3. ed.
    Indianapolis: Wiley, 2013.""",
    """Documentação do Apache Spark (https://spark.apache.org/docs/latest), do Apache Hadoop
    (https://hadoop.apache.org/docs/stable), do Apache Parquet (https://parquet.apache.org/docs), do DuckDB
    (https://duckdb.org/docs), do PostgreSQL (https://www.postgresql.org/docs), do Supabase
    (https://supabase.com/docs), do MongoDB Atlas (https://www.mongodb.com/docs) e do Streamlit
    (https://docs.streamlit.io). Acesso em: nov. 2026.""",
]


def escrever(doc, desempenho=None):
    doc.titulo("RELATÓRIO FINAL - BOLSA FAMÍLIA, AUXÍLIO BRASIL E NOVO BOLSA FAMÍLIA (2019 A 2026)")
    if desempenho is not None and hasattr(desempenho, "resumo"):
        desempenho.resumo(doc)

    # ------------------------------------------------------------------------------------------------------------
    doc.h1("Contexto e perguntas")
    doc.p("""Nesse trabalho acompanhei, município a município, quantas famílias o principal programa federal de
    transferência de renda atendeu e quanto ele pagou de janeiro de 2019 a setembro de 2026. No período o programa
    mudou de nome e de regras duas vezes: foi Bolsa Família até outubro de 2021, Auxílio Brasil de novembro de 2021 a
    fevereiro de 2023 e Novo Bolsa Família a partir de março de 2023. A base são os pagamentos publicados pelo Portal
    da Transparência (CGU), 1,65 bilhão de linhas, uma por parcela paga.""")
    doc.p("""Na Parte 1 a pergunta foi o que os dados mostram: como evoluiu a cobertura (famílias atendidas por 100 mil
    habitantes) e o que mudou em cada transição, quanto mudou o valor médio por família, quais UFs e regiões têm mais
    cobertura, se os municípios pequenos têm cobertura maior e onde a cobertura mais cresceu. Tudo isso rodou numa
    máquina só, com DuckDB. Na Parte 2 a pergunta passou a ser também como processar e servir esse volume e quanto
    custa cada escolha: levei a base para um cluster Hadoop com Spark, montei um data warehouse em camadas (bronze,
    silver e gold), servi a camada final em dois bancos na nuvem e num painel e medi o desempenho em 12 experimentos.
    Com essa estrutura respondi quatro questões que a Parte 1 deixou abertas: os valores corrigidos pela inflação, as
    entradas e saídas de famílias (em especial a saída de 1,27 milhão em julho de 2025), a cobertura comparada com a
    pobreza de cada região e quanto do Auxílio Brasil falta na base do Portal.""")

    # ------------------------------------------------------------------------------------------------------------
    doc.h1("Fonte, volume e limpeza")
    doc.p("""Cada mês de pagamentos vem do Portal num ZIP com um CSV separado por ponto e vírgula, em latin-1, com o
    mês do pagamento, o mês a que a parcela se refere, a UF, o código SIAFI e o nome do município, o NIS e o CPF
    mascarado do favorecido e o valor. A segunda fonte é o IBGE: estimativas de população por município, Censo 2022,
    localidades e malha municipal, mais a tabela que liga o código SIAFI ao do IBGE. Na Parte 2 entraram três tabelas
    do IBGE pelo SIDRA: o IPCA (tabela 1737), para corrigir os valores, a renda per capita dos municípios no Censo
    2022 (tabelas 10295 e 10296) e a pobreza por UF da PNAD Contínua de 2012 a 2024 (tabelas 5877 e 5817). Os
    indicadores do CadÚnico ficaram de fora porque a API do MDS está fora do ar desde 21/10/2026.""")
    doc.p("""A coleta (src/coleta.py) baixa os 94 arquivos com repetição e retomada, converte cada mês para Parquet sem
    carregar o CSV na memória e registra URL, data, linhas e colunas de cada arquivo. O Parquet ficou com menos de 9%
    do tamanho do CSV (Tabela 1), e contar as linhas por UF com DuckDB ficou 23 vezes mais rápido nele. O servidor do
    Portal recusa pedidos (erro 405) depois de 60 a 160 consultas seguidas, então o script espera e tenta de
    novo.""")
    doc.tabela("Volume do recorte coletado", ["Fase", "Meses", "Linhas", "ZIP", "CSV", "Parquet"],
               [["Bolsa Família", "jan/2019 a nov/2021 (35)", "494.674.172", "9,1 GB", "55,6 GB", "5,0 GB"],
                ["Auxílio Brasil", "nov/2021 a fev/2023 (16)", "293.956.157", "5,2 GB", "32,8 GB", "2,8 GB"],
                ["Novo Bolsa Família", "mar/2023 a set/2026 (43)", "859.194.021", "15,2 GB", "94,9 GB", "8,0 GB"],
                ["**Total**", "93 meses, 94 arquivos", "1.647.824.350", "29,4 GB", "183,4 GB", "15,9 GB"]],
               [1928, 2381, 1587, 964, 1020, 1020], direita={2, 3, 4, 5},
               fonte="Fonte: Elaborado pelo autor (2026), a partir dos metadados da coleta.")
    doc.p("""A análise exploratória (notebook 02) terminou com 14 problemas de qualidade, e os três que mais mudavam os
    resultados foram novembro de 2021, os rótulos de competência e referência e a população de 2022. Novembro de 2021
    está publicado nas duas bases: o arquivo do Bolsa Família repete os pagamentos das 14,36 milhões de famílias do
    Auxílio Brasil, então somar as duas dobraria o mês. Mantive o arquivo do Auxílio Brasil e, do Bolsa Família, só as
    151 mil famílias que não estão nele. Esse mesmo arquivo veio com os rótulos de competência (mês do pagamento) e
    referência (mês da parcela) trocados, o que percebi porque nos outros 93 arquivos é a competência que vale o mês
    do arquivo em 100% das linhas. E para a taxa por habitante interpolei a população de 2022 e 2023 entre as
    estimativas de 2021 e 2024, porque o IBGE não estimou esses anos e o Censo 2022, cerca de 5% abaixo das
    estimativas, criava um salto falso. A Tabela 2 resume as decisões, e o log completo está em
    reports/log_limpeza.md.""")
    doc.tabela("Principais decisões de limpeza", ["Problema", "Decisão", "Linhas afetadas"],
               [["Nov/2021 publicado nas duas bases", "Manter o Auxílio Brasil e, do Bolsa Família, só família e mês "
                 "de referência que não estão nele", "14.355.279 removidas"],
                ["Rótulos de competência e referência trocados no Bolsa Família de nov/2021",
                 "Trocar as duas colunas nesse arquivo", "14.508.113 (em 1.812 os meses mudam)"],
                ["População de 2022 e 2023 sem estimativa do IBGE",
                 "Interpolar entre 2021 e 2024, com o Censo 2022 como conferência", "11.142 município × ano"],
                ["Duplicados exatos", "Remover, mantendo uma", "3.975 removidas"],
                ["CPF ausente (vem mascarado)", "Tirar o CPF da silver e manter a marca cpf_ausente", "190.307.921"],
                ["Mesma família e mês de referência repetidos no mês", "Manter e marcar chave_repetida",
                 "1.206.136"],
                ["Pagamento retroativo", "Manter, marcar retroativo e guardar meses_atraso", "8.202.217"],
                ["Valor menor que R$ 20 ou de R$ 3.000 para cima", "Manter e marcar valor_extremo", "17.495"]],
               [3300, 3900, 1700], direita={2},
               fonte="Fonte: Elaborado pelo autor (2026), a partir do log de limpeza.")
    doc.p("""Reescrever a limpeza em PySpark e comparar as contagens mês a mês com as do DuckDB da Parte 1 achou um
    erro nela. No DuckDB o UNION ALL junta as colunas pela posição, e a visão do Bolsa Família de
    novembro de 2021 (a dos rótulos trocados) tinha as colunas de mês em outra ordem. Com isso a troca dos rótulos foi
    desfeita nas colunas de data dessas linhas: as 1.812 parcelas retroativas do mês ficaram com o mês do pagamento
    entre maio e outubro de 2021, e 2.627 linhas foram marcadas como chave repetida por engano. Linhas, famílias,
    valores e a gold não mudavam, porque usam o mês do arquivo e os meses de atraso, que estavam certos. Corrigi com
    UNION ALL BY NAME em src/limpeza.py e reprocessei o mês. Com isso a chave repetida passou de 1.208.763 para
    1.206.136 linhas, e as respostas da Parte 1 continuam as mesmas.""")

    # ------------------------------------------------------------------------------------------------------------
    doc.h1("Arquitetura e processamento em Spark")
    doc.p("""O cluster roda em Docker Compose, a partir de uma imagem única com Hadoop 3.4.3, Spark 4.0.5 e Python
    3.12 ([[fig:arquitetura]]): um NameNode e um ResourceManager, dois workers com DataNode e NodeManager, o Spark History
    Server, o PostgreSQL do catálogo Hive e o Jupyter, que é o driver do Spark. A memória e os núcleos de cada serviço
    vêm do arquivo .env, para o mesmo docker-compose.yml servir no notebook em que escrevi e testei o código, com 1 a
    3 meses, e no PC em que rodei a base inteira e os experimentos (Ryzen 5 5600, com 6 núcleos e 12 threads, e
    16 GB; o Docker ficou com 12 CPUs e 12,7 GiB, e 10,7 GiB no E1 e no E2). Cada worker oferece 4 GB e 6 vcores ao YARN, o que dá 4 executores
    de 2 núcleos e 1 GB, o máximo que o PC comporta.""")
    doc.figura("fig22_arquitetura.png", "Arquitetura: o caminho dos dados, da fonte ao painel", FONTE_AUTOR, 0.98,
               rotulo="arquitetura")
    doc.p("""A ingestão (hdfs/ingestao_bronze.py) levou a bronze da Parte 1 para o HDFS, um arquivo Parquet por base e
    mês com as colunas de linhagem (arquivo de origem, mês do arquivo e data de ingestão), conferindo as linhas de cada
    mês contra a origem. Os 94 pares base × mês entraram em 14 minutos, 4 em paralelo, com 1.647.824.350 linhas
    conferidas e 14,9 GB. Também foram para o HDFS as referências do IBGE (246 MB) e os CSV originais de março de
    2020, dezembro de 2021 e novembro de 2025 (4,7 GB), usados nos testes de formato. Os pagamentos ficaram com fator
    de replicação 2, e o hdfs fsck deu saudável: 263 blocos, nenhum faltando ou corrompido, com as réplicas divididas
    entre os dois DataNodes (221 e 229). Como os dois DataNodes estão no mesmo disco, a segunda cópia mostra a
    distribuição dos blocos, mas não protegeria de uma falha física.""")
    doc.p("""A silver (spark/silver.py) reescreve em PySpark as regras de limpeza, mês a mês, em lotes de 3 meses, e
    grava Parquet zstd particionado por ano e mês. O plano de execução, conferido com explain(), tem uma única troca de
    dados para o dedup e para a janela que conta a chave repetida, porque os dois usam a mesma chave, e os municípios
    entram por broadcast join. Os 31 lotes levaram 152 minutos (de 230 a 390 segundos por lote), e a silver ficou com
    1.633.465.096 linhas e 11,1 GB. A validação compara 18 contagens de cada um dos 93 meses com as da Parte 1, e todas
    batem, até o valor total de R$ 753.365.157.358,00. Dois executores caíram por falta de memória na gravação: o
    repartition por ano e mês põe um mês inteiro, cerca de 20 milhões de linhas, numa tarefa de escrita, e duas dessas
    tarefas estouraram o heap de 1 GB do executor. O Spark refez as tarefas em outro executor e os totais não
    mudaram, mas gravar um arquivo por mês fica no limite com executores desse tamanho.""")
    doc.p("""O NIS identifica a família, e a camada de serviço fica em serviços de terceiros, então ele não sai do
    cluster: na gold ele vira o id_familia, um hash (xxhash64) do NIS com um sal guardado no .env, que fica fora do
    Git, como as senhas dos bancos.""")

    # ------------------------------------------------------------------------------------------------------------
    doc.h1("Data warehouse")
    doc.p("""A gold (spark/gold.py) é um esquema estrela com o processo de negócio pagamento mensal do benefício e o
    grão de uma parcela paga a uma família num mês (Tabela 3). A fato tem as chaves substitutas das dimensões de tempo
    (mês do pagamento e mês de referência), município, programa, situação e faixa de valor, o id_familia como dimensão
    degenerada, o valor e o valor real (medidas aditivas) e os meses de atraso (não aditiva). A dimensão de situação é
    uma dimensão de marcas (junk dimension), que junta as cinco marcas da limpeza em 32 combinações numa chave só. A dimensão
    de tempo traz o IPCA e o fator que leva um valor para reais de setembro de 2026, e a de município, o porte e a renda
    do Censo 2022. As 15 tabelas ficam registradas no banco dw do catálogo Hive, e o diagrama ([[fig:estrela]]) e o
    dicionário de dados são gerados a partir do catálogo (docs/modelo_dimensional.md e docs/dicionario_gold.md).""")
    doc.figura("fig23_modelo_estrela.png", "Modelo dimensional da gold (esquema estrela)", FONTE_AUTOR, 0.95,
               rotulo="estrela")
    doc.tabela("Tabelas da gold no banco dw do catálogo Hive", ["Tabela", "Linhas", "No HDFS", "Conteúdo"],
               [["fato_pagamento", "1.633.465.096", "17,6 GB", "uma parcela por família e mês, particionada por ano e mês"],
                ["dim_tempo, dim_municipio, dim_programa, dim_situacao, dim_faixa_valor", "105; 5.571; 3; 32; 9",
                 "0,2 MB", "mês com IPCA e piso, município com porte e renda, programa, marcas e faixas de valor"],
                ["agg_municipio_mes", "518.022", "27 MB", "famílias, valores e taxa por município e mês (grão da gold da Parte 1)"],
                ["agg_uf_mes, agg_brasil_mes", "2.511; 93", "1 MB", "o mesmo por UF e Brasil, com valores reais"],
                ["agg_dinamica_mes", "2.511", "0,04 MB", "famílias que entram, voltam, ficam e saem, por UF e mês"],
                ["agg_saidas_perfil", "32.166", "0,1 MB", "quem sai: tempo no programa e valor do último mês"],
                ["agg_uf_ano, agg_municipio_ano", "216; 44.562", "1,3 MB", "médias anuais, com pobreza (UF) e renda (município)"],
                ["populacao_municipio_ano", "44.562", "0,2 MB", "população por município e ano"],
                ["fato_pagamento_recorte", "550.294", "3,2 MB", "1 família em 3.000, para a camada de serviço"]],
               [2850, 1500, 900, 3650], direita={1, 2})
    doc.p("""Os agregados contam as famílias em duas etapas, primeiro um registro por família e depois a contagem,
    porque duas contagens distintas na mesma agregação fazem o Spark triplicar as linhas (Expand), o que derrubava
    executores no notebook. A dinâmica das famílias usa funções de janela (lag e lead) por id_familia, processadas em
    8 baldes do hash para caber na memória. A gold inteira levou 196 minutos: 10 para a fato, 145 para os agregados
    mensais, em 31 lotes, e 38 para a dinâmica. A conferência foi o agg_municipio_mes, que tem o grão da gold da Parte 1:
    as 518.022 linhas município × mês batem nos 8 campos, sem nenhuma diferença.""")
    doc.p("""As 10 consultas do data warehouse (warehouse/consultas.sql) respondem às perguntas das duas partes e usam o
    que o Spark SQL oferece além do GROUP BY: RANK em janela (C03, ranking das UFs em 2025 e em 2019),
    PERCENTILE_CONT (C04, cobertura mediana por porte e região), GROUPING SETS para os totais de região (C05 e C08),
    junção por intervalo com a dimensão de faixas e soma em janela (C07). Na gold inteira, as sete que leem agregados
    respondem em 0,5 a 10 segundos, quase tudo agendamento de jobs, e as que leem a fato levam 46 segundos (C07, dois
    meses), cerca de 4 minutos (C09, 16 meses agrupados por família) e cerca de 3 minutos (C10, a fato inteira).""")

    # ------------------------------------------------------------------------------------------------------------
    doc.h1("Camada de serviço e painel")
    doc.p("""Para servir a gold num painel publicado, copiei o data warehouse para dois bancos na nuvem, os dois em São
    Paulo e nos planos grátis: o Supabase (PostgreSQL 17, 500 MB) e o MongoDB Atlas (cluster M0, 512 MB). Os
    agregados e as dimensões vão inteiros, e da fato vai um recorte de 1 família em 3.000, sorteada pelo hash do
    id_familia (10.846 famílias e 550.294 parcelas, em todas as UFs e nos 93 meses), que segue as mesmas famílias no
    tempo. No Supabase, supabase/carga.py cria o esquema dw com as mesmas tabelas e tipos da gold, copia cada tabela
    com COPY e só depois cria as chaves estrangeiras, os índices e uma visão materializada. Criar as chaves
    estrangeiras foi também uma conferência: o PostgreSQL recusaria a chave se alguma parcela apontasse para mês,
    município ou programa inexistente. O banco ficou com 209 MB, e o painel usa um usuário só leitura, com SELECT no
    esquema dw, transações só leitura e 30 segundos de limite por consulta.""")
    doc.p("""No MongoDB, mongodb/carga.py carrega 12 coleções. O documento da fato leva a UF e a região do município,
    porque quase toda consulta agrupa por elas, e os valores em Decimal128, para os centavos não virarem
    arredondamento de ponto flutuante. Uma validação de esquema ($jsonSchema) recusa documentos sem os campos
    obrigatórios. O agg_municipio_mes ficou só no Supabase: o MongoDB guarda o nome de cada campo em cada documento (a
    fato ocupa 281 bytes por documento, contra cerca de 85 por linha no PostgreSQL), e essa tabela passaria da metade
    dos 512 MB sem que nenhuma consulta precise dela. As 10 consultas viraram pipelines de agregação
    (mongodb/pipelines.py): as junções viram $lookup feitos depois de agregar, os GROUPING SETS viram $facet, o RANK
    vira $setWindowFields e os percentis da C04 são calculados no pipeline, porque o $percentile do MongoDB é aproximado
    e não interpola como o PERCENTILE_CONT. O explain() confirma que a C09 usa o índice de ano e mês dentro do $lookup
    e que a C10, que agrega tudo, lê a coleção inteira.""")
    doc.p("""As 10 consultas dão o mesmo resultado nas três tecnologias: rodei o Spark com a fato trocada pelo recorte e
    comparei célula a célula com o Supabase e o MongoDB (warehouse/comparar_resultados.py), com tolerância de uma
    unidade na última casa, porque cada um arredonda o meio de um jeito. A Tabela 4 resume as diferenças entre as
    três.""")
    if desempenho is not None and hasattr(desempenho, "tabela_comparacao"):
        desempenho.tabela_comparacao(doc)
    doc.p("""O painel (app/streamlit_app.py), publicado no Streamlit Community Cloud em
    https://bolsa-familia-2019-2026.streamlit.app, lê o Supabase ou o MongoDB, à escolha na barra lateral, com os
    usuários só leitura, cujas credenciais ficam nos secrets do Streamlit. Os filtros de período, região, UF e programa
    entram na consulta (WHERE no SQL, $match no MongoDB), cada gráfico mostra a fonte e o tempo da consulta, e os
    resultados ficam 15 minutos em cache. As abas são a visão geral (famílias, valores e cobertura, [[fig:painel]]), as
    análises (mapa da cobertura por município, cobertura e pobreza, entradas e saídas, saídas de julho de 2025 e Auxílio
    Brasil contra os totais oficiais) e o desempenho, que lê os resultados dos experimentos. Na apresentação, a reserva
    é o mesmo painel rodando no PC e publicado pelo ngrok.""")
    doc.figura("painel_visao_geral.jpg", "Painel no Streamlit Community Cloud, aba de visão geral", FONTE_AUTOR, 0.9,
               rotulo="painel")

    # ------------------------------------------------------------------------------------------------------------
    doc.h1("Resultados")
    doc.h2("Cobertura e valores: as perguntas da Parte 1")
    doc.p("""A cobertura passou de 6.559 famílias por 100 mil habitantes em 2019 para 9.641 em 2024 e caiu para 8.783
    em 2026, até setembro ([[fig:familias]]). O salto veio com o Auxílio Brasil, que trouxe 3,27 milhões de famílias em janeiro
    de 2022 e 2,32 milhões em agosto de 2022. O Nordeste tem a maior cobertura (15.758 em 2025), seguido do Norte
    (13.307), e o Sul a menor (4.279). Em 2025 o Maranhão atendeu 16.833 famílias por 100 mil habitantes, 6,7 vezes
    Santa Catarina (2.526). De 2019 a 2025 a cobertura cresceu em todas as regiões, mais no Sul (55%), no Sudeste
    (53%) e no Centro-Oeste (52%) do que no Nordeste (29%), e 88% dos municípios aumentaram a cobertura ([[fig:mapa]]).
    Os municípios pequenos têm cobertura maior na maior parte das regiões: no Nordeste a mediana dos municípios de até
    10 mil habitantes é 20.726, contra 10.141 nos de mais de 500 mil, e no Sul a diferença é pequena (4.380 contra
    4.337 nos de 100 a 500 mil).""")
    doc.p("""Em valores nominais, o valor médio por família no mês foi de R$ 188 no Bolsa Família, R$ 314 no Auxílio
    Brasil e R$ 665 no Novo Bolsa Família. Corrigidos pelo IPCA para reais de setembro de 2026, ficam R$ 267, R$ 378 e
    R$ 721: descontada a inflação, o Novo Bolsa Família paga 2,7 vezes o que o Bolsa Família pagava, e não 3,5 vezes,
    como os valores nominais sugerem. Dentro do Bolsa Família o valor real caiu de cerca de R$ 280 para R$ 240 entre
    2019 e 2021, porque o benefício não teve reajuste no período.""")
    doc.figura("fig10_familias_e_valor_real.png", "Famílias atendidas e valor médio real por família, por mês",
               FONTE_DADOS, 0.92, rotulo="familias")
    doc.figura("fig15_mapa_variacao_cobertura_2019_2025.png", "Variação da cobertura por município, 2025 contra 2019",
               FONTE_DADOS, 0.62, rotulo="mapa")

    doc.h2("Entradas e saídas de famílias")
    doc.p("""Seguindo cada id_familia mês a mês, de fevereiro de 2019 a setembro de 2026 entraram 29,0 milhões de
    famílias (novas ou de volta) e saíram 24,1 milhões ([[fig:entradas]]). Os picos de entrada foram janeiro de 2022 (3,27
    milhões, quando a fila do Auxílio Brasil foi zerada) e agosto de 2022 (2,32 milhões), e os de saída foram março de
    2023 (1,33 milhão), na passagem para o Novo Bolsa Família, e julho de 2025 (1,27 milhão). Em 2020 e 2021 quase não
    há entradas nem saídas: o programa ficou praticamente parado durante a pandemia, enquanto o auxílio emergencial
    era pago à parte.""")
    doc.figura("fig11_entradas_e_saidas.png", "Famílias que entraram e saíram do programa em cada mês", FONTE_DADOS,
               rotulo="entradas")
    doc.p("""A saída de julho de 2025 tem explicação nas regras: o MDS informou que cerca de 1 milhão de famílias saiu
    nesse mês por aumento de renda, 536 mil por terem completado os 24 meses da Regra de Proteção e 385 mil por renda
    acima de R$ 759 por pessoa (nota do MDS na Agência Gov, de 18/07/2025). No mesmo mês começou a valer a nova regra
    (Portaria MDS nº 1.084, de maio de 2025), em que quem entra fica no máximo 12 meses (Informe Bolsa Família nº 80).
    Os dados mostram o mesmo pelo valor: das
    famílias que recebiam de R$ 200 a R$ 399 em junho, faixa de quem recebia metade do benefício pela regra de
    proteção, 27,4% saíram (551 mil), contra 3,4% na faixa de R$ 600 a R$ 799, e essa faixa sozinha respondeu por 43%
    das saídas do mês ([[fig:saidas]]).""")
    doc.figura("fig12_saidas_jul2025_por_faixa.png", "Famílias que saíram em julho de 2025, pelo valor recebido em "
               "junho", FONTE_DADOS, 0.8, rotulo="saidas")

    doc.h2("Cobertura e pobreza: Sul e Nordeste")
    doc.p("""A cobertura acompanha a pobreza. Entre os 5.570 municípios, a correlação de Spearman entre a cobertura de
    2025 e a fração de moradores com renda per capita de até 1/4 de salário mínimo no Censo 2022 é de 0,86, e com a
    renda per capita média, de −0,90. Por região, o Nordeste atende 3,4 vezes mais famílias por habitante que o Sul
    (16.309 contra 4.739 por 100 mil em 2024), só que tem também uma parte 3,4 vezes maior da população abaixo da linha
    de pobreza nacional da PNAD (44,7% contra 13,0%). Considerando a pobreza, as regiões quase se igualam: 36,5
    famílias atendidas para cada 100 pessoas em situação de pobreza no Nordeste, 36,4 no Sul, 37,1 no Sudeste e 36,8 no
    Centro-Oeste ([[fig:pobreza]], a medida mistura famílias e pessoas de propósito, para comparar o alcance entre
    regiões). O Norte é a exceção, com 33,8, e Roraima, Acre e Amapá ficam abaixo das UFs do Nordeste com a mesma
    pobreza. A diferença entre Sul e Nordeste está em quantas pessoas estão na pobreza em cada região, e não em quanto
    o programa alcança essas pessoas.""")
    doc.figura("fig13_cobertura_pobreza_uf.png", "Cobertura e pobreza por UF em 2024", FONTE_DADOS, 0.8, rotulo="pobreza")

    doc.h2("Auxílio Brasil: a base do Portal e os totais oficiais")
    doc.p("""A Parte 1 viu que o valor por família do Auxílio Brasil na base fica muito abaixo do piso legal. Para medir
    quanto falta, montei uma tabela com os totais mensais divulgados pelo governo, com a fonte e o trecho de cada
    número (docs/totais_oficiais_auxilio_brasil.csv). Encontrei total e famílias para 7 dos 16 meses, porque as notas
    do MDS em PDF pedem login e, para os outros meses, só havia o valor médio. Em novembro de 2021, primeiro mês do
    programa e antes do benefício extraordinário, a base tem R$ 3,26 bilhões contra R$ 3,25 bilhões divulgados: bate.
    De dezembro de 2021 a junho de 2022 o valor por família na base fica em torno de R$ 215, contra o piso de R$ 400,
    e em janeiro e fevereiro de 2022 falta 48% do total divulgado (R$ 3,7 bilhões na base contra R$ 7,1 e 7,2 bilhões).
    Para conferir que não é erro da coleta, calculei quanto falta para levar cada família da base até o piso. Em
    dezembro de 2021 são R$ 2,61 bilhões, perto dos R$ 2,67 bilhões que o governo estimou para o extraordinário desse
    mês (exposição de motivos da MP nº 1.076/2021), e em janeiro de 2022 a base mais esse complemento dá R$ 7,08
    bilhões, contra R$ 7,1 bilhões divulgados. Em julho de 2022 o valor por família sobe para R$ 409: nesse mês o
    extraordinário aparece na base. De agosto de
    2022 a janeiro de 2023, com o piso de R$ 600, faltam de 34% a 38% ([[fig:auxilio]]).""")
    doc.figura("fig14_auxilio_brasil_base_x_oficial.png", "Auxílio Brasil: valor por família, piso legal e totais "
               "divulgados", FONTE_DADOS + " Totais oficiais em docs/totais_oficiais_auxilio_brasil.csv.", 0.9,
               rotulo="auxilio")
    doc.p("""A base de pagamentos do Portal não traz o benefício extraordinário na maior parte dos meses do Auxílio
    Brasil, então os valores dessa fase estão subestimados e não se comparam diretamente com os das outras fases. As
    famílias não têm esse problema: em fevereiro de 2022 a base tem 17,3 milhões de famílias com parcela do mês,
    contra 18 milhões divulgados.""")

    # ------------------------------------------------------------------------------------------------------------
    if desempenho is not None:
        desempenho.escrever(doc)
        if hasattr(desempenho, "conclusao"):
            desempenho.conclusao(doc)

    # ------------------------------------------------------------------------------------------------------------
    doc.h1("Limitações e trabalhos futuros")
    doc.p("""A base não tem idade, sexo nem o tamanho da família, então a análise fica no nível de município, mês e
    valor. Os valores do Auxílio Brasil estão subestimados, e a tabela de totais oficiais cobre 7 dos 16 meses, com
    números arredondados (quase sempre "mais de"). A população de 2022 e 2023 é interpolada, e a pobreza vem da PNAD
    (por UF, até 2024) e do Censo 2022 (por município), porque os dados do CadÚnico ficaram indisponíveis. Os
    experimentos rodaram num PC só, com os dois DataNodes no mesmo disco, então medem o Spark num cluster pequeno e não
    a escala de um cluster de verdade. E a camada de serviço guarda um recorte de 1 família em 3.000 da fato, então as
    consultas sobre a fato nos bancos respondem sobre esse recorte.""")
    doc.p("""Com mais tempo, eu levaria para a camada de serviço uma fração maior da fato, já que o recorte ocupa pouco
    dos dois bancos, e daria mais memória por executor, para gravar um arquivo por mês sem perder tarefas. Também
    rodaria os experimentos num cluster com máquinas separadas, para medir o Spark com discos e rede de verdade, e
    acrescentaria os dados do CadÚnico quando a API voltar, para separar a cobertura pelo perfil das famílias.""")

    # ------------------------------------------------------------------------------------------------------------
    doc.h1("Referências e fontes de dados")
    for ref in REFERENCIAS:
        doc.referencia(ref)
