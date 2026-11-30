"""Gera numeros.json para deck.js: tamanhos das figuras e os destaques de desempenho, calculados de
benchmarks/resultados.csv (rodar no contêiner jupyter: python reports/gerador/slides/numeros.py)."""

import json
import os
import re
from pathlib import Path

import pandas as pd
from PIL import Image

RAIZ = Path(__file__).resolve().parents[3]
FIG = Path(os.environ.get("FIGURAS_DIR") or RAIZ / "reports" / "figuras")
AQUI = Path(__file__).resolve().parent


def br(x, casas=1):
    if x != x:
        return "—"
    return f"{x:,.{casas}f}".replace(",", "_").replace(".", ",").replace("_", ".")


def main():
    r = pd.read_csv(os.environ.get("BENCHMARKS_CSV") or RAIZ / "benchmarks" / "resultados.csv")
    q = r[(r.status == "ok") & (r.fria.astype(str).str.lower() == "false")]

    def med(exp, tec=None, var=None, col="segundos", comeca=None):
        s = q[q.experimento == exp]
        if exp == "E9":  # só a carga da fato (o E9 do Supabase também mediu o agg_municipio_mes)
            s = s[s.tamanho.str.startswith("fato_pagamento")]
        if tec:
            s = s[s.tecnologia == tec]
        if var:
            s = s[s.variacao == var]
        if comeca:
            s = s[s.variacao.str.startswith(comeca)]
        return float(s[col].median()) if len(s) else float("nan")

    n = {"tamanhos": {f.name: list(Image.open(f).size) for f in FIG.iterdir() if f.suffix in (".png", ".jpg")}}
    copy_sem = med("E9", "Supabase", "COPY sem chaves estrangeiras nem índices")
    copy_com = med("E9", "Supabase", "COPY")
    n["carga_supabase"] = (f"{br(copy_sem, 1)} s com COPY sem chaves e índices; {br(copy_com, 0)} s com eles"
                           if copy_sem == copy_sem else f"{br(copy_com, 0)} s com COPY")
    n["carga_mongo"] = f"{br(med('E9', 'MongoDB', 'insert_many, lotes de 10.000'), 0)} s com insert_many"
    rede = med("E10", "Supabase", "latência (SELECT 1)") * 1000
    n["leve_supabase"] = f"{br(med('E10', 'Supabase', 'C01, cliente') * 1000, 0)} ms (a rede leva ~{br(rede, 0)} ms)"
    n["leve_mongo"] = f"{br(med('E10', 'MongoDB', 'C01, cliente') * 1000, 0)} ms"
    n["c10_supabase"] = f"{br(med('E10', 'Supabase', 'C10, cliente') * 1000, 0)} ms"
    n["c10_mongo"] = f"{br(med('E10', 'MongoDB', 'C10, cliente') * 1000, 0)} ms"

    # E10
    sp = {f"C{i:02d}": med("E10", "Spark SQL", f"C{i:02d}, cliente") for i in range(1, 11)}
    sb = {f"C{i:02d}": med("E10", "Supabase", f"C{i:02d}, cliente") for i in range(1, 11)}
    agg = [sp[c] / sb[c] for c in ["C01", "C02", "C03", "C05", "C06", "C08"]]
    fato = [sp[c] / sb[c] for c in ["C04", "C07", "C09", "C10"]]
    n["e10_texto"] = (f"Nos bancos, as consultas em agregados levam o tempo da rede (~{br(rede, 0)} ms); o Spark, sem "
                      f"rede, leva de {br(min(sp.values()), 2)} a {br(max(sp.values()), 1)} s em qualquer consulta, por "
                      f"agendar jobs no YARN.")
    n["e10_notas"] = ("Mediana de 4 execuções quentes de cada consulta, no recorte de 1 família em 3.000. O traço preto é o "
                      "tempo no servidor (EXPLAIN ANALYZE no PostgreSQL, explain no MongoDB, duração dos jobs no Spark). "
                      f"O Supabase responde de {br(min(agg), 0)} a {br(max(agg), 0)} vezes mais rápido que o Spark nas "
                      f"consultas sobre agregados e de {br(min(fato), 0)} a {br(max(fato), 0)} vezes nas que leem a fato; "
                      "o Spark fica para o processamento da base inteira.")

    # E1, técnicas e conclusões: preenchidos depois da rodada noturna (ver escrever_textos)
    n.update(textos_spark(r, q, med))
    (AQUI / "numeros.json").write_text(json.dumps(n, ensure_ascii=False, indent=1), encoding="utf-8")
    print("numeros.json gravado")


