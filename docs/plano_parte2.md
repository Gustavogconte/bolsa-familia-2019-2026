# Plano da Parte 2 (entrega final em 06/12/2026)

Roteiro e decisões da Parte 2 (Spark e Hadoop, data warehouse em camadas, Supabase, MongoDB Atlas, painel em
Streamlit e testes de desempenho) sobre a mesma base da Parte 1: os pagamentos do Bolsa Família, do Auxílio Brasil e
do Novo Bolsa Família de jan/2019 a set/2026. Este arquivo é a referência para continuar o trabalho em qualquer máquina.

## Ponto de partida

| Exigência da Parte 2 | O que a Parte 1 já tem | O que falta |
|---|---|---|
| Base com 50 milhões de linhas ou mais | 1.647.824.350 linhas na bronze (Parquet, 15,9 GB) | nada |
| Bronze no HDFS, organizada por ano | bronze local em Parquet-texto (ano/UF); os ZIP e CSV foram apagados na coleta | cluster, ingestão no HDFS e CSV originais de três meses para os testes de formato |
| Silver em PySpark com as regras do log | limpeza em DuckDB (`src/limpeza.py`) e log com 16 decisões | reescrever em PySpark e conferir os totais com a Parte 1 |
| Gold como data warehouse | agregados município × mês e Brasil × mês, com população e taxa | esquema estrela, chaves substitutas, agregados, catálogo, 10 consultas, diagrama e dicionário |
| Supabase e MongoDB Atlas | nada | esquemas, cargas, consultas, pipelines e usuários só leitura |
| Testes de desempenho | CSV × Parquet em pandas e DuckDB, um mês por base | experimentos E1–E12, scripts e `benchmarks/resultados.csv` |
| Visualizações | 9 figuras da Parte 1 | 6 analíticas novas e 4 de desempenho |
| Painel Streamlit | nada | app em `app/`, publicado |
| Entrega | notebooks 01–03 e relatório de 10 páginas | notebooks 01–06 da Parte 2, Parte 1 revisada, relatório integrado (até 20 páginas) e slides de 15 minutos |

## Decisões

| Tema | Decisão | Motivo |
|---|---|---|
| Ambiente | Hadoop (HDFS + YARN) e Spark em Docker Compose, com o Jupyter como driver do Spark | custo zero e reprodutível; o `docker-compose.yml` é entregável |
| Máquinas | código escrito e testado no notebook (i7-1255U, 16 GB) com 1 a 3 meses; base completa e benchmarks no PC (Ryzen 5 5600, 6 núcleos e 12 threads, 16 GB, mais de 100 GB livres) | o protocolo pede o mesmo hardware em todos os testes, e o PC aguenta carga longa sem perder desempenho |
| Volume | base completa (1,65 bilhão de linhas) | mantém as 5 perguntas da Parte 1 e dá escala para a pergunta central |
| Formato da bronze | o Parquet-texto da Parte 1 (todas as colunas como texto, valores sem alteração) mais os CSV originais de três meses, um por base (202003, 202112 e 202511, os mesmos do benchmark da Parte 1) | os CSV do recorte somam 183 GB e não cabem; o Parquet-texto guarda cada valor como veio, como o "DBC convertido" da descrição, e os CSV permitem medir schema explícito × inferência e CSV × Parquet |
| Replicação no HDFS | fator 1 por padrão e 2 na bronze, para mostrar a replicação e a distribuição dos blocos no `hdfs fsck` | os dois DataNodes ficam no mesmo disco, então a segunda cópia não protege de falha de disco e dobra o espaço |
| Processamento da silver | mês a mês, como na Parte 1 | o mês é a unidade das regras (duplicados, nov/2021) e o shuffle de um mês cabe na memória e no disco |
| Privacidade | o NIS vira `id_familia`, um hash com sal guardado no `.env`; o NIS não vai para a nuvem | LGPD: a camada de serviço fica em serviços de terceiros |
| Recorte da camada de serviço | dimensões e agregados completos; da fato, uma amostra de famílias sorteadas pelo hash (cerca de 1 em 3.000 a 4.000, todas as UFs e os 93 meses, ajustada para caber) | cabe nos ~400 MB de cada banco, mantém o país e o período inteiros e segue as mesmas famílias no tempo |
| Painel | publicado no Streamlit Community Cloud (link da entrega), com ngrok de reserva na apresentação | a descrição pede ngrok na Etapa 5 e o Community Cloud nos entregáveis |
| Região dos bancos | São Paulo nos dois (Supabase e Atlas) | mesma distância de rede na comparação |
| Experimentos | E1–E12 desenhados abaixo | a descrição cita E1 e E9–E12 sem listar todos |
| Versionamento | trabalho na branch `parte2` e merge na `main` na entrega | a `main` continua igual à entrega da Parte 1 até lá |

## Arquitetura

Fonte (Portal da Transparência, IBGE, MDS) → `hdfs/ingestao_bronze.py` → `/datalake/bronze/` → `spark/silver.py` →
`/datalake/silver/` → `spark/gold.py` → `/datalake/gold/` (catálogo Hive) → `supabase/carga.py` e `mongodb/carga.py`
→ `app/streamlit_app.py`.

