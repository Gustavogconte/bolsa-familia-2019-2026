"""Monta notebooks/05_camada_servico.ipynb (rodar no contêiner jupyter)."""
from pathlib import Path

import nbformat as nbf

nb = nbf.v4.new_notebook()
nb.metadata["kernelspec"] = {"display_name": "Python 3", "language": "python", "name": "python3"}
c = nb.cells
md = lambda s: c.append(nbf.v4.new_markdown_cell(s.strip("\n")))  # noqa: E731
code = lambda s: c.append(nbf.v4.new_code_cell(s.strip("\n")))  # noqa: E731

md("""
# Camada de serviço: Supabase e MongoDB Atlas

Aluno: Gustavo Conte (RA 2576635), Introdução a Big Data e Data Analytics, UTFPR Santa Helena.

Nesse notebook está a camada de serviço da Parte 2: a gold do data warehouse copiada para dois bancos na nuvem, o
Supabase (PostgreSQL 17) e o MongoDB Atlas (cluster M0), os dois em São Paulo. Os agregados e as dimensões vão
inteiros, e da tabela fato vai um recorte de 1 família em 3.000, sorteada pelo hash do `id_familia` (550.294 parcelas
de 10.846 famílias, em todas as UFs e nos 93 meses), porque os planos grátis têm 500 MB (Supabase) e 512 MB (M0). O
NIS nunca sai do cluster: na fato ele já é o `id_familia`, um hash com sal.

A carga é feita pelos scripts `supabase/carga.py` e `mongodb/carga.py`, e as 10 consultas estão em
`supabase/consultas.sql` e `mongodb/pipelines.py`. Aqui eu conecto com os usuários só leitura (os mesmos do painel),
mostro o tamanho de cada banco, rodo as consultas nas duas tecnologias, confiro que dão o mesmo resultado que o Spark
no mesmo recorte e olho os planos de execução. As credenciais vêm do `.env`, que fica fora do Git.
""")

code("""
import re
import sys
import time
from pathlib import Path

import pandas as pd

raiz = Path.cwd().parent if Path.cwd().name == "notebooks" else Path.cwd()
sys.path.insert(0, str(raiz))

from mongodb.carga import conectar as conectar_mongo
from mongodb.pipelines import executar as executar_pipeline, pipelines, resumo_explain
from supabase.consultas import ARQUIVO as SQL_SUPABASE, conectar_painel, executar as executar_sql
from warehouse.comparar_resultados import comparar
from warehouse.executar_consultas import ler_consultas

pd.set_option("display.max_columns", 20)
pd.set_option("display.width", 160)
supabase = conectar_painel()
cliente, mongo = conectar_mongo("MONGODB_URI_PAINEL")
print("Supabase:", supabase.execute("SELECT version()").fetchone()[0][:40])
print("MongoDB: ", cliente.server_info()["version"], "| banco", mongo.name)
""")

md("""
## 1. O que foi para cada banco

No Supabase são 13 tabelas no esquema `dw`, com as mesmas colunas e tipos da gold, mais a visão materializada
`mv_fase_uf_situacao`, usada no experimento E12. As chaves estrangeiras foram criadas depois da carga, e a criação
delas já é uma conferência: o PostgreSQL recusaria a chave se alguma parcela apontasse para mês, município, programa,
situação ou faixa que não existe. No MongoDB são 12 coleções (o `agg_municipio_mes` ficou só no Supabase, porque
ocuparia mais da metade do M0 e nenhuma consulta precisa dele), e o documento da fato leva a UF e a região do
município, porque quase todas as consultas agrupam por elas.
""")

code("""
tam_sb = pd.read_csv(raiz / "data" / "metadados" / "supabase_tamanhos.csv")
tam_sb["MB"] = (tam_sb["bytes_total"] / 2**20).round(1)
tam_mg = pd.read_csv(raiz / "data" / "metadados" / "mongodb_tamanhos.csv")
tam_mg["MB dados"] = (tam_mg["bytes_dados"] / 2**20).round(1)
tam_mg["MB em disco"] = (tam_mg["bytes_em_disco"] / 2**20).round(1)
tam_mg["MB índices"] = (tam_mg["bytes_indices"] / 2**20).round(1)
display(tam_sb[["tabela", "tipo", "linhas_estimadas", "MB"]])
display(tam_mg[["colecao", "documentos", "MB dados", "MB em disco", "MB índices", "tamanho_medio_documento"]])
""")

