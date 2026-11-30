"""Camada de serviço no MongoDB Atlas (M0, São Paulo): coleções, carga das tabelas da gold, índices, validação de
esquema, coleção de agregados ($merge) e tamanhos.

    docker compose exec jupyter spark-submit mongodb/carga.py tudo        coleções, carga, índices, agregado e tamanhos
    docker compose exec jupyter spark-submit mongodb/carga.py carregar    só a carga (recria as coleções)
    docker compose exec jupyter spark-submit mongodb/carga.py indices     índices das coleções
    docker compose exec jupyter spark-submit mongodb/carga.py agregado    coleção agg_fase_uf_situacao ($merge, E12)
    docker compose exec jupyter spark-submit mongodb/carga.py tamanhos    db.stats() e o tamanho de cada coleção
    docker compose exec jupyter spark-submit mongodb/carga.py e9          experimento E9: insert_many em lotes

A conexão vem de MONGODB_URI_CARGA no .env (usuário carga, atlasAdmin); o painel usa MONGODB_URI_PAINEL (usuário
painel, readAnyDatabase). Modelo dos documentos: as dimensões têm a chave substituta como _id; a fato (o recorte de 1
família em 3.000) leva a UF e a região do município no próprio documento, porque quase toda consulta filtra ou agrupa
por elas e assim dispensa o $lookup; as marcas de situação, o programa e a faixa de valor ficam nas dimensões. O
agg_municipio_mes (518 mil linhas) fica só no Supabase: no MongoDB ele ocuparia mais da metade dos 512 MB do M0, e
nenhuma consulta nem o painel precisam dele (o mapa usa o agg_municipio_ano).
"""

from __future__ import annotations

import argparse
import datetime as dt
import decimal
import sys
import time
from pathlib import Path

from bson.decimal128 import Decimal128
from bson.int64 import Int64
from pymongo import ASCENDING, MongoClient
from pymongo.database import Database

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from benchmarks.comum import LIMITE_S, medir  # noqa: E402
from spark.comum import RAIZ, anexar_csv, cronometro, sessao, variavel_env  # noqa: E402

# coleção no MongoDB -> (tabela da gold, campo que vira _id ou None)
COLECOES = {
    "dim_tempo": ("dim_tempo", "sk_tempo"),
    "dim_municipio": ("dim_municipio", "sk_municipio"),
    "dim_programa": ("dim_programa", "sk_programa"),
    "dim_situacao": ("dim_situacao", "sk_situacao"),
    "dim_faixa_valor": ("dim_faixa_valor", "sk_faixa_valor"),
    "fato_pagamento": ("fato_pagamento_recorte", None),
    "agg_brasil_mes": ("agg_brasil_mes", "sk_tempo"),
    "agg_uf_mes": ("agg_uf_mes", None),
    "agg_dinamica_mes": ("agg_dinamica_mes", None),
    "agg_saidas_perfil": ("agg_saidas_perfil", None),
    "agg_uf_ano": ("agg_uf_ano", None),
    "agg_municipio_ano": ("agg_municipio_ano", None),
}
INDICES = {  # coleção -> [(chaves, opções)]
    "fato_pagamento": [([("ano", ASCENDING), ("mes", ASCENDING)], {"name": "ix_fato_ano_mes"}),
                       ([("id_familia", ASCENDING), ("ano", ASCENDING), ("mes", ASCENDING)], {"name": "ix_fato_familia"}),
                       ([("uf", ASCENDING)], {"name": "ix_fato_uf"})],
    "agg_uf_mes": [([("uf", ASCENDING), ("sk_tempo", ASCENDING)], {"name": "ux_uf_mes", "unique": True}),
                   ([("ano", ASCENDING), ("mes", ASCENDING)], {"name": "ix_uf_mes_periodo"})],
    "agg_dinamica_mes": [([("sk_tempo", ASCENDING), ("uf", ASCENDING)], {"name": "ux_dinamica", "unique": True})],
    "agg_saidas_perfil": [([("sk_tempo", ASCENDING), ("uf", ASCENDING)], {"name": "ix_saidas_tempo_uf"})],
    "agg_uf_ano": [([("uf", ASCENDING), ("ano", ASCENDING)], {"name": "ux_uf_ano", "unique": True}),
                   ([("ano", ASCENDING)], {"name": "ix_uf_ano_ano"})],
    "agg_municipio_ano": [([("sk_municipio", ASCENDING), ("ano", ASCENDING)], {"name": "ux_municipio_ano", "unique": True}),
                          ([("ano", ASCENDING)], {"name": "ix_municipio_ano_ano"})],
    "agg_brasil_mes": [([("ano", ASCENDING), ("mes", ASCENDING)], {"name": "ix_brasil_periodo"})],
}
# Validação de esquema da fato: campos obrigatórios e tipos (o MongoDB recusa o documento que não cumprir)
VALIDADOR_FATO = {"$jsonSchema": {
    "bsonType": "object",
    "required": ["sk_tempo_pagamento", "sk_municipio", "uf", "sk_programa", "sk_situacao", "id_familia", "valor",
                 "ano", "mes"],
    "properties": {
        "sk_tempo_pagamento": {"bsonType": "int"}, "sk_tempo_referencia": {"bsonType": ["int", "null"]},
        "sk_municipio": {"bsonType": "int"}, "uf": {"bsonType": "string", "minLength": 2, "maxLength": 2},
        "regiao": {"bsonType": "string"}, "sk_programa": {"bsonType": "int", "minimum": 1, "maximum": 3},
        "sk_situacao": {"bsonType": "int", "minimum": 0, "maximum": 31},
        "sk_faixa_valor": {"bsonType": ["int", "null"]}, "id_familia": {"bsonType": "long"},
        "valor": {"bsonType": "decimal"}, "valor_real": {"bsonType": ["decimal", "null"]},
        "meses_atraso": {"bsonType": ["int", "null"]}, "ano": {"bsonType": "int"},
        "mes": {"bsonType": "int", "minimum": 1, "maximum": 12},
    }}}
