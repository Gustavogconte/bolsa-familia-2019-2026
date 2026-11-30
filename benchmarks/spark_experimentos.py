"""Experimentos E2–E8 no cluster (PySpark no YARN), com o protocolo de benchmarks/comum.py.

    docker compose exec jupyter python benchmarks/spark_experimentos.py e2          1 a 4 executores (4 aplicações)
    docker compose exec jupyter spark-submit benchmarks/spark_experimentos.py e3    formatos de arquivo
    docker compose exec jupyter spark-submit benchmarks/spark_experimentos.py e4    schema explícito × inferência
    docker compose exec jupyter spark-submit benchmarks/spark_experimentos.py e5    broadcast × sort-merge join
    docker compose exec jupyter spark-submit benchmarks/spark_experimentos.py e6    silver particionada × sem partição
    docker compose exec jupyter spark-submit benchmarks/spark_experimentos.py e7    consultas na silver × na gold
    docker compose exec jupyter spark-submit benchmarks/spark_experimentos.py e8    sem cache × cache()

Os arquivos intermediários (E3 e E6) vão para /datalake/benchmarks no HDFS e são apagados no fim.
"""

from __future__ import annotations

import argparse
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from pyspark.sql import functions as F  # noqa: E402
from pyspark.sql import types as T  # noqa: E402

from benchmarks.comum import agora, medir  # noqa: E402
from spark.comum import (BRONZE, BRONZE_CSV, ESQUEMA_BRONZE, LAKE, RAIZ, SILVER, apagar, periodos_entre,  # noqa: E402
                         sessao, tamanho_bytes)
from warehouse.executar_consultas import ARQUIVO as SQL_GOLD, ler_consultas  # noqa: E402

SILVER_PAG = f"{SILVER}/pagamentos"
TMP = f"{LAKE}/benchmarks"
PERIODOS = periodos_entre("201901", "202609")
MESES_E3 = ["202003", "202112", "202511"]  # os mesmos dos CSV originais e do benchmark da Parte 1
SQL_E1 = ("SELECT ano, mes, uf, COUNT(*) AS parcelas, SUM(valor) AS valor, COUNT(DISTINCT nis) AS familias "
          "FROM silver GROUP BY ano, mes, uf")


def escolher(fracao: float) -> list[str]:
    """Os mesmos meses do E1: espaçados ao longo do período, em número proporcional à fração."""
    n = max(1, round(len(PERIODOS) * fracao))
    return [PERIODOS[int(i * len(PERIODOS) / n)] for i in range(n)]


def silver(spark, periodos: list[str] | None = None):
    df = spark.read.parquet(SILVER_PAG)
    if periodos:
        df = df.where((F.col("ano") * 100 + F.col("mes")).isin([int(p) for p in periodos]))
    return df


def rodar(spark, sql: str) -> int:
    return len(spark.sql(sql).collect())


# ---------------------------------------------------------------------------------------------------------------
# E2: escalabilidade com o número de executores
# ---------------------------------------------------------------------------------------------------------------

def cmd_e2(args) -> None:
    """Uma aplicação por número de executores (o número fica fixo quando a aplicação sobe)."""
    for n in [1, 2, 3, 4]:
        cmd = ["spark-submit", "--conf", f"spark.executor.instances={n}",
               "--conf", "spark.dynamicAllocation.enabled=false", __file__, "e2-tarefa", "--executores", str(n),
               "--execucoes", str(args.execucoes)]
        print(f"--- {n} executor(es)", flush=True)
        subprocess.run(cmd, cwd=RAIZ, check=False)


def cmd_e2_tarefa(args) -> None:
    spark = sessao(f"e2-{args.executores}-executores")
    periodos = escolher(0.25)
    silver(spark, periodos).createOrReplaceTempView("silver")
    medir(lambda: rodar(spark, SQL_E1), experimento="E2", tecnologia="PySpark no YARN",
          variacao=f"{args.executores} executor(es) de 2 núcleos e 1 GB", execucoes=args.execucoes, spark=spark,
          tamanho=f"25% da silver ({len(periodos)} meses)", observacao="agregado mês × UF do E1")
    spark.stop()


# ---------------------------------------------------------------------------------------------------------------
# E3: formatos de arquivo
# ---------------------------------------------------------------------------------------------------------------

FORMATOS = {  # nome -> (formato, opções de escrita)
    "CSV": ("csv", {"header": "true"}),
    "CSV gzip": ("csv", {"header": "true", "compression": "gzip"}),
    "Parquet snappy": ("parquet", {"compression": "snappy"}),
    "Parquet zstd": ("parquet", {"compression": "zstd"}),
    "ORC zstd": ("orc", {"compression": "zstd"}),
}


