"""Painel do Bolsa Família, Auxílio Brasil e Novo Bolsa Família (jan/2019 a set/2026).

    streamlit run app/streamlit_app.py

Lê a camada de serviço (Supabase ou MongoDB Atlas, à escolha na barra lateral) com usuários só leitura. As credenciais
vêm de st.secrets: localmente em .streamlit/secrets.toml (fora do Git; o modelo está em app/secrets.toml.exemplo) e no
Streamlit Community Cloud nas configurações do app.
"""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from fontes import FASES, REGIOES, UFS, MongoDB, Resultado, Supabase, medir

RAIZ = Path(__file__).resolve().parents[1]
DADOS = Path(__file__).resolve().parent / "dados"
# paleta categórica validada (ordem fixa; as três primeiras passam em todos os pares, inclusive para daltonismo)
COR_FASE = {"Bolsa Família": "#257de0", "Auxílio Brasil": "#f47230", "Novo Bolsa Família": "#00b894"}
AZUL_SEQ = ["#cce3fd", "#9dc8f7", "#6aabf1", "#338ced", "#2370cd", "#1757ac", "#0e3d7e"]
ENTRA, SAI, CINZA = "#257de0", "#ec4647", "#9c9c9c"
TINTA, TINTA_2, GRADE = "#191919", "#666666", "#e7e7e7"
MESES = ["jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez"]

st.set_page_config(page_title="Bolsa Família 2019–2026", page_icon="📊", layout="wide")


def rotulo_mes(periodo: int | str) -> str:
    p = int(periodo)
    return f"{MESES[p % 100 - 1]}/{p // 100}"


def br(valor: float, casas: int = 0) -> str:
    texto = f"{valor:,.{casas}f}"
    return texto.replace(",", "_").replace(".", ",").replace("_", ".")


def estilo(fig: go.Figure, altura: int = 380) -> go.Figure:
    fig.update_layout(template="plotly_white", height=altura, margin=dict(l=8, r=8, t=40, b=8),
                      font=dict(family="system-ui, -apple-system, Segoe UI, sans-serif", color=TINTA, size=13),
                      legend=dict(orientation="h", yanchor="top", y=-0.12, x=0, title=None),
                      hoverlabel=dict(bgcolor="white", font_color=TINTA))
    fig.update_xaxes(showgrid=False, linecolor="#c2c2c2", tickfont_color=TINTA_2, title_font_color=TINTA_2)
    fig.update_yaxes(gridcolor=GRADE, zeroline=False, tickfont_color=TINTA_2, title_font_color=TINTA_2,
                     separatethousands=True)
    return fig


# ---------------------------------------------------------------------------------------------------------------
# Conexões e consultas (com cache)
# ---------------------------------------------------------------------------------------------------------------

@st.cache_resource(show_spinner="Conectando…")
def conectar(nome: str):
    if nome == "Supabase":
        return Supabase(st.secrets["supabase"]["url"])
    return MongoDB(st.secrets["mongodb"]["uri"], st.secrets["mongodb"].get("db", "dw_bolsa_familia"))


@st.cache_data(ttl=900, show_spinner=False)
def consultar(nome: str, metodo: str, descricao: str, *args) -> Resultado:
    return medir(conectar(nome), metodo, descricao, *args)


TEMPOS: list[Resultado] = []


def dados(nome: str, metodo: str, descricao: str, *args) -> pd.DataFrame:
    with st.spinner(f"Consultando {nome}…"):
        r = consultar(nome, metodo, descricao, *args)
    TEMPOS.append(r)
    return r.dados.copy()


def legenda_fonte(r_descricao: str) -> None:
    r = next((t for t in reversed(TEMPOS) if t.descricao == r_descricao), None)
    if r is not None:
        st.caption(f"Fonte: {r.fonte} · {r_descricao} · {len(r.dados)} linhas em {br(r.segundos, 2)} s "
                   "(na primeira execução; depois, 15 min de cache)")


@st.cache_data
def malha(nome: str) -> dict:
    return json.loads((DADOS / f"{nome}.geojson").read_text(encoding="utf-8"))


@st.cache_data
def totais_oficiais() -> pd.DataFrame:
    return pd.read_csv(RAIZ / "docs" / "totais_oficiais_auxilio_brasil.csv", dtype={"periodo": str})