md("""
O mesmo recorte da fato ocupa 45 MB de dados no PostgreSQL (mais 24 MB de índices) e 148 MB no MongoDB, que guarda o
nome de cada campo em cada documento (281 bytes por documento, contra ~85 bytes por linha no PostgreSQL). Em disco o
MongoDB comprime: os 148 MB viram 28 MB. Um documento da fato:
""")

code("""
doc = mongo.fato_pagamento.find_one({}, {"_id": 0})
doc
""")

code("""
# a validação de esquema da coleção fato ($jsonSchema) e os índices
info = mongo.command("listCollections", filter={"name": "fato_pagamento"})["cursor"]["firstBatch"][0]
print("campos obrigatórios:", info["options"]["validator"]["$jsonSchema"]["required"])
for nome, ind in mongo.fato_pagamento.index_information().items():
    print(f"{nome:18s} {ind['key']}")
""")

md("""
## 2. Usuários só leitura

O painel conecta com o usuário `painel` nos dois bancos. No Supabase ele só tem `SELECT` no esquema `dw`, as
transações dele são só leitura e cada consulta tem 30 s de limite, e no Atlas ele tem o papel `readAnyDatabase`. Uma
tentativa de escrita falha nos dois:
""")

code("""
import psycopg
from pymongo.errors import OperationFailure

try:
    supabase.execute("UPDATE dw.dim_programa SET lei = 'x' WHERE sk_programa = 1")
except psycopg.Error as erro:
    print("Supabase:", type(erro).__name__, "-", str(erro).splitlines()[0])
try:
    mongo.dim_programa.update_one({"_id": 1}, {"$set": {"lei": "x"}})
except OperationFailure as erro:
    print("MongoDB: ", type(erro).__name__, "-", erro.details.get("errmsg", str(erro))[:120])
""")

md("""
## 3. As 10 consultas nas duas tecnologias

As consultas são as mesmas do data warehouse (`warehouse/consultas.sql`): C01 a C06 e C08 leem agregados e
dimensões, completos nos dois bancos, e C07, C09 e C10 leem a fato do recorte. No PostgreSQL o SQL é quase o do Spark
(muda o arredondamento de `double precision` e a divisão inteira). No MongoDB cada consulta vira um pipeline de
agregação: as junções viram `$lookup` (feitos depois de agregar, para cruzar poucos documentos), os `GROUPING SETS`
viram `$facet`, o `RANK()` vira `$setWindowFields` e os percentis da C04 são calculados no próprio pipeline, porque o
`$percentile` do MongoDB é aproximado e não interpola como o `PERCENTILE_CONT`.
""")

code("""
consultas_sql = ler_consultas(SQL_SUPABASE)
todas_pipelines = pipelines()
linhas = []
resultados = {}
for cod, (titulo, sql) in consultas_sql.items():
    inicio = time.perf_counter()
    r_sb = executar_sql(supabase, sql)
    t_sb = time.perf_counter() - inicio
    _, colecao, pipeline, colunas = todas_pipelines[cod]
    inicio = time.perf_counter()
    r_mg = executar_pipeline(mongo, colecao, pipeline, colunas)
    t_mg = time.perf_counter() - inicio
    resultados[cod] = (r_sb, r_mg)
    linhas.append({"consulta": cod, "título": titulo, "linhas": len(r_sb), "Supabase (s)": round(t_sb, 3),
                   "MongoDB (s)": round(t_mg, 3), "estágios do pipeline": len(pipeline)})
pd.DataFrame(linhas)
""")

md("""
Os tempos acima são de uma execução, vistos do cliente, com a ida e volta da rede até São Paulo (~22 ms). O
experimento E10 (notebook 06) repete cada consulta 5 vezes e separa rede e servidor. A C09, por exemplo, nos dois
bancos:
""")

code("""
resultados["C09"][0]
""")

md("""
## 4. Os três dão o mesmo resultado

Para conferir, rodei as 10 consultas no Spark com a fato trocada pelo recorte (`warehouse/executar_consultas.py
--recorte`, resultados em `warehouse/resultados_recorte/`) e comparo célula a célula, com tolerância de uma unidade na
última casa arredondada: o Spark arredonda o meio para cima, o PostgreSQL para longe do zero e o `$round` do MongoDB
para o par.
""")

