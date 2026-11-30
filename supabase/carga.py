"""Camada de serviço no Supabase (PostgreSQL): esquema, carga das tabelas da gold, índices, usuário só leitura e tamanhos.

    docker compose exec jupyter spark-submit supabase/carga.py tudo        esquema, cópia, índices, usuário e tamanhos
    docker compose exec jupyter spark-submit supabase/carga.py esquema     recria as tabelas (supabase/schema.sql)
    docker compose exec jupyter spark-submit supabase/carga.py copiar      COPY de todas as tabelas
    docker compose exec jupyter spark-submit supabase/carga.py indices     chaves estrangeiras, índices e visão (indices.sql)
    docker compose exec jupyter spark-submit supabase/carga.py usuario     usuário só leitura do painel (URL no .env)
    docker compose exec jupyter spark-submit supabase/carga.py tamanhos    tamanho de cada tabela e índice
    docker compose exec jupyter spark-submit supabase/carga.py e9          experimento E9: COPY × JDBC, 5 execuções
    docker compose exec jupyter spark-submit supabase/carga.py e9b         E9: COPY sem chaves e índices, e criá-los depois

A conexão vem de SUPABASE_DB_URL_CARGA no .env (usuário postgres, pelo Session pooler). Os dados saem das tabelas do
banco `dw` do catálogo Hive: dimensões e agregados inteiros e, da fato, o recorte (fato_pagamento_recorte), que no
Supabase se chama fato_pagamento.
"""

from __future__ import annotations

import argparse
import io
import re
import secrets
import sys
import time
from pathlib import Path
from urllib.parse import quote, urlsplit

import psycopg
from psycopg import sql
from pyarrow import csv as pacsv

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from benchmarks.comum import medir  # noqa: E402
from spark.comum import RAIZ, anexar_csv, cronometro, sessao  # noqa: E402
from spark.comum import variavel_env as url_env  # noqa: E402

PASTA = RAIZ / "supabase"
# tabela no Supabase -> tabela da gold (banco dw do catálogo)
TABELAS = {
    "dim_tempo": "dim_tempo", "dim_municipio": "dim_municipio", "dim_programa": "dim_programa",
    "dim_situacao": "dim_situacao", "dim_faixa_valor": "dim_faixa_valor",
    "fato_pagamento": "fato_pagamento_recorte",
    "agg_brasil_mes": "agg_brasil_mes", "agg_uf_mes": "agg_uf_mes", "agg_municipio_mes": "agg_municipio_mes",
    "agg_dinamica_mes": "agg_dinamica_mes", "agg_saidas_perfil": "agg_saidas_perfil", "agg_uf_ano": "agg_uf_ano",
    "agg_municipio_ano": "agg_municipio_ano",
}
USUARIO_PAINEL = "painel"
CARGAS = RAIZ / "data" / "metadados" / "carga_supabase.csv"
TAMANHOS = RAIZ / "data" / "metadados" / "supabase_tamanhos.csv"


def conectar(nome: str = "SUPABASE_DB_URL_CARGA", **kw) -> psycopg.Connection:
    return psycopg.connect(url_env(nome), autocommit=True, application_name="bolsa-familia-carga", **kw)


def rodar_arquivo(conn: psycopg.Connection, arquivo: str) -> None:
    """Roda um arquivo .sql inteiro (sem parâmetros o psycopg manda tudo num comando só, no protocolo simples)."""
    with cronometro() as t:
        conn.execute((PASTA / arquivo).read_text(encoding="utf-8"))
    print(f"{arquivo}: {t():.1f} s", flush=True)


def ler_gold(spark, origem: str):
    """A tabela da gold como tabela Arrow (todas cabem na memória do driver: a maior tem ~520 mil linhas)."""
    return spark.table(f"dw.{origem}").toArrow()


def para_csv(tabela) -> bytes:
    buf = io.BytesIO()
    pacsv.write_csv(tabela, buf, write_options=pacsv.WriteOptions(include_header=False))
    return buf.getvalue()


def copiar_tabela(conn: psycopg.Connection, spark, destino: str, origem: str) -> dict:
    """TRUNCATE e COPY ... FROM STDIN (FORMAT csv), com os tempos de leitura da gold e de envio separados."""
    with cronometro() as t_leitura:
        tabela = ler_gold(spark, origem)
        dados = para_csv(tabela)
    colunas = sql.SQL(", ").join(map(sql.Identifier, tabela.column_names))
    with cronometro() as t_carga:
        with conn.transaction(), conn.cursor() as cur:
            cur.execute(sql.SQL("TRUNCATE dw.{}").format(sql.Identifier(destino)))
            with cur.copy(sql.SQL("COPY dw.{} ({}) FROM STDIN (FORMAT csv)").format(sql.Identifier(destino), colunas)) as cp:
                for i in range(0, len(dados), 1 << 20):
                    cp.write(dados[i:i + (1 << 20)])
    return {"tabela": destino, "metodo": "COPY", "linhas": tabela.num_rows, "bytes_csv": len(dados),
            "segundos_leitura": round(t_leitura(), 2), "segundos_carga": round(t_carga(), 2)}


