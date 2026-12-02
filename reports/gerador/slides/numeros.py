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
        return "-"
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

    recortar_mapa()
    n = {"tamanhos": {f.name: list(Image.open(f).size) for f in FIG.iterdir() if f.suffix in (".png", ".jpg")}}
    copy_sem = med("E9", "Supabase", "COPY sem chaves estrangeiras nem índices")
    copy_com = med("E9", "Supabase", "COPY")
    n["carga_supabase"] = (f"{br(copy_sem, 1)} s com COPY sem chaves e índices e {br(copy_com, 0)} s com eles"
                           if copy_sem == copy_sem else f"{br(copy_com, 0)} s com COPY")
    n["carga_mongo"] = f"{br(med('E9', 'MongoDB', 'insert_many, lotes de 10.000'), 0)} s com insert_many"
    rede = med("E10", "Supabase", "latência (SELECT 1)") * 1000
    n["leve_supabase"] = f"{br(med('E10', 'Supabase', 'C01, cliente') * 1000, 0)} ms (a rede leva uns {br(rede, 0)} ms)"
    n["leve_mongo"] = f"{br(med('E10', 'MongoDB', 'C01, cliente') * 1000, 0)} ms"
    n["c10_supabase"] = f"{br(med('E10', 'Supabase', 'C10, cliente') * 1000, 0)} ms"
    n["c10_mongo"] = f"{br(med('E10', 'MongoDB', 'C10, cliente') * 1000, 0)} ms"

    # E10
    sp = {f"C{i:02d}": med("E10", "Spark SQL", f"C{i:02d}, cliente") for i in range(1, 11)}
    sb = {f"C{i:02d}": med("E10", "Supabase", f"C{i:02d}, cliente") for i in range(1, 11)}
    agg = [sp[c] / sb[c] for c in ["C01", "C02", "C03", "C05", "C06", "C08"]]
    fato = [sp[c] / sb[c] for c in ["C04", "C07", "C09", "C10"]]
    n["e10_texto"] = (f"Nos bancos, as consultas nos agregados levam praticamente o tempo da rede (uns {br(rede, 0)} ms), "
                      f"e o Spark leva de {br(min(sp.values()), 2)} a {br(max(sp.values()), 1)} s em qualquer consulta, só "
                      f"para agendar os jobs no YARN.")
    n["e10_notas"] = ("Cada barra é a mediana de 4 execuções quentes de cada consulta, no recorte de 1 família em 3.000, e o "
                      "traço preto é o tempo no servidor (EXPLAIN ANALYZE no PostgreSQL, explain no MongoDB e a duração dos "
                      f"jobs no Spark). O Supabase responde de {br(min(agg), 0)} a {br(max(agg), 0)} vezes mais rápido que o "
                      f"Spark nas consultas sobre agregados e de {br(min(fato), 0)} a {br(max(fato), 0)} vezes nas que leem a "
                      "fato, então o Spark fica para o processamento da base inteira.")

    # E1, técnicas e conclusões: preenchidos depois da rodada noturna (ver escrever_textos)
    n.update(textos_spark(r, q, med))
    n.update(dados_graficos(r, med))
    (AQUI / "numeros.json").write_text(json.dumps(n, ensure_ascii=False, indent=1), encoding="utf-8")
    print("numeros.json gravado")


MESES = ["jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez"]


def rotulo_mes(periodo) -> str:
    p = str(periodo)
    return f"{MESES[int(p[4:6]) - 1]}/{p[2:4]}"


def recortar_mapa():
    """O mapa da Parte 1 sem o título embutido (no slide o título é o do próprio slide), e um recorte só do mapa, sem
    a barra de cores, para os slides em HTML (lá a legenda é texto)."""
    origem = FIG / "fig07_mapa_taxa_municipios_2025.png"
    if origem.exists():
        im = Image.open(origem)
        w, h = im.size
        recorte = im.crop((0, int(h * 0.06), w, h))
        recorte.save(FIG / "slide_mapa_cobertura_2025.png")
        rw, rh = recorte.size
        recorte.crop((int(rw * 0.035), int(rh * 0.018), int(rw * 0.636), int(rh * 0.952))).save(
            FIG / "slide_mapa_municipios_2025.png", optimize=True)


