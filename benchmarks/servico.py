"""Experimentos da camada de serviço (E10, E11 e E12), com o protocolo de benchmarks/comum.py (5 execuções, a
primeira fria, uma linha por execução em benchmarks/resultados.csv).

    docker compose exec jupyter spark-submit benchmarks/servico.py e10    Spark SQL × Supabase × MongoDB, 10 consultas
    docker compose exec jupyter spark-submit benchmarks/servico.py e11    Supabase e MongoDB com e sem os índices
    docker compose exec jupyter spark-submit benchmarks/servico.py e12    agregado pronto × cálculo na fato (C10)

E10 mede três coisas separadas: o tempo que o cliente vê (consulta e resultado, rede incluída), o tempo no servidor
(EXPLAIN ANALYZE no PostgreSQL, explain executionStats no MongoDB e a duração dos jobs no Spark) e a latência da rede
(SELECT 1 e ping). Todos leem o mesmo recorte (1 família em 3.000) e as mesmas dimensões e agregados.
"""

from __future__ import annotations

import argparse
import re
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from benchmarks.comum import medir  # noqa: E402
from mongodb.carga import INDICES, conectar as conectar_mongo  # noqa: E402
from mongodb.pipelines import pipelines, resumo_explain  # noqa: E402
from spark.comum import RAIZ, sessao  # noqa: E402
from supabase.carga import conectar as conectar_supabase  # noqa: E402
from supabase.consultas import ARQUIVO as SQL_SUPABASE, conectar_painel  # noqa: E402
from warehouse.executar_consultas import ARQUIVO as SQL_SPARK, ler_consultas, no_recorte  # noqa: E402

TAMANHO = "recorte (550.294 parcelas)"


def e10_spark(spark, execucoes: int) -> None:
    """No Spark, segundos_servidor é a soma da duração dos jobs (vem de benchmarks/comum.metricas_spark)."""
    for cod, (_, sql) in ler_consultas(SQL_SPARK).items():
        consulta = no_recorte(sql)
        medir(lambda c=consulta: len(spark.sql(c).toPandas()), experimento="E10", tecnologia="Spark SQL",
              variacao=f"{cod}, cliente", tamanho=TAMANHO, execucoes=execucoes, spark=spark,
              observacao="no PC (YARN), sem rede; segundos_servidor = duração dos jobs")


def e10_supabase(execucoes: int) -> None:
    with conectar_painel() as conn:
        medir(lambda: len(conn.execute("SELECT 1").fetchall()), experimento="E10", tecnologia="Supabase",
              variacao="latência (SELECT 1)", tamanho="-", execucoes=execucoes)
        for cod, (_, sql) in ler_consultas(SQL_SUPABASE).items():
            medir(lambda s=sql: len(conn.execute(s).fetchall()), experimento="E10", tecnologia="Supabase",
                  variacao=f"{cod}, cliente", tamanho=TAMANHO, execucoes=execucoes)

            def servidor(s=sql):
                # TIMING OFF: só o tempo total; cronometrar cada nó do plano encarece as agregações de muitas linhas
                # (no teste a C10 saía mais lenta no servidor do que no cliente)
                plano = "\n".join(r[0] for r in conn.execute("EXPLAIN (ANALYZE, TIMING OFF) " + s).fetchall())
                ms = sum(float(x) for x in re.findall(r"(?:Planning|Execution) Time: ([\d.]+) ms", plano))
                return {"segundos_servidor": round(ms / 1000, 4), "linhas": ""}
            medir(servidor, experimento="E10", tecnologia="Supabase", variacao=f"{cod}, servidor (EXPLAIN ANALYZE)",
                  tamanho=TAMANHO, execucoes=execucoes,
                  observacao="EXPLAIN (ANALYZE, TIMING OFF); segundos inclui a rede; segundos_servidor não")


def e10_mongodb(execucoes: int) -> None:
    cliente, db = conectar_mongo("MONGODB_URI_PAINEL")
    medir(lambda: db.command("ping")["ok"], experimento="E10", tecnologia="MongoDB", variacao="latência (ping)",
          tamanho="-", execucoes=execucoes)
    for cod, (_, colecao, pipeline, _) in pipelines().items():
        medir(lambda c=colecao, p=pipeline: len(list(db[c].aggregate(p, allowDiskUse=True))), experimento="E10",
              tecnologia="MongoDB", variacao=f"{cod}, cliente", tamanho=TAMANHO, execucoes=execucoes)

        def servidor(c=colecao, p=pipeline):
            plano = db.command("explain", {"aggregate": c, "pipeline": p, "cursor": {}}, verbosity="executionStats")
            r = resumo_explain(plano)
            return {"segundos_servidor": round((r["ms"] or r["ms_estimado"]) / 1000, 4), "linhas": ""}
        medir(servidor, experimento="E10", tecnologia="MongoDB", variacao=f"{cod}, servidor (explain)",
              tamanho=TAMANHO, execucoes=execucoes, observacao="segundos inclui a rede; segundos_servidor não")
    cliente.close()


