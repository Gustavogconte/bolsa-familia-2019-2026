"""Gold em PySpark (Etapa 3 da Parte 2): data warehouse em esquema estrela sobre a silver, agregados e catálogo Hive.

Processo de negócio: pagamento mensal do benefício de transferência de renda. Grão da fato: uma parcela paga a uma
família num mês (uma linha da silver). Dimensões: tempo (no papel de mês do pagamento e de mês de referência),
município (geografia e indicadores do Censo 2022), programa, situação da parcela (marcas da limpeza) e faixa de valor.

Uso, no contêiner jupyter (cada passo grava em /datalake/gold e registra as tabelas no banco `dw` do catálogo):

    spark-submit spark/gold.py dimensoes                    dimensões e população por município e ano
    spark-submit spark/gold.py fato [--periodos ...]        fato_pagamento, a partir da silver
    spark-submit spark/gold.py agregados [--lote 3]         município, UF e Brasil por mês
    spark-submit spark/gold.py dinamica [--baldes 8]        entradas, saídas e retornos de famílias (janela)
    spark-submit spark/gold.py socio                        UF × ano com pobreza e município × ano
    spark-submit spark/gold.py recorte [--fracao 3000]      amostra de famílias para o Supabase e o MongoDB
    spark-submit spark/gold.py validar                      compara os agregados com a gold da Parte 1
    spark-submit spark/gold.py tudo                         todos os passos, na ordem
"""

from __future__ import annotations

import argparse
import itertools
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from pyspark import StorageLevel  # noqa: E402
from pyspark.sql import DataFrame, Window  # noqa: E402
from pyspark.sql import functions as F  # noqa: E402

from spark.comum import GOLD, RAIZ, REFERENCIAS, SILVER, anexar_csv, cronometro, sessao, tamanho_bytes  # noqa: E402

SILVER_PAG = f"{SILVER}/pagamentos"
NOMES_MES = ["janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho", "agosto", "setembro", "outubro",
             "novembro", "dezembro"]
PROGRAMAS = [  # sk, programa, base do Portal, início, fim, lei, piso legal por família
    (1, "Bolsa Família", "bolsa_familia_pagamentos", "2003-10-01", "2021-10-31", "Lei 10.836/2004", None),
    (2, "Auxílio Brasil", "auxilio_brasil", "2021-11-01", "2023-02-28", "Lei 14.284/2021",
     "R$ 400 de dez/2021 a jul/2022 e R$ 600 de ago/2022 a fev/2023, com o benefício extraordinário"),
    (3, "Novo Bolsa Família", "novo_bolsa_familia", "2023-03-01", None, "Lei 14.601/2023",
     "R$ 600 por família, mais os adicionais por criança, gestante e nutriz"),
]
FAIXAS_VALOR = [  # sk, faixa, limite inferior (inclusive), limite superior (exclusive)
    (1, "até R$ 49,99", None, 50), (2, "R$ 50 a 99,99", 50, 100), (3, "R$ 100 a 199,99", 100, 200),
    (4, "R$ 200 a 399,99", 200, 400), (5, "R$ 400 a 599,99", 400, 600), (6, "R$ 600 a 799,99", 600, 800),
    (7, "R$ 800 a 999,99", 800, 1000), (8, "R$ 1.000 a 2.999,99", 1000, 3000), (9, "R$ 3.000 ou mais", 3000, None),
]
MARCAS = ["retroativo", "chave_repetida", "valor_extremo", "cpf_ausente", "nis_ausente"]  # bits de sk_situacao
PORTES = [(10_000, "até 10 mil"), (50_000, "10 mil a 50 mil"), (100_000, "50 mil a 100 mil"),
          (500_000, "100 mil a 500 mil"), (None, "mais de 500 mil")]
