"""Monta notebooks/04_spark_hadoop.ipynb (rodar no contêiner jupyter)."""
from pathlib import Path

import nbformat as nbf

nb = nbf.v4.new_notebook()
nb.metadata["kernelspec"] = {"display_name": "Python 3", "language": "python", "name": "python3"}
c = nb.cells
md = lambda s: c.append(nbf.v4.new_markdown_cell(s.strip("\n")))  # noqa: E731
code = lambda s: c.append(nbf.v4.new_code_cell(s.strip("\n")))  # noqa: E731

md("""
# Hadoop e Spark: cluster, bronze, silver e gold

Aluno: Gustavo Conte (RA 2576635), Introdução a Big Data e Data Analytics, UTFPR Santa Helena.

Nesse notebook está a parte de processamento da Parte 2: o cluster Hadoop (HDFS e YARN) com Spark em Docker Compose,
a ingestão da bronze no HDFS, a silver reescrita em PySpark e a gold em esquema estrela, registrada no catálogo Hive.
O trabalho pesado roda nos scripts (`hdfs/ingestao_bronze.py`, `spark/silver.py` e `spark/gold.py`), porque a base
inteira leva horas. Aqui eu mostro o cluster, os números de cada camada, as validações contra a Parte 1, os planos de
execução e as métricas do Spark, e rodo algumas consultas da gold.

O notebook roda dentro do contêiner `jupyter`, que é o driver do Spark: a sessão abaixo sobe uma aplicação no YARN com
os executores nos dois workers. Antes, é preciso subir o cluster (`docker compose up -d`) e esperar o NameNode sair do
safe mode.

```
[Portal da Transparência] 94 arquivos mensais (CSV), baixados e convertidos na Parte 1
        │  hdfs/ingestao_bronze.py (4 meses em paralelo, linhas conferidas contra a origem)
        ▼
[Bronze]  /datalake/bronze/bolsa_familia     um Parquet por base e mês, com as colunas de linhagem
        │  spark/silver.py (as 16 regras da limpeza da Parte 1, em lotes de 3 meses)
        ▼
[Silver]  /datalake/silver/pagamentos        Parquet zstd particionado por ano e mês
        │  spark/gold.py (esquema estrela e agregados, registrados no catálogo Hive)
        ▼
[Gold]    /datalake/gold (banco dw)          fato, 5 dimensões e 9 agregados
        │  supabase/carga.py e mongodb/carga.py (agregados inteiros e um recorte da fato)
        ▼
[Serviço] Supabase (esquema dw) e MongoDB Atlas (dw_bolsa_familia)  ──▶  painel no Streamlit
```

| Camada | Tecnologia | Localização |
|---|---|---|
| Bronze | HDFS (fator de replicação 2) | `/datalake/bronze/bolsa_familia` |
| Silver | Spark, Parquet zstd | `/datalake/silver/pagamentos` |
| Gold | Spark SQL e catálogo Hive | `/datalake/gold`, banco `dw` |
| Serviço | Supabase e MongoDB Atlas | esquema `dw` e banco `dw_bolsa_familia` (notebook 05) |
""")

code("""
import json
import subprocess
import sys
import urllib.request
from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd

raiz = Path.cwd().parent if Path.cwd().name == "notebooks" else Path.cwd()
sys.path.insert(0, str(raiz))
from spark.comum import GOLD, SILVER, sessao, tamanho_bytes

pd.set_option("display.max_columns", 30)
pd.set_option("display.width", 160)
spark = sessao("notebook-04-spark-hadoop")
sc = spark.sparkContext
print("Spark", spark.version, "| Hadoop", sc._jvm.org.apache.hadoop.util.VersionInfo.getVersion(),
      "| Python", sys.version.split()[0], "| aplicação", sc.applicationId)
""")

md("""
## 1. O cluster

O `docker-compose.yml` sobe sete serviços a partir de uma imagem só (Hadoop 3.4.3, Spark 4.0.5 e Python 3.12): o
`namenode` e o `resourcemanager` (mestres), dois workers com DataNode e NodeManager, o `historyserver` do Spark, o
PostgreSQL do catálogo Hive (`metastore-db`) e o `jupyter`, que é o driver. A memória e os núcleos vêm do `.env`, para
o mesmo compose servir no notebook (i7, 16 GB) e no PC (Ryzen 5 5600, 16 GB), onde rodou a base inteira. No PC, o
Docker Desktop tem 12 CPUs e 12,7 GiB (`.wslconfig` com 13 GB), e o E1 e o E2 rodaram com 10,7 GiB (`.wslconfig`
com 11 GB), depois que o Windows travou duas vezes sem memória.
""")