def cmd_e3(args) -> None:
    spark = sessao("e3-formatos")
    base = silver(spark, MESES_E3).withColumn("mes", F.col("mes").cast("int"))
    esquema = base.schema
    linhas = base.count()
    tamanho = f"3 meses da silver ({linhas / 1e6:.1f} mi de linhas)"
    for nome, (formato, opcoes) in FORMATOS.items():
        destino = f"{TMP}/e3/{nome.replace(' ', '_').lower()}"
        apagar(spark, destino)

        def gravar(formato=formato, opcoes=opcoes, destino=destino):
            base.repartition(24).write.mode("overwrite").options(**opcoes).format(formato).save(destino)
            return {"linhas": linhas, "bytes_disco": tamanho_bytes(spark, destino)}
        medir(gravar, experimento="E3", tecnologia="PySpark no YARN", variacao=f"{nome}, gravar", tamanho=tamanho,
              execucoes=1, spark=spark)

        def ler(formato=formato, destino=destino):
            leitor = spark.read.format(formato).schema(esquema)
            if formato == "csv":
                leitor = leitor.option("header", "true")
            leitor.load(destino).createOrReplaceTempView("silver")
            return {"linhas": rodar(spark, SQL_E1), "bytes_disco": tamanho_bytes(spark, destino)}
        medir(ler, experimento="E3", tecnologia="PySpark no YARN", variacao=f"{nome}, ler e agregar",
              tamanho=tamanho, execucoes=args.execucoes, spark=spark, observacao="agregado mês × UF do E1")
    apagar(spark, f"{TMP}/e3")
    spark.stop()


# ---------------------------------------------------------------------------------------------------------------
# E4: schema explícito × inferência
# ---------------------------------------------------------------------------------------------------------------

COLUNAS_CSV = ["MÊS COMPETÊNCIA", "MÊS REFERÊNCIA", "UF", "CÓDIGO MUNICÍPIO SIAFI", "NOME MUNICÍPIO",
               "CPF FAVORECIDO", "NIS FAVORECIDO", "NOME FAVORECIDO", "VALOR PARCELA"]
ESQUEMA_CSV = T.StructType([T.StructField(c, T.StringType()) for c in COLUNAS_CSV])
SQL_E4 = "SELECT UF, COUNT(*) AS parcelas, MAX(`NIS FAVORECIDO`) AS maior_nis FROM bruto GROUP BY UF"


def cmd_e4(args) -> None:
    spark = sessao("e4-schema")
    csv_caminho = f"{BRONZE_CSV}/ano=*/base=*/*.csv"

    def leitor_csv():  # um leitor novo a cada vez: o DataFrameReader guarda o schema e as opções que recebe
        return (spark.read.option("header", "true").option("sep", ";").option("quote", '"')
                .option("encoding", "ISO-8859-1"))
    tamanho_csv = f"3 CSV originais do Portal ({tamanho_bytes(spark, BRONZE_CSV) / 2**30:.1f} GB)"
    variacoes = {
        "CSV, schema explícito (StructType)": lambda: leitor_csv().schema(ESQUEMA_CSV).csv(csv_caminho),
        "CSV, inferSchema": lambda: leitor_csv().option("inferSchema", "true").csv(csv_caminho),
        "CSV, inferSchema com amostra de 10%": lambda: (leitor_csv().option("inferSchema", "true")
                                                        .option("samplingRatio", "0.1").csv(csv_caminho)),
    }
    for nome, ler in variacoes.items():
        def rodada(ler=ler):
            ler().createOrReplaceTempView("bruto")
            return rodar(spark, SQL_E4)
        medir(rodada, experimento="E4", tecnologia="PySpark no YARN", variacao=nome, tamanho=tamanho_csv,
              execucoes=args.execucoes, spark=spark, observacao="contagem por UF; a leitura e a inferência contam")
    # Parquet: o schema vem do rodapé dos arquivos; explícito, lido de um rodapé ou de todos (mergeSchema)
    filtro = F.col("periodo").isin(MESES_E3)
    variacoes_pq = {
        "Parquet, schema explícito": lambda: spark.read.schema(ESQUEMA_BRONZE).parquet(BRONZE),
        "Parquet, schema do rodapé": lambda: spark.read.parquet(BRONZE),
        "Parquet, mergeSchema (todos os rodapés)": lambda: spark.read.option("mergeSchema", "true").parquet(BRONZE),
    }
    for nome, ler in variacoes_pq.items():
        def rodada(ler=ler):
            ler().where(filtro).createOrReplaceTempView("bruto")
            return rodar(spark, SQL_E4)
        medir(rodada, experimento="E4", tecnologia="PySpark no YARN", variacao=nome,
              tamanho="bronze Parquet, os mesmos 3 meses", execucoes=args.execucoes, spark=spark,
              observacao="contagem por UF")
    spark.stop()