def cmd_e10(args) -> None:
    e10_supabase(args.execucoes)
    e10_mongodb(args.execucoes)
    spark = sessao("e10-spark-sql")
    e10_spark(spark, args.execucoes)
    spark.stop()


def indices_supabase() -> list[str]:
    """Os CREATE INDEX ix_* de supabase/indices.sql."""
    texto = (RAIZ / "supabase" / "indices.sql").read_text(encoding="utf-8")
    return re.findall(r"^CREATE INDEX ix_[^;]+;", texto, flags=re.M)


def cmd_e11(args) -> None:
    consultas = ler_consultas(SQL_SUPABASE)
    criar = indices_supabase()
    nomes = [re.search(r"CREATE INDEX (\w+)", c).group(1) for c in criar]
    with conectar_supabase() as adm, conectar_painel() as conn:
        for situacao in ["sem índices", "com índices"]:
            if situacao == "sem índices":
                for nome in nomes:
                    adm.execute(f"DROP INDEX IF EXISTS dw.{nome}")
            else:
                for comando in criar:
                    adm.execute(comando)
            adm.execute("ANALYZE dw.fato_pagamento, dw.agg_municipio_mes, dw.agg_municipio_ano, dw.agg_uf_mes, "
                        "dw.agg_brasil_mes")
            for cod, (_, sql) in consultas.items():
                def servidor(s=sql):
                    plano = "\n".join(r[0] for r in conn.execute("EXPLAIN (ANALYZE, BUFFERS) " + s).fetchall())
                    ms = sum(float(x) for x in re.findall(r"(?:Planning|Execution) Time: ([\d.]+) ms", plano))
                    usa = sorted(set(re.findall(r"using (ix_\w+)", plano)))
                    return {"segundos_servidor": round(ms / 1000, 4), "linhas": "",
                            "observacao": f"índices usados: {', '.join(usa) or 'nenhum ix_'}"}
                medir(servidor, experimento="E11", tecnologia="Supabase", variacao=f"{cod}, {situacao}",
                      tamanho=TAMANHO, execucoes=args.execucoes)
    cliente, db = conectar_mongo()
    _, leitura = conectar_mongo("MONGODB_URI_PAINEL")
    todas = pipelines()
    for situacao in ["sem índices", "com índices"]:
        for colecao, lista in INDICES.items():
            for chaves, opcoes in lista:
                if situacao == "sem índices":
                    if opcoes["name"] in db[colecao].index_information():
                        db[colecao].drop_index(opcoes["name"])
                else:
                    db[colecao].create_index(chaves, **opcoes)
        for cod, (_, colecao, pipeline, _) in todas.items():
            def servidor(c=colecao, p=pipeline):
                r = resumo_explain(leitura.command("explain", {"aggregate": c, "pipeline": p, "cursor": {}},
                                                   verbosity="executionStats"))
                usados = [i for i in r["indices"] if i != "_id_"]
                return {"segundos_servidor": round((r["ms"] or r["ms_estimado"]) / 1000, 4), "linhas": "",
                        "observacao": f"índices usados: {', '.join(usados) or 'nenhum'}; docs lidos {r['docs']}"}
            medir(servidor, experimento="E11", tecnologia="MongoDB", variacao=f"{cod}, {situacao}",
                  tamanho=TAMANHO, execucoes=args.execucoes)
    cliente.close()


C10_MV = """
SELECT p.programa AS fase, v.uf,
       SUM(v.parcelas) AS parcelas,
       ROUND(SUM(v.valor) / 1e6, 1) AS valor_total_mi,
       ROUND(100.0 * SUM(CASE WHEN s.retroativo THEN v.parcelas ELSE 0 END) / SUM(v.parcelas), 2) AS pct_parcelas_retroativas,
       ROUND(100 * SUM(CASE WHEN s.retroativo THEN v.valor ELSE 0 END) / SUM(v.valor), 2) AS pct_valor_retroativo,
       ROUND(100.0 * SUM(CASE WHEN s.valor_extremo THEN v.parcelas ELSE 0 END) / SUM(v.parcelas), 3) AS pct_parcelas_valor_extremo,
       ROUND(100 * SUM(CASE WHEN s.valor_extremo THEN v.valor ELSE 0 END) / SUM(v.valor), 3) AS pct_valor_extremo
FROM dw.mv_fase_uf_situacao v
JOIN dw.dim_programa p ON p.sk_programa = v.sk_programa
JOIN dw.dim_situacao s ON s.sk_situacao = v.sk_situacao
GROUP BY p.sk_programa, p.programa, v.uf
ORDER BY p.sk_programa, v.uf"""