code("""
def api(url):
    with urllib.request.urlopen(url, timeout=20) as r:
        return json.load(r)

metricas = api("http://resourcemanager:8088/ws/v1/cluster/metrics")["clusterMetrics"]
nos = api("http://resourcemanager:8088/ws/v1/cluster/nodes")["nodes"]["node"]
print(f"YARN: {metricas['activeNodes']} NodeManagers, {metricas['totalMB'] / 1024:.0f} GB e "
      f"{metricas['totalVirtualCores']} vcores no total")
display(pd.DataFrame([{"nó": n["nodeHostName"], "estado": n["state"], "memória (MB)": n["availMemoryMB"] + n["usedMemoryMB"],
                       "vcores": n["availableVirtualCores"] + n["usedVirtualCores"]} for n in nos]))
conf = {k: spark.conf.get(k, "-") for k in ["spark.master", "spark.submit.deployMode", "spark.executor.instances",
        "spark.executor.cores", "spark.executor.memory", "spark.executor.memoryOverhead", "spark.driver.memory",
        "spark.sql.shuffle.partitions", "spark.sql.adaptive.enabled", "spark.sql.parquet.compression.codec"]}
pd.Series(conf, name="valor").to_frame()
""")

md("""
Cada worker oferece 4 GB e 6 vcores ao YARN. Com executores de 1 GB (mais 512 MB de overhead) e 2 núcleos, cabem 4
executores no total, que é o máximo do PC e a configuração de todas as rodadas (o experimento E2 mede 1, 2, 3 e 4).

## 2. HDFS e a bronze

A ingestão (`hdfs/ingestao_bronze.py`) leva para o HDFS o Parquet-texto da Parte 1, um arquivo por base e mês
(os 27 arquivos de UF de cada mês viram um), com as colunas de linhagem `_arquivo_origem`, `_periodo_arquivo` e
`_data_ingestao`, e confere a contagem de linhas de cada mês contra a origem. Também vão para lá as referências do IBGE
e os CSV originais de três meses, usados nos testes de formato.
""")

code("""
saida = subprocess.run(["hdfs", "dfs", "-du", "-s", "-h", "/datalake/bronze/bolsa_familia",
                        "/datalake/bronze/bolsa_familia_csv", "/datalake/bronze/referencias",
                        "/datalake/silver/pagamentos", "/datalake/gold"], capture_output=True, text=True).stdout
print(saida)
ing = pd.read_csv(raiz / "data" / "metadados" / "ingestao_hdfs.csv")
print(f"{len(ing)} pares base × mês, {ing.linhas_origem.sum():,} linhas na origem e {ing.linhas_hdfs.sum():,} no HDFS; "
      f"meses com diferença: {(ing.linhas_origem != ing.linhas_hdfs).sum()}; "
      f"{ing.bytes_hdfs.sum() / 2**30:.1f} GB em Parquet zstd".replace(",", "."))
""")

code("""
fsck = pd.read_csv(raiz / "data" / "metadados" / "hdfs_fsck_resumo.csv")
fsck[["caminho", "bytes_total", "arquivos", "blocos", "blocos_sub_replicados", "replicacao_media", "blocos_faltando",
      "blocos_corrompidos", "saudavel", "replicas_por_datanode"]]
""")

md("""
O `hdfs fsck /datalake/bronze` deu saudável: 263 blocos, nenhum faltando ou corrompido. Os pagamentos da bronze foram
replicados com fator 2 (o resto ficou com 1), por isso a replicação média é 1,71, e as réplicas se dividem entre os
dois DataNodes (221 e 229). Como os dois DataNodes estão no mesmo disco físico, a segunda cópia mostra a distribuição
dos blocos, mas não protegeria de uma falha do disco. A saída completa está em `hdfs/fsck_bronze.txt`.

## 3. A silver em PySpark

`spark/silver.py` reescreve em PySpark as 16 regras do log de limpeza da Parte 1, mês a mês (em lotes de 3 meses):
troca dos rótulos de nov/2021, retirada das linhas repetidas entre as bases e das duplicadas exatas, marcas (chave
repetida, retroativo, valor extremo, CPF e NIS ausentes), tipos e o município do IBGE. A saída é Parquet zstd
particionado por ano e mês, um arquivo por mês, ordenado por UF e município.
""")