def jdbc(url: str) -> tuple[str, dict]:
    """postgresql://usuario:senha@host:porta/banco -> URL JDBC e propriedades."""
    u = urlsplit(url)
    return (f"jdbc:postgresql://{u.hostname}:{u.port or 5432}{u.path}?reWriteBatchedInserts=true",
            {"user": u.username, "password": u.password, "driver": "org.postgresql.Driver", "batchsize": "10000"})


def carregar_jdbc(conn: psycopg.Connection, spark, destino: str, origem: str, particoes: int) -> dict:
    """TRUNCATE e escrita pelo JDBC do Spark, em `particoes` conexões paralelas (uma por partição)."""
    url, props = jdbc(url_env("SUPABASE_DB_URL_CARGA"))
    df = spark.table(f"dw.{origem}").repartition(particoes)
    conn.execute(sql.SQL("TRUNCATE dw.{}").format(sql.Identifier(destino)))
    with cronometro() as t:
        df.write.jdbc(url, f"dw.{destino}", mode="append", properties=props)
    return {"tabela": destino, "metodo": f"JDBC ({particoes} conexões)", "linhas": df.count(), "bytes_csv": "",
            "segundos_leitura": "", "segundos_carga": round(t(), 2)}


def contar(conn: psycopg.Connection, destino: str) -> int:
    return conn.execute(sql.SQL("SELECT count(*) FROM dw.{}").format(sql.Identifier(destino))).fetchone()[0]


def cmd_esquema(args, spark=None) -> None:
    with conectar() as conn:
        rodar_arquivo(conn, "schema.sql")


def cmd_copiar(args, spark=None) -> None:
    spark = spark or sessao("supabase-carga")
    escolhidas = args.tabelas.split(",") if args.tabelas else list(TABELAS)
    with conectar() as conn:
        for destino in escolhidas:
            r = copiar_tabela(conn, spark, destino, TABELAS[destino])
            conferido = contar(conn, destino)
            if conferido != r["linhas"]:
                raise SystemExit(f"{destino}: {conferido} linhas no Supabase contra {r['linhas']} na gold")
            anexar_csv(CARGAS, {"data_hora": time.strftime("%Y-%m-%dT%H:%M:%S"), **r})
            print(f"{destino}: {r['linhas']:,} linhas, {r['bytes_csv'] / 2**20:.1f} MB em CSV, leitura "
                  f"{r['segundos_leitura']} s, COPY {r['segundos_carga']} s", flush=True)


def cmd_indices(args, spark=None) -> None:
    with conectar() as conn:
        rodar_arquivo(conn, "indices.sql")


def senha_aleatoria() -> str:
    return secrets.token_urlsafe(24).replace("-", "x").replace("_", "y")


def gravar_env(nome: str, valor: str) -> None:
    """Troca a linha `nome=...` do .env (que fica fora do Git), sem mexer no resto."""
    env = RAIZ / ".env"
    texto = env.read_text(encoding="utf-8")
    novo, n = re.subn(rf"(?m)^{nome}=.*$", f"{nome}={valor}", texto)
    env.write_text(novo if n else texto.rstrip("\n") + f"\n{nome}={valor}\n", encoding="utf-8")