COMENTARIOS = {
    "dim_tempo": "Dimensão de tempo, um mês por linha (jan/2018 a set/2026), com IPCA e piso do Auxílio Brasil",
    "dim_municipio": "Dimensão geográfica: município, UF e região do IBGE, porte e renda do Censo 2022",
    "dim_programa": "Dimensão do programa: Bolsa Família, Auxílio Brasil e Novo Bolsa Família",
    "dim_situacao": "Dimensão de marcas da limpeza (junk dimension): 5 marcas, 32 combinações",
    "dim_faixa_valor": "Dimensão de faixas do valor da parcela",
    "fato_pagamento": "Fato: uma parcela paga a uma família num mês (grão da silver), particionada por ano e mês",
    "populacao_municipio_ano": "População por município e ano (2022 e 2023 interpolados entre 2021 e 2024)",
    "agg_municipio_mes": "Agregado: famílias, valores e taxa por 100 mil habitantes, por município e mês",
    "agg_uf_mes": "Agregado: famílias, valores e taxa por 100 mil habitantes, por UF e mês",
    "agg_brasil_mes": "Agregado: famílias e valores nominais e reais por mês, Brasil",
    "agg_dinamica_mes": "Agregado: famílias que entram, voltam, permanecem e saem, por UF e mês",
    "agg_saidas_perfil": "Agregado: perfil das famílias que saem (tempo no programa e valor), por UF e mês da saída",
    "agg_uf_ano": "Agregado: cobertura média anual por UF com a pobreza da PNAD Contínua (ODS 1.1.1 e 1.2.1)",
    "agg_municipio_ano": "Agregado: cobertura e valores médios anuais por município",
    "fato_pagamento_recorte": "Recorte da fato para a camada de serviço: amostra de famílias pelo hash do id_familia",
}
PARTICIONADAS = {"fato_pagamento": ["ano", "mes"], "agg_municipio_mes": ["ano", "mes"], "agg_uf_mes": ["ano", "mes"],
                 "agg_brasil_mes": ["ano", "mes"]}


def ref(caminho: str) -> DataFrame:
    return SPARK.read.parquet(f"{REFERENCIAS}/{caminho}")


def valor_sidra(coluna: str = "Valor", tipo: str = "double"):
    """Converte um valor do SIDRA: "-" é zero absoluto; "...", "X" e outros símbolos viram nulo (modo ANSI do Spark 4)."""
    return F.when(F.col(coluna) == "-", F.lit(0).cast(tipo)).otherwise(F.expr(f"try_cast(`{coluna}` AS {tipo})"))


def gravar(df: DataFrame, tabela: str, particoes: list[str] | None = None) -> None:
    w = df.write.mode("overwrite")
    if particoes:
        w = w.partitionBy(*particoes)
    w.parquet(f"{GOLD}/{tabela}")
    registrar(tabela)


def registrar(tabela: str) -> None:
    """Registra (ou atualiza) a tabela externa no banco dw do catálogo Hive."""
    SPARK.sql(f"CREATE DATABASE IF NOT EXISTS dw COMMENT 'Data warehouse do Bolsa Família (camada gold)' "
              f"LOCATION '{GOLD}/_dw'")
    SPARK.sql(f"DROP TABLE IF EXISTS dw.{tabela}")  # tabela externa: os arquivos ficam
    comentario = COMENTARIOS.get(tabela, "").replace("'", "")
    SPARK.sql(f"CREATE TABLE dw.{tabela} USING parquet COMMENT '{comentario}' LOCATION '{GOLD}/{tabela}'")
    if tabela in PARTICIONADAS:
        SPARK.sql(f"MSCK REPAIR TABLE dw.{tabela}")


def tabela(nome: str) -> DataFrame:
    return SPARK.read.parquet(f"{GOLD}/{nome}")


# ---------------------------------------------------------------------------------------------------------------
# Dimensões
# ---------------------------------------------------------------------------------------------------------------

def dim_tempo() -> DataFrame:
    silver = SPARK.read.parquet(SILVER_PAG)
    inicio, fim = silver.agg(F.min("mes_referencia"), F.max("mes_pagamento")).first()
    meses = []
    a, m = inicio.year, inicio.month
    while (a, m) <= (fim.year, fim.month):
        meses.append(f"{a}{m:02d}")
        a, m = (a + 1, 1) if m == 12 else (a, m + 1)
    ipca = ref("ibge_ipca/ipca_numero_indice.parquet").select(
        F.col("Mês (Código)").alias("periodo"), valor_sidra().alias("ipca_indice"))
    base_ipca = ipca.where(F.col("periodo") == meses[-1]).first()["ipca_indice"]
    df = SPARK.createDataFrame([(i + 1, p) for i, p in enumerate(meses)], "sk_tempo int, periodo string")
    mes = F.substring("periodo", 5, 2).cast("int")
    return (df.join(ipca, "periodo", "left").select(
        "sk_tempo", F.to_date("periodo", "yyyyMM").alias("data"), "periodo",
        F.substring("periodo", 1, 4).cast("int").alias("ano"), mes.alias("mes"),
        F.element_at(F.array(*[F.lit(n) for n in NOMES_MES]), mes).alias("nome_mes"),
        F.ceil(mes / 3).cast("int").alias("trimestre"), F.ceil(mes / 6).cast("int").alias("semestre"),
        F.when(F.col("periodo") < "202111", "Bolsa Família").when(F.col("periodo") < "202303", "Auxílio Brasil")
         .otherwise("Novo Bolsa Família").alias("fase_vigente"),
        F.when(F.col("periodo").between("202112", "202207"), 400).when(F.col("periodo").between("202208", "202302"), 600)
         .alias("piso_auxilio_brasil"),
        "ipca_indice", F.round(F.lit(base_ipca) / F.col("ipca_indice"), 6).alias("fator_real"),
        F.lit(meses[-1]).alias("periodo_base_real")))


