"""Figuras da Parte 2 (relatório e notebook 06): análises novas e desempenho.

    docker compose exec jupyter python src/figuras_parte2.py            todas
    docker compose exec jupyter python src/figuras_parte2.py fig11 fig16

As figuras analíticas leem os resultados das consultas na gold (warehouse/resultados/, base inteira) e, quando
precisam de séries mensais, o Supabase (usuário só leitura); as de desempenho leem benchmarks/resultados.csv. Saída em
reports/figuras/. Cores: a paleta categórica validada para daltonismo (azul, laranja e verde-água nas três fases, na
ordem fixa), azul sequencial para magnitude e azul × vermelho com cinza no meio para variação.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib.colors import LinearSegmentedColormap, TwoSlopeNorm  # noqa: E402
from matplotlib.ticker import FuncFormatter  # noqa: E402

RAIZ = Path(__file__).resolve().parents[1]
FIGURAS = Path(os.environ.get("FIGURAS_DIR") or RAIZ / "reports" / "figuras")  # outra pasta: prévia
GOLD = RAIZ / "warehouse" / "resultados"
RESULTADOS = Path(os.environ.get("BENCHMARKS_CSV") or RAIZ / "benchmarks" / "resultados.csv")

AZUL, LARANJA, AGUA, AMARELO, MAGENTA = "#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac"
VERMELHO, CINZA, CINZA_CLARO = "#ec4647", "#9c9c9c", "#efefef"
TINTA, TINTA_2, GRADE, EIXO = "#191919", "#666666", "#e7e7e7", "#c2c2c2"
COR_FASE = {"Bolsa Família": AZUL, "Auxílio Brasil": LARANJA, "Novo Bolsa Família": AGUA}
SEQ_AZUL = ["#cce3fd", "#9dc8f7", "#6aabf1", "#338ced", "#2370cd", "#1757ac", "#0e3d7e"]
MESES = ["jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez"]

plt.rcParams.update({
    "font.family": "DejaVu Sans", "font.size": 10, "axes.edgecolor": EIXO, "axes.labelcolor": TINTA_2,
    "axes.titlesize": 11, "axes.titleweight": "bold", "axes.titlecolor": TINTA, "axes.titlelocation": "left",
    "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True, "axes.grid.axis": "y",
    "grid.color": GRADE, "grid.linewidth": 0.8, "xtick.color": TINTA_2, "ytick.color": TINTA_2,
    "legend.frameon": False, "figure.dpi": 110, "savefig.dpi": 200, "savefig.bbox": "tight",
    "lines.linewidth": 2,
})


def br(x: float, casas: int = 0) -> str:
    return f"{x:,.{casas}f}".replace(",", "_").replace(".", ",").replace("_", ".")


def milhar(casas: int = 0):
    return FuncFormatter(lambda x, _: br(x, casas))


def numero_log(v, _=None) -> str:
    """Rótulo de eixo em escala log sem notação científica: 0,05; 0,5; 5; 50; 5.000."""
    if v <= 0:
        return ""
    casas = 0 if v >= 1 else (1 if v >= 0.1 else (2 if v >= 0.01 else 3))
    return br(v, casas)


def eixo_log(ax, eixo: str = "y") -> None:
    alvo = ax.yaxis if eixo == "y" else ax.xaxis
    alvo.set_major_formatter(FuncFormatter(numero_log))
    alvo.set_minor_formatter(FuncFormatter(lambda v, _: ""))


def rotulo_mes(periodo) -> str:
    p = int(periodo)
    return f"{MESES[p % 100 - 1]}/{p // 100}"


def salvar(fig, nome: str) -> Path:
    FIGURAS.mkdir(parents=True, exist_ok=True)
    caminho = FIGURAS / f"{nome}.png"
    fig.savefig(caminho)
    plt.close(fig)
    print(f"{caminho.relative_to(RAIZ)}")
    return caminho


def supabase(sql: str, params: dict | None = None) -> pd.DataFrame:
    import psycopg
    sys.path.insert(0, str(RAIZ))
    from spark.comum import variavel_env
    with psycopg.connect(variavel_env("SUPABASE_DB_URL_PAINEL")) as conn, conn.cursor() as cur:
        cur.execute(sql, params or {})
        df = pd.DataFrame(cur.fetchall(), columns=[c.name for c in cur.description])
    for c in df.columns:  # numeric do PostgreSQL vem como Decimal
        if df[c].dtype == object and len(df) and type(df[c].dropna().iloc[0]).__name__ == "Decimal":
            df[c] = df[c].astype(float)
    return df


def serie_brasil() -> pd.DataFrame:
    df = supabase("""
        SELECT t.periodo, t.data, t.fase_vigente, b.familias, b.familias_mes_corrente, b.valor_total,
               b.valor_mes_corrente, b.valor_real_mes_corrente, b.familias_100mil_hab
        FROM dw.agg_brasil_mes b JOIN dw.dim_tempo t ON t.sk_tempo = b.sk_tempo ORDER BY t.periodo""")
    df["data"] = pd.to_datetime(df["data"])
    df["valor_real_familia"] = df["valor_real_mes_corrente"] / df["familias_mes_corrente"]
    return df


def marcar_fases(ax, df: pd.DataFrame, coluna: str) -> None:
    """Uma linha por fase, emendada na fronteira para não deixar buraco."""
    for fase, cor in COR_FASE.items():
        parte = df[df.fase_vigente == fase]
        if parte.empty:
            continue
        ax.plot(parte["data"], parte[coluna], color=cor, label=fase)
    ax.legend(loc="upper left", ncols=3)


# ---------------------------------------------------------------------------------------------------------------
# Análises
# ---------------------------------------------------------------------------------------------------------------

def fig10() -> Path:
    df = serie_brasil()
    fig, (a, b) = plt.subplots(2, 1, figsize=(9, 6.2), sharex=True)
    df["familias_mi"] = df["familias"] / 1e6
    marcar_fases(a, df, "familias_mi")
    a.set_title("Famílias que receberam no mês (milhões)")
    a.yaxis.set_major_formatter(milhar(0))
    a.set_ylim(0, df["familias_mi"].max() * 1.18)
    jul25 = df[df.periodo == "202507"].iloc[0]
    a.annotate(f"jul/2025: {br(jul25.familias_mi, 1)} mi\n(fim da Regra de Proteção)", (jul25.data, jul25.familias_mi),
               xytext=(-120, -38), textcoords="offset points", color=TINTA_2, fontsize=9,
               arrowprops=dict(arrowstyle="-", color=EIXO))
    marcar_fases(b, df, "valor_real_familia")
    b.set_title("Valor médio por família no mês, em reais de set/2026 (IPCA)")
    b.yaxis.set_major_formatter(FuncFormatter(lambda x, _: f"R$ {br(x)}"))
    b.get_legend().remove()
    b.set_ylim(0, df["valor_real_familia"].max() * 1.12)
    fig.tight_layout()
    return salvar(fig, "fig10_familias_e_valor_real")


def fig11() -> Path:
    d = pd.read_csv(GOLD / "C06.csv", dtype={"periodo": str})
    d["data"] = pd.to_datetime(d["periodo"], format="%Y%m")
    entradas = (d["novas"] + d["retornos"]) / 1e6
    fig, ax = plt.subplots(figsize=(9, 4))
    ax.bar(d["data"], entradas, width=24, color=AZUL, label="entraram (novas ou de volta)")
    ax.bar(d["data"], -d["saidas"] / 1e6, width=24, color=VERMELHO, label="saíram")
    ax.axhline(0, color=EIXO, linewidth=1)
    ax.set_title("Famílias que entraram e saíram do programa em cada mês (milhões)")
    ax.yaxis.set_major_formatter(FuncFormatter(lambda x, _: br(abs(x), 1)))
    notas = [("202507", "saidas", "jul/2025: {v} mi saíram", (-170, -16)),
             ("202303", "saidas", "mar/2023, início do\nNovo Bolsa Família: {v} mi saíram", (-215, -4)),
             ("202201", "entradas", "jan/2022: {v} mi entraram\n(fila do Auxílio Brasil zerada)", (14, -10))]
    d["entradas"] = d["novas"] + d["retornos"]
    for per, coluna, texto, desloc in notas:
        linha = d[d.periodo == per]
        if linha.empty:
            continue
        r = linha.iloc[0]
        valor = r[coluna] / 1e6
        ax.annotate(texto.format(v=br(valor, 2)), (r.data, valor if coluna == "entradas" else -valor), xytext=desloc,
                    textcoords="offset points", color=TINTA_2, fontsize=9, va="center",
                    arrowprops=dict(arrowstyle="-", color=EIXO))
    ax.set_ylim(-1.95, 3.6)
    ax.legend(loc="upper right")
    fig.tight_layout()
    return salvar(fig, "fig11_entradas_e_saidas")


def fig12() -> Path:
    todas = pd.read_csv(GOLD / "C07.csv")
    d = todas[todas.familias_em_junho >= 1000].reset_index(drop=True)
    fora = todas[todas.familias_em_junho < 1000]
    fig, ax = plt.subplots(figsize=(8, 3.6))
    y = np.arange(len(d))[::-1]
    ax.barh(y, d["pct_da_faixa_que_saiu"], color=AZUL, height=0.62)
    ax.set_yticks(y, d["valor_em_junho"])
    ax.grid(axis="x")
    ax.grid(axis="y", visible=False)
    ax.set_xlabel("% das famílias da faixa que não receberam em jul/2025")
    for yi, pct, n in zip(y, d["pct_da_faixa_que_saiu"], d["sairam_em_julho"]):
        ax.text(pct + 0.4, yi, f"{br(pct, 1)}% ({br(n)} famílias)", va="center", color=TINTA_2, fontsize=9)
    ax.set_xlim(0, d["pct_da_faixa_que_saiu"].max() * 1.5)
    ax.set_title("Quem saiu em jul/2025, pelo valor recebido em junho")
    if not fora.empty:
        ax.text(0, -0.28, f"Fora do gráfico, as faixas com menos de mil famílias em junho ({br(fora.familias_em_junho.sum())} "
                f"famílias no total).", transform=ax.transAxes, fontsize=8, color=TINTA_2)
    fig.tight_layout()
    return salvar(fig, "fig12_saidas_jul2025_por_faixa")


def fig13() -> Path:
    d = pd.read_csv(GOLD / "C08.csv")
    ufs = d[d.uf_ou_total != "total"].copy()
    totais = d[d.uf_ou_total == "total"].set_index("regiao")
    cor = ufs["regiao"].map({"Nordeste": AZUL, "Sul": LARANJA}).fillna(CINZA)
    fig, ax = plt.subplots(figsize=(8.5, 5.4))
    ax.scatter(ufs["pct_pobres"], ufs["cobertura"], s=70, c=cor, edgecolor="white", linewidth=2, zorder=3)
    desloc = {"SE": (6, -11), "BA": (-16, 4), "MS": (-19, 2), "MG": (5, 5), "SP": (-17, 3), "PR": (5, -9)}
    for _, r in ufs.iterrows():
        ax.annotate(r.uf_ou_total, (r.pct_pobres, r.cobertura), xytext=desloc.get(r.uf_ou_total, (5, 3)),
                    textcoords="offset points", fontsize=8, color=TINTA_2)
    ax.set_xlabel("% de pessoas abaixo da linha de pobreza nacional (PNAD Contínua, 2024)")
    ax.set_ylabel("famílias atendidas por 100 mil habitantes (média de 2024)")
    ax.yaxis.set_major_formatter(milhar(0))
    ax.grid(axis="x")
    texto = "Famílias atendidas para cada 100\npessoas em situação de pobreza:\n" + "\n".join(
        f"{reg}: {br(totais.loc[reg, 'familias_por_100_pobres'], 1)}" for reg in
        ["Nordeste", "Sul", "Norte", "Sudeste", "Centro-Oeste"] if reg in totais.index)
    ax.text(0.98, 0.04, texto, transform=ax.transAxes, ha="right", va="bottom", fontsize=9, color=TINTA,
            bbox=dict(boxstyle="round,pad=0.5", facecolor="white", edgecolor=GRADE))
    from matplotlib.lines import Line2D
    ax.legend(handles=[Line2D([], [], marker="o", linestyle="", color=c, label=l, markersize=8)
                       for l, c in [("Nordeste", AZUL), ("Sul", LARANJA), ("outras regiões", CINZA)]],
              loc="upper left")
    ax.set_title("Cobertura × pobreza por UF em 2024")
    fig.tight_layout()
    return salvar(fig, "fig13_cobertura_pobreza_uf")


def fig14() -> Path:
    d = pd.read_csv(GOLD / "C09.csv", dtype={"periodo": str})
    d["rotulo"] = d["periodo"].map(rotulo_mes)
    x = np.arange(len(d))
    fig, (a, b) = plt.subplots(2, 1, figsize=(9, 6.4), sharex=True)
    a.plot(x, d["valor_por_familia"], color=AZUL, marker="o", markersize=5, label="valor por família na base do Portal")
    a.step(x, d["piso"], where="mid", color=TINTA_2, linestyle="--", linewidth=1.5, label="piso legal por família")
    a.set_ylim(0, 700)
    a.yaxis.set_major_formatter(FuncFormatter(lambda v, _: f"R$ {br(v)}"))
    a.legend(loc="upper left", ncols=2)
    a.set_title("Auxílio Brasil: valor por família na base × piso legal")
    largura = 0.4
    b.bar(x - largura / 2, d["valor_base_bi"], width=largura, color=AZUL, label="na base do Portal")
    b.bar(x + largura / 2, d["valor_oficial_bi"], width=largura, color=LARANJA, label="divulgado pelo governo")
    for xi, pct, ofi in zip(x, d["pct_fora_da_base"], d["valor_oficial_bi"]):
        if pd.notna(pct):
            b.text(xi + largura / 2, ofi + 0.25, f"{br(abs(pct)) if abs(pct) < 0.5 else br(pct)}%", ha="center",
                   fontsize=8, color=TINTA_2)
    b.set_ylabel("R$ bilhões no mês")
    b.legend(loc="upper left", ncols=2)
    b.set_title("Total pago na base × total divulgado (o % é a parte que não está na base)")
    b.set_xticks(x, d["rotulo"], rotation=45, ha="right")
    fig.tight_layout()
    return salvar(fig, "fig14_auxilio_brasil_base_x_oficial")


def fig15() -> Path:
    import geopandas as gpd
    d = supabase("""
        SELECT m.cod_ibge, a.ano, a.familias_100mil_hab
        FROM dw.agg_municipio_ano a JOIN dw.dim_municipio m ON m.sk_municipio = a.sk_municipio
        WHERE a.ano IN (2019, 2025)""")
    p = d.pivot(index="cod_ibge", columns="ano", values="familias_100mil_hab").dropna()
    p["variacao"] = 100 * (p[2025] / p[2019] - 1)
    malhas = RAIZ / "data" / "bronze" / "referencias" / "malhas_ibge_2025"
    mun = gpd.read_file("zip://" + (malhas / "BR_Municipios_2025.zip").as_posix())
    ufs = gpd.read_file("zip://" + (malhas / "BR_UF_2025.zip").as_posix())
    mun["cod_ibge"] = mun["CD_MUN"].astype(int)
    mun = mun.merge(p[["variacao"]], left_on="cod_ibge", right_index=True, how="left")
    cmap = LinearSegmentedColormap.from_list("div", ["#ec4647", "#f5a3a3", CINZA_CLARO, "#84b9f3", "#1757ac"])
    fig, ax = plt.subplots(figsize=(8, 8))
    mun.plot(column="variacao", cmap=cmap, norm=TwoSlopeNorm(vmin=-60, vcenter=0, vmax=120), ax=ax, linewidth=0,
             missing_kwds={"color": "white"}, legend=True,
             legend_kwds={"shrink": 0.55, "label": "variação da cobertura de 2019 a 2025 (%)", "extend": "both"})
    ufs.boundary.plot(ax=ax, color="white", linewidth=0.6)
    ax.set_axis_off()
    acima = (p["variacao"] > 0).mean()
    ax.set_title(f"Cobertura por município: 2025 contra 2019 ({br(100 * acima)}% dos municípios aumentaram)")
    fig.tight_layout()
    return salvar(fig, "fig15_mapa_variacao_cobertura_2019_2025")


# ---------------------------------------------------------------------------------------------------------------
# Desempenho (benchmarks/resultados.csv)
# ---------------------------------------------------------------------------------------------------------------

def resultados(experimento: str, quentes: bool = True) -> pd.DataFrame:
    if not RESULTADOS.exists():
        return pd.DataFrame()
    r = pd.read_csv(RESULTADOS)
    r = r[r.experimento == experimento]
    if quentes:
        r = r[(r.status == "ok") & ~r.fria.astype(str).str.lower().eq("true")]
    return r


def fig16() -> Path | None:
    r = resultados("E1", quentes=False)
    if r.empty:
        return None
    r["linhas_mi"] = r["tamanho"].str.extract(r"([\d.]+) mi de linhas").astype(float)
    ok = r[(r.status == "ok") & ~r.fria.astype(str).str.lower().eq("true")]
    med = ok.groupby(["tecnologia", "linhas_mi"])["segundos"].median().reset_index()
    fig, ax = plt.subplots(figsize=(8.5, 5))
    cores = {"pandas": MAGENTA, "DuckDB": AGUA, "PySpark local": LARANJA, "PySpark no YARN": AZUL}
    for tec, cor in cores.items():
        m = med[med.tecnologia == tec]
        if m.empty:
            continue
        ax.plot(m["linhas_mi"], m["segundos"], color=cor, marker="o", markersize=6, label=tec)
        ultimo = m.iloc[-1]
        acima = tec == "PySpark local"  # termina perto da linha do YARN: o nome vai acima e à esquerda do ponto
        ax.annotate(tec, (ultimo.linhas_mi, ultimo.segundos), xytext=(-6, 9) if acima else (6, 0),
                    textcoords="offset points", ha="right" if acima else "left", va="center", fontsize=9,
                    color=TINTA_2)
        tem_ok = r[(r.tecnologia == tec) & (r.status == "ok")]["linhas_mi"]
        falhas = r[(r.tecnologia == tec) & (r.status != "ok") & ~r["linhas_mi"].isin(tem_ok)].sort_values("linhas_mi")
        if not falhas.empty:  # o primeiro tamanho sem nenhuma execução que terminou, na altura do último ponto
            x = falhas["linhas_mi"].iloc[0]
            motivo = "passou de 30 min" if falhas["status"].iloc[0] == "limite" else "faltou memória"
            ax.scatter([x], [m["segundos"].iloc[-1]], marker="x", color=cor, s=60, zorder=4)
            ax.annotate(motivo, (x, m["segundos"].iloc[-1]), xytext=(6, -12), textcoords="offset points",
                        fontsize=8, color=TINTA_2)
    ax.set_xscale("log")
    ax.set_yscale("log")
    eixo_log(ax, "x")
    eixo_log(ax, "y")
    ax.grid(axis="x")
    ax.set_xlabel("milhões de linhas da silver (escala log)")
    ax.set_ylabel("segundos (mediana das execuções quentes, log)")
    ax.legend(loc="upper left")
    maior = r["linhas_mi"].max()
    if set(ok[ok.linhas_mi == maior].tecnologia) == {"PySpark no YARN"}:
        ax.set_title("E1. Na base inteira, só o Spark no YARN terminou o agregado")
    else:
        ax.set_title("E1. Tempo conforme o tamanho: parcelas, valor e famílias por mês e UF")
    fig.tight_layout()
    return salvar(fig, "fig16_e1_tempo_tamanho")


def fig17() -> Path | None:
    r = resultados("E2")
    if r.empty:
        return None
    r["executores"] = r["variacao"].str.extract(r"^(\d+)").astype(int)
    med = r.groupby("executores")["segundos"].median()
    speedup = med.loc[med.index.min()] / med
    fig, (a, b) = plt.subplots(1, 2, figsize=(9, 3.8))
    a.plot(med.index, med.values, color=AZUL, marker="o", markersize=7)
    a.set_title("Tempo (s)")
    a.set_xlabel("executores (2 núcleos e 1 GB cada)")
    a.set_xticks(med.index)
    b.plot(speedup.index, speedup.values, color=AZUL, marker="o", markersize=7, label="medido")
    b.plot(speedup.index, speedup.index / speedup.index.min(), color=CINZA, linestyle="--", linewidth=1.5,
           label="ideal (linear)")
    for x, s in speedup.items():
        b.annotate(f"{br(s, 2)}× ({br(100 * s / x * speedup.index.min())}%)", (x, s), xytext=(0, 8),
                   textcoords="offset points", ha="center", fontsize=8, color=TINTA_2)
    a.yaxis.set_major_formatter(milhar(0))
    b.yaxis.set_major_formatter(milhar(1))
    b.set_title("Speedup (e eficiência)")
    b.set_xlabel("executores")
    b.set_xticks(speedup.index)
    b.legend(loc="upper left")
    fig.suptitle("E2. Escalabilidade no YARN: 25% da silver", x=0.01, ha="left", fontweight="bold", color=TINTA)
    fig.tight_layout()
    return salvar(fig, "fig17_e2_executores")


def fig18() -> Path | None:
    r = resultados("E3", quentes=False)
    if r.empty:
        return None
    gravar = r[r.variacao.str.endswith("gravar")].copy()
    gravar["formato"] = gravar["variacao"].str.replace(", gravar", "")
    ler = r[r.variacao.str.endswith("ler e agregar") & (r.status == "ok")
            & ~r.fria.astype(str).str.lower().eq("true")].copy()
    ler["formato"] = ler["variacao"].str.replace(", ler e agregar", "")
    ordem = list(dict.fromkeys(gravar["formato"]))
    tam = gravar.groupby("formato")["bytes_disco"].median().reindex(ordem) / 2**20
    # a gravação é medida uma vez por formato (a primeira e única execução, fria)
    t_gravar = gravar[gravar.status == "ok"].groupby("formato")["segundos"].median().reindex(ordem)
    tempo = ler.groupby("formato")["segundos"].median().reindex(ordem)
    fig, (a, c, b) = plt.subplots(1, 3, figsize=(10, 3.8), sharey=True)
    y = np.arange(len(ordem))[::-1]
    a.barh(y, tam, color=AZUL, height=0.6)
    a.set_yticks(y, ordem)
    a.set_title("Espaço no HDFS (MB)")
    c.barh(y, t_gravar, color=AZUL, height=0.6)
    c.set_title("Gravar (s, 1 execução)")
    b.barh(y, tempo, color=AZUL, height=0.6)
    b.set_title("Ler e agregar (s, mediana)")
    for ax, valores, casas in [(a, tam, 0), (c, t_gravar, 1), (b, tempo, 1)]:
        ax.grid(axis="x")
        ax.grid(axis="y", visible=False)
        ax.xaxis.set_major_formatter(milhar(0))
        ax.set_xlim(right=max(valores) * 1.28)
        for yi, v in zip(y, valores):
            ax.text(v, yi, f" {br(v, casas)}", va="center", fontsize=8, color=TINTA_2)
    fig.suptitle("E3. Formatos de arquivo: 3 meses da silver", x=0.01, ha="left", fontweight="bold", color=TINTA)
    fig.tight_layout()
    return salvar(fig, "fig18_e3_formatos")


def fig19() -> Path | None:
    r = resultados("E10")
    if r.empty:
        return None
    cli = r[r.variacao.str.endswith("cliente")].copy()
    cli["consulta"] = cli["variacao"].str.slice(0, 3)
    med = cli.groupby(["consulta", "tecnologia"])["segundos"].median().unstack()
    # tempo no servidor: EXPLAIN ANALYZE e explain() nos bancos; no Spark, a duração dos jobs (linhas "cliente")
    srv = pd.concat([r[r.variacao.str.contains("servidor")], cli[cli.tecnologia == "Spark SQL"]]).copy()
    srv["consulta"] = srv["variacao"].str.slice(0, 3)
    med_srv = srv.groupby(["consulta", "tecnologia"])["segundos_servidor"].median().unstack()
    med_srv = med_srv.clip(lower=0.0005)  # o explain do MongoDB dá milissegundos inteiros: 0 quer dizer menos de 1 ms
    latencia = r[r.variacao.str.startswith("latência")].groupby("tecnologia")["segundos"].median()
    fig, ax = plt.subplots(figsize=(9.5, 4.6))
    x = np.arange(len(med))
    largura = 0.26
    cores = {"Spark SQL": AZUL, "Supabase": LARANJA, "MongoDB": AGUA}
    for i, (tec, cor) in enumerate(cores.items()):
        if tec in med:
            ax.bar(x + (i - 1) * largura, med[tec], width=largura, color=cor, label=f"{tec}, cliente")
        if tec in med_srv:
            ax.scatter(x + (i - 1) * largura, med_srv[tec], marker="_", s=120, color=TINTA, zorder=4,
                       label="servidor (no Spark, os jobs no cluster)" if i == 0 else None)
    ax.set_yscale("log")
    ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _: br(v, 3 if v < 0.01 else (2 if v < 0.1 else 1))
                                               if v < 1 else br(v)))
    ax.set_xticks(x, med.index)
    ax.set_ylabel("segundos (mediana, escala log)")
    for tec in ["Supabase", "MongoDB"]:
        if tec in latencia:
            ax.axhline(latencia[tec], color=TINTA_2, linestyle=":", linewidth=1,
                       label=f"ida e volta da rede (~{br(latencia.max() * 1000)} ms)" if tec == "Supabase" else None)
    ax.set_ylim(top=6)
    ax.legend(loc="upper left", ncols=3, fontsize=8)
    ax.set_title("E10. As 10 consultas no recorte: Spark SQL (no PC) × Supabase × MongoDB (São Paulo)")
    fig.tight_layout()
    return salvar(fig, "fig19_e10_bancos")


def fig20() -> Path | None:
    """Uma figura-resumo dos experimentos de técnica: quanto cada escolha poupa (razão entre as medianas)."""
    pares = [  # (experimento, rótulo, variação lenta, variação rápida, filtro opcional na variação)
        ("E5", "join com municípios e população", "sort-merge join", "broadcast join"),
        ("E6", "partição por mês num filtro de mês", "um mês (jul/2025), sem partição",
         "um mês (jul/2025), particionada por ano/mês"),
        ("E8", "consulta repetida", "sem cache", "com cache() (a 1ª execução preenche)"),
        ("E12", "C10 no Spark", "C10 na fato, cliente", "C10 no agregado, cliente"),
        ("E4", "ler os CSV com schema explícito", "CSV, inferSchema", "CSV, schema explícito (StructType)"),
        ("E3", "Parquet zstd em vez de CSV", "CSV, ler e agregar", "Parquet zstd, ler e agregar"),
    ]
    linhas = []
    for exp, rotulo, lenta, rapida in pares:
        r = resultados(exp)
        if r.empty:
            continue
        if exp == "E12":
            r = r[r.tecnologia == "Spark SQL"]
        m = r.groupby("variacao")["segundos"].median()
        if lenta in m and rapida in m:
            linhas.append((f"{exp}: {rotulo}", m[lenta], m[rapida]))
    for tec in ["Supabase", "MongoDB"]:
        r = resultados("E11")
        r = r[r.tecnologia == tec]
        if not r.empty:
            for cod in ["C07", "C09"]:
                m = r[r.variacao.str.startswith(cod)].groupby("variacao")["segundos_servidor"].median()
                sem, com = f"{cod}, sem índices", f"{cod}, com índices"
                if sem in m and com in m:
                    linhas.append((f"E11: {cod} no {tec}, índices", m[sem], m[com]))
    if not linhas:
        return None
    d = pd.DataFrame(linhas, columns=["caso", "sem", "com"])
    d["vezes"] = d["sem"] / d["com"]
    d = d.sort_values("vezes")
    fig, ax = plt.subplots(figsize=(8.5, 0.45 * len(d) + 1.2))
    y = np.arange(len(d))
    # a barra parte de 1×: o que fica mais lento cresce para a esquerda
    ax.barh(y, d["vezes"] - 1, left=1, color=[AZUL if v >= 1 else VERMELHO for v in d["vezes"]], height=0.6)
    ax.axvline(1, color=EIXO, linewidth=1)
    ax.set_xlim(left=min(0.5, d["vezes"].min() * 0.7))
    ax.set_xscale("log")
    ax.set_yticks(y, d["caso"])
    ax.grid(axis="x")
    ax.grid(axis="y", visible=False)
    for yi, v, s, c in zip(y, d["vezes"], d["sem"], d["com"]):
        ax.text(max(v, 1), yi, f" {br(v, 1)}× ({br(s, 2)} s → {br(c, 2)} s)", va="center", fontsize=8,
                color=TINTA_2)
    ax.xaxis.set_major_formatter(FuncFormatter(lambda v, _: numero_log(v) + "×"))
    ax.xaxis.set_minor_formatter(FuncFormatter(lambda v, _: ""))
    ax.set_xlim(right=d["vezes"].max() * 4)
    ax.set_xlabel("quantas vezes mais rápido (mediana, escala log)")
    ax.set_title("Quanto cada técnica poupa")
    fig.tight_layout()
    return salvar(fig, "fig20_tecnicas")


def fig21() -> Path | None:
    r = resultados("E9")
    if r.empty:
        return None
    r = r.copy()
    r["tabela"] = r["tamanho"].str.extract(r"^(\w+)")
    med = r.groupby(["tecnologia", "variacao", "tabela"])["segundos"].median().reset_index()
    med = med[med.tabela == "fato_pagamento"].sort_values("segundos")
    nomes = {"COPY": "COPY, tabela com chaves e índices", "JDBC, 1 conexão": "JDBC, 1 conexão, com chaves e índices",
             "JDBC, 4 conexões": "JDBC, 4 conexões, com chaves e índices",
             "COPY sem chaves estrangeiras nem índices": "COPY, tabela sem chaves nem índices",
             "criar as chaves e os índices depois do COPY": "criar as chaves e os índices depois"}
    med["variacao"] = med["variacao"].replace(nomes)
    fig, ax = plt.subplots(figsize=(8.5, 0.42 * len(med) + 1.3))
    y = np.arange(len(med))
    cores = med["tecnologia"].map({"Supabase": LARANJA, "MongoDB": AGUA})
    ax.barh(y, med["segundos"], color=cores, height=0.6)
    ax.set_yticks(y, med["tecnologia"] + ": " + med["variacao"])
    ax.set_xscale("log")
    eixo_log(ax, "x")
    ax.set_xlim(right=med["segundos"].max() * 3)
    ax.grid(axis="x")
    ax.grid(axis="y", visible=False)
    for yi, v in zip(y, med["segundos"]):
        ax.text(v, yi, f" {br(v, 1)} s", va="center", fontsize=8, color=TINTA_2)
    ax.set_xlabel("segundos para carregar o recorte da fato (550 mil parcelas; mediana, log)")
    ax.set_title("E9. Carga na nuvem")
    fig.tight_layout()
    return salvar(fig, "fig21_e9_carga")


def fig22() -> Path:
    """Arquitetura: o caminho dos dados, da fonte ao painel."""
    from matplotlib.patches import FancyArrowPatch, FancyBboxPatch
    fig, ax = plt.subplots(figsize=(10, 5))
    ax.set_xlim(0, 100)
    ax.set_ylim(0, 50)
    ax.axis("off")
    ax.grid(False)

    def caixa(x, y, w, h, titulo, texto, cor=AZUL, fundo="#eef5fd"):
        ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.4,rounding_size=1.2", linewidth=1.4,
                                    edgecolor=cor, facecolor=fundo))
        ax.text(x + w / 2, y + h - 1.6, titulo, ha="center", va="top", fontsize=9.5, fontweight="bold", color=TINTA)
        ax.text(x + w / 2, y + h - 5.4, texto, ha="center", va="top", fontsize=7.8, color=TINTA_2, linespacing=1.35)

    def seta(x0, y0, x1, y1):
        ax.add_patch(FancyArrowPatch((x0, y0), (x1, y1), arrowstyle="-|>", mutation_scale=12, color=TINTA_2,
                                     linewidth=1.2))

    topo, altura = 22, 23
    caixa(0.5, topo, 13, altura, "Fontes", "Portal da\nTransparência:\n94 arquivos\nmensais (CSV)\n\nIBGE: população,\n"
          "Censo, malhas,\nPNAD, IPCA", cor=CINZA, fundo="#f5f5f5")
    caixa(17, topo, 15, altura, "Bronze (HDFS)", "Parquet-texto\n1,65 bi de linhas\n14,9 GB, fator 2\n"
          "hdfs fsck saudável\n\nhdfs/\ningestao_bronze.py")
    caixa(35.5, topo, 15, altura, "Silver (PySpark)", "1,63 bi de linhas\ntipos, marcas,\nmunicípio IBGE\n"
          "11,1 GB, ano/mês\n\nspark/silver.py")
    caixa(54, topo, 15, altura, "Gold (Spark SQL)", "esquema estrela\nfato + 5 dimensões\n9 agregados\n"
          "catálogo Hive (dw)\n\nspark/gold.py")
    caixa(72.5, 34.5, 13, 10.5, "Supabase", "PostgreSQL 17\nSQL e índices", cor=LARANJA, fundo="#fef1ea")
    caixa(72.5, 21.5, 13, 10.5, "MongoDB Atlas", "documentos\npipelines", cor=AGUA, fundo="#e6f8f4")
    caixa(89, 27.5, 10.5, 12, "Painel", "Streamlit\nCommunity\nCloud", cor=TINTA_2, fundo="#f5f5f5")
    meio = topo + altura / 2
    for x0, x1 in [(14.3, 16.6), (32.4, 35.1), (50.9, 53.6)]:
        seta(x0, meio, x1, meio)
    seta(69.4, meio + 2, 72.1, 39)
    seta(69.4, meio - 2, 72.1, 27)
    seta(85.9, 39, 88.6, 35.5)
    seta(85.9, 27, 88.6, 31)
    ax.text(79, 19.3, "agregados inteiros +\nrecorte da fato\n(1 família em 3.000)", ha="center", va="top",
            fontsize=7.5, color=TINTA_2)
    ax.add_patch(FancyBboxPatch((0.5, 1.5), 69, 15.5, boxstyle="round,pad=0.4,rounding_size=1.2", linewidth=1,
                                edgecolor=EIXO, facecolor="white", linestyle="--"))
    ax.text(35, 15.6, "Cluster em Docker Compose (PC: Ryzen 5 5600, 12 CPUs e 12,7 GiB para o Docker)",
            ha="center", va="top", fontsize=8.5, fontweight="bold", color=TINTA)
    ax.text(35, 11.6, "NameNode · ResourceManager (YARN) · 2 workers com DataNode e NodeManager (4 GB e 6 vcores cada)\n"
            "Spark History Server · PostgreSQL do catálogo Hive · Jupyter (driver do Spark)\n"
            "Hadoop 3.4.3 · Spark 4.0.5 · 4 executores de 2 núcleos e 1 GB", ha="center", va="top", fontsize=7.6,
            color=TINTA_2, linespacing=1.5)
    ax.set_title("Arquitetura da Parte 2: o caminho dos dados", loc="left")
    fig.tight_layout()
    return salvar(fig, "fig22_arquitetura")


def fig23() -> Path:
    """Modelo dimensional da gold: a fato no meio e as cinco dimensões em volta (detalhes em docs/modelo_dimensional.md)."""
    from matplotlib.patches import FancyBboxPatch
    fig, ax = plt.subplots(figsize=(10, 5.2))
    ax.set_xlim(0, 100)
    ax.set_ylim(0, 52)
    ax.axis("off")
    ax.grid(False)

    def caixa(x, y, w, h, titulo, texto, cor=AZUL, fundo="#eef5fd"):
        ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.4,rounding_size=1.2", linewidth=1.4,
                                    edgecolor=cor, facecolor=fundo, zorder=2))
        ax.text(x + w / 2, y + h - 1.2, titulo, ha="center", va="top", fontsize=9.5, fontweight="bold", color=TINTA,
                zorder=3)
        ax.text(x + w / 2, y + h - 4.4, texto, ha="center", va="top", fontsize=8, color=TINTA_2, linespacing=1.4,
                zorder=3)

    def ligar(x0, y0, x1, y1, texto=None):
        ax.plot([x0, x1], [y0, y1], color=EIXO, linewidth=1.3, zorder=1)
        if texto:
            ax.text((x0 + x1) / 2, (y0 + y1) / 2 + 1.2, texto, ha="center", va="bottom", fontsize=7.5,
                    color=TINTA_2, zorder=3, bbox={"facecolor": "white", "edgecolor": "none", "pad": 1})

    ligar(25.4, 43.5, 35.6, 33, "mês do\npagamento e\nde referência")
    ligar(74.6, 43.5, 64.4, 33)
    ligar(25.4, 18.5, 35.6, 20)
    ligar(74.6, 18.5, 64.4, 20)
    ligar(50, 9.9, 50, 13.6)
    caixa(36, 14, 28, 23, "fato_pagamento (1,63 bi de linhas)",
          "chaves das cinco dimensões\n(sk_tempo_pagamento, sk_tempo_referencia,\nsk_municipio, sk_programa,\n"
          "sk_situacao, sk_faixa_valor)\n\nid_familia (dimensão degenerada)\nvalor e valor_real (aditivas)\n"
          "meses_atraso (não aditiva)", cor=TINTA_2, fundo="#f5f5f5")
    caixa(1, 37, 24, 13, "dim_tempo (105)", "sk_tempo\nano, mês, fase vigente\npiso do Auxílio Brasil\nIPCA e fator real")
    caixa(75, 37, 24, 13, "dim_municipio (5.571)",
          "sk_municipio\ncódigo IBGE e SIAFI, UF, região\nporte e população 2022\nrenda per capita 2022")
    caixa(1, 13, 24, 11, "dim_programa (3)", "sk_programa\nprograma, lei, piso legal\ninício e fim")
    caixa(75, 13, 24, 11, "dim_situacao (32)", "sk_situacao\nretroativo, chave repetida,\nvalor extremo, CPF e NIS ausentes")
    caixa(38, 0.5, 24, 9, "dim_faixa_valor (9)", "sk_faixa_valor\nfaixa, valor mínimo e máximo")
    ax.set_title("Esquema estrela da gold: uma parcela paga a uma família num mês", loc="left")
    fig.tight_layout()
    return salvar(fig, "fig23_modelo_estrela")


TODAS = {f.__name__: f for f in [fig10, fig11, fig12, fig13, fig14, fig15, fig16, fig17, fig18, fig19, fig20, fig21, fig22,
                                 fig23]}

if __name__ == "__main__":
    for nome in sys.argv[1:] or TODAS:
        TODAS[nome]()
