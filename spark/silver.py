"""Silver em PySpark (Etapa 2 da Parte 2): as regras do log de limpeza da Parte 1 (src/limpeza.py) sobre a bronze do
HDFS. Grava /datalake/silver/pagamentos/ano=AAAA/mes=MM, um registro por pagamento, e as mesmas contagens do log em
/datalake/silver/_contagens, para conferir mês a mês com a Parte 1.

Uso, no contêiner jupyter:

    spark-submit spark/silver.py --periodos 202111,202507     meses escolhidos
    spark-submit spark/silver.py --lote 3                      todos os meses da bronze, 3 por job
    spark-submit spark/silver.py --validar                     compara com a Parte 1 (reports/validacao_silver.md)

As regras, na ordem da Parte 1:
 1. rótulos trocados: no arquivo de nov/2021 do Bolsa Família, a coluna "MÊS REFERÊNCIA" é que vale o mês do arquivo;
 2. mês publicado em duas bases (nov/2021): fica o programa mais novo e, do mais antigo, só as famílias (NIS e mês de
    referência) que não estão no mais novo;
 3. duplicados exatos saem (linhas sem NIS ficam todas);
 4. mesmo NIS e mês de referência mais de uma vez no mês: fica, com a marca chave_repetida (função de janela);
 5. tipos, nomes em snake_case, município do IBGE pelo código SIAFI (broadcast join) e as marcas (Spark SQL).
"""

from __future__ import annotations

import argparse
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from pyspark import StorageLevel  # noqa: E402
from pyspark.sql import Window  # noqa: E402
from pyspark.sql import functions as F  # noqa: E402

from spark.comum import (BRONZE, COL_COMP, COL_REF, ESQUEMA_BRONZE, FASES, RAIZ, REFERENCIAS, SILVER,  # noqa: E402
                         anexar_csv, cronometro, listar_periodos_bronze, sessao)

SAIDA = f"{SILVER}/pagamentos"
CONTAGENS = f"{SILVER}/_contagens"
ACENTOS = ("ÁÀÂÃÄÉÈÊËÍÌÎÏÓÒÔÕÖÚÙÛÜÇÑáàâãäéèêëíìîïóòôõöúùûüçñ",
           "AAAAAEEEEIIIIOOOOOUUUUCNaaaaaeeeeiiiiooooouuuucn")

# Spark SQL: tipos, município do IBGE e marcas (a parte da limpeza escrita em SQL)
SQL_TIPOS = """
SELECT /*+ BROADCAST(m) */
       CASE d.base WHEN 'bolsa_familia_pagamentos' THEN 'Bolsa Família'
                   WHEN 'auxilio_brasil' THEN 'Auxílio Brasil'
                   WHEN 'novo_bolsa_familia' THEN 'Novo Bolsa Família' END        AS fase,
       to_date(d.mes_competencia, 'yyyyMM')                                       AS mes_pagamento,
       to_date(d.mes_referencia, 'yyyyMM')                                        AS mes_referencia,
       CAST(d.m_comp - d.m_ref AS SMALLINT)                                       AS meses_atraso,
       m.uf, m.regiao, m.cod_municipio, m.municipio,
       TRY_CAST(d.nis AS BIGINT)                                                  AS nis,
       CAST(d.valor AS DECIMAL(10, 2))                                            AS valor,
       d.m_ref < d.m_comp                                                         AS retroativo,
       d.cpf IS NULL OR trim(d.cpf) = ''                                          AS cpf_ausente,
       d.nis IS NOT NULL AND d.n_chave > 1                                        AS chave_repetida,
       d.valor < 20 OR d.valor >= 3000                                            AS valor_extremo,
       d.nome_municipio                                                           AS nome_portal,
       CAST(substr(d.periodo, 1, 4) AS INT)                                       AS ano,
       substr(d.periodo, 5, 2)                                                    AS mes
FROM (
    SELECT *,
           -- texto fora do formato 1.234,56 vira nulo (ilegível), e não um número 10 ou 100 vezes maior
           CASE WHEN trim(valor_txt) RLIKE '^-?[0-9]{1,3}([.]?[0-9]{3})*,[0-9]{2}$'
                THEN CAST(replace(replace(trim(valor_txt), '.', ''), ',', '.') AS DECIMAL(14, 2)) END AS valor,
           TRY_CAST(substr(mes_competencia, 1, 4) AS INT) * 12 + TRY_CAST(substr(mes_competencia, 5, 2) AS INT) AS m_comp,
           TRY_CAST(substr(mes_referencia, 1, 4) AS INT) * 12 + TRY_CAST(substr(mes_referencia, 5, 2) AS INT) AS m_ref
    FROM dedup
) d
LEFT JOIN municipios m ON m.cod_siafi = d.cod_siafi
"""