| Camada | Caminho no HDFS | Conteúdo |
|---|---|---|
| Bronze | `/datalake/bronze/bolsa_familia/ano=AAAA/` | Parquet-texto das três bases, com `_arquivo_origem`, `_periodo_arquivo` e `_data_ingestao` |
| Bronze (CSV) | `/datalake/bronze/bolsa_familia_csv/ano=AAAA/` | CSV originais de três meses |
| Bronze (referências) | `/datalake/bronze/referencias/` | IBGE (população, localidades, malhas), SIAFI ↔ IBGE, IPCA, indicadores de pobreza e totais do MDS |
| Silver | `/datalake/silver/pagamentos/ano=AAAA/mes=MM/` | um registro por pagamento, tipado e marcado, como na Parte 1 |
| Gold | `/datalake/gold/<tabela>/` | dimensões, fato e agregados, registrados no catálogo |

Serviços do Docker Compose: `namenode` e `resourcemanager` (mestre), `worker1` e `worker2` (DataNode e NodeManager),
`historyserver` (Spark History Server), `metastore-db` (PostgreSQL do catálogo Hive) e `jupyter` (driver do Spark e
notebooks). A memória de cada serviço vem do `.env`, para o mesmo compose servir no notebook e no PC.

## Modelo dimensional (rascunho)

Processo de negócio: pagamento mensal do benefício. Grão da fato: uma parcela paga a uma família num mês.

| Tabela | Chave | Conteúdo |
|---|---|---|
| `fato_pagamento` | — | `sk_tempo_pagamento`, `sk_tempo_referencia`, `sk_municipio`, `sk_programa`, `sk_situacao`, `id_familia` (dimensão degenerada), `valor` (aditiva), `valor_real` (aditiva, em R$ de set/2026) e `meses_atraso` (não aditiva) |
| `dim_tempo` | `sk_tempo` | mês, ano, trimestre, semestre, fase vigente, número-índice do IPCA e fator de correção |
| `dim_municipio` | `sk_municipio` | código IBGE e SIAFI, município, UF, região, porte, capital e indicadores de renda e pobreza |
| `dim_programa` | `sk_programa` | Bolsa Família, Auxílio Brasil e Novo Bolsa Família: início, fim, lei e piso |
| `dim_situacao` | `sk_situacao` | dimensão de marcas: retroativo, chave repetida, valor extremo, CPF ausente e NIS ausente |

Medidas não aditivas: famílias (contagem distinta de `id_familia`), valor por família e famílias por 100 mil
habitantes. Agregados: `agg_municipio_mes` (o mesmo da gold da Parte 1, que serve de conferência), `agg_uf_mes`,
`agg_brasil_mes` (com valores reais) e `agg_dinamica_mes` (famílias que entram, saem, voltam e ficam, por UF e mês).

## Análises novas

1. **Valores reais.** Corrigir pelo IPCA (SIDRA 1737) para comparar as fases em reais de set/2026. De dez/2018 a
   set/2026 o índice subiu 50,9%, então os valores de 2019 sobem cerca de metade.
2. **Entradas e saídas.** Seguir cada `id_familia` mês a mês (funções de janela `lag` e `lead`) para medir quem entra,
   sai e volta em cada transição e descrever a saída de jul/2025. O MDS explica essa saída (nota na Agência Gov de
   18/07/2025): cerca de 1 milhão de famílias saiu por aumento de renda, 536 mil por terem completado os 24 meses da
   Regra de Proteção e 385 mil por renda acima de R$ 759 per capita. No mesmo mês começou a valer a nova regra
   (Portaria MDS nº 1.084, de maio de 2025, explicada no Informe Bolsa Família 80), com prazo de 12 meses para quem entra.
3. **Cobertura × pobreza, e a diferença entre Sul e Nordeste.** Fontes: Censo 2022 por município (SIDRA 10295, renda
   per capita média e mediana; 10296, moradores por classe de renda per capita) e pobreza por UF de 2012 a 2024 (SIDRA
   5877, linha nacional; 5817, linha internacional), coletadas por `src/referencias_parte2.py`. O CadÚnico do MDS ficou
   de fora porque a API do MDS está fora do ar desde 21/10/2026. Teste preliminar (gold da Parte 1, 2022): a cobertura
   municipal tem correlação de Spearman de 0,84 com a fração de moradores com renda per capita até 1/4 de salário
   mínimo ou sem renda, e de −0,88 com a renda per capita média. O Nordeste tem 3,8 vezes a cobertura do Sul (15.196
   contra 4.018 famílias por 100 mil habitantes) e 4,1 vezes a fração de pobres (22,4% contra 5,4%): por pobre, a
   cobertura é parecida (68 famílias para cada 100 moradores pobres no Nordeste e 74 no Sul). O Norte é a exceção, com a
   maior fração de pobres (23,2%) e a menor cobertura relativa (50 por 100).
