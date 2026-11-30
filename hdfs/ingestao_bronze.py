"""Ingestão na camada bronze do HDFS (Etapa 1 da Parte 2).

A coleta da Parte 1 (src/coleta.py) baixa cada mês do Portal da Transparência e converte o CSV para Parquet com todas
as colunas como texto, sem alterar nenhum valor. Este script leva esses arquivos para o HDFS e acrescenta a data de
ingestão (o arquivo de origem já vem em `_arquivo_origem`). Os 27 arquivos de cada mês (um por UF, ~6 MB cada) viram
um arquivo por base e mês (~170 MB), para não encher o HDFS de arquivos menores que o bloco de 128 MB.

Comandos, dentro do contêiner jupyter (`docker compose exec jupyter python hdfs/ingestao_bronze.py ...`):

    baixar --periodos 202507          busca no Portal os meses que faltam na bronze local (usa src/coleta.py)
    pagamentos [--periodos ...]       bronze local -> /datalake/bronze/bolsa_familia/ano=AAAA/base=.../periodo=AAAAMM
    csv-originais [--periodos ...]    CSV originais (como vêm do Portal) -> /datalake/bronze/bolsa_familia_csv/
    referencias                       IBGE, SIAFI e demais fontes de data/bronze/referencias -> /datalake/bronze/referencias
    replicar --fator 2                muda o fator de replicação da bronze
    fsck                              hdfs fsck e dfsadmin -report, com resumo em data/metadados/hdfs_fsck_resumo.csv
"""

from __future__ import annotations

import argparse
import re
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from spark.comum import (BRONZE, BRONZE_CSV, ESQUEMA_BRONZE_LOCAL, FASES, LAKE, RAIZ, REFERENCIAS,  # noqa: E402
                         anexar_csv, cronometro, existe, periodos_entre, sessao, tamanho_bytes)

BRONZE_LOCAL = RAIZ / "data" / "bronze"
METADADOS = RAIZ / "data" / "metadados"
CSV_PADRAO = {"202003": "bolsa_familia_pagamentos", "202112": "auxilio_brasil", "202511": "novo_bolsa_familia"}
FUSO = ZoneInfo("America/Sao_Paulo")


def hdfs(*args: str, entrada=None, capturar: bool = False) -> subprocess.CompletedProcess:
    return subprocess.run(["hdfs", *args], input=entrada, check=True, text=capturar, capture_output=capturar)


def arquivos_locais(base: str, periodo: str) -> list[Path]:
    pasta = BRONZE_LOCAL / base / base
    return sorted(pasta.glob(f"ano=*/uf_sigla=*/{periodo}.parquet")) + sorted(
        pasta.glob(f"ano=*/uf_sigla=*/{periodo}_[0-9]*.parquet"))


def periodos_locais() -> list[tuple[str, str]]:
    """(base, periodo) presentes na bronze local, dentro da janela de cada fase."""
    pares = set()
    for base, (_, inicio, fim) in FASES.items():
        for arq in (BRONZE_LOCAL / base / base).glob("ano=*/uf_sigla=*/*.parquet"):
            per = arq.stem.split("_")[0]
            if re.fullmatch(r"\d{6}", per) and inicio <= per <= fim:
                pares.add((base, per))
    return sorted(pares, key=lambda x: (x[1], x[0]))


def escolher(pares: list[tuple[str, str]], args) -> list[tuple[str, str]]:
    if args.periodos:
        alvo = set(p.strip() for p in args.periodos.split(","))
        return [x for x in pares if x[1] in alvo]
    if args.inicio or args.fim:
        ini, fim = (args.inicio or "201901").ljust(6, "0"), (args.fim or "999912").ljust(6, "9")
        return [x for x in pares if ini <= x[1] <= fim]
    return pares


# ---------------------------------------------------------------------------------------------------------------
# pagamentos: bronze local (Parquet-texto) -> HDFS
# ---------------------------------------------------------------------------------------------------------------

def ingerir_mes(spark, base: str, periodo: str, refazer: bool) -> dict | None:
    import pyarrow.parquet as pq
    from pyspark.sql import functions as F

    destino = f"{BRONZE}/ano={periodo[:4]}/base={base}/periodo={periodo}"
    if existe(spark, f"{destino}/_SUCCESS") and not refazer:
        return None
    arquivos = arquivos_locais(base, periodo)
    linhas_origem = sum(pq.ParquetFile(a).metadata.num_rows for a in arquivos)
    bytes_origem = sum(a.stat().st_size for a in arquivos)
    agora = datetime.now(FUSO).replace(microsecond=0)
    with cronometro() as t:
        df = (spark.read.schema(ESQUEMA_BRONZE_LOCAL).parquet(*[f"file://{a.as_posix()}" for a in arquivos])
              .select(*ESQUEMA_BRONZE_LOCAL.fieldNames()))  # só as colunas do arquivo, sem as pastas locais (uf_sigla)
        (df.withColumn("_data_ingestao", F.lit(agora).cast("timestamp"))
           .coalesce(1)
           .write.mode("overwrite").parquet(destino))
    linhas_hdfs = spark.read.parquet(destino).count()  # contagem pelos rodapés do Parquet
    if linhas_hdfs != linhas_origem:
        raise RuntimeError(f"{base} {periodo}: {linhas_origem} linhas na origem e {linhas_hdfs} no HDFS")
    return {"base": base, "periodo": periodo, "arquivos_origem": len(arquivos), "linhas_origem": linhas_origem,
            "bytes_origem": bytes_origem, "caminho_hdfs": destino.removeprefix(LAKE.rsplit("/datalake", 1)[0]),
            "linhas_hdfs": linhas_hdfs, "bytes_hdfs": tamanho_bytes(spark, destino),
            "data_ingestao": agora.isoformat(), "segundos": round(t(), 1)}