code("""
silver = spark.read.parquet(f"{SILVER}/pagamentos")
silver.printSchema()
print(f"{tamanho_bytes(spark, f'{SILVER}/pagamentos') / 2**30:.1f} GB no HDFS")
""")

code("""
por_fase = (silver.groupBy("fase").agg({"*": "count", "valor": "sum"})
            .withColumnRenamed("count(1)", "parcelas").withColumnRenamed("sum(valor)", "valor").toPandas())
por_fase["valor (R$ bi)"] = (por_fase["valor"].astype(float) / 1e9).round(2)
por_fase.sort_values("parcelas", ascending=False)[["fase", "parcelas", "valor (R$ bi)"]]
""")

md("""
A validação (`spark/silver.py --validar`, relatório em `reports/validacao_silver.md`) compara 18 contagens de cada um
dos 93 meses com as da Parte 1 (DuckDB): linhas, marcas, famílias e valor total. Todas batem. No caminho ela achou um
erro da Parte 1 (o `UNION ALL` posicional do DuckDB desfazia a troca dos rótulos nas colunas de data de 1.812 parcelas
de nov/2021), que foi corrigido em `src/limpeza.py` e entra no relatório.
""")

code("""
print((raiz / "reports" / "validacao_silver.md").read_text(encoding="utf-8").split("## Contagens")[0])
tempos = pd.read_csv(raiz / "data" / "metadados" / "silver_spark_tempos.csv")
tempos["inicio"] = tempos["periodos"].str.slice(0, 6)
fig, ax = plt.subplots(figsize=(10, 3))
ax.bar(tempos["inicio"], tempos["segundos"] / 60, color="#257de0")
ax.set_ylabel("minutos por lote")
ax.set_title(f"Silver: 31 lotes de 3 meses, {tempos.segundos.sum() / 60:.0f} min no total", loc="left")
ax.tick_params(axis="x", labelrotation=90, labelsize=7)
plt.show()
""")

md("""
O lote cresce com o número de linhas do mês (de ~230 s em 2021 a ~390 s em 2024). O pico de jan a mar/2025 (496 s)
foi um executor perdido por falta de memória: o `repartition("ano", "mes")` põe um mês inteiro (~20 milhões de linhas)
numa tarefa de escrita, e duas dessas tarefas no mesmo executor de 1 GB estouraram o heap. O Spark refez as tarefas em
outro executor e os totais não mudaram.

## 4. Plano de execução e métricas do Spark

O plano da silver (`reports/plano_silver.txt`, gerado com `explain(mode="formatted")`) tem uma única troca de dados
(`Exchange`) para o dedup e a janela juntos, porque os dois usam a mesma chave (`periodo`, `nis`), e os municípios
entram por broadcast join. O começo do plano:
""")

code("""
print("\\n".join((raiz / "reports" / "plano_silver.txt").read_text(encoding="utf-8").splitlines()[:22]))
""")

md("""
Para olhar as métricas que o Spark UI mostra, rodo uma consulta na silver (parcelas e famílias por UF em jul/2025) e
leio os estágios pela API REST do próprio Spark UI (a mesma de `http://localhost:4040`, e as rodadas completas ficam no
History Server, em `http://localhost:18080`).
""")

code("""
sc.setJobGroup("nb04", "parcelas e famílias por UF em jul/2025")
consulta = (silver.where("ano = 2025 AND mes = 7").groupBy("uf")
            .agg({"*": "count", "nis": "approx_count_distinct"}).orderBy("uf"))
consulta.explain(mode="formatted")
resultado = consulta.toPandas()
url = f"{sc.uiWebUrl}/api/v1/applications/{sc.applicationId}"
jobs = [j for j in api(f"{url}/jobs") if j.get("jobGroup") == "nb04"]
estagios = {s for j in jobs for s in j["stageIds"]}
tabela = [{"estágio": s["stageId"], "nome": s["name"][:40], "tarefas": s["numTasks"],
           "entrada (MB)": round(s["inputBytes"] / 2**20, 1), "shuffle escrito (MB)": round(s["shuffleWriteBytes"] / 2**20, 2),
           "shuffle lido (MB)": round(s["shuffleReadBytes"] / 2**20, 2),
           "tempo de executor (s)": round(s["executorRunTime"] / 1000, 1)}
          for s in api(f"{url}/stages") if s["stageId"] in estagios and s["status"] == "COMPLETE"]
pd.DataFrame(tabela).sort_values("estágio")
""")