# ---------------------------------------------------------------------------------------------------------------
# E5: broadcast join × sort-merge join
# ---------------------------------------------------------------------------------------------------------------

SQL_E5 = """
SELECT /*+ {dica}(m), {dica}(p) */ m.regiao, m.porte, s.mes,
       COUNT(*) AS parcelas, SUM(s.valor) AS valor, AVG(p.populacao) AS populacao_media_dos_municipios
FROM silver s
JOIN dw.dim_municipio m ON m.cod_ibge = s.cod_municipio
JOIN dw.populacao_municipio_ano p ON p.cod_ibge = s.cod_municipio AND p.ano = s.ano
GROUP BY m.regiao, m.porte, s.mes"""


def cmd_e5(args) -> None:
    spark = sessao("e5-joins")
    periodos = [p for p in PERIODOS if p.startswith("2024")]
    silver(spark, periodos).createOrReplaceTempView("silver")
    tamanho = "silver de 2024 (12 meses) × dim_municipio (5.571) × população (44.562)"
    for nome, dica, limiar in [("broadcast join", "BROADCAST", None), ("sort-merge join", "MERGE", "-1")]:
        if limiar:  # sem isso o AQE troca o sort-merge por broadcast durante a execução
            spark.conf.set("spark.sql.autoBroadcastJoinThreshold", limiar)
            spark.conf.set("spark.sql.adaptive.autoBroadcastJoinThreshold", limiar)
        sql = SQL_E5.format(dica=dica)
        medir(lambda s=sql: rodar(spark, s), experimento="E5", tecnologia="PySpark no YARN", variacao=nome,
              tamanho=tamanho, execucoes=args.execucoes, spark=spark)
    spark.stop()


# ---------------------------------------------------------------------------------------------------------------
# E6: particionamento
# ---------------------------------------------------------------------------------------------------------------

CONSULTAS_E6 = {
    "um mês (jul/2025)": "SELECT COUNT(*) AS parcelas, SUM(valor) AS valor FROM s WHERE ano = 2025 AND mes = 7",
    "uma UF (RR), todos os meses": "SELECT COUNT(*) AS parcelas, SUM(valor) AS valor FROM s WHERE uf = 'RR'",
    "tudo, por ano": "SELECT ano, COUNT(*) AS parcelas, SUM(valor) AS valor FROM s GROUP BY ano",
}


def cmd_e6(args) -> None:
    spark = sessao("e6-particoes")
    sem_particao = f"{TMP}/e6/silver_sem_particao"
    if not tamanho_bytes(spark, sem_particao):
        def copiar():
            # o repartition round-robin ordena as linhas de cada tarefa antes de distribuir (para que uma tarefa
            # refeita gere a mesma saída); com 1 GB por executor essa ordenação de 1,6 bilhão de linhas derramou
            # 76 GB em disco no teste. A cópia é só o preparo do experimento, então a ordenação sai.
            spark.conf.set("spark.sql.execution.sortBeforeRepartition", "false")
            try:
                spark.read.parquet(SILVER_PAG).repartition(96).write.mode("overwrite").parquet(sem_particao)
            finally:
                spark.conf.unset("spark.sql.execution.sortBeforeRepartition")
            return {"bytes_disco": tamanho_bytes(spark, sem_particao)}
        # preparo medido uma vez, com limite próprio de 90 min: no teste a cópia passou dos 30 min do protocolo
        medir(copiar, experimento="E6", tecnologia="PySpark no YARN", variacao="gravar a cópia sem partição",
              tamanho="silver inteira", execucoes=1, spark=spark, limite_s=90 * 60,
              observacao="repartition(96) sem a ordenação prévia: as linhas de cada mês e UF ficam espalhadas "
                         "pelos arquivos")
    leituras = {"particionada por ano/mês": SILVER_PAG, "sem partição": sem_particao}
    for consulta, sql in CONSULTAS_E6.items():
        for layout, caminho in leituras.items():
            def rodada(caminho=caminho, sql=sql):
                spark.read.parquet(caminho).createOrReplaceTempView("s")
                return rodar(spark, sql)
            medir(rodada, experimento="E6", tecnologia="PySpark no YARN", variacao=f"{consulta}, {layout}",
                  tamanho=f"silver inteira ({tamanho_bytes(spark, caminho) / 2**30:.1f} GB)",
                  execucoes=args.execucoes, spark=spark)
    if not args.manter:
        apagar(spark, f"{TMP}/e6")
    spark.stop()