def cmd_pagamentos(args) -> None:
    pares = escolher(periodos_locais(), args)
    if not pares:
        raise SystemExit("Nenhum mês da bronze local no recorte pedido (use `baixar` antes).")
    spark = sessao("ingestao-bronze", local=True, hive=False, conf={
        "spark.driver.memory": args.memoria, "spark.sql.parquet.compression.codec": "zstd",
        "spark.sql.files.maxRecordsPerFile": 0, "spark.ui.port": 4041})
    print(f"Ingerindo {len(pares)} base × mês na bronze do HDFS ({args.paralelos} em paralelo)", flush=True)
    manifesto = METADADOS / "ingestao_hdfs.csv"
    feitos = 0
    with ThreadPoolExecutor(max_workers=args.paralelos) as pool:
        tarefas = {pool.submit(ingerir_mes, spark, b, p, args.refazer): (b, p) for b, p in pares}
        for tarefa in as_completed(tarefas):
            b, p = tarefas[tarefa]
            linha = tarefa.result()
            if linha is None:
                print(f"  {p} {b}: já está no HDFS (use --refazer para gravar de novo)", flush=True)
                continue
            anexar_csv(manifesto, linha)
            feitos += 1
            print(f"  {p} {b}: {linha['linhas_hdfs']:,} linhas, {linha['bytes_hdfs'] / 2**20:,.0f} MB, "
                  f"{linha['segundos']} s", flush=True)
    spark.stop()
    print(f"Pronto: {feitos} gravados. Manifesto em {manifesto.relative_to(RAIZ)}")


# ---------------------------------------------------------------------------------------------------------------
# csv-originais: ZIP do Portal -> CSV original no HDFS (sem converter nada)
# ---------------------------------------------------------------------------------------------------------------

def cmd_csv_originais(args) -> None:
    sys.path.insert(0, str(RAIZ / "src"))
    import catalogo
    import portal
    from conversao import _MembroZip, membros_csv

    pedidos = args.periodos.split(",") if args.periodos else list(CSV_PADRAO)
    pasta_tmp = RAIZ / "data" / "_tmp" / "csv_originais"
    pasta_tmp.mkdir(parents=True, exist_ok=True)
    for periodo in pedidos:
        base = CSV_PADRAO.get(periodo) or next(b for b, (_, i, f) in FASES.items() if i <= periodo <= f)
        print(f"{periodo} {base}: baixando o ZIP do Portal", flush=True)
        res = portal.baixar(catalogo.BASES[base], periodo, pasta_tmp)
        if res.status != "ok":
            print(f"  falhou ({res.status}): {res.erro}", flush=True)
            continue
        try:
            membros = membros_csv(res.caminho) if res.tipo == "zip" else []
            for info, nome in membros:
                destino = f"{BRONZE_CSV}/ano={periodo[:4]}/base={base}/{nome}"
                hdfs("dfs", "-mkdir", "-p", destino.rsplit("/", 1)[0])
                with _MembroZip(res.caminho, info) as origem:
                    proc = subprocess.Popen(["hdfs", "dfs", "-put", "-f", "-", destino], stdin=subprocess.PIPE)
                    shutil.copyfileobj(origem, proc.stdin, 8 * 1024 * 1024)
                    proc.stdin.close()
                    if proc.wait() != 0:
                        raise RuntimeError(f"hdfs dfs -put falhou para {destino}")
                tamanho = int(hdfs("dfs", "-du", "-s", destino, capturar=True).stdout.split()[0])
                anexar_csv(METADADOS / "ingestao_hdfs_csv.csv", {
                    "base": base, "periodo": periodo, "arquivo": nome, "url": res.url_final or res.url,
                    "sha256_zip": res.sha256, "bytes_zip": res.bytes, "bytes_csv": tamanho,
                    "caminho_hdfs": destino.split("namenode:9000", 1)[-1],
                    "data_ingestao": datetime.now(FUSO).replace(microsecond=0).isoformat()})
                print(f"  {nome}: {tamanho / 2**30:.2f} GB no HDFS", flush=True)
        finally:
            Path(res.caminho).unlink(missing_ok=True)


# ---------------------------------------------------------------------------------------------------------------
# referencias, replicar, fsck, baixar
# ---------------------------------------------------------------------------------------------------------------