def cmd_usuario(args, spark=None) -> None:
    """Usuário só leitura do painel: SELECT no esquema dw, transações só leitura e limite de 30 s por consulta."""
    senha = senha_aleatoria()
    with conectar() as conn:
        existe = conn.execute("SELECT 1 FROM pg_roles WHERE rolname = %s", [USUARIO_PAINEL]).fetchone()
        acao = "ALTER" if existe else "CREATE"
        conn.execute(sql.SQL(acao + " ROLE {} LOGIN PASSWORD {}").format(
            sql.Identifier(USUARIO_PAINEL), sql.Literal(senha)))
        for comando in ["GRANT USAGE ON SCHEMA dw TO {u}",
                        "GRANT SELECT ON ALL TABLES IN SCHEMA dw TO {u}",
                        "ALTER DEFAULT PRIVILEGES IN SCHEMA dw GRANT SELECT ON TABLES TO {u}",
                        "ALTER ROLE {u} SET default_transaction_read_only = on",
                        "ALTER ROLE {u} SET statement_timeout = '30s'",
                        "ALTER ROLE {u} CONNECTION LIMIT 10"]:
            conn.execute(sql.SQL(comando).format(u=sql.Identifier(USUARIO_PAINEL)))
    u = urlsplit(url_env("SUPABASE_DB_URL_CARGA"))
    ref = u.username.split(".", 1)[1]
    url = f"postgresql://{USUARIO_PAINEL}.{ref}:{quote(senha, safe='')}@{u.hostname}:{u.port or 5432}{u.path}"
    gravar_env("SUPABASE_DB_URL_PAINEL", url)
    # confere: lê, mas não escreve
    for tentativa in range(6):
        try:
            with psycopg.connect(url, autocommit=True) as c:
                n = c.execute("SELECT count(*) FROM dw.dim_tempo").fetchone()[0]
                try:
                    c.execute("CREATE TABLE dw.teste_escrita (x int)")
                    raise SystemExit("o usuário do painel conseguiu criar tabela")
                except psycopg.errors.ReadOnlySqlTransaction:
                    pass
            break
        except psycopg.OperationalError as erro:  # o pooler leva alguns segundos para ver a senha nova
            if tentativa == 5:
                raise
            print(f"aguardando o pooler: {erro}".splitlines()[0], flush=True)
            time.sleep(10)
    print(f"usuário {USUARIO_PAINEL}: lê dw.dim_tempo ({n} linhas) e não escreve; URL gravada no .env "
          "(SUPABASE_DB_URL_PAINEL)", flush=True)


def cmd_tamanhos(args, spark=None) -> None:
    consulta = """
        SELECT c.relname AS tabela,
               CASE c.relkind WHEN 'm' THEN 'visão materializada' ELSE 'tabela' END AS tipo,
               c.reltuples::bigint AS linhas_estimadas,
               pg_relation_size(c.oid) AS bytes_dados,
               pg_indexes_size(c.oid) AS bytes_indices,
               pg_total_relation_size(c.oid) AS bytes_total
        FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
        WHERE n.nspname = 'dw' AND c.relkind IN ('r', 'm')
        ORDER BY pg_total_relation_size(c.oid) DESC"""
    with conectar() as conn:
        linhas = conn.execute(consulta).fetchall()
        banco = conn.execute("SELECT pg_database_size(current_database())").fetchone()[0]
    TAMANHOS.unlink(missing_ok=True)
    for tabela, tipo, n, dados, indices, total in linhas:
        anexar_csv(TAMANHOS, {"tabela": tabela, "tipo": tipo, "linhas_estimadas": n, "bytes_dados": dados,
                              "bytes_indices": indices, "bytes_total": total})
        print(f"{tabela:22s} {tipo:20s} {n:>9,} linhas  dados {dados / 2**20:7.1f} MB  índices "
              f"{indices / 2**20:6.1f} MB  total {total / 2**20:7.1f} MB")
    soma = sum(t[-1] for t in linhas)
    anexar_csv(TAMANHOS, {"tabela": "(esquema dw)", "tipo": "soma", "linhas_estimadas": "", "bytes_dados": "",
                          "bytes_indices": "", "bytes_total": soma})
    anexar_csv(TAMANHOS, {"tabela": "(banco inteiro)", "tipo": "pg_database_size", "linhas_estimadas": "",
                          "bytes_dados": "", "bytes_indices": "", "bytes_total": banco})
    print(f"esquema dw: {soma / 2**20:.1f} MB; banco inteiro: {banco / 2**20:.1f} MB (limite do plano grátis: 500 MB)")


def cmd_e9(args, spark=None) -> None:
    """E9: tempo de carga no Supabase, COPY (pelo driver) × JDBC do Spark com 1 e 4 conexões, nas duas maiores tabelas.
    Cada execução recarrega a tabela inteira; no fim a tabela fica carregada pelo COPY, como na carga normal."""
    spark = spark or sessao("supabase-e9")
    with conectar() as conn:
        for destino in args.tabelas.split(",") if args.tabelas else ["fato_pagamento", "agg_municipio_mes"]:
            origem = TABELAS[destino]
            n = spark.table(f"dw.{origem}").count()
            for metodo, funcao in [("COPY", lambda: copiar_tabela(conn, spark, destino, origem)),
                                   ("JDBC, 1 conexão", lambda: carregar_jdbc(conn, spark, destino, origem, 1)),
                                   ("JDBC, 4 conexões", lambda: carregar_jdbc(conn, spark, destino, origem, 4))]:
                def rodada(f=funcao):
                    r = f()
                    return {"linhas": contar(conn, destino), "bytes_disco": r["bytes_csv"],
                            "observacao": f"leitura da gold {r['segundos_leitura']} s" if r["segundos_leitura"] else ""}
                medir(rodada, experimento="E9", tecnologia="Supabase", variacao=metodo, tamanho=f"{destino} ({n} linhas)",
                      execucoes=args.execucoes, spark=spark)
            copiar_tabela(conn, spark, destino, origem)
        conn.execute("ANALYZE dw.fato_pagamento, dw.agg_municipio_mes")