def pipeline_c10_agregado() -> list[dict]:
    """A C10 do MongoDB lendo a coleção de agregados em vez da fato: o mesmo pipeline sem o primeiro $group."""
    _, _, pipeline, _ = pipelines()["C10"]
    return [{"$project": {"_id": {"sk_programa": "$sk_programa", "uf": "$uf", "sk_situacao": "$sk_situacao"},
                          "parcelas": 1, "valor": 1}},
            {"$group": {"_id": "$_id", "parcelas": {"$sum": "$parcelas"}, "valor": {"$sum": "$valor"}}}] + pipeline[1:]


def cmd_e12(args) -> None:
    sql_c10 = ler_consultas(SQL_SUPABASE)["C10"][1]
    with conectar_supabase() as adm, conectar_painel() as conn:
        def atualizar_visao():
            adm.execute("REFRESH MATERIALIZED VIEW dw.mv_fase_uf_situacao")
            return adm.execute("SELECT count(*) FROM dw.mv_fase_uf_situacao").fetchone()[0]
        medir(atualizar_visao, experimento="E12", tecnologia="Supabase",
              variacao="atualizar a visão materializada (REFRESH)", tamanho=TAMANHO, execucoes=args.execucoes)
        for nome, sql in [("C10 na fato", sql_c10), ("C10 na visão materializada", C10_MV)]:
            medir(lambda s=sql: len(conn.execute(s).fetchall()), experimento="E12", tecnologia="Supabase",
                  variacao=f"{nome}, cliente", tamanho=TAMANHO, execucoes=args.execucoes)
            medir(lambda s=sql: {"segundos_servidor": round(sum(float(x) for x in re.findall(
                      r"(?:Planning|Execution) Time: ([\d.]+) ms",
                      "\n".join(r[0] for r in conn.execute("EXPLAIN (ANALYZE) " + s).fetchall()))) / 1000, 4),
                  "linhas": ""},
                  experimento="E12", tecnologia="Supabase", variacao=f"{nome}, servidor", tamanho=TAMANHO,
                  execucoes=args.execucoes)
    from mongodb.carga import PIPELINE_AGREGADO
    cliente, db = conectar_mongo()
    _, leitura = conectar_mongo("MONGODB_URI_PAINEL")
    def atualizar_colecao():
        list(db.fato_pagamento.aggregate(PIPELINE_AGREGADO))
        return db.agg_fase_uf_situacao.count_documents({})
    medir(atualizar_colecao, experimento="E12", tecnologia="MongoDB",
          variacao="atualizar a coleção de agregados ($merge)", tamanho=TAMANHO, execucoes=args.execucoes)
    _, _, p_fato, _ = pipelines()["C10"]
    for nome, colecao, pipeline in [("C10 na fato", "fato_pagamento", p_fato),
                                    ("C10 na coleção de agregados", "agg_fase_uf_situacao", pipeline_c10_agregado())]:
        medir(lambda c=colecao, p=pipeline: len(list(leitura[c].aggregate(p))), experimento="E12",
              tecnologia="MongoDB", variacao=f"{nome}, cliente", tamanho=TAMANHO, execucoes=args.execucoes)
    cliente.close()
    # Spark: a C10 na fato inteira (1,63 bilhão de parcelas) × num agregado da gold com o mesmo grão da visão
    spark = sessao("e12-spark")
    sql_spark = ler_consultas(SQL_SPARK)["C10"][1]
    agregado = ("SELECT f.sk_programa, m.uf, f.sk_situacao, f.ano, COUNT(*) AS parcelas, SUM(f.valor) AS valor "
                "FROM dw.fato_pagamento f LEFT JOIN dw.dim_municipio m ON m.sk_municipio = f.sk_municipio "
                "GROUP BY f.sk_programa, m.uf, f.sk_situacao, f.ano")
    def criar_agregado():
        spark.sql(agregado).write.mode("overwrite").saveAsTable("dw.agg_fase_uf_situacao")
        return spark.table("dw.agg_fase_uf_situacao").count()
    medir(criar_agregado, experimento="E12", tecnologia="Spark SQL", variacao="criar o agregado na gold",
          tamanho="fato inteira", execucoes=1, spark=spark)
    sql_agg = C10_MV.replace("dw.mv_fase_uf_situacao", "dw.agg_fase_uf_situacao").replace("100.0 *", "100 *")
    for nome, sql in [("C10 na fato", sql_spark), ("C10 no agregado", sql_agg)]:
        medir(lambda s=sql: len(spark.sql(s).toPandas()), experimento="E12", tecnologia="Spark SQL",
              variacao=f"{nome}, cliente", tamanho="fato inteira", execucoes=args.execucoes, spark=spark)
    spark.stop()


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="Experimentos E10–E12 da camada de serviço")
    parser.add_argument("experimento", choices=["e10", "e11", "e12"])
    parser.add_argument("--execucoes", type=int, default=5)
    args = parser.parse_args()
    inicio = time.time()
    {"e10": cmd_e10, "e11": cmd_e11, "e12": cmd_e12}[args.experimento](args)
    print(f"{args.experimento} terminado em {time.time() - inicio:.0f} s")


if __name__ == "__main__":
    main()