def dados_graficos(r, med):
    """Séries dos gráficos nativos dos slides: a gold (warehouse/resultados), os experimentos e a série mensal do
    Supabase (a mesma da figura 10)."""
    import sys
    sys.path.insert(0, str(RAIZ))
    gold = RAIZ / "warehouse" / "resultados"
    g = {}

    # famílias e valor real por família, mês a mês, com a fase vigente
    from src.figuras_parte2 import serie_brasil
    serie = serie_brasil()
    g["serie_mes"] = [{"periodo": str(x.periodo), "fase": x.fase_vigente,
                       "familias_mi": round(float(x.familias) / 1e6, 2),
                       "valor_real": round(float(x.valor_real_familia))} for x in serie.itertuples()]

    # saídas por mês desde 2024 e, em julho de 2025, por faixa do valor recebido em junho
    c6 = pd.read_csv(gold / "C06.csv", dtype={"periodo": str})
    c6 = c6[c6.periodo >= "202401"]
    g["saidas_mes"] = [{"periodo": p, "rotulo": rotulo_mes(p), "mil": round(v / 1000)}
                       for p, v in zip(c6.periodo, c6.saidas)]
    c7 = pd.read_csv(gold / "C07.csv")
    c7 = c7[c7.familias_em_junho >= 1000]  # as três primeiras faixas têm menos de 20 famílias
    g["saidas_faixa"] = [{"faixa": f.replace(",99", ""), "pct": float(pc), "mil": round(sa / 1000)}
                         for f, pc, sa in zip(c7.valor_em_junho, c7.pct_da_faixa_que_saiu, c7.sairam_em_julho)]

    # cobertura por região em 2024: por habitante e por pessoa pobre
    c8 = pd.read_csv(gold / "C08.csv")
    tot = c8[c8.uf_ou_total == "total"].set_index("regiao")
    g["regioes"] = [{"regiao": reg, "cobertura": float(tot.loc[reg, "cobertura"]),
                     "por_100_pobres": float(tot.loc[reg, "familias_por_100_pobres"]),
                     "pct_pobres": float(tot.loc[reg, "pct_pobres"])}
                    for reg in ["Norte", "Nordeste", "Centro-Oeste", "Sudeste", "Sul"]]

    # Auxílio Brasil: valor na base contra o total divulgado, nos meses com total oficial
    c9 = pd.read_csv(gold / "C09.csv", dtype={"periodo": str})
    c9 = c9[c9.valor_oficial_bi.notna()]
    g["auxilio"] = [{"rotulo": rotulo_mes(p), "base": float(b), "oficial": float(o), "falta_pct": float(f)}
                    for p, b, o, f in zip(c9.periodo, c9.valor_base_bi, c9.valor_oficial_bi, c9.pct_fora_da_base)]

    # valor médio real por família em cada fase (reais de set/2026)
    c2 = pd.read_csv(gold / "C02.csv")
    g["fases_valor"] = [{"fase": f, "real": round(float(v)), "nominal": round(float(n_))}
                        for f, v, n_ in zip(c2.fase, c2.valor_real_por_familia, c2.valor_por_familia)]

    # E1: até onde cada motor chegou (maior fração com execução que terminou) e o tempo nela
    e1 = r[r.experimento == "E1"].copy()
    e1["mi"] = e1["tamanho"].str.extract(r"([\d.]+) mi de linhas")[0].astype(float)
    e1["fracao"] = e1["tamanho"].str.split(" ").str[0]
    g["e1_alcance"] = []
    for tec, nome in [("pandas", "pandas"), ("DuckDB", "DuckDB"), ("PySpark local", "Spark local"),
                      ("PySpark no YARN", "Spark no YARN")]:
        ok = e1[(e1.tecnologia == tec) & (e1.status == "ok")]
        if ok.empty:
            continue
        maior = ok["mi"].max()
        quentes = ok[(ok["mi"] == maior) & (ok.fria.astype(str).str.lower() == "false")]["segundos"].median()
        g["e1_alcance"].append({"motor": nome, "mi": float(maior), "fracao": ok[ok["mi"] == maior].fracao.iloc[0],
                                "segundos": float(quentes)})

    # técnicas: quantas vezes mais rápido com a técnica (mediana sem / mediana com)
    pares = [("E12", "Agregado pronto na gold (C10)", "C10 na fato, cliente", "C10 no agregado, cliente", "segundos",
              "Spark SQL"),
             ("E11", "Índices no MongoDB (C09)", "C09, sem índices", "C09, com índices", "segundos_servidor", "MongoDB"),
             ("E5", "Broadcast join com municípios", "sort-merge join", "broadcast join", "segundos", None),
             ("E11", "Índices no Supabase (C07)", "C07, sem índices", "C07, com índices", "segundos_servidor", "Supabase"),
             ("E4", "Schema declarado ao ler CSV", "CSV, inferSchema", "CSV, schema explícito (StructType)", "segundos",
              None),
             ("E3", "Parquet no lugar do CSV", "CSV, ler e agregar", "Parquet zstd, ler e agregar", "segundos", None),
             ("E8", "Cache numa consulta repetida", "sem cache", "com cache() (a 1ª execução preenche)", "segundos",
              None),
             ("E6", "Partição por mês", "um mês (jul/2025), sem partição",
              "um mês (jul/2025), particionada por ano/mês", "segundos", None)]
    g["tecnicas"] = []
    for exp, rotulo, lenta, rapida, col, tecnologia in pares:
        a, b = med(exp, tecnologia, lenta, col=col), med(exp, tecnologia, rapida, col=col)
        if a == a and b == b and b > 0:
            g["tecnicas"].append({"tecnica": rotulo, "exp": exp, "vezes": round(a / b, 1), "sem": a, "com": b})
    g["tecnicas"].sort(key=lambda t: -t["vezes"])

    # E10 e E9: tempo de consulta (cliente) e carga do recorte
    g["e10"] = {c: {t: med("E10", t, f"{c}, cliente") for t in ["Spark SQL", "Supabase", "MongoDB"]}
                for c in ["C01", "C07", "C09", "C10"]}
    g["carga"] = {"Supabase": med("E9", "Supabase", "COPY"), "MongoDB": med("E9", "MongoDB", "insert_many, lotes de 10.000")}
    return g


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
        return f"{br(x / 60, 0)} min" if x >= 600 else f"{br(x, 0 if x >= 10 else 1)} s"
    # onde cada motor parou: maior tamanho que terminou e primeiro tamanho sem nenhuma execução ok
    parou = {}
    for tec_, g in e1.groupby("tecnologia"):
        ok = g[g.status == "ok"]
        ruins = g[(g.status != "ok") & ~g["mi"].isin(ok["mi"])].sort_values("mi")
        parou[tec_] = {"maior_ok": ok["mi"].max() if len(ok) else float("nan"),
                       "fracao": ruins.iloc[0].tamanho.split(" (")[0] if len(ruins) else ""}
    so_yarn = all(parou.get(t_, {}).get("maior_ok", 0) < maior for t_ in ["pandas", "DuckDB", "PySpark local"])
    numeros = []
    if maior == maior:
        if so_yarn:
            numeros.append([tempo(em("PySpark no YARN", maior)),
                            f"Spark no YARN com a base inteira ({br(maior / 1000, 2)} bi de linhas)"])
            dk = parou.get("DuckDB", {})
            numeros.append([tempo(em("DuckDB", dk["maior_ok"])),
                            f"DuckDB com {br(dk['maior_ok'], 0)} mi de linhas, contra "
                            f"{tempo(em('PySpark no YARN', dk['maior_ok']))} do Spark no YARN"])
            fr = [parou[t_]["fracao"] for t_ in ["pandas", "DuckDB", "PySpark local"]]
            numeros.append(["3 de 4", f"motores ficaram sem memória antes (pandas em {fr[0]}, DuckDB em {fr[1]} "
                                      f"e Spark local em {fr[2]})"])
        else:
            numeros.append([f"{tempo(em('DuckDB', maior))} e {tempo(em('PySpark no YARN', maior))}",
                            f"DuckDB e Spark no YARN na base inteira ({br(maior / 1000, 2)} bi de linhas)"])
            numeros.append([f"{tempo(em('PySpark no YARN', menor))}",
                            f"Spark no YARN com 1 mês ({br(menor, 0)} mi de linhas): quase tudo é subir a aplicação"])
    saida["e1_numeros"] = numeros
    saida["e1_so_yarn"] = bool(so_yarn)
    saida["e1_titulo"] = ("Só o Spark no YARN fez a base inteira" if so_yarn
                          else "Tempo conforme o tamanho dos dados")
    saida["e1_notas"] = ("É o mesmo agregado (parcelas, valor e famílias distintas por mês e UF) em frações da silver, com "
                         "5 execuções por tamanho (3 em 50% e 100%) e a mediana das quentes. Com um mês, o Spark gasta "
                         "quase tudo só para subir a aplicação, e enquanto o dado cabe na memória o DuckDB é o mais "
                         "rápido. Contar famílias distintas guarda cada par de mês, UF e família, então o pandas (5 GB), o "
                         "DuckDB (4 GB) e o Spark local (4 GB de heap para 12 tarefas) ficam sem memória pelo caminho, e o "
                         "Spark no YARN, que divide o trabalho entre os executores e grava o shuffle no disco, termina a "
                         "base inteira."
                         if so_yarn else
                         "É o mesmo agregado (parcelas, valor e famílias distintas por mês e UF) em frações da silver, "
                         "com 5 execuções por tamanho e a mediana das quentes. Num PC só o DuckDB vence em todos os "
                         "tamanhos, o pandas carrega tudo na memória e para cedo, e o Spark gasta dezenas de segundos "
                         "para subir, mas é o único que divide o trabalho entre várias máquinas.")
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
                               "vêm de não refazer trabalho, com o agregado pronto (calcular uma vez e consultar muitas), "
                               "o índice que evita ler a coleção inteira dentro do $lookup e o broadcast, que evita "
                               "embaralhar a silver. O cache não compensa numa consulta só, e o inferSchema lê os CSV "
                               "uma vez a mais.")
    c01_silver, c01_gold = med("E7", "PySpark no YARN", "C01 na silver"), med("E7", "PySpark no YARN", "C01 na gold")
    rede = med("E10", "Supabase", "latência (SELECT 1)") * 1000
    saida["conclusoes"] = [
        ("Num PC, o DuckDB é o mais rápido enquanto o dado cabe na memória, mas na base inteira só o Spark no YARN "
         "terminou, então ele vale a pena para montar a silver e a gold" if so_yarn else
         "Num PC só, o DuckDB vence o Spark em todos os tamanhos, e o Spark vale a pena quando o dado não cabe numa "
         "máquina"),
        f"Na gold em esquema estrela, um agregado sai em {br(c01_gold, 1)} s, contra {br(c01_silver / 60, 0)} min "
        "na silver",
        f"Entre relacional e documentos, o Supabase carrega e consulta a fato mais rápido, e nos agregados os dois "
        f"levam o tempo da rede (uns {br(rede, 0)} ms)",
        "As perguntas que ficaram abertas na Parte 1 (valor real, saídas de jul/2025, cobertura e pobreza e o que "
        "falta no Auxílio Brasil) agora têm resposta",
    ]
    saida["conclusoes_notas"] = ("Fecho respondendo à pergunta do trabalho. O processamento distribuído vale a pena "
                                 "quando o dado não cabe numa máquina, e neste projeto o modelo relacional serviu melhor "
                                 "ao consumo analítico. E conferi o caminho dos dados em cada camada, da bronze até os "
                                 "bancos.")
    return saida


if __name__ == "__main__":
    main()
