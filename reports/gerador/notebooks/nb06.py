"""Monta notebooks/06_desempenho_visualizacoes.ipynb (rodar no contêiner jupyter). Os textos de interpretação vêm de
nb06_textos.py, escrito depois dos experimentos."""
import importlib.util
from pathlib import Path

import nbformat as nbf

spec = importlib.util.spec_from_file_location("textos", Path(__file__).with_name("nb06_textos.py"))
T = importlib.util.module_from_spec(spec)
spec.loader.exec_module(T)

nb = nbf.v4.new_notebook()
nb.metadata["kernelspec"] = {"display_name": "Python 3", "language": "python", "name": "python3"}
c = nb.cells
md = lambda s: c.append(nbf.v4.new_markdown_cell(s.strip("\n")))  # noqa: E731
code = lambda s: c.append(nbf.v4.new_code_cell(s.strip("\n")))  # noqa: E731

md(T.INTRO)
code("""
import sys
from pathlib import Path

import pandas as pd
from IPython.display import Image, display

raiz = Path.cwd().parent if Path.cwd().name == "notebooks" else Path.cwd()
sys.path.insert(0, str(raiz))
import src.figuras_parte2 as figs

pd.set_option("display.max_columns", 30)
pd.set_option("display.width", 180)
pd.set_option("display.max_colwidth", 70)
res = pd.read_csv(raiz / "benchmarks" / "resultados.csv")
print(f"{len(res)} execuções em {res.experimento.nunique()} experimentos; status:", res.status.value_counts().to_dict())
res.groupby("experimento").agg(configuracoes=("variacao", "nunique"), execucoes=("variacao", "size"),
                               tecnologias=("tecnologia", lambda s: ", ".join(sorted(set(s)))))
""")

md(T.RESUMO)
code("""
quentes = res[(res.status == "ok") & ~res.fria.astype(str).str.lower().eq("true")]
frias = res[(res.status == "ok") & res.fria.astype(str).str.lower().eq("true")]
resumo = (quentes.groupby(["experimento", "tecnologia", "variacao", "tamanho"], dropna=False)
          .agg(n=("segundos", "size"), mediana_s=("segundos", "median"), desvio_s=("segundos", "std"),
               servidor_s=("segundos_servidor", "median"), memoria_mb=("memoria_max_mb", "median"))
          .reset_index())
fria = frias.groupby(["experimento", "tecnologia", "variacao", "tamanho"], dropna=False)["segundos"].first()
resumo["fria_s"] = resumo.set_index(["experimento", "tecnologia", "variacao", "tamanho"]).index.map(fria)
resumo.round(3)
""")

for exp, figura, texto in T.SECOES:
    md(texto)
    if figura:
        code(f"display(Image(filename=str(figs.{figura}())))")
    code(f"""
r = resumo[resumo.experimento == "{exp}"].drop(columns="experimento")
r.round(3)
""")

md(T.VISUALIZACOES)
for figura in ["fig10", "fig11", "fig12", "fig13", "fig14", "fig15"]:
    code(f"display(Image(filename=str(figs.{figura}())))")

md(T.INTERATIVA)
code("""
import json
import plotly.express as px

malha = json.loads((raiz / "app" / "dados" / "ufs.geojson").read_text(encoding="utf-8"))
ufs = pd.read_csv(raiz / "warehouse" / "resultados" / "C08.csv")
ufs = ufs[ufs.uf_ou_total != "total"].rename(columns={"uf_ou_total": "uf"})
fig = px.choropleth(ufs, geojson=malha, locations="uf", featureidkey="properties.codigo",
                    color="familias_por_100_pobres", hover_name="uf",
                    hover_data={"cobertura": ":,.0f", "pct_pobres": ":.1f", "familias_por_100_pobres": ":.1f"},
                    color_continuous_scale=["#cce3fd", "#6aabf1", "#2370cd", "#0e3d7e"],
                    labels={"familias_por_100_pobres": "famílias por 100<br>pessoas na pobreza",
                            "cobertura": "famílias por 100 mil hab.", "pct_pobres": "% abaixo da linha"},
                    title="Famílias atendidas para cada 100 pessoas em situação de pobreza, por UF (2024)")
fig.update_geos(fitbounds="locations", visible=False)
fig.update_layout(height=520, margin=dict(l=0, r=0, t=50, b=0))
fig.show()
""")
md(T.FECHO)

nbf.write(nb, str(Path(__file__).resolve().parents[3] / "notebooks" / "06_desempenho_visualizacoes.ipynb"))
print("notebook 06 montado")