# ---------------------------------------------------------------------------------------------------------------
# E7: as consultas na silver × na gold
# ---------------------------------------------------------------------------------------------------------------

def cmd_e7(args) -> None:
    import pandas as pd
    spark = sessao("e7-silver-gold")
    silver(spark).createOrReplaceTempView("silver")
    na_silver = ler_consultas(RAIZ / "benchmarks" / "consultas_silver.sql")
    na_gold = ler_consultas(SQL_GOLD)
    escolhidas = args.consultas.split(",") if args.consultas else list(na_silver)
    pasta = RAIZ / "benchmarks" / "resultados_e7"
    pasta.mkdir(parents=True, exist_ok=True)
    for cod in escolhidas:
        for camada, sql in [("gold", na_gold[cod][1]), ("silver", na_silver[cod][1])]:
            resultado = {}

            def rodada(sql=sql):
                resultado["df"] = spark.sql(sql).toPandas()
                return len(resultado["df"])
            medir(rodada, experimento="E7", tecnologia="PySpark no YARN", variacao=f"{cod} na {camada}",
                  tamanho="base inteira", execucoes=args.execucoes, spark=spark)
            if "df" in resultado:
                resultado["df"].to_csv(pasta / f"{cod}_{camada}.csv", index=False)
    # as duas camadas têm de dar o mesmo resultado
    from warehouse.comparar_resultados import comparar
    for cod in escolhidas:
        a, b = pasta / f"{cod}_gold.csv", pasta / f"{cod}_silver.csv"
        if a.exists() and b.exists():
            ok, motivo = comparar(pd.read_csv(a), pd.read_csv(b))
            print(f"E7 {cod}: silver × gold {motivo}", flush=True)
    spark.stop()


# ---------------------------------------------------------------------------------------------------------------
# E8: cache em consultas repetidas
# ---------------------------------------------------------------------------------------------------------------

SQL_E8 = ("SELECT sk_programa, sk_situacao, COUNT(*) AS parcelas, SUM(valor) AS valor, COUNT(DISTINCT sk_municipio) "
          "AS municipios FROM f GROUP BY sk_programa, sk_situacao")


def cmd_e8(args) -> None:
    spark = sessao("e8-cache")
    fato = (spark.table("dw.fato_pagamento").where("ano = 2025 AND mes <= 3")
            .select("sk_programa", "sk_situacao", "sk_municipio", "valor"))
    tamanho = "fato de jan a mar/2025 (4 colunas)"
    fato.createOrReplaceTempView("f")
    medir(lambda: rodar(spark, SQL_E8), experimento="E8", tecnologia="PySpark no YARN", variacao="sem cache",
          tamanho=tamanho, execucoes=args.execucoes, spark=spark)
    fato.cache()
    fato.createOrReplaceTempView("f")

    def com_cache():
        n = rodar(spark, SQL_E8)
        armazenado = sum(r.get("memoryUsed", 0) for r in (_rdds(spark) or []))
        return {"linhas": n, "bytes_disco": armazenado}
    medir(com_cache, experimento="E8", tecnologia="PySpark no YARN", variacao="com cache() (a 1ª execução preenche)",
          tamanho=tamanho, execucoes=args.execucoes, spark=spark, observacao="bytes_disco = memória ocupada pelo cache")
    fato.unpersist()
    spark.stop()


def _rdds(spark):
    from benchmarks.comum import _api
    try:
        return _api(spark, "storage/rdd")
    except Exception:
        return []


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="Experimentos E2–E8 no Spark")
    parser.add_argument("experimento", choices=["e2", "e2-tarefa", "e3", "e4", "e5", "e6", "e7", "e8"])
    parser.add_argument("--execucoes", type=int, default=5)
    parser.add_argument("--executores", type=int)
    parser.add_argument("--consultas", help="e7: códigos separados por vírgula")
    parser.add_argument("--manter", action="store_true", help="e6: não apagar a cópia sem partição")
    args = parser.parse_args()
    inicio = time.time()
    {"e2": cmd_e2, "e2-tarefa": cmd_e2_tarefa, "e3": cmd_e3, "e4": cmd_e4, "e5": cmd_e5, "e6": cmd_e6,
     "e7": cmd_e7, "e8": cmd_e8}[args.experimento](args)
    print(f"{args.experimento} terminado em {(time.time() - inicio) / 60:.1f} min ({agora()})", flush=True)


if __name__ == "__main__":
    main()