def cmd_e9b(args, spark=None) -> None:
    """E9, complemento: o COPY da fato sem as chaves estrangeiras e os índices (como na carga inicial) e o tempo de
    criá-los depois. O e9 mede a recarga com tudo criado: no PostgreSQL cada chave estrangeira é conferida linha a
    linha por um gatilho, e cada índice é atualizado a cada linha. Roda o Spark em modo local, sem disputar o YARN."""
    spark = spark or sessao("supabase-e9b", local=True)
    texto = (PASTA / "indices.sql").read_text(encoding="utf-8")
    criar_fk = re.search(r"ALTER TABLE dw\.fato_pagamento\s.*?;", texto, flags=re.S).group(0)
    criar_ix = re.findall(r"CREATE INDEX ix_fato_\w+ ON dw\.fato_pagamento[^;]*;", texto)
    nomes_fk = re.findall(r"ADD CONSTRAINT (fk_fato_\w+)", criar_fk)
    nomes_ix = [re.search(r"CREATE INDEX (\w+)", c).group(1) for c in criar_ix]
    tamanho = "fato_pagamento (550294 linhas)"
    with conectar() as conn:
        def tirar():
            for nome in nomes_fk:
                conn.execute(sql.SQL("ALTER TABLE dw.fato_pagamento DROP CONSTRAINT IF EXISTS {}").format(
                    sql.Identifier(nome)))
            for nome in nomes_ix:
                conn.execute(sql.SQL("DROP INDEX IF EXISTS dw.{}").format(sql.Identifier(nome)))

        def criar():
            conn.execute(criar_fk)
            for comando in criar_ix:
                conn.execute(comando)

        tirar()

        def carga_sem():
            r = copiar_tabela(conn, spark, "fato_pagamento", "fato_pagamento_recorte")
            return {"linhas": contar(conn, "fato_pagamento"), "bytes_disco": r["bytes_csv"],
                    "observacao": f"leitura da gold {r['segundos_leitura']} s; sem as {len(nomes_fk)} chaves "
                                  f"estrangeiras e os {len(nomes_ix)} índices da fato"}
        medir(carga_sem, experimento="E9", tecnologia="Supabase", variacao="COPY sem chaves estrangeiras nem índices",
              tamanho=tamanho, execucoes=args.execucoes)

        def depois():
            tirar()
            inicio = time.perf_counter()
            criar()
            return {"linhas": contar(conn, "fato_pagamento"),
                    "observacao": f"{len(nomes_fk)} chaves estrangeiras e {len(nomes_ix)} índices, com a tabela cheia; "
                                  f"{time.perf_counter() - inicio:.1f} s só na criação"}
        medir(depois, experimento="E9", tecnologia="Supabase", variacao="criar as chaves e os índices depois do COPY",
              tamanho=tamanho, execucoes=args.execucoes)
        conn.execute("ANALYZE dw.fato_pagamento")


def cmd_tudo(args) -> None:
    spark = sessao("supabase-carga")
    for passo in (cmd_esquema, cmd_copiar, cmd_indices, cmd_usuario, cmd_tamanhos):
        print(f"--- {passo.__name__.removeprefix('cmd_')}", flush=True)
        passo(args, spark)


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="Camada de serviço no Supabase")
    parser.add_argument("passo", choices=["tudo", "esquema", "copiar", "indices", "usuario", "tamanhos", "e9", "e9b"])
    parser.add_argument("--tabelas", help="tabelas do Supabase separadas por vírgula (padrão: todas)")
    parser.add_argument("--execucoes", type=int, default=5, help="e9: execuções por configuração (padrão 5)")
    args = parser.parse_args()
    {"tudo": cmd_tudo, "esquema": cmd_esquema, "copiar": cmd_copiar, "indices": cmd_indices, "usuario": cmd_usuario,
     "tamanhos": cmd_tamanhos, "e9": cmd_e9, "e9b": cmd_e9b}[args.passo](args)


if __name__ == "__main__":
    main()
