"""Confere se as 10 consultas dão o mesmo resultado no Spark SQL (gold, fato do recorte), no Supabase e no MongoDB.

    python warehouse/comparar_resultados.py            (no contêiner jupyter ou no Python local, só precisa do pandas)

Lê warehouse/resultados_recorte/, supabase/resultados/ e mongodb/resultados/ e grava reports/comparacao_resultados.md.
Os números são comparados com tolerância de uma unidade na última casa arredondada: o Spark arredonda metade para
cima, o PostgreSQL arredonda numeric para longe do zero e o MongoDB ($round) arredonda metade para o par, então um
valor terminado em 5 pode sair diferente na última casa.
"""

from __future__ import annotations

import math
import sys
from pathlib import Path

import pandas as pd

RAIZ = Path(__file__).resolve().parents[1]
FONTES = {"Spark SQL": RAIZ / "warehouse" / "resultados_recorte", "Supabase": RAIZ / "supabase" / "resultados",
          "MongoDB": RAIZ / "mongodb" / "resultados"}
RELATORIO = RAIZ / "reports" / "comparacao_resultados.md"
CONSULTAS = [f"C{i:02d}" for i in range(1, 11)]


def casas(valor: float) -> int:
    """Casas decimais com que o número foi escrito (0 para inteiros), para a tolerância."""
    texto = repr(float(valor))
    if "e" in texto or "E" in texto:
        return 0
    inteiro, _, frac = texto.partition(".")
    frac = frac.rstrip("0")
    return len(frac)


def iguais(a, b) -> bool:
    if (a is None or (isinstance(a, float) and math.isnan(a))) and (b is None or (isinstance(b, float) and math.isnan(b))):
        return True
    try:
        fa, fb = float(a), float(b)
    except (TypeError, ValueError):
        return str(a).strip() == str(b).strip()
    if math.isnan(fa) or math.isnan(fb):
        return math.isnan(fa) and math.isnan(fb)
    tolerancia = 10 ** -min(casas(fa), casas(fb)) * 1.000001
    return abs(fa - fb) <= max(tolerancia, 1e-9 * max(abs(fa), abs(fb)))


def comparar(ref: pd.DataFrame, outro: pd.DataFrame) -> tuple[bool, str]:
    if list(ref.columns) != list(outro.columns):
        return False, f"colunas diferentes: {list(outro.columns)}"
    if len(ref) != len(outro):
        return False, f"{len(outro)} linhas contra {len(ref)}"
    diferencas = [(i, c, ref.at[i, c], outro.at[i, c]) for i in range(len(ref)) for c in ref.columns
                  if not iguais(ref.at[i, c], outro.at[i, c])]
    if diferencas:
        i, c, a, b = diferencas[0]
        return False, f"{len(diferencas)} células diferentes (linha {i + 1}, {c}: {a} contra {b})"
    return True, "igual"


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    linhas = ["# Mesmas consultas, três tecnologias", "",
              "Resultado das 10 consultas no Spark SQL (gold, com a fato do recorte), no Supabase e no MongoDB, "
              "comparado célula a célula com o Spark como referência. Números iguais até uma unidade na última casa "
              "arredondada (os três arredondam o meio de formas diferentes).", "",
              "| consulta | linhas no Spark | " + " | ".join(f for f in FONTES if f != "Spark SQL") + " |",
              "|---|---:|" + "---|" * (len(FONTES) - 1)]
    tudo_igual = True
    for cod in CONSULTAS:
        ref_csv = FONTES["Spark SQL"] / f"{cod}.csv"
        if not ref_csv.exists():
            linhas.append(f"| {cod} | sem resultado | " + " | ".join("—" for _ in range(len(FONTES) - 1)) + " |")
            continue
        ref = pd.read_csv(ref_csv)
        celulas = []
        for fonte, pasta in FONTES.items():
            if fonte == "Spark SQL":
                continue
            arq = pasta / f"{cod}.csv"
            if not arq.exists():
                celulas.append("sem resultado")
                continue
            ok, motivo = comparar(ref, pd.read_csv(arq))
            tudo_igual &= ok
            celulas.append(motivo)
        linhas.append(f"| {cod} | {len(ref)} | " + " | ".join(celulas) + " |")
        print(cod, *celulas, sep=" | ")
    RELATORIO.write_text("\n".join(linhas) + "\n", encoding="utf-8")
    print(f"{'Todas iguais' if tudo_igual else 'HÁ DIFERENÇAS'}; relatório em {RELATORIO.relative_to(RAIZ)}")


if __name__ == "__main__":
    main()