4. **Auxílio Brasil × totais oficiais.** Sem a API do MDS, a comparação usa o piso legal de cada mês (R$ 400 de dez/2021
   a jul/2022 e R$ 600 depois) e os totais mensais divulgados pelo governo (por exemplo, fev/2022: R$ 7,2 bilhões para
   18 milhões de famílias, benefício médio de R$ 409; ago/2022: R$ 12,1 bilhões para 20,2 milhões), numa tabela pequena
   com a fonte de cada número, para medir quanto do benefício extraordinário não está na base do Portal.

## As 10 consultas (rascunho)

| # | Pergunta | Tabelas |
|---|---|---|
| C01 | Famílias por 100 mil habitantes por ano e fase | agregados |
| C02 | Valor médio por família no mês, nominal e real, por fase | agregados e IPCA |
| C03 | Ranking das UFs por cobertura em 2025 e posição em 2019 | agregados (janela `RANK`) |
| C04 | Cobertura mediana por porte do município e região em 2025 | agregados e `dim_municipio` |
| C05 | Variação da cobertura por região em 2019, 2022 e 2025 | agregados |
| C06 | Entradas, saídas e retornos de famílias por mês | `agg_dinamica_mes` |
| C07 | Perfil das famílias que saíram em jul/2025 | fato e dimensões |
| C08 | Cobertura × pobreza por UF (Sul × Nordeste) | agregados e indicadores |
| C09 | Auxílio Brasil: total na base × total do MDS por mês | agregados e MDS |
| C10 | Peso dos pagamentos retroativos e dos valores extremos por fase e UF | fato e `dim_situacao` |

As consultas ficam em `warehouse/consultas.sql` (Spark SQL), `supabase/consultas.sql` e `mongodb/pipelines.py` (pelo
menos 6 como pipelines), e os resultados têm de bater entre os três no mesmo recorte.

## Experimentos

| Exp. | Pergunta | Tecnologias e variações |
|---|---|---|
| E1 | Como o tempo cresce com o tamanho dos dados em cada tecnologia? | pandas, DuckDB, PySpark local e PySpark no YARN; 1%, 5%, 10%, 25%, 50% e 100% da silver |
| E2 | Quanto se ganha com mais executores? | PySpark no YARN com 1, 2, 3 e 4 executores de 2 núcleos (o máximo do PC); speedup e eficiência |
| E3 | Quanto ocupa e quanto custa ler cada formato? | CSV, CSV gzip, Parquet snappy, Parquet zstd e ORC |
| E4 | Quanto custa inferir o schema? | `StructType` explícito × inferência, no CSV e no Parquet |
| E5 | O broadcast join compensa? | broadcast × sort-merge no join da silver com municípios e população |
| E6 | Quanto o particionamento poupa? | silver por ano/mês × sem partição, com filtro de mês e de UF |
| E7 | A gold responde mais rápido que a silver? | as 10 consultas na silver e na gold |
| E8 | O cache ajuda em consultas repetidas? | sem cache × `cache()`, execução fria e quente |
| E9 | Quanto demora a carga na nuvem? | Supabase (COPY e JDBC) e MongoDB (`insert_many` em lotes) |
| E10 | Qual banco responde mais rápido às mesmas consultas? | Spark SQL × Supabase × MongoDB no recorte, com latência de rede e tempo do servidor à parte |
| E11 | Quanto os índices ajudam? | Supabase e MongoDB com e sem os índices |
| E12 | Agregado pronto ou cálculo na hora? | visão materializada e coleção de agregados × consulta na fato |

Protocolo: 5 execuções por configuração (a primeira é a fria, analisada à parte), com mediana e desvio-padrão; tempo,
memória máxima, CPU, tamanho em disco e, no Spark, tarefas e shuffle (pela API do Spark UI); limite de 30 minutos;
falhas registradas como resultado; tudo em `benchmarks/resultados.csv`, uma linha por execução.

## Painel Streamlit

`app/streamlit_app.py`, com seletor de fonte (Supabase ou MongoDB Atlas) na barra lateral; filtros de período, UF ou
região e programa aplicados na consulta; abas Visão geral (`st.metric`), Análises (com o mapa) e Desempenho (a partir
de `benchmarks/resultados.csv`); tempo de cada consulta e fonte na tela; `st.cache_data` com `ttl` e
`st.cache_resource` nas conexões; credenciais em `st.secrets`.

## Cronograma

| Dia | Trabalho | Fica pronto |
|---|---|---|
| dom 29/11 | plano, imagem Docker e docker-compose, cluster testado no notebook; contas nos serviços | cluster no ar |
| seg 30/11 | ingestão da bronze no HDFS; silver em PySpark testada com 1 a 3 meses; PC preparado e dados copiados | silver completa rodando no PC à noite |
| ter 01/12 | validação da silver; gold; fontes novas; 10 consultas; diagrama | gold completa rodando à noite |
| qua 02/12 | Supabase e MongoDB: esquemas, cargas, índices, visões, consultas, validação, tamanhos e usuários | camada de serviço |
| qui 03/12 | benchmarks E1–E12 | rodando à noite |
| sex 04/12 | visualizações e painel publicado | link do painel |
| sáb 05/12 | notebooks executados de ponta a ponta, relatório e slides | versão completa |
| dom 06/12 | revisão, README, merge na `main` e entrega | entrega |