md("""
O filtro de mês vira `PartitionFilters` no `Scan parquet`: o Spark lê só a pasta `ano=2025/mes=7` (~130 MB), e não a
silver inteira. A agregação acontece em duas fases (parcial em cada tarefa, final depois do shuffle), então só
algumas centenas de KB cruzam a rede. O experimento E6 (notebook 06) compara com uma cópia sem partição: o filtro de
mês leva o mesmo tempo nela, porque as estatísticas por página do Parquet também pulam os outros meses.

## 5. A gold e o data warehouse

`spark/gold.py` monta o esquema estrela: a fato no grão da parcela (1.633.465.096 linhas, 17,6 GB), cinco dimensões
com chaves substitutas, nove agregados e a tabela de população, todos registrados no banco `dw` do catálogo Hive. O
diagrama e o dicionário são gerados a partir do catálogo por `warehouse/dicionario_gold.py`
(`docs/modelo_dimensional.md` e `docs/dicionario_gold.md`).
""")

code("""
tabelas = spark.sql("SHOW TABLES IN dw").toPandas()
dic = pd.read_csv(raiz / "docs" / "dicionario_gold.csv")
resumo = []
for t in tabelas["tableName"]:
    resumo.append({"tabela": t, "colunas": int((dic.tabela == t).sum()),
                   "MB no HDFS": round(tamanho_bytes(spark, f"{GOLD}/{t}") / 2**20, 1)})
pd.DataFrame(resumo).sort_values("MB no HDFS", ascending=False)
""")

md("""
A validação da gold compara o `agg_municipio_mes` com a gold da Parte 1, que tinha o mesmo grão: 518.022 linhas
município × mês e zero diferenças nos 8 campos (`reports/validacao_gold.md`). As 10 consultas do data warehouse estão
em `warehouse/consultas.sql`, e abaixo rodo três delas na gold inteira (as outras estão em `reports/consultas_gold.md`,
com o tempo de cada uma):
""")

code("""
from warehouse.executar_consultas import ler_consultas
consultas = ler_consultas()
for cod in ["C01", "C05", "C08"]:
    titulo, sql = consultas[cod]
    print(f"{cod}. {titulo}")
    display(spark.sql(sql).toPandas())
""")

md("""
As consultas que leem só agregados respondem em 1 a 10 s, quase todo esse tempo de agendamento, e as que leem a fato
levam de 46 s (C07, dois meses) a 4 min (C09 agrupa 16 meses por família). O experimento E7 compara essas consultas
com as mesmas calculadas direto na silver.
""")

md("""
## 6. Resumo do pipeline

Para fechar, o funil de linhas da bronze até a camada de serviço. A bronze tem 14,4 milhões de linhas a mais que a
silver porque a limpeza tira as linhas repetidas entre as bases (nov/2021 aparece nas duas) e as duplicadas exatas, e
a gold tem uma linha por parcela da silver. Na nuvem vai só um recorte de 1 família em 3.000.
""")

code("""
recorte = pd.read_csv(raiz / "data" / "metadados" / "supabase_tamanhos.csv").set_index("tabela")
funil = pd.DataFrame([
    ("Bronze (HDFS)", ing.linhas_hdfs.sum(), "Parquet por base e mês, conferido contra a origem"),
    ("Silver (Parquet)", silver.count(), "depois das 16 regras da limpeza"),
    ("Gold (fato_pagamento)", spark.table("dw.fato_pagamento").count(), "uma linha por parcela"),
    ("Serviço (recorte da fato)", int(recorte.loc["fato_pagamento", "linhas_estimadas"]), "1 família em 3.000"),
], columns=["camada", "linhas", "observação"])
funil["linhas"] = funil["linhas"].map(lambda n: f"{n:,}".replace(",", "."))
funil
""")

code("""
spark.stop()
""")

nbf.write(nb, str(Path(__file__).resolve().parents[3] / "notebooks" / "04_spark_hadoop.ipynb"))
print("notebook 04 montado")
