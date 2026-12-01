"""E1: como o tempo cresce com o tamanho dos dados em cada tecnologia (pandas, DuckDB, PySpark local e PySpark no YARN).

    docker compose exec jupyter python benchmarks/e1_escala.py                  roda tudo (algumas horas: à noite)
    docker compose exec jupyter python benchmarks/e1_escala.py --tecnologias duckdb,pandas --fracoes 0.01,0.05

A tarefa é a mesma nas quatro: parcelas, valor e famílias distintas por mês e UF,

    SELECT ano, mes, uf, COUNT(*) AS parcelas, SUM(valor) AS valor, COUNT(DISTINCT nis) AS familias
    FROM silver GROUP BY ano, mes, uf

em 1%, 5%, 10%, 25%, 50% e 100% da silver (meses inteiros, espaçados ao longo do período; a fração real em linhas
fica registrada). pandas, DuckDB e o PySpark local leem uma cópia da silver no disco do contêiner (/tmp/bf_silver);
o PySpark no YARN lê a mesma silver no HDFS, que é onde o cluster trabalha. Cada tecnologia roda num processo
próprio (o tempo de subir o Python ou a JVM fica de fora), com 5 execuções por tamanho; o pandas roda com um vigia que
encerra o processo acima de 5 GB de memória (o contêiner tem 6 GB) e registra a falha.
"""

from __future__ import annotations

import argparse
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from benchmarks.comum import LIMITE_S, agora, medir, registrar  # noqa: E402

RAIZ = Path(__file__).resolve().parents[1]
LOCAL = Path("/tmp/bf_silver/pagamentos")
HDFS = "hdfs://namenode:9000/datalake/silver/pagamentos"
FRACOES = [0.01, 0.05, 0.10, 0.25, 0.50, 1.00]
TECNOLOGIAS = ["duckdb", "pandas", "spark-local", "spark-yarn"]
NOMES = {"duckdb": "DuckDB", "pandas": "pandas", "spark-local": "PySpark local", "spark-yarn": "PySpark no YARN"}
LIMITE_PANDAS = 5 * 2**30
SQL = ("SELECT ano, mes, uf, COUNT(*) AS parcelas, SUM(valor) AS valor, COUNT(DISTINCT nis) AS familias "
       "FROM silver GROUP BY ano, mes, uf")


def copiar_silver() -> None:
    if LOCAL.exists() and any(LOCAL.glob("ano=*/mes=*/*.parquet")):
        return
    LOCAL.parent.mkdir(parents=True, exist_ok=True)
    inicio = time.time()
    subprocess.run(["hdfs", "dfs", "-get", HDFS, str(LOCAL.parent)], check=True)
    print(f"silver copiada do HDFS para {LOCAL} em {time.time() - inicio:.0f} s", flush=True)


def meses_disponiveis() -> list[dict]:
    import pyarrow.parquet as pq
    meses = []
    for pasta in sorted(LOCAL.glob("ano=*/mes=*")):
        arquivos = sorted(pasta.glob("*.parquet"))
        linhas = sum(pq.ParquetFile(a).metadata.num_rows for a in arquivos)
        meses.append({"ano": int(pasta.parent.name[4:]), "mes": int(pasta.name[4:]), "pasta": str(pasta),
                      "rel": f"{pasta.parent.name}/{pasta.name}", "linhas": linhas,
                      "bytes": sum(a.stat().st_size for a in arquivos)})
    return meses


def escolher(meses: list[dict], fracao: float) -> list[dict]:
    """Meses espaçados ao longo do período, em número proporcional à fração."""
    n = max(1, round(len(meses) * fracao))
    return [meses[int(i * len(meses) / n)] for i in range(n)]


def rotulo(fracao: float, escolhidos: list[dict], total_linhas: int) -> str:
    linhas = sum(m["linhas"] for m in escolhidos)
    return (f"{fracao:.0%} ({len(escolhidos)} meses, {linhas / 1e6:.1f} mi de linhas, "
            f"{100 * linhas / total_linhas:.1f}% das linhas)")


# ---------------------------------------------------------------------------------------------------------------
# Tarefas (rodam num processo próprio)
# ---------------------------------------------------------------------------------------------------------------