code("""
comparacao = []
for cod, (r_sb, r_mg) in resultados.items():
    spark = pd.read_csv(raiz / "warehouse" / "resultados_recorte" / f"{cod}.csv")
    sb = pd.read_csv(pd.io.common.StringIO(r_sb.to_csv(index=False)))
    mg = pd.read_csv(pd.io.common.StringIO(r_mg.to_csv(index=False)))
    comparacao.append({"consulta": cod, "linhas": len(spark), "Supabase × Spark": comparar(spark, sb)[1],
                       "MongoDB × Spark": comparar(spark, mg)[1]})
pd.DataFrame(comparacao)
""")

md("""
## 5. Planos de execução e índices

No PostgreSQL, o `EXPLAIN (ANALYZE, BUFFERS)` mostra o plano escolhido e o tempo no servidor. Na C09, o filtro de
período da fato usa a comparação de linhas `(ano, mes)`, que o índice `ix_fato_ano_mes` atende:
""")

code("""
plano = "\\n".join(r[0] for r in supabase.execute("EXPLAIN (ANALYZE, BUFFERS) " + consultas_sql["C09"][1]).fetchall())
print("\\n".join(l for l in plano.splitlines() if re.search(r"Scan|Join|Aggregate|Time|Sort ", l)))
""")

md("""
No MongoDB, o `explain("executionStats")` mostra o mesmo: a C09 entra na fato por um `$lookup` correlacionado (um
por mês do Auxílio Brasil), e cada um usa o índice `ix_fato_ano_mes`. Já a C07 usa o `ix_fato_familia`, e a C10, que
agrega a fato inteira, lê a coleção toda (COLLSCAN), como deve.
""")

code("""
for cod in ["C04", "C07", "C09", "C10"]:
    _, colecao, pipeline, _ = todas_pipelines[cod]
    plano = mongo.command("explain", {"aggregate": colecao, "pipeline": pipeline, "cursor": {}},
                          verbosity="executionStats")
    r = resumo_explain(plano)
    usados = [i for i in r["indices"] if i != "_id_"] or ["nenhum além do _id"]
    mil = lambda n: f"{n:,}".replace(",", ".")
    print(f"{cod}: índices {', '.join(usados)}; {mil(r['docs'])} documentos e {mil(r['chaves'])} chaves lidos; "
          f"{r['ms'] or r['ms_estimado']} ms no servidor")
""")

md("""
## 6. Comparação entre as três tecnologias

| | Spark SQL (gold no HDFS) | Supabase (PostgreSQL 17) | MongoDB Atlas (M0) |
|---|---|---|---|
| Papel no projeto | processamento e data warehouse da base inteira (1,63 bilhão de parcelas) | serviço do painel: SQL, junções e visões | serviço do painel: documentos e pipelines |
| Modelo | tabelas Parquet particionadas, catálogo Hive | relacional, esquema estrela com chaves estrangeiras | documentos com UF e região dentro da fato, e `$jsonSchema` |
| Linguagem | Spark SQL | SQL (quase o mesmo do Spark) | pipelines de agregação (`$group`, `$lookup`, `$facet`, `$setWindowFields`) |
| Volume | 17,6 GB só na fato | 209 MB dos 500 MB grátis | 167 MB de dados e 32 MB de índices dos 512 MB |
| Carga do recorte da fato | não se aplica | 15 s com `COPY` antes das chaves e índices e 55 s depois deles | 5 a 7 min com `insert_many` em lotes de 10 mil (o M0 limita a vazão) |
| Consulta leve (agregados) | 0,26 a 1,2 s (agendamento dos jobs) | 22 a 25 ms, praticamente a ida e volta da rede | 22 a 34 ms |
| Consulta na fato do recorte (C04, C07, C09, C10) | 0,4 a 0,9 s | 0,03 a 0,31 s | 0,5 a 0,9 s |
| Índices | não tem, usa a partição por ano e mês e as estatísticas do Parquet | B-tree, conferidos com `EXPLAIN ANALYZE` | B-tree, conferidos com `explain()` |
| Agregado pronto | tabelas da gold | visão materializada (`REFRESH`) | coleção atualizada com `$merge` |

Os números de tempo vêm do experimento E10 (mediana de 4 execuções quentes, com os detalhes no notebook 06). Para o
painel, os dois bancos respondem bem abaixo de um segundo, e o Spark fica para o processamento pesado, onde os bancos
grátis nem caberiam.
""")

code("""
supabase.close()
cliente.close()
""")

nbf.write(nb, str(Path(__file__).resolve().parents[3] / "notebooks" / "05_camada_servico.ipynb"))
print("notebook 05 montado")