def municipios(spark):
    """Código SIAFI (usado pelo Portal) -> código, nome, UF e região do IBGE."""
    siafi = spark.read.parquet(f"{REFERENCIAS}/municipios_siafi_ibge/municipios.parquet")
    loc = spark.read.parquet(f"{REFERENCIAS}/ibge_localidades_municipios/municipios.parquet")
    return (siafi.select(F.lpad("siafi_id", 4, "0").alias("cod_siafi"),
                         F.col("codigo_ibge").cast("int").alias("cod_municipio"))
            .join(loc.select(F.col("id_municipio").cast("int").alias("cod_municipio"),
                             F.col("nome").alias("municipio"), F.col("sigla_uf").alias("uf"), "regiao"),
                  "cod_municipio", "left"))


def piso(col_periodo):
    # piso legal por família no Auxílio Brasil (fora desse período não se aplica)
    return (F.when(col_periodo.between("202112", "202207"), 400)
             .when(col_periodo.between("202208", "202302"), 600).otherwise(0))


def processar_lote(spark, periodos: list[str], explicar: bool = False) -> list[dict]:
    bronze = spark.read.schema(ESQUEMA_BRONZE).parquet(BRONZE).where(F.col("periodo").isin(periodos))

    # 1) uma passada colunar: linhas e meses diferentes do mês do arquivo, por base e mês
    chk = (bronze.groupBy("base", "periodo").agg(
        F.count(F.lit(1)).alias("linhas"),
        F.sum((~F.col(COL_COMP).eqNullSafe(F.col("periodo"))).cast("long")).alias("comp_dif"),
        F.sum((~F.col(COL_REF).eqNullSafe(F.col("periodo"))).cast("long")).alias("ref_dif"),
        F.sum((F.col(COL_COMP) != F.col(COL_REF)).cast("long")).alias("comp_ref_dif")).collect())
    n = defaultdict(lambda: defaultdict(int))
    trocados, bases_do_mes = set(), defaultdict(list)
    for r in chk:
        n[r.periodo]["linhas_bronze"] += r.linhas
        bases_do_mes[r.periodo].append(r.base)
        if r.comp_dif and not r.ref_dif:
            trocados.add((r.base, r.periodo))
            n[r.periodo]["rotulos_trocados"] += r.linhas
            n[r.periodo]["meses_alterados_pela_troca"] += r.comp_ref_dif or 0
            print(f"  {r.periodo} {r.base}: rótulos de competência e referência trocados; colunas invertidas")

    # 2) colunas padronizadas, com a troca onde ela foi detectada
    troca = F.lit(False)
    for base, per in trocados:
        troca = troca | ((F.col("base") == base) & (F.col("periodo") == per))
    std = bronze.select(
        "base", "periodo",
        F.when(troca, F.col(COL_REF)).otherwise(F.col(COL_COMP)).alias("mes_competencia"),
        F.when(troca, F.col(COL_COMP)).otherwise(F.col(COL_REF)).alias("mes_referencia"),
        F.col("UF").alias("uf_portal"), F.col("CÓDIGO MUNICÍPIO SIAFI").alias("cod_siafi"),
        F.col("NOME MUNICÍPIO").alias("nome_municipio"), F.col("CPF FAVORECIDO").alias("cpf"),
        F.col("NIS FAVORECIDO").alias("nis"), F.col("VALOR PARCELA").alias("valor_txt"))

    # 3) mês em duas bases: do programa mais antigo, só o que não está no mais novo (DataFrame API, left anti join)
    ordem = list(FASES)
    juntas = std
    for per, bases in bases_do_mes.items():
        if len(bases) < 2:
            continue
        bases = sorted(bases, key=ordem.index, reverse=True)
        nova, antigas = bases[0], bases[1:]
        chaves = std.where((F.col("periodo") == per) & (F.col("base") == nova)).select("nis", "mes_referencia")
        restantes = (std.where((F.col("periodo") == per) & F.col("base").isin(antigas))
                        .join(chaves, ["nis", "mes_referencia"], "left_anti"))
        juntas = (juntas.where(~((F.col("periodo") == per) & F.col("base").isin(antigas)))
                        .unionByName(restantes))
    for r in juntas.groupBy("periodo").count().collect():
        n[r.periodo]["repetidas_entre_bases"] = n[r.periodo]["linhas_bronze"] - r["count"]
        n[r.periodo]["_linhas_juntas"] = r["count"]

    # 4) duplicados exatos e chave repetida com uma troca de dados só: a partição por (periodo, nis) já serve ao
    #    dropDuplicates (todas as colunas) e à janela (periodo, nis, mes_referencia). Linhas sem NIS recebem uma
    #    marca única para nunca serem tratadas como duplicadas, como na Parte 1.
    colunas = ["base", "periodo", "mes_competencia", "mes_referencia", "uf_portal", "cod_siafi", "nome_municipio",
               "cpf", "nis", "valor_txt"]
    dedup = (juntas.withColumn("_unico", F.when(F.col("nis").isNull(), F.monotonically_increasing_id()))
                   .repartition("periodo", "nis")
                   .dropDuplicates(colunas + ["_unico"])
                   .withColumn("n_chave", F.count(F.lit(1)).over(
                       Window.partitionBy("periodo", "nis", "mes_referencia"))))

    # 5) tipos, município do IBGE e marcas, em Spark SQL
    dedup.createOrReplaceTempView("dedup")
    municipios(spark).createOrReplaceTempView("municipios")
    limpo = spark.sql(SQL_TIPOS)
    if explicar:
        import contextlib
        import io
        buffer = io.StringIO()
        with contextlib.redirect_stdout(buffer):
            limpo.explain(mode="formatted")
        (RAIZ / "reports" / "plano_silver.txt").write_text(buffer.getvalue(), encoding="utf-8")
        print("  plano de execução salvo em reports/plano_silver.txt")
    limpo = limpo.persist(StorageLevel.MEMORY_AND_DISK)

    (limpo.drop("nome_portal")
          .repartition("ano", "mes")                 # um arquivo por mês
          .sortWithinPartitions("uf", "cod_municipio")  # ordenado: estatísticas por UF úteis para pular blocos
          .write.mode("overwrite").partitionBy("ano", "mes").parquet(SAIDA))

    # 6) contagens do log de limpeza, a partir da silver em cache
    sem_acento = lambda c: F.upper(F.translate(F.col(c), *ACENTOS))  # noqa: E731
    periodo = F.concat(F.col("ano").cast("string"), F.col("mes"))
    ag = limpo.groupBy(periodo.alias("periodo")).agg(
        F.count(F.lit(1)).alias("linhas_silver"),
        F.sum(F.col("nis").isNull().cast("long")).alias("nis_ausente"),
        F.sum(F.col("cpf_ausente").cast("long")).alias("cpf_ausente"),
        F.sum(F.col("chave_repetida").cast("long")).alias("chave_repetida"),
        F.sum(F.col("retroativo").cast("long")).alias("retroativo"),
        F.sum(F.col("valor_extremo").cast("long")).alias("valor_extremo"),
        F.sum(F.col("cod_municipio").isNull().cast("long")).alias("sem_codigo_ibge"),
        F.sum((sem_acento("municipio") != sem_acento("nome_portal")).cast("long")).alias("nome_diferente_do_ibge"),
        F.sum(F.col("valor").isNull().cast("long")).alias("valor_ilegivel"),
        F.sum(((F.col("fase") == "Auxílio Brasil") & (F.col("meses_atraso") == 0)
               & (F.col("valor") < piso(F.concat(F.col("ano").cast("string"), F.col("mes"))))).cast("long"))
         .alias("abaixo_do_piso"),
        F.sum(F.col("valor")).alias("valor_total"),
        F.countDistinct("nis").alias("familias")).collect()
    dois = (limpo.where(F.col("nis").isNotNull())
                 .groupBy(periodo.alias("periodo"), "nis").agg(F.countDistinct("cod_municipio").alias("k"))
                 .where("k > 1").groupBy("periodo").count().collect())
    limpo.unpersist()

    for r in ag:
        d = r.asDict()
        per = d.pop("periodo")
        n[per].update(d)
        n[per]["duplicadas_exatas"] = n[per].pop("_linhas_juntas") - d["linhas_silver"]
    for r in dois:
        n[r.periodo]["nis_em_dois_municipios"] = r["count"]
    linhas = []
    ordem_campos = ["periodo", "linhas_bronze", "rotulos_trocados", "meses_alterados_pela_troca",
                    "repetidas_entre_bases", "duplicadas_exatas", "linhas_silver", "nis_ausente", "cpf_ausente",
                    "chave_repetida", "retroativo", "valor_extremo", "sem_codigo_ibge", "nome_diferente_do_ibge",
                    "valor_ilegivel", "abaixo_do_piso", "nis_em_dois_municipios", "familias", "valor_total"]
    for per in sorted(n):
        linha = {c: n[per].get(c, 0) for c in ordem_campos[1:]}
        linha["periodo"] = per
        linha["valor_total"] = float(linha["valor_total"] or 0)
        linhas.append({c: linha[c] for c in ordem_campos})
    (spark.createDataFrame(linhas).write.mode("overwrite").partitionBy("periodo").parquet(CONTAGENS))
    return linhas


