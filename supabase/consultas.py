"""Roda as 10 consultas no Supabase (supabase/consultas.sql) com o usuário só leitura do painel.

    docker compose exec jupyter python supabase/consultas.py              as 10 consultas
    docker compose exec jupyter python supabase/consultas.py --explicar   EXPLAIN ANALYZE de C04, C07, C09 e C10

O resultado de cada consulta vai para supabase/resultados/Cnn.csv e o relatório para reports/consultas_supabase.md.
O EXPLAIN (ANALYZE, BUFFERS) vai para reports/explain_supabase.md, com o plano escolhido e o tempo no servidor.
"""

from __future__ import annotations

import argparse
import re
import sys
import time
from pathlib import Path

import pandas as pd
import psycopg

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from benchmarks.comum import agora  # noqa: E402
from spark.comum import RAIZ  # noqa: E402
from supabase.carga import url_env  # noqa: E402
from warehouse.executar_consultas import ler_consultas  # noqa: E402

ARQUIVO = RAIZ / "supabase" / "consultas.sql"
RESULTADOS = RAIZ / "supabase" / "resultados"
RELATORIO = RAIZ / "reports" / "consultas_supabase.md"
EXPLAIN = RAIZ / "reports" / "explain_supabase.md"
PARA_EXPLICAR = ["C04", "C07", "C09", "C10"]


def conectar_painel() -> psycopg.Connection:
    return psycopg.connect(url_env("SUPABASE_DB_URL_PAINEL"), autocommit=True, application_name="bolsa-familia-consultas")


def executar(conn: psycopg.Connection, consulta: str) -> pd.DataFrame:
    with conn.cursor() as cur:
        cur.execute(consulta)
        return pd.DataFrame(cur.fetchall(), columns=[c.name for c in cur.description])


def explicar(conn: psycopg.Connection, consulta: str) -> tuple[str, float, float]:
    """Plano com EXPLAIN (ANALYZE, BUFFERS) e os tempos de planejamento e de execução no servidor (ms)."""
    linhas = [r[0] for r in conn.execute("EXPLAIN (ANALYZE, BUFFERS) " + consulta).fetchall()]
    plano = "\n".join(linhas)
    planejamento = float(re.search(r"Planning Time: ([\d.]+) ms", plano).group(1))
    execucao = float(re.search(r"Execution Time: ([\d.]+) ms", plano).group(1))
    return plano, planejamento, execucao


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="Consultas no Supabase")
    parser.add_argument("--explicar", action="store_true", help=f"EXPLAIN ANALYZE de {', '.join(PARA_EXPLICAR)}")
    args = parser.parse_args()
    consultas = ler_consultas(ARQUIVO)

    with conectar_painel() as conn:
        if args.explicar:
            secoes = []
            for cod in PARA_EXPLICAR:
                titulo, consulta = consultas[cod]
                plano, planejamento, execucao = explicar(conn, consulta)
                print(f"{cod}: planejamento {planejamento} ms, execução {execucao} ms", flush=True)
                secoes += [f"## {cod}. {titulo}", "", f"Planejamento {planejamento:.1f} ms, execução {execucao:.1f} ms "
                           "no servidor.", "", "```", plano, "```", ""]
            EXPLAIN.write_text("\n".join([
                "# EXPLAIN ANALYZE no Supabase", "",
                f"Gerado em {agora()} por `supabase/consultas.py --explicar`, com os índices de `supabase/indices.sql` e "
                "a fato do recorte (550.294 parcelas). Os tempos são do servidor, sem a rede.", ""] + secoes) + "\n",
                encoding="utf-8")
            print(f"Planos em {EXPLAIN.relative_to(RAIZ)}")
            return

        RESULTADOS.mkdir(parents=True, exist_ok=True)
        latencia = []
        for _ in range(5):
            inicio = time.perf_counter()
            conn.execute("SELECT 1").fetchone()
            latencia.append((time.perf_counter() - inicio) * 1000)
        tempos, secoes = [], []
        for cod, (titulo, consulta) in consultas.items():
            inicio = time.perf_counter()
            resultado = executar(conn, consulta)
            segundos = round(time.perf_counter() - inicio, 3)
            resultado.to_csv(RESULTADOS / f"{cod}.csv", index=False)
            tempos.append((cod, titulo, len(resultado), segundos))
            print(f"{cod} | {titulo}: {len(resultado)} linhas em {segundos} s", flush=True)
            secoes += [f"## {cod}. {titulo}", "", f"{len(resultado)} linhas, {segundos} s.", "",
                       resultado.to_markdown(index=False), ""]

    cabecalho = ["# Consultas no Supabase (PostgreSQL 17)", "",
                 f"Executadas em {agora()} com o usuário só leitura `painel`, pelo Session pooler (São Paulo). A ida e "
                 f"volta de um `SELECT 1` levou {sorted(latencia)[2]:.0f} ms (mediana de 5). O SQL está em "
                 "`supabase/consultas.sql` e os resultados em `supabase/resultados/`. C07, C09 e C10 leem a fato do "
                 "recorte (1 família em 3.000); as outras leem dimensões e agregados completos. Tempos de uma execução "
                 "só, medidos no cliente (rede incluída); o experimento E10 separa rede e servidor.", "",
                 "| consulta | título | linhas | segundos |", "|---|---|---:|---:|"]
    cabecalho += [f"| {c} | {t} | {n} | {s} |" for c, t, n, s in tempos] + [""]
    RELATORIO.write_text("\n".join(cabecalho + secoes) + "\n", encoding="utf-8")
    print(f"Relatório em {RELATORIO.relative_to(RAIZ)}")


if __name__ == "__main__":
    main()