CARGAS = RAIZ / "data" / "metadados" / "carga_mongodb.csv"
TAMANHOS = RAIZ / "data" / "metadados" / "mongodb_tamanhos.csv"


def conectar(nome: str = "MONGODB_URI_CARGA") -> tuple[MongoClient, Database]:
    cliente = MongoClient(variavel_env(nome), appname="bolsa-familia", serverSelectionTimeoutMS=20000)
    return cliente, cliente[variavel_env("MONGODB_DB", obrigatoria=False) or "dw_bolsa_familia"]


def para_bson(valor):
    """Tipos do Arrow/Python para o BSON: decimal vira Decimal128 (valores em reais exatos), data vira datetime;
    inteiros cabem em int32 quando podem (o id_familia, de 64 bits, fica long)."""
    if isinstance(valor, decimal.Decimal):
        return Decimal128(valor)
    if isinstance(valor, dt.date) and not isinstance(valor, dt.datetime):
        return dt.datetime(valor.year, valor.month, valor.day)
    return valor


def documentos(spark, colecao: str) -> list[dict]:
    origem, chave = COLECOES[colecao]
    df = spark.table(f"dw.{origem}")
    if colecao == "fato_pagamento":  # a UF e a região entram no documento da fato
        df = df.join(spark.table("dw.dim_municipio").select("sk_municipio", "uf", "regiao"), "sk_municipio", "left")
        df = df.select("sk_tempo_pagamento", "sk_tempo_referencia", "sk_municipio", "uf", "regiao", "sk_programa",
                       "sk_situacao", "sk_faixa_valor", "id_familia", "valor", "valor_real", "meses_atraso", "ano", "mes")
    docs = []
    for linha in df.toArrow().to_pylist():
        doc = {k: para_bson(v) for k, v in linha.items()}
        if doc.get("id_familia") is not None:  # hash de 64 bits: sempre long, mesmo quando caberia em int32
            doc["id_familia"] = Int64(doc["id_familia"])
        if chave:
            doc = {"_id": doc[chave], **doc}
        docs.append(doc)
    return docs


def inserir(db: Database, colecao: str, docs: list[dict], lote: int = 10_000, ordenado: bool = False) -> None:
    for i in range(0, len(docs), lote):
        db[colecao].insert_many(docs[i:i + lote], ordered=ordenado)