@st.cache_data(ttl=900)
def resultados_benchmarks() -> pd.DataFrame:
    arq = RAIZ / "benchmarks" / "resultados.csv"
    return pd.read_csv(arq) if arq.exists() else pd.DataFrame()


# ---------------------------------------------------------------------------------------------------------------
# Barra lateral: fonte e filtros (aplicados na consulta)
# ---------------------------------------------------------------------------------------------------------------

st.sidebar.title("Bolsa Família 2019–2026")
fonte = st.sidebar.radio("Fonte dos dados", ["Supabase", "MongoDB Atlas"], horizontal=True,
                         help="As duas têm as mesmas tabelas da camada gold; as consultas são escritas para cada uma.")
periodos = [a * 100 + m for a in range(2019, 2027) for m in range(1, 13) if a * 100 + m <= 202609]
ini, fim = st.sidebar.select_slider("Período", options=periodos, value=(periodos[0], periodos[-1]),
                                    format_func=rotulo_mes)
regioes = st.sidebar.multiselect("Região", list(REGIOES), placeholder="Brasil inteiro")
opcoes_uf = sorted(uf for r in (regioes or REGIOES) for uf in REGIOES[r])
ufs_escolhidas = st.sidebar.multiselect("UF", opcoes_uf, placeholder="todas as UFs das regiões escolhidas")
ufs = ufs_escolhidas or ([uf for r in regioes for uf in REGIOES[r]] if regioes else [])
fases = st.sidebar.multiselect("Programa", FASES, default=FASES)
if not fases:
    st.sidebar.warning("Escolha pelo menos um programa.")
    st.stop()
st.sidebar.caption("Os filtros entram na consulta ao banco (WHERE no Supabase, $match no MongoDB). Com UFs escolhidas, "
                   "a série soma os agregados das UFs; sem filtro, usa o agregado do Brasil.")

st.title("Bolsa Família, Auxílio Brasil e Novo Bolsa Família")
recorte = "Brasil" if not ufs else ", ".join(ufs) if len(ufs) <= 6 else f"{len(ufs)} UFs"
st.markdown(f"**{recorte}**, de {rotulo_mes(ini)} a {rotulo_mes(fim)} · fonte: **{fonte}** · "
            "1,63 bilhão de pagamentos do Portal da Transparência (CGU), tratados em Spark e servidos pela camada gold.")

aba_geral, aba_analises, aba_desempenho, aba_sobre = st.tabs(["Visão geral", "Análises", "Desempenho", "Sobre"])

# ---------------------------------------------------------------------------------------------------------------
# Visão geral
# ---------------------------------------------------------------------------------------------------------------

with aba_geral:
    desc_serie = "famílias e valores por mês"
    serie = dados(fonte, "serie", desc_serie, ini, fim, fases, ufs)
    if serie.empty:
        st.info("Nenhum mês no filtro escolhido.")
    else:
        serie["data"] = pd.to_datetime(serie["data"])
        serie["taxa"] = 1e5 * serie["familias"] / serie["populacao"]
        serie["valor_familia"] = serie["valor_mes_corrente"] / serie["familias_mes_corrente"]
        serie["valor_real_familia"] = serie["valor_real_mes_corrente"] / serie["familias_mes_corrente"]
        ultimo, primeiro = serie.iloc[-1], serie.iloc[0]
        c1, c2, c3, c4 = st.columns(4)
        c1.metric(f"Famílias em {rotulo_mes(ultimo.periodo)}", br(ultimo.familias / 1e6, 2) + " mi",
                  delta=f"{br(100 * (ultimo.familias / primeiro.familias - 1), 1)}% desde {rotulo_mes(primeiro.periodo)}",
                  delta_color="off")
        c2.metric("Valor pago no período", f"R$ {br(serie.valor_total.sum() / 1e9, 1)} bi",
                  help="Soma das parcelas pagas nos meses do filtro, em reais da época.")
        c3.metric(f"Valor por família em {rotulo_mes(ultimo.periodo)}", f"R$ {br(ultimo.valor_familia, 2)}",
                  help="Valor do mês corrente (sem retroativos) dividido pelas famílias que o receberam.")
        taxa = ultimo.taxa
        c4.metric("Famílias por 100 mil habitantes", br(taxa) if pd.notna(taxa) else "—",
                  help="Cobertura no último mês do filtro (população do IBGE).")

        col_a, col_b = st.columns(2)
        with col_a:
            fig = px.line(serie, x="data", y="familias", color="fase_vigente", color_discrete_map=COR_FASE,
                          labels={"data": "", "familias": "famílias", "fase_vigente": "programa"},
                          title="Famílias que receberam no mês")
            fig.update_traces(line_width=2, hovertemplate="%{x|%b/%Y}: %{y:,.0f} famílias<extra></extra>")
            st.plotly_chart(estilo(fig), width="stretch")
        with col_b:
            fig = px.line(serie, x="data", y="valor_real_familia", color="fase_vigente", color_discrete_map=COR_FASE,
                          labels={"data": "", "valor_real_familia": "R$ de set/2026", "fase_vigente": "programa"},
                          title="Valor médio por família, em reais de set/2026 (IPCA)")
            fig.update_traces(line_width=2, hovertemplate="%{x|%b/%Y}: R$ %{y:,.2f}<extra></extra>")
            st.plotly_chart(estilo(fig), width="stretch")
        legenda_fonte(desc_serie)
        with st.expander("Tabela"):
            st.dataframe(serie[["periodo", "fase_vigente", "familias", "valor_total", "valor_familia",
                                "valor_real_familia", "taxa"]], hide_index=True, width="stretch")