def dim_municipio() -> DataFrame:
    loc = ref("ibge_localidades_municipios/municipios.parquet").select(
        F.col("id_municipio").cast("int").alias("cod_ibge"), F.col("nome").alias("municipio"),
        F.col("sigla_uf").alias("uf"), F.col("uf").alias("nome_uf"), F.col("id_uf").cast("int").alias("cod_uf"),
        "regiao", "regiao_imediata", "regiao_intermediaria")
    siafi = ref("municipios_siafi_ibge/municipios.parquet").select(
        F.col("codigo_ibge").cast("int").alias("cod_ibge"), F.lpad("siafi_id", 4, "0").alias("cod_siafi"),
        (F.col("capital") == "1").alias("capital"), F.col("latitude").cast("double").alias("latitude"),
        F.col("longitude").cast("double").alias("longitude"))
    pop = ref("ibge_censo2022_populacao_municipios/populacao.parquet").select(
        F.col("Município (Código)").cast("int").alias("cod_ibge"), valor_sidra(tipo="int").alias("populacao_censo2022"))
    renda = (ref("ibge_censo2022_renda_municipios/renda_per_capita.parquet")
             .groupBy(F.col("Município (Código)").cast("int").alias("cod_ibge"))
             .pivot("Variável (Código)", ["13431", "13534"]).agg(F.first(valor_sidra()))
             .withColumnRenamed("13431", "renda_pc_media_2022").withColumnRenamed("13534", "renda_pc_mediana_2022"))
    classe = F.col("Classes de rendimento nominal mensal domiciliar per capita")
    pct = valor_sidra()
    classes = (ref("ibge_censo2022_renda_municipios/classes_renda_per_capita.parquet")
               .groupBy(F.col("Município (Código)").cast("int").alias("cod_ibge")).agg(
                   F.sum(F.when(classe.isin("Até 1/4 de salário mínimo", "Sem rendimento"), pct)).alias("pct_ate_1_4_sm_2022"),
                   F.sum(F.when(classe.isin("Até 1/4 de salário mínimo", "Sem rendimento",
                                            "Mais de 1/4 a 1/2 salário mínimo"), pct)).alias("pct_ate_1_2_sm_2022")))
    porte = None
    for limite, nome in PORTES:
        # sem população no Censo 2022 (município instalado depois), o porte fica nulo
        cond = F.col("populacao_censo2022") <= limite if limite else F.col("populacao_censo2022").isNotNull()
        porte = F.when(cond, nome) if porte is None else porte.when(cond, nome)
    df = (loc.join(siafi, "cod_ibge", "left").join(pop, "cod_ibge", "left").join(renda, "cod_ibge", "left")
             .join(classes, "cod_ibge", "left").withColumn("porte", porte))
    return df.select(F.row_number().over(Window.orderBy("cod_ibge")).alias("sk_municipio"), "*")


def dim_programa() -> DataFrame:
    return SPARK.createDataFrame(PROGRAMAS, "sk_programa int, programa string, base_portal string, inicio string, "
                                            "fim string, lei string, piso_legal string").select(
        "sk_programa", "programa", "base_portal", F.to_date("inicio").alias("inicio"), F.to_date("fim").alias("fim"),
        "lei", "piso_legal")


def dim_situacao() -> DataFrame:
    linhas = []
    for bits in itertools.product([False, True], repeat=len(MARCAS)):
        sk = 1 + sum(int(b) << (len(MARCAS) - 1 - i) for i, b in enumerate(bits))
        descricao = "; ".join(m.replace("_", " ") for m, b in zip(MARCAS, bits) if b) or "regular"
        linhas.append((sk, *bits, descricao))
    esquema = "sk_situacao int, " + ", ".join(f"{m} boolean" for m in MARCAS) + ", descricao string"
    return SPARK.createDataFrame(sorted(linhas), esquema)