## Checklist da entrega

- [x] `docker-compose.yml` e configuração do cluster documentada (nós, memória, núcleos, versões)
- [x] bronze no HDFS e `hdfs fsck` registrado
- [x] silver em Parquet particionado, validada contra a Parte 1, com `explain()` e Spark UI analisados
- [x] gold: diagrama, dicionário, catálogo, 3 ou mais agregados e 10 consultas
- [x] `supabase/schema.sql`, `supabase/consultas.sql`, EXPLAIN ANALYZE em 3 consultas, usuário só leitura, tamanhos
- [x] `mongodb/pipelines.py` com 6 ou mais pipelines, índices verificados com `explain()`, `db.stats()`
- [x] tabela comparando Spark SQL, Supabase e MongoDB
- [x] `benchmarks/resultados.csv` e gráficos
- [x] 6 ou mais visualizações analíticas (com mapa e uma interativa) e 4 ou mais de desempenho
- [x] painel publicado e `app/requirements.txt`
- [x] notebooks 01–06 executados e Parte 1 revisada
- [x] `.env.example` e README com o passo a passo
- [x] relatório integrado (até 20 páginas) e slides de 15 minutos

## Andamento

**29/11, no notebook.** O cluster sobe e foi testado de ponta a ponta (`spark/teste_cluster.py`): Spark 4.0.5 no YARN,
driver em Java 17, tarefas nos dois workers com o mesmo Python, leitura e gravação no HDFS e catálogo Hive no
PostgreSQL. O esquema do metastore vem do script oficial do Hive 2.3 (`docker/metastore`), porque a criação automática
do DataNucleus trava no PostgreSQL (duas conexões da mesma aplicação esperando uma pela outra).

A ingestão (`hdfs/ingestao_bronze.py`) foi testada com nov/2021 (as duas bases) e jul/2025: os 27 arquivos de cada mês
(um por UF, ~6 MB) viraram um arquivo de 140 a 170 MB, com a contagem de linhas conferida contra a origem, e as
referências do IBGE foram para o HDFS (246 MB).

A silver em PySpark (`spark/silver.py`) foi rodada nesses dois meses e conferida com a Parte 1 em 18 campos (linhas,
marcas, famílias e valor total): todos batem. O plano de execução (`reports/plano_silver.txt`) tem uma única troca de
dados para o dedup e a janela juntos, broadcast join com os municípios e sort-merge só no anti-join de nov/2021. Cada
mês levou ~4 minutos no notebook, com 2 executores de 768 MB.

**Erro da Parte 1 achado pela validação.** No DuckDB, o `UNION ALL` junta as colunas pela posição, e a view do Bolsa
Família de nov/2021 (a dos rótulos trocados) tinha as colunas de mês em outra ordem. Com isso, a troca dos rótulos foi
desfeita nas colunas de data dessas linhas: as 1.812 parcelas retroativas ficaram com o mês do pagamento entre mai e
out/2021 e a referência em nov/2021, e 2.627 linhas foram marcadas como chave repetida por engano. Linhas, famílias,
valores, retroativos e a gold não mudavam, porque usam o mês do arquivo e `meses_atraso`, que estavam certos. A
correção (`UNION ALL BY NAME` em `src/limpeza.py`) foi aplicada e o mês reprocessado: chave repetida passou de
1.208.763 para 1.206.136 no log. Entra no relatório como parte da Parte 1 revisada.

**29/11, gold no notebook.** As fontes novas do IBGE (`src/referencias_parte2.py`) e a gold (`spark/gold.py`) foram
testadas nos mesmos dois meses: dimensões com chaves substitutas, fato no grão da parcela, agregados de município, UF
e Brasil por mês, dinâmica das famílias (janela por família, em baldes), agregados anuais com pobreza, recorte de 1
família em 3.000 e as 15 tabelas registradas no banco `dw` do catálogo. Os agregados por município e mês batem com a
gold da Parte 1 em todos os campos (11.140 linhas, zero diferenças). Cada mês de agregados levou ~3 minutos no notebook.
Na dinâmica, jan/2019 aparece com todas as famílias como novas (não há histórico antes do recorte): a análise de
entradas começa em fev/2019.

**29 e 30/11, rodada completa no PC.** O PC precisou da virtualização (SVM) ligada na BIOS e do `wsl --update`; o
Docker Desktop 4.91 ficou com 12 CPUs e 12,7 GiB (`.wslconfig` com 13 GB). A imagem veio do HD com `docker load`, o
cluster subiu sem `--build` e o `teste_cluster.py` passou nos dois workers. A rodada inteira (bronze, silver e gold)
levou 6 h 10 min, das 23:10 às 05:20, e os logs de cada passo ficaram em `data/metadados/logs/rodada_completa/` (fora
do Git).