# ---------------------------------------------------------------------------------------------------------------
# Análises
# ---------------------------------------------------------------------------------------------------------------

with aba_analises:
    st.subheader("Cobertura por município")
    ano = st.select_slider("Ano", options=list(range(2019, 2027)), value=2025,
                           help="Média mensal de famílias no ano, por 100 mil habitantes (2026: até setembro).")
    desc_mapa = f"cobertura por município em {ano}"
    mun = dados(fonte, "municipios_ano", desc_mapa, ano, ufs)
    if not mun.empty:
        mun["codigo"] = mun["cod_ibge"].astype(int).astype(str)
        teto = float(mun["familias_100mil_hab"].quantile(0.98))
        fig = px.choropleth(mun, geojson=malha("municipios"), locations="codigo", featureidkey="properties.codigo",
                            color="familias_100mil_hab", color_continuous_scale=AZUL_SEQ, range_color=(0, teto),
                            hover_name="municipio",
                            hover_data={"uf": True, "codigo": False, "familias_100mil_hab": ":,.0f",
                                        "familias_media_mensal": ":,.0f", "populacao": ":,.0f"},
                            labels={"familias_100mil_hab": "famílias por 100 mil hab.",
                                    "familias_media_mensal": "famílias (média mensal)", "populacao": "população"})
        fig.update_geos(fitbounds="locations", visible=False)
        fig.update_traces(marker_line_width=0)
        fig.update_layout(height=560, margin=dict(l=0, r=0, t=0, b=0),
                          coloraxis_colorbar=dict(title="famílias por<br>100 mil hab.", thickness=12))
        st.plotly_chart(fig, width="stretch")
        legenda_fonte(desc_mapa)

    st.subheader("Cobertura × pobreza por UF")
    ano_pobreza = st.select_slider("Ano da PNAD", options=list(range(2019, 2025)), value=2024)
    desc_ufs = f"UFs em {ano_pobreza}"
    uf_ano = dados(fonte, "ufs_ano", desc_ufs, ano_pobreza)
    if not uf_ano.empty:
        uf_ano["grupo"] = uf_ano["regiao"].where(uf_ano["regiao"].isin(["Nordeste", "Sul"]), "outras regiões")
        fig = px.scatter(uf_ano, x="pct_pobreza_linha_nacional", y="familias_100mil_hab", color="grupo", text="uf",
                         size="populacao", size_max=38,
                         color_discrete_map={"Nordeste": "#257de0", "Sul": "#f47230", "outras regiões": CINZA},
                         labels={"pct_pobreza_linha_nacional": "% de pessoas abaixo da linha de pobreza (PNAD)",
                                 "familias_100mil_hab": "famílias por 100 mil habitantes", "grupo": ""},
                         hover_name="nome_uf", hover_data={"uf": False, "populacao": ":,.0f", "grupo": False})
        fig.update_traces(textposition="top center", textfont_color=TINTA_2,
                          marker=dict(line=dict(width=2, color="white")))
        st.plotly_chart(estilo(fig, 460), width="stretch")
        st.caption("Quanto maior a pobreza na UF, maior a cobertura. Considerando a pobreza, Sul e Nordeste quase se "
                   "igualam: o Nordeste atende mais famílias porque tem mais pessoas em situação de pobreza, não porque "
                   "o programa seja mais generoso lá.")
        legenda_fonte(desc_ufs)

    st.subheader("Famílias que entram e saem")
    desc_din = "entradas e saídas por mês"
    din = dados(fonte, "dinamica", desc_din, ini, fim, ufs)
    if not din.empty:
        din["data"] = pd.to_datetime(din["data"])
        din["entradas"] = din["novas"] + din["retornos"]
        fig = go.Figure()
        fig.add_bar(x=din["data"], y=din["entradas"], name="entraram (novas ou de volta)", marker_color=ENTRA,
                    hovertemplate="%{x|%b/%Y}: %{y:,.0f} entraram<extra></extra>")
        fig.add_bar(x=din["data"], y=-din["saidas"], name="saíram", marker_color=SAI,
                    customdata=din["saidas"], hovertemplate="%{x|%b/%Y}: %{customdata:,.0f} saíram<extra></extra>")
        fig.update_layout(barmode="relative", bargap=0.15, title="Famílias que entraram e saíram em cada mês",
                          yaxis_title="famílias")
        st.plotly_chart(estilo(fig, 400), width="stretch")
        legenda_fonte(desc_din)

    col_a, col_b = st.columns(2)
    with col_a:
        st.subheader("Quem saiu em jul/2025")
        desc_saidas = "perfil das saídas de jul/2025"
        saidas = dados(fonte, "saidas_perfil", desc_saidas, "202507", ufs)
        if not saidas.empty:
            por_valor = saidas.groupby("valor_ultimo_mes", as_index=False)["familias"].sum()
            fig = px.bar(por_valor, x="familias", y="valor_ultimo_mes", orientation="h",
                         labels={"familias": "famílias que saíram", "valor_ultimo_mes": "valor recebido em junho"},
                         color_discrete_sequence=["#257de0"])
            fig.update_traces(hovertemplate="%{y}: %{x:,.0f} famílias<extra></extra>")
            fig.update_yaxes(categoryorder="array", showgrid=False,
                             categoryarray=["R$ 800 ou mais", "R$ 600 a 799", "R$ 400 a 599", "menos de R$ 400"])
            fig.update_xaxes(showgrid=True, gridcolor=GRADE)
            st.plotly_chart(estilo(fig, 360), width="stretch")
            st.caption("Em jul/2025 acabou o prazo da Regra de Proteção (metade do benefício por até 24 meses) para "
                       "quem tinha entrado nela: as saídas se concentram em quem recebia menos de R$ 400 em junho.")
            legenda_fonte(desc_saidas)
    with col_b:
        st.subheader("Auxílio Brasil: base do Portal × totais oficiais")
        desc_ab = "Auxílio Brasil por mês"
        ab = dados(fonte, "auxilio_brasil", desc_ab)
        if not ab.empty:
            ofi = totais_oficiais()
            ab["periodo"] = ab["periodo"].astype(str)
            ab = ab.merge(ofi[["periodo", "valor_oficial", "fonte"]], on="periodo", how="left")
            ab["rotulo"] = ab["periodo"].map(rotulo_mes)
            fig = go.Figure()
            fig.add_bar(x=ab["rotulo"], y=ab["valor_total"] / 1e9, name="na base do Portal", marker_color="#257de0",
                        hovertemplate="%{x}: R$ %{y:.2f} bi na base<extra></extra>")
            fig.add_bar(x=ab["rotulo"], y=ab["valor_oficial"] / 1e9, name="divulgado pelo governo",
                        marker_color="#f47230", customdata=ab["fonte"],
                        hovertemplate="%{x}: R$ %{y:.1f} bi divulgados<br>%{customdata}<extra></extra>")
            fig.update_layout(barmode="group", bargap=0.2, yaxis_title="R$ bilhões")
            st.plotly_chart(estilo(fig, 360), width="stretch")
            st.caption("Os meses sem barra laranja não têm total divulgado com fonte legível. De dez/2021 a jun/2022 "
                       "falta ~48% (o benefício extraordinário que completava R$ 400 não está na base); de ago/2022 em "
                       "diante faltam 34% a 38%.")
            legenda_fonte(desc_ab)

