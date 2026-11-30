"""Fontes novas da Parte 2 (IBGE), gravadas em data/bronze/referencias como as da Parte 1.

Por que cada uma:
- IPCA (SIDRA 1737, número-índice mensal): corrigir os valores pela inflação e comparar as fases do programa em reais
  de set/2026.
- Proporção da população abaixo da linha de pobreza nacional e da internacional (SIDRA 5877 e 5817, indicadores ODS
  1.2.1 e 1.1.1, PNAD Contínua): pobreza por Brasil, região e UF, ano a ano de 2012 a 2024.
- Censo 2022 (SIDRA 10295 e 10296): rendimento domiciliar per capita médio e mediano e a distribuição dos moradores
  por classe de rendimento per capita, por município. Dá a fração de pobres em cada um dos 5.570 municípios.

A API do MDS (MI Social e VIS DATA) está fora do ar desde 21/10/2026, em manutenção de segurança, então o CadÚnico
por município não entra; a pobreza vem do IBGE.

Uso, na raiz do projeto:  python src/referencias_parte2.py
"""

from __future__ import annotations

import csv
import logging
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from referencias import _get, _meta, _salvar, _sidra  # noqa: E402

RAIZ = Path(__file__).resolve().parents[1]
REF = RAIZ / "data" / "bronze" / "referencias"
META = RAIZ / "data" / "metadados" / "referencias.csv"
log = logging.getLogger("coleta")


def categoria_total(tabela: int, classificacao: int) -> int:
    """Id da categoria "Total" de uma classificação, lido dos metadados da tabela no IBGE."""
    meta = _get(f"https://servicodados.ibge.gov.br/api/v3/agregados/{tabela}/metadados").json()
    classif = next(c for c in meta["classificacoes"] if c["id"] == classificacao)
    return next(x["id"] for x in classif["categorias"] if x["nome"] == "Total")


def fontes() -> list[tuple[str, str, str, Path]]:
    sexo, cor, idade = categoria_total(10295, 2), categoria_total(10295, 86), categoria_total(10295, 58)
    sexo2, cor2 = categoria_total(10296, 2), categoria_total(10296, 86)
    return [
        ("IBGE/SIDRA 1737", "IPCA, número-índice mensal (dez/1993 = 100)",
         "t/1737/n1/all/v/2266/p/all", REF / "ibge_ipca" / "ipca_numero_indice.parquet"),
        ("IBGE/SIDRA 5877", "proporção da população abaixo da linha de pobreza nacional (ODS 1.2.1), Brasil, região e UF",
         "t/5877/n1/all/n2/all/n3/all/v/9948/p/all", REF / "ibge_pobreza_ods" / "pobreza_linha_nacional.parquet"),
        ("IBGE/SIDRA 5817", "proporção da população abaixo da linha de pobreza internacional (ODS 1.1.1), Brasil, região e UF",
         "t/5817/n1/all/n2/all/n3/all/v/9617/p/all", REF / "ibge_pobreza_ods" / "pobreza_linha_internacional.parquet"),
        ("IBGE/SIDRA 10295", "Censo 2022: rendimento domiciliar per capita médio e mediano por município",
         f"t/10295/n6/all/v/13431,13534/p/all/c2/{sexo}/c86/{cor}/c58/{idade}",
         REF / "ibge_censo2022_renda_municipios" / "renda_per_capita.parquet"),
        ("IBGE/SIDRA 10296", "Censo 2022: moradores por classe de rendimento domiciliar per capita (%), por município",
         f"t/10296/n6/all/v/1013604/p/all/c2/{sexo2}/c86/{cor2}/c386/all",
         REF / "ibge_censo2022_renda_municipios" / "classes_renda_per_capita.parquet"),
    ]


def registrar(novas: list[dict]) -> None:
    """Atualiza data/metadados/referencias.csv, trocando as linhas destas fontes se já existirem."""
    linhas, campos = [], list(novas[0])
    if META.exists():
        with open(META, encoding="utf-8-sig", newline="") as f:
            leitor = csv.DictReader(f)
            campos = leitor.fieldnames or campos
            chaves = {(n["fonte"], n["descricao"]) for n in novas}
            linhas = [l for l in leitor if (l["fonte"], l["descricao"]) not in chaves]
    with open(META, "w", encoding="utf-8-sig", newline="") as f:
        escritor = csv.DictWriter(f, fieldnames=campos, extrasaction="ignore")
        escritor.writeheader()
        escritor.writerows(linhas + novas)


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    metas = []
    for fonte, descricao, consulta, destino in fontes():
        url = f"https://apisidra.ibge.gov.br/values/{consulta}"
        try:
            linhas = _sidra(consulta)
            n = _salvar(linhas, destino)
            metas.append(_meta(fonte, descricao, url, destino, n, len(linhas[0]) if linhas else 0))
            print(f"{fonte}: {n:,} linhas -> {destino.relative_to(RAIZ).as_posix()}")
        except Exception as e:  # noqa: BLE001
            metas.append(_meta(fonte, descricao, url, None, None, None, status="erro", erro=str(e)[:300]))
            print(f"{fonte}: falhou ({e})")
    registrar(metas)
    print(f"Metadados em {META.relative_to(RAIZ).as_posix()}")


if __name__ == "__main__":
    main()