def textos_spark(r, q, med):
    """Destaques do E1 e das técnicas (números grandes nos slides) e as conclusões, calculados dos resultados."""
    saida = {}
    # ---- E1
    e1 = r[r.experimento == "E1"].copy()
    e1["mi"] = e1["tamanho"].str.extract(r"([\d.]+) mi de linhas")[0].astype(float)
    e1q = e1[(e1.status == "ok") & (e1.fria.astype(str).str.lower() == "false")]
    t = e1q.groupby(["tecnologia", "mi"])["segundos"].median().unstack(0)
    maior, menor = e1["mi"].max(), e1["mi"].min()

    def em(tec, mi):
        return float(t.loc[mi, tec]) if tec in t and mi in t.index else float("nan")

    def tempo(x):
        return f"{br(x / 60, 0)} min" if x >= 120 else f"{br(x, 0 if x >= 10 else 1)} s"
    numeros = []
    if maior == maior:
        numeros.append([f"{tempo(em('DuckDB', maior))} × {tempo(em('PySpark no YARN', maior))}",
                        f"DuckDB × Spark no YARN na base inteira ({br(maior / 1000, 2)} bi de linhas)"])
        numeros.append([f"{tempo(em('PySpark no YARN', menor))}",
                        f"Spark no YARN com 1 mês ({br(menor, 0)} mi de linhas): quase tudo é subir a aplicação"])
        falha = e1[(e1.tecnologia == "pandas") & (e1.status != "ok")].sort_values("mi")
        if len(falha):
            numeros.append([f"{br(falha.iloc[0].mi, 0)} mi", "de linhas: o pandas passa dos 5 GB de memória"])
    saida["e1_numeros"] = numeros
    saida["e1_notas"] = ("O mesmo agregado (parcelas, valor e famílias distintas por mês e UF) em frações da silver, "
                         "5 execuções por tamanho, mediana das 4 quentes. Num PC só o DuckDB vence em todos os "
                         "tamanhos: lê o Parquet em paralelo, sem rede e sem coordenar executores. O pandas carrega tudo "
                         "na memória e para cedo. O Spark paga dezenas de segundos de partida, mas é o único que "
                         "distribui o trabalho por várias máquinas, que é para quando os dados não cabem numa.")
    # ---- técnicas (as maiores razões da figura 20)
    pares = [("E12", "agregado pronto na gold (C10 no Spark)", "C10 na fato, cliente", "C10 no agregado, cliente",
              "segundos", "Spark SQL"),
             ("E11", "índice de ano e mês no $lookup (C09, MongoDB)", "C09, sem índices", "C09, com índices",
              "segundos_servidor", "MongoDB"),
             ("E5", "broadcast join no lugar do sort-merge", "sort-merge join", "broadcast join", "segundos", None),
             ("E6", "partição por mês num filtro de um mês", "um mês (jul/2025), sem partição",
              "um mês (jul/2025), particionada por ano/mês", "segundos", None),
             ("E3", "Parquet zstd em vez de CSV", "CSV, ler e agregar", "Parquet zstd, ler e agregar", "segundos",
              None)]
    tec = []
    for exp, rotulo, lenta, rapida, col, tecnologia in pares:
        a, b = med(exp, tecnologia, lenta, col=col), med(exp, tecnologia, rapida, col=col)
        if a == a and b == b and b > 0:
            tec.append((a / b, rotulo))
    tec.sort(reverse=True)
    saida["tecnicas_numeros"] = [[f"{br(v, 0 if v >= 10 else 1)}×", rot] for v, rot in tec[:3]]
    saida["tecnicas_notas"] = ("Cada barra é a mediana sem a técnica dividida pela mediana com ela. As maiores economias "
                               "vêm de não fazer o trabalho: o agregado pronto (calcular uma vez, consultar muitas), o "
                               "índice que evita ler a coleção inteira dentro do $lookup e o broadcast, que evita "
                               "embaralhar a silver. O cache não compensa numa consulta só, e o inferSchema lê os CSV "
                               "uma vez a mais.")
    saida["conclusoes"] = [
        "O Spark no cluster processou 1,63 bilhão de parcelas em 6 h, da bronze à gold, com a validação batendo com a "
        "Parte 1 em todos os meses",
        "A gold em esquema estrela serve o painel pelos agregados; na leitura da fato, a silver ganha",
        "Os bancos grátis na nuvem respondem ao painel em décimos de segundo; o Spark fica com o processamento pesado",
        "Valores reais, saídas de jul/2025, cobertura × pobreza e o que falta no Auxílio Brasil: as perguntas abertas "
        "da Parte 1 têm resposta",
    ]
    saida["conclusoes_notas"] = ("Fechar com o que fica: o caminho dos dados funciona de ponta a ponta e foi conferido "
                                 "em cada camada; os experimentos mostram onde cada tecnologia vale a pena.")
    return saida


if __name__ == "__main__":
    main()