def recriar(db: Database, colecao: str) -> None:
    db.drop_collection(colecao)
    if colecao == "fato_pagamento":
        db.create_collection(colecao, validator=VALIDADOR_FATO, validationLevel="strict", validationAction="error")
    else:
        db.create_collection(colecao)


def cmd_carregar(args, spark=None) -> None:
    spark = spark or sessao("mongodb-carga")
    cliente, db = conectar()
    escolhidas = args.colecoes.split(",") if args.colecoes else list(COLECOES)
    for colecao in escolhidas:
        with cronometro() as t_leitura:
            docs = documentos(spark, colecao)
        recriar(db, colecao)
        with cronometro() as t_carga:
            inserir(db, colecao, docs, lote=args.lote)
        conferido = db[colecao].count_documents({})
        if conferido != len(docs):
            raise SystemExit(f"{colecao}: {conferido} documentos no MongoDB contra {len(docs)} na gold")
        anexar_csv(CARGAS, {"data_hora": time.strftime("%Y-%m-%dT%H:%M:%S"), "colecao": colecao,
                            "metodo": f"insert_many, lotes de {args.lote}, não ordenado", "documentos": len(docs),
                            "segundos_leitura": round(t_leitura(), 2), "segundos_carga": round(t_carga(), 2)})
        print(f"{colecao}: {len(docs):,} documentos, leitura {t_leitura():.1f} s, insert_many {t_carga():.1f} s",
              flush=True)
    cliente.close()


def cmd_indices(args, spark=None) -> None:
    cliente, db = conectar()
    for colecao, lista in INDICES.items():
        for chaves, opcoes in lista:
            with cronometro() as t:
                db[colecao].create_index(chaves, **opcoes)
            print(f"{colecao}.{opcoes['name']}: {t():.1f} s", flush=True)
    cliente.close()


PIPELINE_AGREGADO = [  # a C10 pronta: parcelas e valor por programa, UF, situação e ano (como a visão do Supabase)
    {"$group": {"_id": {"sk_programa": "$sk_programa", "uf": "$uf", "sk_situacao": "$sk_situacao", "ano": "$ano"},
                "parcelas": {"$sum": 1}, "valor": {"$sum": "$valor"}}},
    {"$replaceWith": {"$mergeObjects": ["$_id", {"parcelas": "$parcelas", "valor": "$valor"}]}},
    {"$merge": {"into": "agg_fase_uf_situacao", "whenMatched": "replace", "whenNotMatched": "insert"}},
]


def cmd_agregado(args, spark=None) -> None:
    """Coleção de agregados (experimento E12), como uma visão materializada sob demanda: $group + $merge."""
    cliente, db = conectar()
    db.drop_collection("agg_fase_uf_situacao")
    with cronometro() as t:
        db.fato_pagamento.aggregate(PIPELINE_AGREGADO)
    print(f"agg_fase_uf_situacao: {db.agg_fase_uf_situacao.count_documents({})} documentos em {t():.1f} s", flush=True)
    cliente.close()


def cmd_tamanhos(args, spark=None) -> None:
    cliente, db = conectar()
    TAMANHOS.unlink(missing_ok=True)
    for colecao in sorted(db.list_collection_names()):
        s = db.command("collStats", colecao)
        anexar_csv(TAMANHOS, {"colecao": colecao, "documentos": s["count"], "bytes_dados": s["size"],
                              "bytes_em_disco": s["storageSize"], "bytes_indices": s["totalIndexSize"],
                              "tamanho_medio_documento": s.get("avgObjSize", 0), "indices": s["nindexes"]})
        print(f"{colecao:22s} {s['count']:>9,} docs  dados {s['size'] / 2**20:7.1f} MB  disco "
              f"{s['storageSize'] / 2**20:6.1f} MB  índices {s['totalIndexSize'] / 2**20:6.1f} MB  "
              f"média {s.get('avgObjSize', 0):.0f} B")
    st = db.command("dbStats")
    anexar_csv(TAMANHOS, {"colecao": "(banco, db.stats())", "documentos": st["objects"], "bytes_dados": st["dataSize"],
                          "bytes_em_disco": st["storageSize"], "bytes_indices": st["indexSize"],
                          "tamanho_medio_documento": round(st.get("avgObjSize", 0)), "indices": st["indexes"]})
    print(f"db.stats(): {st['objects']:,} documentos, dados {st['dataSize'] / 2**20:.1f} MB, disco "
          f"{st['storageSize'] / 2**20:.1f} MB, índices {st['indexSize'] / 2**20:.1f} MB (limite do M0: 512 MB)")
    cliente.close()