def dim_faixa_valor() -> DataFrame:
    return SPARK.createDataFrame(FAIXAS_VALOR, "sk_faixa_valor int, faixa string, valor_min int, valor_max int")


def populacao_municipio_ano() -> DataFrame:
    """Como na Parte 1: estimativas do IBGE e 2022 e 2023 interpolados em linha reta entre 2021 e 2024."""
    # recursiveFileLookup desliga a leitura das pastas ano=AAAA como partição: os arquivos já têm a coluna "Ano", e as
    # duas colidiriam (o Spark não diferencia maiúsculas nos nomes de coluna)
    est = (SPARK.read.option("recursiveFileLookup", "true")
           .parquet(f"{REFERENCIAS}/ibge_estimativas_populacao_municipios")
           .select(F.col("Município (Código)").cast("int").alias("cod_ibge"), F.col("Ano").cast("int").alias("ano"),
                   valor_sidra(tipo="bigint").alias("populacao"))
           .where("ano >= 2019 AND populacao IS NOT NULL"))
    p21 = est.where("ano = 2021").select("cod_ibge", F.col("populacao").alias("p21"))
    p24 = est.where("ano = 2024").select("cod_ibge", F.col("populacao").alias("p24"))
    ponte = p21.join(p24, "cod_ibge")
    interp = [ponte.select("cod_ibge", F.lit(ano).alias("ano"),
                           F.round(F.col("p21") + k * (F.col("p24") - F.col("p21")) / 3).cast("long").alias("populacao"),
                           F.lit("interpolada entre 2021 e 2024").alias("fonte"))
              for ano, k in ((2022, 1), (2023, 2))]
    df = est.withColumn("fonte", F.lit("estimativa IBGE"))
    for parte in interp:
        df = df.unionByName(parte)
    return df


def cmd_dimensoes(args) -> None:
    for nome, construir in [("dim_tempo", dim_tempo), ("dim_municipio", dim_municipio), ("dim_programa", dim_programa),
                            ("dim_situacao", dim_situacao), ("dim_faixa_valor", dim_faixa_valor),
                            ("populacao_municipio_ano", populacao_municipio_ano)]:
        with cronometro() as t:
            gravar(construir().coalesce(1), nome)
        print(f"{nome}: {tabela(nome).count():,} linhas ({t():.0f} s)", flush=True)


# ---------------------------------------------------------------------------------------------------------------
# Fato
# ---------------------------------------------------------------------------------------------------------------

def filtro_periodos(df: DataFrame, periodos: list[str] | None) -> DataFrame:
    if not periodos:
        return df
    return df.where((F.col("ano") * 100 + F.col("mes")).isin([int(p) for p in periodos]))


def cmd_fato(args) -> None:
    sal = os.environ.get("SAL_ID_FAMILIA", "")
    if len(sal) < 16:
        raise SystemExit("Defina SAL_ID_FAMILIA no .env (texto aleatório com 16 caracteres ou mais).")
    silver = filtro_periodos(SPARK.read.parquet(SILVER_PAG), args.periodos)
    tempo = tabela("dim_tempo")
    municipio = tabela("dim_municipio")
    programa = tabela("dim_programa")
    sk_situacao = F.lit(1)
    for i, marca in enumerate(MARCAS):
        valor = F.col("nis").isNull() if marca == "nis_ausente" else F.coalesce(F.col(marca), F.lit(False))
        sk_situacao = sk_situacao + F.when(valor, 1 << (len(MARCAS) - 1 - i)).otherwise(0)
    sk_faixa = None
    for sk, _, _, maximo in FAIXAS_VALOR:
        cond = F.col("valor") < maximo if maximo else F.lit(True)
        sk_faixa = F.when(cond, sk) if sk_faixa is None else sk_faixa.when(cond, sk)
    fato = (silver
            .join(F.broadcast(tempo.select(F.col("data").alias("mes_pagamento"),
                                           F.col("sk_tempo").alias("sk_tempo_pagamento"), "fator_real")), "mes_pagamento")
            .join(F.broadcast(tempo.select(F.col("data").alias("mes_referencia"),
                                           F.col("sk_tempo").alias("sk_tempo_referencia"))), "mes_referencia")
            .join(F.broadcast(municipio.select(F.col("cod_ibge").alias("cod_municipio"), "sk_municipio")),
                  "cod_municipio", "left")
            .join(F.broadcast(programa.select(F.col("programa").alias("fase"), "sk_programa")), "fase")
            .select("sk_tempo_pagamento", "sk_tempo_referencia", "sk_municipio", "sk_programa",
                    sk_situacao.cast("tinyint").alias("sk_situacao"), sk_faixa.cast("tinyint").alias("sk_faixa_valor"),
                    F.when(F.col("nis").isNotNull(), F.xxhash64(F.lit(sal), F.col("nis"))).alias("id_familia"),
                    "valor", (F.col("valor") * F.col("fator_real")).cast("decimal(12,2)").alias("valor_real"),
                    "meses_atraso", "ano", "mes"))
    with cronometro() as t:
        (fato.write.mode("overwrite").option("partitionOverwriteMode", "dynamic")
             .partitionBy("ano", "mes").parquet(f"{GOLD}/fato_pagamento"))
        registrar("fato_pagamento")
    print(f"fato_pagamento gravada ({t():.0f} s)", flush=True)