Bronze: os 94 pares base × mês (93 meses, com nov/2021 nas duas bases) entraram em 14 min, 4 em paralelo, com
1.647.824.350 linhas conferidas mês a mês contra a origem e 14,9 GB em Parquet zstd. As referências (246 MB) e os CSV
originais de 202003, 202112 e 202511 (1,37, 1,49 e 1,88 GB, baixados do Portal) entraram em 2 min, e o fator 2 na
bronze levou 163 s. O `hdfs fsck` deu saudável: 263 blocos, 21,4 GB em 227 arquivos, replicação média de 1,71 (só os
pagamentos têm fator 2) e 221 e 229 réplicas nos dois DataNodes. O resumo do fsck saía com tamanho e arquivos zerados,
porque o Hadoop 3 repete esses campos na seção de erasure coding (vazia); o parser de `hdfs/ingestao_bronze.py` agora
fica com a primeira ocorrência.

Silver: 31 lotes de 3 meses em 152 min, com 4 executores de 2 núcleos e 1 GB (de ~230 s por lote em 2021 a ~390 s em
2024), e 11,1 GB no HDFS. A validação bate com a Parte 1 nos 18 campos e nos 93 meses: 1.633.465.096 linhas e
R$ 753.365.157.358,00 nas duas. Dois executores morreram por `OutOfMemoryError` (heap de 1 GB), às 23:55 e à 01:26,
nos dois casos na gravação: o `repartition("ano", "mes")` põe um mês inteiro (~20 milhões de linhas) numa tarefa de
escrita, e duas dessas tarefas no mesmo executor estouram o heap. O Spark refez as tarefas (o lote de jan a mar/2025
levou 496 s em vez de ~350 s) e os totais não mudaram. Entra no relatório e merece um teste no E2 (mais memória por
executor ou mais de um arquivo por mês).

Gold: 196 min. A fato foi gravada em 591 s (17,6 GB), os agregados em 31 lotes de 220 a 330 s e a dinâmica em 8 baldes
de ~290 s, com as 15 tabelas registradas no banco `dw`. O `agg_municipio_mes` bate com a gold da Parte 1 nas 518.022
linhas município × mês e nos 8 campos, sem nenhuma diferença. O recorte de 1 família em 3.000 ficou com 10.846 famílias
e 550.294 parcelas, só 3,4 MB em Parquet: há folga para uma fração menor (mais famílias) na camada de serviço.

**30/11, consultas, dicionário e diagrama.** As 10 consultas estão em `warehouse/consultas.sql` e rodam com
`warehouse/executar_consultas.py` (resultados em `warehouse/resultados/` e `reports/consultas_gold.md`). Sete respondem
em até 9 s pelos agregados; as que leem a fato levam 46 s (C07, dois meses), 239 s (C09, 16 meses agrupados por
família) e 178 s (C10, a fato inteira). `warehouse/dicionario_gold.py` gera `docs/dicionario_gold.md` (e `.csv`) e o
diagrama em Mermaid de `docs/modelo_dimensional.md` a partir do catálogo, com nomes e tipos das tabelas gravadas.

Primeiros resultados. Saíram 1.272.761 famílias em jul/2025; 43% delas recebiam de R$ 200 a 399 em junho, e 27% dessa
faixa saiu, contra 3,4% da faixa de R$ 600 a 799, o que combina com a Regra de Proteção (metade do benefício). De
dez/2021 a jun/2022 o valor por família na base do Portal fica em ~R$ 215, contra o piso de R$ 400, e em fev/2022 a base
tem R$ 3,76 bilhões contra os R$ 7,2 bilhões divulgados: 48% do valor fora da base, com 17,3 milhões de famílias contra
18 milhões. Em 2024, Sul e Nordeste têm a mesma cobertura por pobre (36,4 e 36,5 famílias para cada 100 pessoas abaixo
da linha nacional da PNAD), e o Norte fica abaixo (33,8).

Pendência que fica: o disco virtual do Docker cresceu ~180 GB durante a rodada (o C: foi de 395 a 216 GB livres,
contra ~65 GB de dados no HDFS) por causa dos arquivos temporários do shuffle e não devolve o espaço sozinho.

**30/11, camada de serviço.** Supabase (PostgreSQL 17, projeto big-data-auxilio, Session pooler de São Paulo):
`supabase/carga.py` cria o esquema `dw` (`supabase/schema.sql`), copia as 13 tabelas da gold com `COPY ... FROM STDIN`
(o `agg_municipio_mes`, 518 mil linhas e 83 MB em CSV, em 4,8 s; o recorte da fato, 550 mil linhas, em 1,2 s) e só
depois cria as chaves estrangeiras, os índices e a visão materializada (`supabase/indices.sql`). As chaves
estrangeiras validaram na criação: nenhuma parcela aponta para mês, município, programa, situação ou faixa
inexistente. O usuário `painel` só lê o esquema `dw` (transações só leitura e 30 s por consulta); o banco ficou com
209 MB dos 500 MB do plano grátis. MongoDB Atlas (M0, São Paulo, MongoDB 8.0): `mongodb/carga.py` carrega 12 coleções,
com a UF e a região dentro do documento da fato (quase toda consulta agrupa por elas), valores em `Decimal128` e
validação de esquema (`$jsonSchema`) na fato. O `agg_municipio_mes` ficou só no Supabase: no MongoDB ocuparia mais da
metade dos 512 MB e nenhuma consulta precisa dele. A fato levou 337 s no `insert_many` (o M0 limita a vazão), contra
1,2 s do COPY no Supabase; o banco ficou com 167 MB de dados e 31 MB de índices.