def cmd_e9(args, spark=None) -> None:
    """E9: carga da fato no MongoDB com insert_many em lotes de 1.000 e 10.000, ordenado e não ordenado.

    `--lotes` escolhe as configurações (um "o" no fim marca o insert ordenado: 1000,10000,10000o). A carga não é
    interrompida aos 30 min: no M0 cada execução levou de 24 a 39 min, e o tempo da carga inteira é a medida; a
    execução que passa do limite do protocolo sai com uma observação."""
    spark = spark or sessao("mongodb-e9")
    docs = documentos(spark, "fato_pagamento")
    spark.stop()  # daqui em diante só a rede trabalha: devolve os executores ao YARN para os outros jobs
    cliente, db = conectar()
    configuracoes = [(int(c.rstrip("o")), c.endswith("o")) for c in args.lotes.split(",")]
    for lote, ordenado in configuracoes:
        def rodada(lote=lote, ordenado=ordenado):
            inicio = time.perf_counter()
            recriar(db, "fato_pagamento")
            inserir(db, "fato_pagamento", [dict(d) for d in docs], lote=lote, ordenado=ordenado)
            saida = {"linhas": db.fato_pagamento.count_documents({})}
            if time.perf_counter() - inicio > LIMITE_S:
                saida["observacao"] = "passou dos 30 min do protocolo; a carga do MongoDB não é interrompida"
            return saida
        medir(rodada, experimento="E9", tecnologia="MongoDB",
              variacao="insert_many, lotes de " + f"{lote:,}".replace(",", ".") + (", ordenado" if ordenado else ""),
              tamanho=f"fato_pagamento ({len(docs)} linhas)", execucoes=args.execucoes)
    if db.fato_pagamento.count_documents({}) != len(docs):  # a última execução já deixa a fato inteira
        print("Recarregando a fato...", flush=True)
        recriar(db, "fato_pagamento")
        inserir(db, "fato_pagamento", docs, lote=10_000)
    print("Criando os índices da fato...", flush=True)
    for chaves, opcoes in INDICES["fato_pagamento"]:
        db.fato_pagamento.create_index(chaves, **opcoes)
    print(f"fato_pagamento: {db.fato_pagamento.count_documents({}):,} documentos, com os índices", flush=True)
    cliente.close()
    cmd_agregado(args)


def cmd_tudo(args) -> None:
    spark = sessao("mongodb-carga")
    for passo in (cmd_carregar, cmd_indices, cmd_agregado, cmd_tamanhos):
        print(f"--- {passo.__name__.removeprefix('cmd_')}", flush=True)
        passo(args, spark)


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="Camada de serviço no MongoDB Atlas")
    parser.add_argument("passo", choices=["tudo", "carregar", "indices", "agregado", "tamanhos", "e9"])
    parser.add_argument("--colecoes", help="coleções separadas por vírgula (padrão: todas)")
    parser.add_argument("--lote", type=int, default=10_000, help="documentos por insert_many (padrão 10.000)")
    parser.add_argument("--execucoes", type=int, default=5, help="e9: execuções por configuração (padrão 5)")
    parser.add_argument("--lotes", default="1000,10000,10000o",
                        help="e9: tamanhos de lote separados por vírgula; 'o' no fim = insert ordenado")
    args = parser.parse_args()
    {"tudo": cmd_tudo, "carregar": cmd_carregar, "indices": cmd_indices, "agregado": cmd_agregado,
     "tamanhos": cmd_tamanhos, "e9": cmd_e9}[args.passo](args)


if __name__ == "__main__":
    main()