def validar(spark) -> None:
    """Compara as contagens e os totais da silver do Spark com os da Parte 1 (DuckDB)."""
    import pandas as pd

    spark_n = spark.read.parquet(CONTAGENS).toPandas()
    spark_n["periodo"] = spark_n["periodo"].astype(str)
    p1 = pd.concat(pd.read_parquet(a) for a in sorted((RAIZ / "data" / "silver" / "_contagens").glob("*.parquet")))
    p1["periodo"] = p1["periodo"].astype(str)
    gold1 = pd.read_parquet(RAIZ / "data" / "gold" / "brasil_mes.parquet")
    gold1["periodo"] = pd.to_datetime(gold1["mes"]).dt.strftime("%Y%m")
    p1 = p1.merge(gold1[["periodo", "familias", "valor_total"]], on="periodo", how="left")

    comuns = sorted(set(spark_n["periodo"]) & set(p1["periodo"]))
    campos = [c for c in p1.columns if c != "periodo" and c in spark_n.columns]
    a = spark_n.set_index("periodo").loc[comuns, campos].astype(float)
    b = p1.set_index("periodo").loc[comuns, campos].astype(float)
    dif = (a - b).round(2)
    divergentes = dif[(dif != 0).any(axis=1)]

    silver = spark.read.parquet(SAIDA)
    nulos = silver.select([F.sum(F.col(c).isNull().cast("long")).alias(c) for c in silver.columns]).toPandas().T
    nulos.columns = ["nulos"]
    nulos["%"] = (100 * nulos["nulos"] / max(int(a["linhas_silver"].sum()), 1)).round(3)

    linhas = ["# Validação da silver (Spark × Parte 1)", "",
              f"Meses comparados: {len(comuns)}. Campos comparados: {', '.join(campos)}.", "",
              f"Totais da silver do Spark: {int(a['linhas_silver'].sum()):,} linhas e R$ "
              f"{a['valor_total'].sum():,.2f}; na Parte 1: {int(b['linhas_silver'].sum()):,} linhas e R$ "
              f"{b['valor_total'].sum():,.2f}.".replace(",", "X").replace(".", ",").replace("X", "."), ""]
    if divergentes.empty:
        linhas.append("Todos os campos batem em todos os meses comparados.")
    else:
        linhas += [f"{len(divergentes)} mês(es) com diferença (Spark − Parte 1):", "",
                   divergentes.loc[:, (divergentes != 0).any()].to_markdown()]
    linhas += ["", "## Contagens por mês (Spark)", "", a.round(0).astype("int64").to_markdown(),
               "", "## Nulos por coluna na silver", "", nulos.to_markdown()]
    destino = RAIZ / "reports" / "validacao_silver.md"
    destino.write_text("\n".join(linhas) + "\n", encoding="utf-8")
    print("\n".join(linhas[:8]))
    print(f"Relatório em {destino.relative_to(RAIZ)}")


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="Silver em PySpark")
    parser.add_argument("--periodos", help="AAAAMM separados por vírgula (padrão: todos os da bronze)")
    parser.add_argument("--lote", type=int, default=1, help="meses por job (padrão 1)")
    parser.add_argument("--explicar", action="store_true", help="salva o plano de execução do primeiro lote")
    parser.add_argument("--validar", action="store_true", help="só compara com a Parte 1")
    args = parser.parse_args()

    spark = sessao("silver", hive=False, conf={
        "spark.sql.sources.partitionOverwriteMode": "dynamic",
        "spark.sql.files.maxPartitionBytes": "64m"})
    if args.validar:
        validar(spark)
        spark.stop()
        return

    disponiveis = sorted({p for _, p in listar_periodos_bronze(spark)})
    periodos = [p.strip() for p in args.periodos.split(",")] if args.periodos else disponiveis
    faltam = [p for p in periodos if p not in disponiveis]
    if faltam:
        print(f"Fora da bronze do HDFS (rode a ingestão antes): {', '.join(faltam)}")
    periodos = [p for p in periodos if p in disponiveis]
    executores = spark.conf.get("spark.executor.instances", "?")
    for i in range(0, len(periodos), args.lote):
        lote = periodos[i:i + args.lote]
        with cronometro() as t:
            linhas = processar_lote(spark, lote, explicar=args.explicar and i == 0)
        segundos = round(t(), 1)
        total = sum(x["linhas_silver"] for x in linhas)
        anexar_csv(RAIZ / "data" / "metadados" / "silver_spark_tempos.csv", {
            "periodos": " ".join(lote), "linhas_silver": total, "segundos": segundos,
            "executores": executores, "nucleos_por_executor": spark.conf.get("spark.executor.cores", "?"),
            "memoria_executor": spark.conf.get("spark.executor.memory", "?"), "app": spark.sparkContext.applicationId})
        for x in linhas:
            print(f"{x['periodo']}: {x['linhas_bronze']:,} na bronze -> {x['linhas_silver']:,} na silver "
                  f"(entre bases {x['repetidas_entre_bases']:,}, duplicadas {x['duplicadas_exatas']:,}, "
                  f"chave repetida {x['chave_repetida']:,})", flush=True)
        print(f"  lote {' '.join(lote)} em {segundos} s", flush=True)
    spark.stop()


if __name__ == "__main__":
    main()