# ---------------------------------------------------------------------------------------------------------------
# Agregados por mês (município, UF, Brasil)
# ---------------------------------------------------------------------------------------------------------------

SOMAS = ["parcelas", "valor_total", "valor_mes_corrente", "valor_retroativo", "valor_real_total",
         "valor_real_mes_corrente"]


def por_familia(df: DataFrame, chaves: list[str]) -> DataFrame:
    """Um registro por família dentro das chaves, com as somas e se ela teve parcela do mês corrente. Contar famílias
    a partir daqui evita o countDistinct, que com duas contagens distintas triplica as linhas (Expand) no Spark."""
    corrente = F.col("meses_atraso") == 0
    return df.groupBy(*chaves, "id_familia").agg(
        F.count(F.lit(1)).alias("parcelas"),
        F.sum("valor").alias("valor_total"),
        F.sum(F.when(corrente, F.col("valor"))).alias("valor_mes_corrente"),
        F.sum(F.when(F.col("meses_atraso") > 0, F.col("valor"))).alias("valor_retroativo"),
        F.sum("valor_real").alias("valor_real_total"),
        F.sum(F.when(corrente, F.col("valor_real"))).alias("valor_real_mes_corrente"),
        F.max(corrente.cast("int")).alias("tem_corrente"))


def reagrupar(df: DataFrame, chaves: list[str]) -> DataFrame:
    """Junta registros por família de um nível mais fino (a família que recebeu em dois municípios conta uma vez)."""
    return df.groupBy(*chaves, "id_familia").agg(*[F.sum(c).alias(c) for c in SOMAS],
                                                 F.max("tem_corrente").alias("tem_corrente"))


def contar(df: DataFrame, chaves: list[str]) -> DataFrame:
    """Famílias = id_familia não nulos, como o count(DISTINCT nis) da Parte 1; parcelas sem NIS entram nas somas."""
    tem_id = F.col("id_familia").isNotNull()
    return df.groupBy(*chaves).agg(*[F.sum(c).alias(c) for c in SOMAS],
                                   F.count("id_familia").alias("familias"),
                                   F.sum(F.when(tem_id, F.col("tem_corrente"))).alias("familias_mes_corrente"))


def taxas(df: DataFrame) -> DataFrame:
    return (df.withColumn("familias_100mil_hab", 1e5 * F.col("familias") / F.col("populacao"))
              .withColumn("valor_por_familia", F.col("valor_mes_corrente") / F.col("familias_mes_corrente"))
              .withColumn("valor_real_por_familia", F.col("valor_real_mes_corrente") / F.col("familias_mes_corrente")))


