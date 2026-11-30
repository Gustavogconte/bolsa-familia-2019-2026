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
   sai e volta em cada transição e descrever a saída de jul/2025. O MDS explica essa saída (Informe Bolsa Família 80 e
   Agência Gov): a nova Regra de Proteção valeu a partir da folha de julho, e cerca de 1 milhão de famílias saiu, 536 mil
   por fim do prazo de 24 meses e 385 mil por renda acima de R$ 759 per capita.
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

- [ ] `docker-compose.yml` e configuração do cluster documentada (nós, memória, núcleos, versões)
- [ ] bronze no HDFS e `hdfs fsck` registrado
- [ ] silver em Parquet particionado, validada contra a Parte 1, com `explain()` e Spark UI analisados
- [ ] gold: diagrama, dicionário, catálogo, 3 ou mais agregados e 10 consultas
- [ ] `supabase/schema.sql`, `supabase/consultas.sql`, EXPLAIN ANALYZE em 3 consultas, usuário só leitura, tamanhos
- [ ] `mongodb/pipelines.py` com 6 ou mais pipelines, índices verificados com `explain()`, `db.stats()`
- [ ] tabela comparando Spark SQL, Supabase e MongoDB
- [ ] `benchmarks/resultados.csv` e gráficos
- [ ] 6 ou mais visualizações analíticas (com mapa e uma interativa) e 4 ou mais de desempenho
- [ ] painel publicado e `app/requirements.txt`
- [ ] notebooks 01–06 executados e Parte 1 revisada
- [ ] `.env.example` e README com o passo a passo
- [ ] relatório integrado (até 20 páginas) e slides de 15 minutos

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

## Para continuar no PC

1. Instalar o Docker Desktop (com WSL 2) e o Git.
2. Criar `C:\Users\<usuário>\.wslconfig` com `[wsl2]`, `memory=13GB` e `processors=12`, e rodar `wsl --shutdown`.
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
