"""Peças comuns aos jobs Spark da Parte 2: sessão, caminhos do data lake no HDFS, esquema da bronze e utilidades.

Os jobs rodam dentro do contêiner `jupyter` (driver do Spark), com o repositório montado em /workspace:

    docker compose exec jupyter spark-submit spark/silver.py --periodos 202507
"""

from __future__ import annotations

import csv
import os
import time
from contextlib import contextmanager
from pathlib import Path

from pyspark.sql import SparkSession
from pyspark.sql import types as T

RAIZ = Path(__file__).resolve().parents[1]  # /workspace no contêiner
HDFS = os.environ.get("HDFS_URI", "hdfs://namenode:9000")
LAKE = f"{HDFS}/datalake"
BRONZE = f"{LAKE}/bronze/bolsa_familia"
BRONZE_CSV = f"{LAKE}/bronze/bolsa_familia_csv"
REFERENCIAS = f"{LAKE}/bronze/referencias"
SILVER = f"{LAKE}/silver"
GOLD = f"{LAKE}/gold"

# base -> (fase do programa, primeiro mês da base no recorte, último mês), na ordem cronológica dos programas
FASES = {
    "bolsa_familia_pagamentos": ("Bolsa Família", "201901", "202111"),
    "auxilio_brasil": ("Auxílio Brasil", "202111", "202302"),
    "novo_bolsa_familia": ("Novo Bolsa Família", "202303", "999912"),
}

COL_COMP = "MÊS COMPETÊNCIA"
COL_REF = "MÊS REFERÊNCIA"
COLUNAS_FONTE = [COL_COMP, COL_REF, "UF", "CÓDIGO MUNICÍPIO SIAFI", "NOME MUNICÍPIO", "CPF FAVORECIDO",
                 "NIS FAVORECIDO", "VALOR PARCELA"]
COLUNAS_LINHAGEM = ["_periodo_arquivo", "_arquivo_origem"]

# Bronze local (Parte 1): tudo como texto, como veio do CSV
ESQUEMA_BRONZE_LOCAL = T.StructType([T.StructField(c, T.StringType()) for c in COLUNAS_FONTE + COLUNAS_LINHAGEM])
# Bronze no HDFS: o mesmo, mais a data de ingestão e as partições (ano/base/periodo)
ESQUEMA_BRONZE = T.StructType(ESQUEMA_BRONZE_LOCAL.fields + [
    T.StructField("_data_ingestao", T.TimestampType()),
    T.StructField("ano", T.IntegerType()),
    T.StructField("base", T.StringType()),
    T.StructField("periodo", T.StringType()),
])


def sessao(nome: str, local: bool = False, hive: bool = True, conf: dict | None = None) -> SparkSession:
    """Sessão no YARN (padrão) ou local[*]. O que vier em `conf` sobrescreve o spark-defaults.conf."""
    construtor = SparkSession.builder.appName(nome)
    if local:
        construtor = construtor.master(os.environ.get("SPARK_LOCAL_MASTER", "local[*]"))
    if not hive:
        construtor = construtor.config("spark.sql.catalogImplementation", "in-memory")
    for chave, valor in (conf or {}).items():
        construtor = construtor.config(chave, str(valor))
    spark = construtor.getOrCreate()
    spark.sparkContext.setLogLevel("WARN")
    return spark


# Sistema de arquivos (HDFS) pela JVM do próprio Spark, sem abrir outro processo

def _fs(spark: SparkSession, caminho: str):
    p = spark._jvm.org.apache.hadoop.fs.Path(caminho)
    return p.getFileSystem(spark._jsc.hadoopConfiguration()), p


def existe(spark: SparkSession, caminho: str) -> bool:
    fs, p = _fs(spark, caminho)
    return bool(fs.exists(p))


def tamanho_bytes(spark: SparkSession, caminho: str) -> int:
    fs, p = _fs(spark, caminho)
    return int(fs.getContentSummary(p).getLength()) if fs.exists(p) else 0


def apagar(spark: SparkSession, caminho: str) -> None:
    fs, p = _fs(spark, caminho)
    if fs.exists(p):
        fs.delete(p, True)


def listar_periodos_bronze(spark: SparkSession) -> list[tuple[str, str]]:
    """(base, periodo) já ingeridos na bronze do HDFS, lidos da estrutura de pastas."""
    fs, raiz = _fs(spark, BRONZE)
    pares = []
    if not fs.exists(raiz):
        return pares
    for ano in fs.listStatus(raiz):
        if not ano.getPath().getName().startswith("ano="):
            continue
        for base in fs.listStatus(ano.getPath()):
            nome_base = base.getPath().getName().removeprefix("base=")
            for per in fs.listStatus(base.getPath()):
                nome = per.getPath().getName()
                if nome.startswith("periodo=") and fs.exists(spark._jvm.org.apache.hadoop.fs.Path(per.getPath(), "_SUCCESS")):
                    pares.append((nome_base, nome.removeprefix("periodo=")))
    return sorted(pares, key=lambda x: (x[1], x[0]))


def periodos_entre(inicio: str, fim: str) -> list[str]:
    """Meses AAAAMM de `inicio` a `fim`, inclusive."""
    a, m = int(inicio[:4]), int(inicio[4:])
    saida = []
    while f"{a}{m:02d}" <= fim:
        saida.append(f"{a}{m:02d}")
        m += 1
        if m == 13:
            a, m = a + 1, 1
    return saida


@contextmanager
def cronometro():
    """Mede o tempo de um bloco: `with cronometro() as t: ...; t()` devolve os segundos."""
    inicio = time.perf_counter()
    fim = [None]
    yield lambda: (fim[0] or time.perf_counter()) - inicio
    fim[0] = time.perf_counter()


def variavel_env(nome: str, obrigatoria: bool = True) -> str:
    """Valor de uma variável do .env, lido do próprio arquivo: o contêiner só relê o env_file quando é recriado, e o
    Compose guarda o comentário da linha quando o valor está vazio. Sem o arquivo, vale o ambiente."""
    from dotenv import dotenv_values

    arquivo = RAIZ / ".env"
    valor = ((dotenv_values(arquivo).get(nome) if arquivo.exists() else None) or os.environ.get(nome, "")).strip()
    if valor.startswith("#"):
        valor = ""
    if not valor and obrigatoria:
        raise SystemExit(f"Defina {nome} no .env.")
    return valor


def anexar_csv(caminho: Path, linha: dict) -> None:
    """Acrescenta uma linha num CSV (cria com cabeçalho se ainda não existe)."""
    caminho.parent.mkdir(parents=True, exist_ok=True)
    novo = not caminho.exists()
    with open(caminho, "a", encoding="utf-8", newline="") as f:
        escritor = csv.DictWriter(f, fieldnames=list(linha))
        if novo:
            escritor.writeheader()
        escritor.writerow(linha)