def cmd_agregados(args) -> None:
    fato = tabela("fato_pagamento")
    tempo = tabela("dim_tempo").select(F.col("sk_tempo").alias("sk_tempo_pagamento"), "ano", "mes", "fase_vigente")
    mun = tabela("dim_municipio").select("sk_municipio", "cod_ibge", "uf", "regiao")
    pop = tabela("populacao_municipio_ano").join(mun, "cod_ibge")
    pop_uf = pop.groupBy("uf", "ano").agg(F.sum("populacao").alias("populacao"))
    pop_br = pop.groupBy("ano").agg(F.sum("populacao").alias("populacao"))
    disponiveis = sorted({r.ano * 100 + r.mes for r in fato.select("ano", "mes").distinct().collect()})
    periodos = [int(p) for p in args.periodos] if args.periodos else disponiveis
    for i in range(0, len(periodos), args.lote):
        lote = periodos[i:i + args.lote]
        with cronometro() as t:
            f = (fato.where((F.col("ano") * 100 + F.col("mes")).isin(lote))
                     .join(F.broadcast(mun.select("sk_municipio", "uf")), "sk_municipio", "left"))
            fam_mun = por_familia(f, ["sk_tempo_pagamento", "sk_municipio", "uf"]).persist(StorageLevel.MEMORY_AND_DISK)
            m = (contar(fam_mun, ["sk_tempo_pagamento", "sk_municipio"])
                  .join(F.broadcast(tempo), "sk_tempo_pagamento").join(F.broadcast(mun), "sk_municipio")
                  .join(pop.select("cod_ibge", "ano", "populacao"), ["cod_ibge", "ano"], "left"))
            u = (contar(reagrupar(fam_mun, ["sk_tempo_pagamento", "uf"]), ["sk_tempo_pagamento", "uf"])
                  .join(F.broadcast(tempo), "sk_tempo_pagamento").join(pop_uf, ["uf", "ano"], "left"))
            b = (contar(reagrupar(fam_mun, ["sk_tempo_pagamento"]), ["sk_tempo_pagamento"])
                  .join(F.broadcast(tempo), "sk_tempo_pagamento").join(pop_br, "ano", "left"))
            for nome, df in (("agg_municipio_mes", m), ("agg_uf_mes", u), ("agg_brasil_mes", b)):
                (taxas(df).withColumnRenamed("sk_tempo_pagamento", "sk_tempo").coalesce(1)
                   .write.mode("overwrite").option("partitionOverwriteMode", "dynamic")
                   .partitionBy("ano", "mes").parquet(f"{GOLD}/{nome}"))
            fam_mun.unpersist()
        print(f"agregados {' '.join(map(str, lote))}: {t():.0f} s", flush=True)
    for nome in ("agg_municipio_mes", "agg_uf_mes", "agg_brasil_mes"):
        registrar(nome)


# ---------------------------------------------------------------------------------------------------------------
# Dinâmica das famílias: funções de janela por família, processadas em baldes de id_familia
# ---------------------------------------------------------------------------------------------------------------

def cmd_dinamica(args) -> None:
    fato = tabela("fato_pagamento").where(F.col("id_familia").isNotNull())
    mun = F.broadcast(tabela("dim_municipio").select("sk_municipio", "uf", "regiao"))
    ultimo = tabela("dim_tempo").agg(F.max("sk_tempo")).first()[0]
    w = Window.partitionBy("id_familia").orderBy("t")
    parciais_din, parciais_saida = [], []
    for balde in range(args.baldes):
        with cronometro() as t:
            pres = (fato.where(F.pmod(F.col("id_familia"), F.lit(args.baldes)) == balde)
                        .select("id_familia", F.col("sk_tempo_pagamento").alias("t"), "sk_municipio", "valor")
                        .repartition("id_familia")  # uma troca só: serve ao groupBy e às janelas por família
                        .groupBy("id_familia", "t").agg(F.min("sk_municipio").alias("sk_municipio"),
                                                        F.sum("valor").alias("valor_mes"))
                        .withColumn("t_ant", F.lag("t").over(w))
                        .withColumn("t_prox", F.lead("t").over(w))
                        .withColumn("meses_no_programa", F.row_number().over(w))
                        .join(mun, "sk_municipio", "left"))
            entrada = (F.when(F.col("t_ant").isNull(), "nova").when(F.col("t_ant") == F.col("t") - 1, "permanece")
                        .otherwise("retorno"))
            sai = (F.col("t") < ultimo) & (F.col("t_prox").isNull() | (F.col("t_prox") > F.col("t") + 1))
            pres = pres.withColumn("entrada", entrada).withColumn("sai_no_mes_seguinte", sai)
            pres.persist(StorageLevel.MEMORY_AND_DISK)
            din = pres.groupBy(F.col("t").alias("sk_tempo"), "uf", "regiao").agg(
                F.count(F.lit(1)).alias("familias"),
                F.sum((F.col("entrada") == "nova").cast("long")).alias("novas"),
                F.sum((F.col("entrada") == "retorno").cast("long")).alias("retornos"),
                F.sum((F.col("entrada") == "permanece").cast("long")).alias("permanecem"))
            saidas = (pres.where("sai_no_mes_seguinte").groupBy((F.col("t") + 1).alias("sk_tempo"), "uf", "regiao")
                          .agg(F.count(F.lit(1)).alias("saidas")))
            faixa_tempo = (F.when(F.col("meses_no_programa") <= 6, "até 6 meses")
                            .when(F.col("meses_no_programa") <= 12, "7 a 12 meses")
                            .when(F.col("meses_no_programa") <= 24, "13 a 24 meses")
                            .when(F.col("meses_no_programa") <= 48, "25 a 48 meses").otherwise("mais de 48 meses"))
            faixa_valor = (F.when(F.col("valor_mes") < 400, "menos de R$ 400").when(F.col("valor_mes") < 600, "R$ 400 a 599")
                            .when(F.col("valor_mes") < 800, "R$ 600 a 799").otherwise("R$ 800 ou mais"))
            perfil = (pres.where("sai_no_mes_seguinte")
                          .groupBy((F.col("t") + 1).alias("sk_tempo"), "uf", "regiao",
                                   faixa_tempo.alias("tempo_no_programa"), faixa_valor.alias("valor_ultimo_mes"))
                          .agg(F.count(F.lit(1)).alias("familias")))
            parciais_din.append(din.join(saidas, ["sk_tempo", "uf", "regiao"], "full").toPandas())
            parciais_saida.append(perfil.toPandas())
            pres.unpersist()
        print(f"dinâmica, balde {balde + 1} de {args.baldes}: {t():.0f} s", flush=True)

    import pandas as pd
    chaves = ["sk_tempo", "uf", "regiao"]
    din = pd.concat(parciais_din).fillna({c: 0 for c in ("familias", "novas", "retornos", "permanecem", "saidas")})
    din = din.groupby(chaves, dropna=False, as_index=False).sum()
    perfil = pd.concat(parciais_saida).groupby(chaves + ["tempo_no_programa", "valor_ultimo_mes"], dropna=False,
                                               as_index=False).sum()
    for nome, df in (("agg_dinamica_mes", din), ("agg_saidas_perfil", perfil)):
        sdf = SPARK.createDataFrame(df.astype({c: "int64" for c in df.columns if df[c].dtype.kind == "f"}))
        gravar(sdf.coalesce(1), nome)
        print(f"{nome}: {len(df):,} linhas", flush=True)