As 10 consultas existem nas três tecnologias (`warehouse/consultas.sql`, `supabase/consultas.sql` e os pipelines de
`mongodb/pipelines.py`) e dão o mesmo resultado no recorte (`warehouse/comparar_resultados.py`, relatório em
`reports/comparacao_resultados.md`): Spark com `--recorte`, Supabase e MongoDB batem célula a célula nas 10. Nos
bancos, cada consulta leva de 0,03 a 1,5 s pelo cliente. Os planos: `reports/explain_supabase.md` (C04, C07, C09 e
C10) e `reports/explain_mongodb.md` (a C09 usa o índice `ix_fato_ano_mes` dentro do `$lookup`, a C07 usa o
`ix_fato_familia`, a C10 lê a coleção inteira, como esperado).

Totais oficiais do Auxílio Brasil: `docs/totais_oficiais_auxilio_brasil.csv` tem 7 dos 16 meses com total e famílias
divulgados, cada um com a fonte e o trecho (as notas do MDS em PDF pedem login no gov.br, e para os outros meses só
havia o valor médio ou nenhuma fonte legível). A C09 ficou mais clara: em nov/2021 a base do Portal tem R$ 3,26 bi
contra R$ 3,25 bi divulgados (bate); de dez/2021 a jun/2022 falta ~48% (o Benefício Extraordinário que completava os
R$ 400 não está na base, e 89% a 90% das famílias aparecem abaixo do piso); em jul/2022 o extraordinário aparece (R$ 409
por família); e de ago/2022 a jan/2023 faltam 34% a 38% (os R$ 200 a mais do piso de R$ 600, com 99% das famílias
abaixo do piso na base).

**30/11, painel, figuras e experimentos da camada de serviço.** O painel (`app/streamlit_app.py`) está publicado em
<https://bolsa-familia-2019-2026.streamlit.app> (Streamlit Community Cloud, branch `parte2`, Python 3.12, credenciais
dos usuários só leitura nos secrets do app) e foi conferido nas duas fontes. `src/figuras_parte2.py` gera as figuras
analíticas (10 a 15), a da arquitetura (22) e as de desempenho (16 a 21, a partir de `benchmarks/resultados.csv`).
E10: a ida e volta até São Paulo leva ~28 ms; as consultas leves respondem nesse tempo no Supabase e no MongoDB, as
que leem o recorte da fato em 0,06 a 0,4 s (Supabase) e 0,5 a 1 s (MongoDB), e o Spark, sem rede, leva 0,3 a 1,3 s por
consulta por causa do agendamento dos jobs. E9 no Supabase: recarregar a fato com as 6 chaves estrangeiras e os 3
índices leva ~55 s no COPY, contra 1,2 s na carga inicial sem eles (o complemento `carga.py e9b` mede os dois). Os
scripts E1–E8 passam por um teste rápido (1 execução, dados pequenos, `BENCHMARKS_CSV` desviado para
`benchmarks/_tmp/`) antes da rodada noturna.

**30/11, testes rápidos e rodada dos experimentos.** Os testes dos scripts E1–E8 (09:06 às 10:20) passaram, com três
correções: o E4 passou a criar um leitor de CSV novo em cada variação (o `DataFrameReader` guarda o schema da variação
anterior), a memória do Spark local vem do pico do driver e o tempo no cluster é o intervalo dos jobs, não a soma das
durações (jobs do mesmo grupo correm em paralelo). No E6, a cópia sem partição da silver passou do limite de 30 min: o
`repartition(96)` ordena as linhas de cada tarefa antes de distribuir (para que uma tarefa refeita gere a mesma saída),
e com 1 GB por executor essa ordenação de 1,6 bilhão de linhas derramou 76 GB em disco em 23 min, antes de a gravação
começar. A cópia é só o preparo do experimento, então passou a gravar sem essa ordenação, com limite próprio de 90 min.

No E7, a C07 e a C10 deram o mesmo resultado na silver e na gold, mas a silver foi mais rápida (29 contra 39 s e 164
contra 184 s). O motivo está nos arquivos: em jul/2025 a fato da gold tem 205 MB e a silver 129 MB, e quase toda a
diferença é o `id_familia`, um hash de 64 bits do NIS que não comprime (8 bytes por linha, 145 MB), contra 2,3 bytes por
linha do NIS na silver; a C10 na gold ainda lê o `sk_municipio` (1,6 byte por linha) para chegar à UF, que na silver
custa 0,6 byte. A gold ganha onde há agregado pronto (E12), não na leitura da fato.

