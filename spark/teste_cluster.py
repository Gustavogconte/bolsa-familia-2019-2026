"""Teste rápido do ambiente: Spark no YARN, executores nos workers, HDFS e catálogo Hive.

    docker compose exec jupyter spark-submit spark/teste_cluster.py
"""

import socket
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from spark.comum import LAKE, sessao  # noqa: E402

spark = sessao("teste-cluster")
sc = spark.sparkContext
print(f"Spark {spark.version} | master={sc.master} | app={sc.applicationId}")
print(f"Java do driver: {sc._jvm.System.getProperty('java.version')}")

# executores: em que nós rodaram as tarefas e com que Python
nos = (sc.parallelize(range(64), 16)
         .map(lambda _: (socket.gethostname(), sys.version.split()[0]))
         .distinct().collect())
print("Tarefas rodaram em:", sorted(nos))

# um job com shuffle, gravado e lido do HDFS
df = spark.range(0, 5_000_000).selectExpr("id % 27 AS uf", "id % 1000 AS valor")
caminho = f"{LAKE}/_teste/agg"
df.groupBy("uf").sum("valor").write.mode("overwrite").parquet(caminho)
print("Linhas gravadas e lidas do HDFS:", spark.read.parquet(caminho).count())

# catálogo Hive (metastore no PostgreSQL)
spark.sql("CREATE DATABASE IF NOT EXISTS teste")
spark.sql(f"CREATE TABLE IF NOT EXISTS teste.agg USING parquet LOCATION '{caminho}'")
print("Tabelas no catálogo:", [t.name for t in spark.catalog.listTables("teste")])
print(spark.sql("SELECT count(*) AS n, sum(`sum(valor)`) AS total FROM teste.agg").collect())
spark.sql("DROP TABLE teste.agg")
spark.sql("DROP DATABASE teste")
spark.stop()
print("OK")