# ---------------------------------------------------------------------------------------------------------------
# Agregados socioeconômicos (anuais)
# ---------------------------------------------------------------------------------------------------------------

def cmd_socio(args) -> None:
    uf = tabela("agg_uf_mes")
    pobreza = None
    for arq, nome in (("pobreza_linha_nacional", "pct_pobreza_linha_nacional"),
                      ("pobreza_linha_internacional", "pct_pobreza_linha_internacional")):
        p = (ref(f"ibge_pobreza_ods/{arq}.parquet").where(F.col("Nível Territorial (Código)") == "3")
             .select(F.col("Brasil, Grande Região e Unidade da Federação (Código)").cast("int").alias("cod_uf"),
                     F.col("Ano").cast("int").alias("ano"), valor_sidra().alias(nome)))
        pobreza = p if pobreza is None else pobreza.join(p, ["cod_uf", "ano"], "full")
    cod_uf = tabela("dim_municipio").select("uf", "cod_uf", "nome_uf", "regiao").distinct()
    anual_uf = (uf.groupBy("uf", "ano").agg(
                    F.avg("familias").alias("familias_media_mensal"), F.avg("populacao").alias("populacao"),
                    F.avg("familias_100mil_hab").alias("familias_100mil_hab"),
                    F.sum("valor_total").alias("valor_total"), F.sum("valor_real_total").alias("valor_real_total"),
                    F.avg("valor_real_por_familia").alias("valor_real_por_familia"),
                    F.count(F.lit(1)).alias("meses"))
                .join(cod_uf, "uf").join(pobreza, ["cod_uf", "ano"], "left"))
    gravar(anual_uf.coalesce(1), "agg_uf_ano")
    anual_mun = (tabela("agg_municipio_mes").groupBy("sk_municipio", "cod_ibge", "uf", "regiao", "ano").agg(
                     F.avg("familias").alias("familias_media_mensal"), F.max("populacao").alias("populacao"),
                     F.avg("familias_100mil_hab").alias("familias_100mil_hab"),
                     F.sum("valor_real_total").alias("valor_real_total"),
                     F.avg("valor_real_por_familia").alias("valor_real_por_familia"),
                     F.count(F.lit(1)).alias("meses")))
    gravar(anual_mun.coalesce(1), "agg_municipio_ano")
    print("agg_uf_ano e agg_municipio_ano gravados", flush=True)


