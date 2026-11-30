"""Roda as 10 consultas do data warehouse (warehouse/consultas.sql) na gold, pelo Spark SQL no YARN.

    docker compose exec jupyter spark-submit warehouse/executar_consultas.py               todas
    docker compose exec jupyter spark-submit warehouse/executar_consultas.py --consultas C07,C10
    docker compose exec jupyter spark-submit warehouse/executar_consultas.py --recorte     fato do recorte

O resultado de cada consulta vai para warehouse/resultados/Cnn.csv. Rodando todas, o relatório com os resultados e o
tempo de cada uma vai para reports/consultas_gold.md. Com --recorte, a fato é trocada pelo recorte da camada de serviço
(fato_pagamento_recorte), para comparar com o Supabase e o MongoDB, e os resultados vão para
warehouse/resultados_recorte/.
"""

from __future__ import annotations

import argparse
import re
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from spark.comum import RAIZ, cronometro, sessao  # noqa: E402

ARQUIVO = RAIZ / "warehouse" / "consultas.sql"
RESULTADOS = RAIZ / "warehouse" / "resultados"
RESULTADOS_RECORTE = RAIZ / "warehouse" / "resultados_recorte"
RELATORIO = RAIZ / "reports" / "consultas_gold.md"


def ler_consultas(caminho: Path = ARQUIVO) -> dict[str, tuple[str, str]]:
    """{'C01': (título, sql)}, separando o arquivo pelas linhas '-- Cnn | título'."""
    partes = re.split(r"^-- (C\d{2}) \| (.+)$", caminho.read_text(encoding="utf-8"), flags=re.M)
    return {partes[i]: (partes[i + 1].strip(), partes[i + 2].strip().rstrip(";").strip())
            for i in range(1, len(partes), 3)}


def no_recorte(consulta: str) -> str:
    """A mesma consulta lendo a fato do recorte (1 família em 3.000) em vez da fato inteira."""
    return re.sub(r"\bdw\.fato_pagamento\b", "dw.fato_pagamento_recorte", consulta)


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="Consultas do data warehouse na gold")
    parser.add_argument("--consultas", help="códigos separados por vírgula (padrão: todas)")
    parser.add_argument("--recorte", action="store_true", help="ler a fato do recorte da camada de serviço")
    args = parser.parse_args()

    consultas = ler_consultas()
    escolhidas = [c.strip() for c in args.consultas.split(",")] if args.consultas else list(consultas)
    spark = sessao("consultas-gold-recorte" if args.recorte else "consultas-gold")
    pasta = RESULTADOS_RECORTE if args.recorte else RESULTADOS
    pasta.mkdir(parents=True, exist_ok=True)
    secoes, tempos = [], []
    for cod in escolhidas:
        titulo, sql = consultas[cod]
        if args.recorte:
            sql = no_recorte(sql)
        with cronometro() as t:
            resultado = spark.sql(sql).toPandas()
        segundos = round(t(), 1)
        resultado.to_csv(pasta / f"{cod}.csv", index=False)
        tempos.append((cod, titulo, len(resultado), segundos))
        print(f"{cod} | {titulo}: {len(resultado)} linhas em {segundos} s", flush=True)
        secoes += [f"## {cod}. {titulo}", "", f"{len(resultado)} linhas, {segundos} s.", "",
                   resultado.to_markdown(index=False), ""]

    if not args.consultas and not args.recorte:
        conf = spark.conf.get
        agora = datetime.now(ZoneInfo("America/Sao_Paulo")).replace(microsecond=0).isoformat()
        cabecalho = ["# Consultas do data warehouse (Spark SQL na gold)", "",
                     f"Executadas em {agora}, aplicação {spark.sparkContext.applicationId}, com "
                     f"{conf('spark.executor.instances', '?')} executores de {conf('spark.executor.cores', '?')} "
                     f"núcleos e {conf('spark.executor.memory', '?')}. O SQL está em `warehouse/consultas.sql` e os "
                     "resultados em `warehouse/resultados/`. Tempos de uma execução só, sem cache (os tempos do "
                     "protocolo, com 5 execuções, ficam no experimento E7).", "",
                     "| consulta | título | linhas | segundos |", "|---|---|---:|---:|"]
        cabecalho += [f"| {c} | {ti} | {n} | {s} |" for c, ti, n, s in tempos] + [""]
        RELATORIO.write_text("\n".join(cabecalho + secoes) + "\n", encoding="utf-8")
        print(f"Relatório em {RELATORIO.relative_to(RAIZ)}")
    spark.stop()


if __name__ == "__main__":
    main()