def cmd_referencias(args) -> None:
    origem = BRONZE_LOCAL / "referencias"
    destino = REFERENCIAS.split("namenode:9000", 1)[-1]
    hdfs("dfs", "-mkdir", "-p", destino)
    for item in sorted(origem.iterdir()):
        hdfs("dfs", "-put", "-f", str(item), destino)
        print(f"  {item.name}", flush=True)
    print(hdfs("dfs", "-du", "-s", "-h", destino, capturar=True).stdout.strip())


def cmd_replicar(args) -> None:
    caminho = args.caminho or BRONZE.split("namenode:9000", 1)[-1]
    with cronometro() as t:
        hdfs("dfs", "-setrep", "-w", str(args.fator), caminho)
    print(f"Fator {args.fator} aplicado em {caminho} ({t():.0f} s)")


def cmd_fsck(args) -> None:
    caminho = args.caminho or "/datalake/bronze"
    saida = hdfs("fsck", caminho, "-files", "-blocks", "-locations", capturar=True).stdout
    relatorio = hdfs("dfsadmin", "-report", capturar=True).stdout
    pasta = RAIZ / "hdfs"
    (pasta / "fsck_bronze.txt").write_text(saida, encoding="utf-8")
    (pasta / "dfsadmin_report.txt").write_text(relatorio, encoding="utf-8")

    resumo = {"caminho": caminho, "data": datetime.now(FUSO).replace(microsecond=0).isoformat()}
    campos = {"Total size": "bytes_total", "Total files": "arquivos", "Total blocks (validated)": "blocos",
              "Minimally replicated blocks": "blocos_min_replicados", "Under-replicated blocks": "blocos_sub_replicados",
              "Default replication factor": "fator_padrao", "Average block replication": "replicacao_media",
              "Number of data-nodes": "datanodes", "Missing blocks": "blocos_faltando", "Corrupt blocks": "blocos_corrompidos"}
    # o fsck do Hadoop 3 repete "Total size" e "Total files" na seção de erasure coding (zerada): vale a primeira
    for linha in saida.splitlines():
        for rotulo, chave in campos.items():
            if linha.strip().startswith(rotulo + ":") and chave not in resumo:
                resumo[chave] = re.split(r":\s*", linha.strip(), maxsplit=1)[1].split(" ")[0].strip("()")
    resumo["saudavel"] = "is HEALTHY" in saida
    # distribuição das réplicas por DataNode
    por_no: dict[str, int] = {}
    for ip in re.findall(r"DatanodeInfoWithStorage\[([\d.]+):\d+", saida):
        por_no[ip] = por_no.get(ip, 0) + 1
    resumo["replicas_por_datanode"] = "; ".join(f"{ip}={n}" for ip, n in sorted(por_no.items()))
    anexar_csv(METADADOS / "hdfs_fsck_resumo.csv", resumo)
    for chave, valor in resumo.items():
        print(f"{chave:>24}: {valor}")


def cmd_baixar(args) -> None:
    """Busca no Portal (com o script da Parte 1) os meses que ainda não estão na bronze local."""
    pedidos = args.periodos.split(",") if args.periodos else periodos_entre(args.inicio or "201901", args.fim or "202609")
    for periodo in pedidos:
        for base, (_, inicio, fim) in FASES.items():
            if not (inicio <= periodo <= fim) or arquivos_locais(base, periodo):
                continue
            print(f"{periodo} {base}: baixando do Portal", flush=True)
            subprocess.run([sys.executable, str(RAIZ / "src" / "coleta.py"), "baixar", "--bases", base,
                            "--inicio", periodo, "--fim", periodo, "--remover-nomes"], check=True, cwd=RAIZ)


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="Ingestão na bronze do HDFS")
    sub = parser.add_subparsers(dest="comando", required=True)

    def recorte(sp):
        sp.add_argument("--periodos", help="lista AAAAMM separada por vírgula")
        sp.add_argument("--inicio", help="AAAA ou AAAAMM")
        sp.add_argument("--fim", help="AAAA ou AAAAMM")

    sp = sub.add_parser("pagamentos")
    recorte(sp)
    sp.add_argument("--refazer", action="store_true")
    sp.add_argument("--paralelos", type=int, default=4, help="meses gravados ao mesmo tempo (padrão 4)")
    sp.add_argument("--memoria", default="2g", help="memória do driver local (padrão 2g)")
    sp = sub.add_parser("csv-originais")
    sp.add_argument("--periodos", help="padrão: 202003,202112,202511 (um mês por base)")
    sub.add_parser("referencias")
    sp = sub.add_parser("replicar")
    sp.add_argument("--fator", type=int, default=2)
    sp.add_argument("--caminho")
    sp = sub.add_parser("fsck")
    sp.add_argument("--caminho")
    sp = sub.add_parser("baixar")
    recorte(sp)

    args = parser.parse_args()
    {"pagamentos": cmd_pagamentos, "csv-originais": cmd_csv_originais, "referencias": cmd_referencias,
     "replicar": cmd_replicar, "fsck": cmd_fsck, "baixar": cmd_baixar}[args.comando](args)


if __name__ == "__main__":
    main()