def tarefa_duckdb(escolhidos: list[dict]):
    import duckdb
    arquivos = [str(a) for m in escolhidos for a in sorted(Path(m["pasta"]).glob("*.parquet"))]
    lista = ", ".join(f"'{a}'" for a in arquivos)

    def rodar():
        # Conexão nova a cada execução: na rodada de 01/12, com uma conexão só por tamanho, a memória da execução
        # anterior ficava presa e as execuções 2 a 5 de 10% caíram sem memória em 1 s.
        import threading
        con = duckdb.connect()
        con.execute("SET threads = 12; SET memory_limit = '4GB'; SET temp_directory = '/tmp/duckdb_tmp'")
        con.execute(f"CREATE VIEW silver AS SELECT * FROM read_parquet([{lista}], hive_partitioning = true)")
        relogio = threading.Timer(LIMITE_S, con.interrupt)  # o limite de 30 min do protocolo
        relogio.start()
        try:
            return len(con.execute(SQL).fetchall())
        finally:
            relogio.cancel()
            con.close()
    return rodar


def tarefa_pandas(escolhidos: list[dict]):
    import pandas as pd
    import pyarrow as pa
    import pyarrow.compute as pc
    import pyarrow.parquet as pq

    def rodar():
        partes = []
        for m in escolhidos:
            for arq in sorted(Path(m["pasta"]).glob("*.parquet")):
                t = pq.read_table(arq, columns=["uf", "nis", "valor"], read_dictionary=["uf"])
                t = t.set_column(t.schema.get_field_index("valor"), "valor", pc.cast(t["valor"], pa.float64()))
                df = t.to_pandas()
                df["ano"], df["mes"] = m["ano"], m["mes"]
                partes.append(df)
        silver = pd.concat(partes, ignore_index=True)
        del partes
        r = silver.groupby(["ano", "mes", "uf"], observed=True).agg(
            parcelas=("valor", "size"), valor=("valor", "sum"), familias=("nis", "nunique"))
        return len(r)
    return rodar


def sessao_spark(local: bool):
    from spark.comum import sessao
    return sessao("e1-escala-local" if local else "e1-escala-yarn", local=local)


def tarefa_spark(spark, escolhidos: list[dict], local: bool):
    raiz = f"file://{LOCAL}" if local else HDFS
    caminhos = [f"{raiz}/{m['rel']}" for m in escolhidos]
    df = spark.read.option("basePath", raiz).parquet(*caminhos)
    df.createOrReplaceTempView("silver")
    return lambda: len(spark.sql(SQL).collect())


def executar_tarefa(args) -> None:
    """Processo filho: roda as 5 execuções de uma tecnologia em um ou mais tamanhos e registra cada uma."""
    meses = meses_disponiveis()
    total = sum(m["linhas"] for m in meses)
    fracoes = [float(f) for f in args.fracoes.split(",")]
    spark = sessao_spark(args.tecnologia == "spark-local") if args.tecnologia.startswith("spark") else None
    passou = ""  # depois de passar do limite num tamanho, os maiores não rodam (como o pandas depois da falha)
    for fracao in fracoes:
        escolhidos = escolher(meses, fracao)
        tamanho = rotulo(fracao, escolhidos, total)
        bytes_disco = sum(m["bytes"] for m in escolhidos)
        if passou:
            registrar(experimento="E1", tecnologia=NOMES[args.tecnologia], variacao="agregado mês × UF",
                      tamanho=tamanho, execucao=1, fria=True, status="limite", bytes_disco=bytes_disco,
                      erro=f"não executado: passou dos 30 min com {passou}")
            continue
        if args.tecnologia == "duckdb":
            funcao = tarefa_duckdb(escolhidos)
        elif args.tecnologia == "pandas":
            funcao = tarefa_pandas(escolhidos)
        else:
            funcao = tarefa_spark(spark, escolhidos, args.tecnologia == "spark-local")
        linhas = medir(funcao, experimento="E1", tecnologia=NOMES[args.tecnologia], variacao="agregado mês × UF",
                       tamanho=tamanho, execucoes=execucoes(args, fracao), spark=spark, bytes_disco=bytes_disco,
                       observacao="lê o HDFS" if args.tecnologia == "spark-yarn" else "lê a cópia local da silver")
        if any(l["status"] == "limite" for l in linhas):
            passou = tamanho.split(" (")[0] + " da silver"
    if spark is not None:
        spark.stop()


# ---------------------------------------------------------------------------------------------------------------
# Orquestração
# ---------------------------------------------------------------------------------------------------------------

def execucoes(args, fracao: float) -> int:
    """Nos tamanhos de 50% e 100% o E1 roda menos vezes (a fria e duas quentes), para a rodada caber numa noite."""
    return args.execucoes_grandes if fracao >= 0.5 else args.execucoes