E9 no MongoDB: com lotes de 1.000 documentos cada carga levou 24 e 39 min (as duas execuções que ficaram), contra 343 s
com lotes de 10.000. Um insert pequeno leva ~30 ms com `w: 1` e ~40 ms com `w: "majority"` (o padrão do Atlas), então
o custo não é a confirmação das réplicas; o M0 é compartilhado e a vazão caiu ao longo das cargas seguidas. O E9 do
MongoDB ficou com 3 execuções por configuração (lotes de 10.000, ordenado e não ordenado).

Rodar o E9 do MongoDB em paralelo com o Spark não deu certo: os 1,7 GB do processo (os documentos em Python e a JVM do
Spark local que os leu) puseram a VM do Docker no swap (3,4 GB usados, tarefas paradas esperando memória 8% do tempo),
e o E3 saiu ~40% mais lento que no teste. Interrompi o E3, apaguei as linhas dele e a rodada (`noite4.sh`) começa só
depois do E9 do MongoDB: E10 primeiro, com o MongoDB recarregado e com os índices, depois E3, E4, E5, E8, E6, E7, E2 e
E1. Dois ajustes de protocolo para caber numa noite: no E1, uma tecnologia que passa dos 30 min num tamanho não roda
os maiores (como o pandas depois de faltar memória), e os tamanhos de 50% e 100% rodam 3 vezes (a fria e duas
quentes).

O E9 do MongoDB terminou às 11:06 com as 6 cargas: lotes de 10.000 ordenados em 343, 451 e 419 s e não ordenados em
329, 313 e 336 s. Na criação dos índices, depois da última carga, o Atlas trocou o primário do conjunto de réplicas
(`InterruptedDueToReplStateChange`, comum no M0 compartilhado) e o processo parou; os índices foram criados à parte
(`carga.py indices`) e a coleção de agregados refeita (`carga.py agregado`, 825 documentos) antes de o E10 consultar
o MongoDB.

**30/11, resultados da rodada (até o E6).** E10, refeito com `EXPLAIN (ANALYZE, TIMING OFF)`: ida e volta de ~22 ms;
agregados em 22 a 34 ms nos dois bancos; na fato do recorte, 0,03 a 0,31 s no Supabase, 0,5 a 0,9 s no MongoDB e 0,4 a
0,9 s no Spark, que leva 0,26 a 1,2 s em qualquer consulta. E3 (3 meses da silver): 5,2 GB em CSV, 812 MB com gzip, 523
MB em Parquet snappy, 439 MB em Parquet zstd e 469 MB em ORC zstd; ler e agregar leva 87 s no CSV, 57 s no CSV gzip
(o disco é o gargalo), 43 a 44 s no Parquet e 37 s no ORC. E4: 11 s com o schema declarado, 23 s com inferSchema (lê
os CSV duas vezes; a amostra de 10% não diminui a leitura) e 7 s no Parquet. E5: broadcast em 13 s contra 112 s do
sort-merge (2,8 GB de shuffle). E8: o cache ganhou 6% (3,5 contra 3,3 s), porque o tempo é agendamento, e ocupa 4,6
vezes o Parquet na memória. E6: a cópia sem partição levou 48 min (63 GB de shuffle, sem derramar em disco) e o filtro
de um mês leva o mesmo tempo nas duas (~4,5 s): a cópia lê 56 MB contra 12 MB da particionada, porque cada arquivo
junta pedaços de ~170 mil linhas de um mesmo mês e as estatísticas por página do Parquet pulam os outros meses.

**01/12, duas quedas e a VM em 11 GB.** A rodada de 30/11 caiu às 15h42 no E7 (às 15h05 a VM já matava executores
por falta de memória, e depois o Docker parou); o E7 foi completado de manhã (C10 nas duas camadas e conferência da
C09: as quatro consultas que terminam nas duas camadas dão o mesmo resultado). Às 09h11 o Windows travou de vez no
E2, com 3 executores: com a VM podendo crescer até 13 GB, sobravam ~0,4 GB para o Windows e os programas abertos. A
VM passou para 11 GB (`.wslconfig`; o anterior ficou em `.wslconfig.13gb.bak`) e o E2 é refeito inteiro nessa
condição, seguido do E1 (`noite6.sh`); as linhas do E2 com 13 GB ficaram em `benchmarks/_tmp/e2_vm13gb.csv` (1 e 2
executores: 535 e ~330 s). Os outros experimentos rodaram com 13 GB; o E1 e o E2 são comparações internas, que não
dependem disso.