# ---------------------------------------------------------------------------------------------------------------
# Desempenho (benchmarks/resultados.csv)
# ---------------------------------------------------------------------------------------------------------------

with aba_desempenho:
    res = resultados_benchmarks()
    if res.empty:
        st.info("Os resultados dos experimentos (benchmarks/resultados.csv) ainda não foram gerados.")
    else:
        ok = res[res["status"] == "ok"].copy()
        quentes = ok[~ok["fria"].astype(str).str.lower().eq("true")]
        st.caption(f"{len(res)} execuções registradas em benchmarks/resultados.csv (em geral 5 por "
                   "configuração; a primeira, fria, fica fora das medianas abaixo). Máquina: Ryzen 5 5600, 16 GB, Docker com 12 CPUs.")

        e10 = quentes[(quentes.experimento == "E10") & quentes.variacao.str.endswith("cliente")].copy()
        if not e10.empty:
            st.subheader("E10. As mesmas consultas em três tecnologias")
            e10["consulta"] = e10["variacao"].str.slice(0, 3)
            med = e10.groupby(["consulta", "tecnologia"], as_index=False)["segundos"].median()
            fig = px.bar(med, x="consulta", y="segundos", color="tecnologia", barmode="group", log_y=True,
                         color_discrete_map={"Spark SQL": "#257de0", "Supabase": "#f47230", "MongoDB": "#00b894"},
                         labels={"segundos": "segundos (mediana, escala log)", "consulta": "", "tecnologia": ""})
            fig.update_traces(hovertemplate="%{x}: %{y:.3f} s<extra></extra>")
            st.plotly_chart(estilo(fig), width="stretch")
            st.caption("Tempo visto pelo cliente, com a rede. O Spark roda no PC, sem rede, mas paga o agendamento "
                       "dos jobs; o Supabase e o MongoDB respondem do servidor de São Paulo em décimos de segundo.")

        e1 = quentes[quentes.experimento == "E1"].copy()
        if not e1.empty:
            st.subheader("E1. Tempo × tamanho dos dados")
            e1["linhas_mi"] = e1["tamanho"].str.extract(r"([\d.]+) mi de linhas").astype(float)
            med = e1.groupby(["tecnologia", "linhas_mi"], as_index=False)["segundos"].median()
            fig = px.line(med, x="linhas_mi", y="segundos", color="tecnologia", markers=True, log_x=True, log_y=True,
                          color_discrete_map={"PySpark no YARN": "#257de0", "PySpark local": "#f47230",
                                              "DuckDB": "#00b894", "pandas": "#ee7fac"},
                          category_orders={"tecnologia": ["PySpark no YARN", "PySpark local", "DuckDB", "pandas"]},
                          labels={"linhas_mi": "milhões de linhas (log)", "segundos": "segundos (mediana, log)",
                                  "tecnologia": ""})
            fig.update_traces(line_width=2, marker_size=8,
                              hovertemplate="%{x:,.0f} mi de linhas: %{y:,.1f} s<extra></extra>")
            st.plotly_chart(estilo(fig), width="stretch")
            falhas = res[(res.experimento == "E1") & (res.status != "ok")]
            if not falhas.empty:
                st.caption("Sem ponto no gráfico: " + "; ".join(
                    f"{t} em {g['tamanho'].iloc[0].split(' (')[0]} ({g['status'].iloc[0]})"
                    for t, g in falhas.sort_values("inicio").groupby("tecnologia", sort=False)) + ".")

        descricoes = {
            "E2": "Escalabilidade: o mesmo agregado com 1 a 4 executores no YARN.",
            "E3": "Formatos: gravar uma vez e ler e agregar 3 meses da silver em cada formato.",
            "E4": "Leitura dos CSV originais com schema explícito ou inferido, e do Parquet da bronze.",
            "E5": "Junção da silver de 2024 com municípios e população: broadcast × sort-merge.",
            "E6": "Partição por ano e mês: filtros na silver particionada e numa cópia sem partição.",
            "E7": "As consultas lendo a silver ou a gold, com o mesmo resultado.",
            "E8": "A mesma consulta repetida, com e sem cache().",
            "E9": "Carga do recorte da fato no Supabase (COPY, JDBC) e no MongoDB (insert_many).",
            "E11": "As consultas no servidor com e sem os índices secundários.",
            "E12": "A C10 lendo a fato ou um agregado pronto.",
        }
        presentes = [e for e in descricoes if e in set(res.experimento)]
        if presentes:
            st.subheader("Demais experimentos")
            exp = st.selectbox("Experimento", presentes, format_func=lambda e: f"{e}. {descricoes[e]}")
            todas = res[res.experimento == exp]
            q = quentes[quentes.experimento == exp]
            coluna = "segundos_servidor" if exp == "E11" else "segundos"
            resumo = (todas.groupby(["tecnologia", "variacao", "tamanho"], sort=False, as_index=False)
                      .agg(execucoes=("segundos", "size"), status=("status", lambda s: ", ".join(sorted(set(s))))))
            quentes_med = (q.groupby(["tecnologia", "variacao", "tamanho"], sort=False, as_index=False)
                           .agg(mediana_s=(coluna, "median"), desvio_s=(coluna, "std")))
            fria = (todas[todas.fria.astype(str).str.lower().eq("true")]
                    .groupby(["tecnologia", "variacao", "tamanho"], sort=False, as_index=False)
                    .agg(fria_s=("segundos", "first")))
            resumo = resumo.merge(quentes_med, how="left").merge(fria, how="left")
            resumo["mediana_s"] = resumo["mediana_s"].fillna(resumo["fria_s"])  # medidas de uma execução só
            resumo["rotulo"] = (resumo["tecnologia"] + ": " + resumo["variacao"]).str.slice(0, 70)
            graf = resumo.dropna(subset=["mediana_s"])
            if not graf.empty:
                fig = px.bar(graf, x="mediana_s", y="rotulo", orientation="h", log_x=graf["mediana_s"].max()
                             / max(graf["mediana_s"].min(), 1e-6) > 50,
                             labels={"mediana_s": "segundos no servidor (mediana)" if exp == "E11"
                                     else "segundos (mediana das execuções quentes)", "rotulo": ""},
                             color_discrete_sequence=["#257de0"])
                fig.update_traces(hovertemplate="%{y}: %{x:,.3f} s<extra></extra>")
                fig.update_yaxes(autorange="reversed")
                st.plotly_chart(estilo(fig, altura=max(260, 34 * len(graf) + 90)), width="stretch")
            st.dataframe(resumo.drop(columns="rotulo"), hide_index=True, width="stretch",
                         column_config={"mediana_s": st.column_config.NumberColumn(format="%.3f"),
                                        "desvio_s": st.column_config.NumberColumn(format="%.3f"),
                                        "fria_s": st.column_config.NumberColumn(format="%.3f")})