def comando(tecnologia: str, fracoes: list[float], execucoes: int, execucoes_grandes: int) -> list[str]:
    base = [__file__, "tarefa", "--tecnologia", tecnologia, "--fracoes", ",".join(map(str, fracoes)),
            "--execucoes", str(execucoes), "--execucoes-grandes", str(execucoes_grandes)]
    if tecnologia == "spark-local":
        return ["spark-submit", "--master", "local[12]", "--driver-memory", "4g",
                "--conf", "spark.sql.shuffle.partitions=48", *base]
    if tecnologia == "spark-yarn":
        return ["spark-submit", *base]
    return [sys.executable, *base]


def rodar_vigiado(cmd: list[str], limite_bytes: int | None, limite_s: float) -> str:
    """Roda o filho e o encerra se passar do limite de memória (RSS somada com os netos) ou de tempo."""
    import psutil
    proc = subprocess.Popen(cmd, cwd=RAIZ)
    p = psutil.Process(proc.pid)
    inicio = time.time()
    while proc.poll() is None:
        time.sleep(0.5)
        try:
            rss = p.memory_info().rss + sum(c.memory_info().rss for c in p.children(recursive=True))
        except psutil.Error:
            continue
        if limite_bytes and rss > limite_bytes:
            proc.kill()
            proc.wait()
            return f"memória acima de {limite_bytes / 2**30:.0f} GB ({rss / 2**30:.1f} GB)"
        if time.time() - inicio > limite_s:
            proc.kill()
            proc.wait()
            return "limite de tempo"
    return "" if proc.returncode == 0 else f"saiu com código {proc.returncode}"


def orquestrar(args) -> None:
    copiar_silver()
    meses = meses_disponiveis()
    total = sum(m["linhas"] for m in meses)
    fracoes = [float(f) for f in args.fracoes.split(",")] if args.fracoes else FRACOES
    for tecnologia in args.tecnologias.split(","):
        print(f"--- {NOMES[tecnologia]}", flush=True)
        if tecnologia != "pandas":
            # um processo para todos os tamanhos; o limite de 30 min por execução fica dentro do processo
            erro = rodar_vigiado(comando(tecnologia, fracoes, args.execucoes, args.execucoes_grandes), None,
                                 limite_s=sum(execucoes(args, f) for f in fracoes) * LIMITE_S)
            if erro:
                print(f"{NOMES[tecnologia]}: {erro}", flush=True)
            continue
        # pandas: um processo por tamanho, vigiado; depois da primeira falha de memória os maiores nem rodam
        falhou = ""
        for fracao in fracoes:
            escolhidos = escolher(meses, fracao)
            tamanho = rotulo(fracao, escolhidos, total)
            if falhou:
                registrar(experimento="E1", tecnologia="pandas", variacao="agregado mês × UF", tamanho=tamanho,
                          execucao=1, fria=True, status="falha", erro=f"não executado: {falhou} num tamanho menor",
                          bytes_disco=sum(m["bytes"] for m in escolhidos))
                continue
            erro = rodar_vigiado(comando("pandas", [fracao], args.execucoes, args.execucoes_grandes), LIMITE_PANDAS,
                                 limite_s=execucoes(args, fracao) * LIMITE_S)
            if erro:
                falhou = erro
                registrar(experimento="E1", tecnologia="pandas", variacao="agregado mês × UF", tamanho=tamanho,
                          execucao=1, fria=True, status="limite" if "tempo" in erro else "falha",
                          erro=f"processo encerrado: {erro}", memoria_max_mb=round(LIMITE_PANDAS / 2**20),
                          bytes_disco=sum(m["bytes"] for m in escolhidos))
                print(f"pandas {tamanho}: {erro}", flush=True)


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="E1: tempo × tamanho dos dados")
    parser.add_argument("modo", nargs="?", default="orquestrar", choices=["orquestrar", "tarefa", "copiar"])
    parser.add_argument("--tecnologias", default=",".join(TECNOLOGIAS))
    parser.add_argument("--tecnologia")
    parser.add_argument("--fracoes")
    parser.add_argument("--execucoes", type=int, default=5)
    parser.add_argument("--execucoes-grandes", type=int, default=3, help="execuções nos tamanhos de 50%% e 100%%")
    args = parser.parse_args()
    if args.modo == "copiar":
        copiar_silver()
    elif args.modo == "tarefa":
        executar_tarefa(args)
    else:
        inicio = time.time()
        orquestrar(args)
        print(f"E1 terminado em {(time.time() - inicio) / 60:.0f} min ({agora()})")


if __name__ == "__main__":
    main()