# ---------------------------------------------------------------------------------------------------------------
# Recorte para a camada de serviço, validação e catálogo
# ---------------------------------------------------------------------------------------------------------------

def cmd_recorte(args) -> None:
    rec = tabela("fato_pagamento").where(F.pmod(F.col("id_familia"), F.lit(args.fracao)) == 0)
    gravar(rec.repartition(1), "fato_pagamento_recorte")
    n = tabela("fato_pagamento_recorte").count()
    familias = tabela("fato_pagamento_recorte").select("id_familia").distinct().count()
    print(f"fato_pagamento_recorte: 1 em {args.fracao} famílias = {familias:,} famílias e {n:,} parcelas", flush=True)
    anexar_csv(RAIZ / "data" / "metadados" / "recorte_servico.csv", {
        "fracao": args.fracao, "familias": familias, "parcelas": n,
        "bytes_parquet": tamanho_bytes(SPARK, f"{GOLD}/fato_pagamento_recorte")})


def cmd_validar(args) -> None:
    import pandas as pd
    p1 = pd.read_parquet(RAIZ / "data" / "gold" / "municipio_mes.parquet")
    p1["periodo"] = pd.to_datetime(p1["mes"]).dt.strftime("%Y%m").astype(int)
    g = tabela("agg_municipio_mes").select(
        (F.col("ano") * 100 + F.col("mes")).alias("periodo"), F.col("cod_ibge").alias("cod_municipio"), "parcelas",
        "familias", "familias_mes_corrente", "valor_total", "valor_mes_corrente", "valor_retroativo", "populacao",
        "familias_100mil_hab").toPandas()
    p1 = p1.rename(columns={"linhas": "parcelas"})
    juntos = g.merge(p1, on=["periodo", "cod_municipio"], how="left", suffixes=("", "_p1"))
    campos = ["parcelas", "familias", "familias_mes_corrente", "valor_total", "valor_mes_corrente", "valor_retroativo",
              "populacao", "familias_100mil_hab"]
    linhas = ["# Validação da gold (Spark × Parte 1)", "",
              f"Município × mês comparados: {len(juntos):,} ({juntos['periodo'].nunique()} meses). "
              f"Sem par na Parte 1: {int(juntos['parcelas_p1'].isna().sum())}.", "",
              "| campo | linhas com diferença | maior diferença absoluta |", "|---|---:|---:|"]
    for c in campos:
        dif = (juntos[c].astype(float) - juntos[f"{c}_p1"].astype(float)).abs()
        tolerancia = 1e-6 if c == "familias_100mil_hab" else 0.005
        linhas.append(f"| {c} | {int((dif > tolerancia).sum()):,} | {dif.max():.6g} |")
    destino = RAIZ / "reports" / "validacao_gold.md"
    destino.write_text("\n".join(linhas) + "\n", encoding="utf-8")
    print("\n".join(linhas))


def cmd_tudo(args) -> None:
    for passo in (cmd_dimensoes, cmd_fato, cmd_agregados, cmd_dinamica, cmd_socio, cmd_recorte, cmd_validar):
        passo(args)


def main() -> None:
    global SPARK
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="Gold: data warehouse em esquema estrela")
    parser.add_argument("passo", choices=["dimensoes", "fato", "agregados", "dinamica", "socio", "recorte", "validar",
                                          "tudo"])
    parser.add_argument("--periodos", type=lambda s: [p.strip() for p in s.split(",")], help="AAAAMM,AAAAMM")
    parser.add_argument("--lote", type=int, default=3, help="meses por lote nos agregados (padrão 3)")
    parser.add_argument("--baldes", type=int, default=8, help="baldes de famílias na dinâmica (padrão 8)")
    parser.add_argument("--fracao", type=int, default=3000, help="recorte: 1 família em N (padrão 3000)")
    args = parser.parse_args()
    SPARK = sessao(f"gold-{args.passo}", conf={"spark.sql.sources.partitionOverwriteMode": "dynamic"})
    {"dimensoes": cmd_dimensoes, "fato": cmd_fato, "agregados": cmd_agregados, "dinamica": cmd_dinamica,
     "socio": cmd_socio, "recorte": cmd_recorte, "validar": cmd_validar, "tudo": cmd_tudo}[args.passo](args)
    SPARK.stop()


SPARK = None

if __name__ == "__main__":
    main()