**01/12, noite: E2 e E1 completos, relatório e slides fechados.** Com a VM em 11 GB a rodada `noite6.sh` terminou
às 18h58 sem cair. E2 (25% da silver, mediana das quentes): 524 s com 1 executor, 307 com 2, 261 com 3 e 229 com 4,
speedup de 2,3 vezes (57% de eficiência). E1: só o Spark no YARN fez a base inteira (1.077 s, 18 min, e 479 s com
metade). O pandas passou dos 5 GB a partir de 5%, o Spark local ficou sem memória (heap de 4 GB para 12 tarefas) em
100% depois de fazer 50% em 516 s, e o DuckDB, com `memory_limit` de 4 GB, foi o mais rápido até 25% (143 s contra 238
s do YARN), mas caiu sem memória em 50% e 100% e em 3 das 5 execuções de 10%. Como na primeira rodada as execuções 2 a
5 de 10% tinham caído em 1 s, refiz só o DuckDB (`noite7.sh`) abrindo uma conexão nova a cada execução, e o resultado
se repetiu (2 de 5 em 10%), então é o limite de memória mesmo, e não a conexão. As linhas antigas do DuckDB ficaram em
`benchmarks/_tmp/e1_duckdb_conexao_unica.csv`, e a coluna `maquina` das linhas do E1 e do E2 diz 10,7 GiB.

O relatório passou a sair do modelo das atividades (`reports/modelo_relatorio.docx`, com a disciplina preenchida pelo
gerador) e ganhou Resumo, Discussão (quando vale o processamento distribuído e qual banco serve melhor),
Limitações e trabalhos futuros, Referências, o diagrama da estrela (fig23) e a captura do painel. O texto do
relatório, dos slides e dos notebooks foi revisado no estilo de escrita do usuário (sem ponto e vírgula, travessão e
negrito no meio do texto, sem citar o enunciado). O relatório ficou com 20 páginas e os slides com 15.

**02/12: slides refeitos em HTML.** O relatório, o roteiro e os notebooks foram aprovados, e os slides foram refeitos
em HTML com o mesmo conteúdo, os mesmos títulos e as mesmas notas, num visual mais caprichado. A capa, o painel e o
fecho ficaram em azul-marinho, os gráficos são desenhados no próprio HTML com os números de `numeros.json`, o mapa
ganhou a legenda como texto (`slide_mapa_municipios_2025.png`, sem a barra de cores) e as cores das fases são as
mesmas do painel. Os arquivos ficam em `reports/gerador/slides/html/`, o `montar_html.py` gera
`reports/apresentacao.html` e o PDF pelo Edge, e o deck também foi publicado no Claude para apresentar pelo navegador.
O `.pptx` anterior ficou de reserva.

Na revisão, "pessoas pobres" virou "pessoas em situação de pobreza" nos slides, no relatório, na figura 13, no
notebook 06 e no painel. O título do slide 13 passou a ser "Considerando a pobreza de cada região, Nordeste e Sul têm
a mesma cobertura" e o do 14, "A base do Portal não traz o benefício extraordinário do Auxílio Brasil". Também
conferi que a falta no Auxílio Brasil não é erro da coleta (`spark/verifica_extraordinario.py`). O arquivo do Portal
tem uma coluna só de valor (`VALOR PARCELA`), e em dez/2021 levar cada família da base até R$ 400 custaria R$ 2,61
bi, contra R$ 2,67 bi estimados para o extraordinário na exposição de motivos da MP nº 1.076/2021. Em jan/2022, a base
mais esse complemento dá R$ 7,08 bi, contra R$ 7,1 bi divulgados, e em jul/2022, quando o extraordinário aparece na
base, só 13.968 famílias ficam abaixo do piso. O relatório ganhou essa conferência e a referência da MP, e continua
com 20 páginas.

## Para continuar no PC

1. Instalar o Docker Desktop (com WSL 2) e o Git.
2. Criar `C:\Users\<usuário>\.wslconfig` com `[wsl2]`, `memory=11GB` e `processors=12`, e rodar `wsl --shutdown`
   (com 13 GB o Windows travou duas vezes sem memória durante os experimentos).
3. Copiar a pasta do projeto do pendrive (com `data/`) e atualizar o código com `git pull` na branch `parte2`.
4. Usar o `.env` que veio no pendrive (o sal do `id_familia` tem de ser o mesmo) e trocar o perfil do cluster para o
   do PC (bloco comentado no `.env.example`).
5. Carregar a imagem que veio no HD (`docker load -i <HD>\parte2-bolsa-familia\imagem-docker\...tar`), subir o cluster
   sem `--build` e rodar a bronze, a silver e a gold completas (a silver e a gold levam algumas horas: rodar à noite):

```bash
docker compose up -d
docker compose exec jupyter hdfs dfsadmin -safemode wait
docker compose exec jupyter spark-submit spark/teste_cluster.py
docker compose exec jupyter python hdfs/ingestao_bronze.py pagamentos --paralelos 4
docker compose exec jupyter python hdfs/ingestao_bronze.py referencias
docker compose exec jupyter python hdfs/ingestao_bronze.py csv-originais
docker compose exec jupyter python hdfs/ingestao_bronze.py replicar --fator 2
docker compose exec jupyter python hdfs/ingestao_bronze.py fsck
docker compose exec jupyter spark-submit spark/silver.py --lote 3 --explicar
docker compose exec jupyter spark-submit spark/silver.py --validar
docker compose exec jupyter spark-submit spark/gold.py tudo
```