# ---------------------------------------------------------------------------------------------------------------
# Sobre
# ---------------------------------------------------------------------------------------------------------------

with aba_sobre:
    st.markdown("""
**Dados.** Pagamentos do Bolsa Família (jan/2019 a out/2021), do Auxílio Brasil (nov/2021 a fev/2023) e do Novo Bolsa
Família (mar/2023 a set/2026) publicados no Portal da Transparência (CGU): 1,65 bilhão de linhas brutas, 1,63 bilhão
depois da limpeza. População e malhas do IBGE, IPCA (SIDRA 1737) e pobreza da PNAD Contínua (ODS 1.2.1).

**Caminho dos dados.** Bronze no HDFS → silver em PySpark → gold em esquema estrela (Spark SQL e catálogo Hive) →
camada de serviço no Supabase (PostgreSQL) e no MongoDB Atlas → este painel. Os agregados estão completos nos dois
bancos; da tabela fato, só um recorte de 1 família em 3.000 (sorteada pelo hash do identificador) vai para a nuvem, e o
NIS nunca sai do cluster.

**Leitura.** Famílias por 100 mil habitantes é a cobertura; valores reais estão em reais de set/2026, corrigidos
pelo IPCA. Código: github.com/Gustavogconte/bolsa-familia-2019-2026 (branch parte2).
""")

with st.sidebar.expander("Tempo das consultas desta página"):
    if TEMPOS:
        st.dataframe(pd.DataFrame([{"consulta": t.descricao, "fonte": t.fonte, "linhas": len(t.dados),
                                    "segundos": round(t.segundos, 3)} for t in TEMPOS]),
                     hide_index=True, width="stretch")
