"""As 10 consultas do data warehouse como pipelines de agregação do MongoDB (as mesmas de warehouse/consultas.sql).

    docker compose exec jupyter python mongodb/pipelines.py              roda os 10 pipelines com o usuário painel
    docker compose exec jupyter python mongodb/pipelines.py --explicar   explain("executionStats") de C04, C07, C09 e C10

Resultados em mongodb/resultados/Cnn.csv e reports/consultas_mongodb.md; planos em reports/explain_mongodb.md.
Como no Supabase, a fato é o recorte (1 família em 3.000): C07, C09 e C10 batem com o Spark no mesmo recorte.

Diferenças em relação ao SQL: as junções viram $lookup (feitas depois de agregar, para cruzar poucos documentos), os
GROUPING SETS viram $facet com dois agrupamentos, a junção por intervalo da C07 é um $lookup com pipeline e $expr, os
percentis da C04 são calculados na mão (o $percentile do MongoDB é aproximado e não interpola como o PERCENTILE_CONT),
e o $round arredonda o meio para o par (o Spark arredonda para cima).
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
import time
from decimal import Decimal
from pathlib import Path

import pandas as pd
from bson.decimal128 import Decimal128

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from benchmarks.comum import agora  # noqa: E402
from mongodb.carga import conectar  # noqa: E402
from spark.comum import RAIZ  # noqa: E402

RESULTADOS = RAIZ / "mongodb" / "resultados"
RELATORIO = RAIZ / "reports" / "consultas_mongodb.md"
EXPLAIN = RAIZ / "reports" / "explain_mongodb.md"
PARA_EXPLICAR = ["C04", "C07", "C09", "C10"]


def oficiais() -> list[dict]:
    """Totais oficiais do Auxílio Brasil com fonte (docs/totais_oficiais_auxilio_brasil.csv), para a C09."""
    with open(RAIZ / "docs" / "totais_oficiais_auxilio_brasil.csv", encoding="utf-8") as f:
        return [{"ano": int(l["periodo"][:4]), "mes": int(l["periodo"][4:]), "valor_oficial": float(l["valor_oficial"]),
                 "familias_oficial": float(l["familias_oficial"]), "fonte": l["fonte"]} for l in csv.DictReader(f)]


def periodo(ano: str = "$ano", mes: str = "$mes") -> dict:
    return {"$add": [{"$multiply": [ano, 100]}, mes]}


def percentil(p: float, lista: str = "$valores") -> dict:
    """PERCENTILE_CONT: interpolação linear entre os vizinhos na lista ordenada."""
    return {"$let": {
        "vars": {"pos": {"$multiply": [p, {"$subtract": [{"$size": lista}, 1]}]}},
        "in": {"$let": {
            "vars": {"lo": {"$floor": "$$pos"}, "hi": {"$ceil": "$$pos"}},
            "in": {"$add": [
                {"$arrayElemAt": [lista, {"$toInt": "$$lo"}]},
                {"$multiply": [{"$subtract": ["$$pos", "$$lo"]},
                               {"$subtract": [{"$arrayElemAt": [lista, {"$toInt": "$$hi"}]},
                                              {"$arrayElemAt": [lista, {"$toInt": "$$lo"}]}]}]}]}}}}}


def pct(parte: str, todo: str, casas: int) -> dict:
    return {"$round": [{"$divide": [{"$multiply": [100, parte]}, todo]}, casas]}


def no_ano(ano: int, campo: str) -> dict:
    return {"$max": {"$cond": [{"$eq": ["$ano", ano]}, campo, None]}}


def pipelines() -> dict[str, tuple[str, str, list[dict], list[str]]]:
    """código -> (título, coleção, pipeline, colunas na ordem do SQL)."""
    p = {}
    p["C01"] = ("Famílias por 100 mil habitantes por ano e fase", "agg_brasil_mes", [
        {"$group": {"_id": {"ano": "$ano", "fase": "$fase_vigente"}, "meses": {"$sum": 1},
                    "familias_media_mensal": {"$avg": "$familias"},
                    "familias_100mil_hab": {"$avg": "$familias_100mil_hab"}, "primeiro_mes": {"$min": "$sk_tempo"}}},
        {"$sort": {"_id.ano": 1, "primeiro_mes": 1}},
        {"$project": {"_id": 0, "ano": "$_id.ano", "fase": "$_id.fase", "meses": 1,
                      "familias_media_mensal": {"$round": ["$familias_media_mensal", 0]},
                      "familias_100mil_hab": {"$round": ["$familias_100mil_hab", 1]}}},
    ], ["ano", "fase", "meses", "familias_media_mensal", "familias_100mil_hab"])

    p["C02"] = ("Valor médio por família no mês, nominal e real, por fase", "agg_brasil_mes", [
        {"$group": {"_id": "$fase_vigente", "de": {"$min": periodo()}, "ate": {"$max": periodo()}, "meses": {"$sum": 1},
                    "valor": {"$sum": "$valor_mes_corrente"}, "valor_real": {"$sum": "$valor_real_mes_corrente"},
                    "familias": {"$sum": "$familias_mes_corrente"}}},
        {"$sort": {"de": 1}},
        {"$project": {"_id": 0, "fase": "$_id", "de": 1, "ate": 1, "meses": 1,
                      "valor_por_familia": {"$round": [{"$divide": ["$valor", "$familias"]}, 2]},
                      "valor_real_por_familia": {"$round": [{"$divide": ["$valor_real", "$familias"]}, 2]}}},
    ], ["fase", "de", "ate", "meses", "valor_por_familia", "valor_real_por_familia"])

    p["C03"] = ("Ranking das UFs por cobertura em 2025 e posição em 2019", "agg_uf_ano", [
        {"$match": {"ano": {"$in": [2019, 2025]}}},
        {"$setWindowFields": {"partitionBy": "$ano", "sortBy": {"familias_100mil_hab": -1},
                              "output": {"posicao": {"$rank": {}}}}},
        {"$group": {"_id": "$uf", "cobertura_2025": no_ano(2025, "$familias_100mil_hab"),
                    "posicao_2025": no_ano(2025, "$posicao"), "cobertura_2019": no_ano(2019, "$familias_100mil_hab"),
                    "posicao_2019": no_ano(2019, "$posicao")}},
        {"$match": {"posicao_2025": {"$ne": None}, "posicao_2019": {"$ne": None}}},
        {"$sort": {"posicao_2025": 1, "_id": 1}},
        {"$project": {"_id": 0, "uf": "$_id", "cobertura_2025": {"$round": ["$cobertura_2025", 0]}, "posicao_2025": 1,
                      "cobertura_2019": {"$round": ["$cobertura_2019", 0]}, "posicao_2019": 1,
                      "posicoes_ganhas": {"$subtract": ["$posicao_2019", "$posicao_2025"]}}},
    ], ["uf", "cobertura_2025", "posicao_2025", "cobertura_2019", "posicao_2019", "posicoes_ganhas"])

    p["C04"] = ("Cobertura mediana por porte do município e região em 2025", "agg_municipio_ano", [
        {"$match": {"ano": 2025, "familias_100mil_hab": {"$ne": None}}},
        {"$lookup": {"from": "dim_municipio", "localField": "sk_municipio", "foreignField": "_id", "as": "m"}},
        {"$unwind": "$m"},
        {"$match": {"m.porte": {"$ne": None}}},
        {"$group": {"_id": {"regiao": "$m.regiao", "porte": "$m.porte"}, "municipios": {"$sum": 1},
                    "valores": {"$push": "$familias_100mil_hab"}, "menor_populacao": {"$min": "$m.populacao_censo2022"}}},
        {"$set": {"valores": {"$sortArray": {"input": "$valores", "sortBy": 1}}}},
        {"$sort": {"_id.regiao": 1, "menor_populacao": 1}},
        {"$project": {"_id": 0, "regiao": "$_id.regiao", "porte": "$_id.porte", "municipios": 1,
                      "cobertura_p25": {"$round": [percentil(0.25), 0]},
                      "cobertura_mediana": {"$round": [percentil(0.5), 0]},
                      "cobertura_p75": {"$round": [percentil(0.75), 0]}}},
    ], ["regiao", "porte", "municipios", "cobertura_p25", "cobertura_mediana", "cobertura_p75"])

    soma_regiao = {"familias": {"$sum": "$familias_media_mensal"}, "populacao": {"$sum": "$populacao"}}
    p["C05"] = ("Variação da cobertura por região em 2019, 2022 e 2025", "agg_uf_ano", [
        {"$match": {"ano": {"$in": [2019, 2022, 2025]}}},
        {"$facet": {"regioes": [{"$group": {"_id": {"regiao": "$regiao", "ano": "$ano"}, **soma_regiao}}],
                    "brasil": [{"$group": {"_id": {"regiao": "Brasil", "ano": "$ano"}, **soma_regiao}}]}},
        {"$project": {"linhas": {"$concatArrays": ["$regioes", "$brasil"]}}},
        {"$unwind": "$linhas"},
        {"$replaceWith": "$linhas"},
        {"$set": {"ano": "$_id.ano", "cobertura": {"$divide": [{"$multiply": [1e5, "$familias"]}, "$populacao"]}}},
        {"$group": {"_id": "$_id.regiao", "c2019": no_ano(2019, "$cobertura"), "c2022": no_ano(2022, "$cobertura"),
                    "c2025": no_ano(2025, "$cobertura")}},
        {"$set": {"brasil_por_ultimo": {"$cond": [{"$eq": ["$_id", "Brasil"]}, 1, 0]}}},
        {"$sort": {"brasil_por_ultimo": 1, "_id": 1}},
        {"$project": {"_id": 0, "regiao": "$_id", "cobertura_2019": {"$round": ["$c2019", 0]},
                      "cobertura_2022": {"$round": ["$c2022", 0]}, "cobertura_2025": {"$round": ["$c2025", 0]},
                      "variacao_2019_2025_pct": {"$round": [
                          {"$multiply": [100, {"$subtract": [{"$divide": ["$c2025", "$c2019"]}, 1]}]}, 1]}}},
    ], ["regiao", "cobertura_2019", "cobertura_2022", "cobertura_2025", "variacao_2019_2025_pct"])

    p["C06"] = ("Entradas, saídas e retornos de famílias por mês", "agg_dinamica_mes", [
        {"$group": {"_id": "$sk_tempo", "familias": {"$sum": "$familias"}, "novas": {"$sum": "$novas"},
                    "retornos": {"$sum": "$retornos"}, "permanecem": {"$sum": "$permanecem"},
                    "saidas": {"$sum": "$saidas"}}},
        {"$lookup": {"from": "dim_tempo", "localField": "_id", "foreignField": "_id", "as": "t"}},
        {"$unwind": "$t"},
        {"$match": {"t.periodo": {"$gte": "201902"}}},
        {"$sort": {"t.periodo": 1}},
        {"$project": {"_id": 0, "periodo": "$t.periodo", "familias": 1, "novas": 1, "retornos": 1, "permanecem": 1,
                      "saidas": 1, "saldo": {"$subtract": [{"$add": ["$novas", "$retornos"]}, "$saidas"]}}},
    ], ["periodo", "familias", "novas", "retornos", "permanecem", "saidas", "saldo"])

    p["C07"] = ("Perfil das famílias que saíram em jul/2025", "fato_pagamento", [
        {"$match": {"ano": 2025, "mes": {"$in": [6, 7]}, "id_familia": {"$ne": None}}},
        {"$group": {"_id": "$id_familia",
                    "valor_junho": {"$sum": {"$cond": [{"$eq": ["$mes", 6]}, "$valor", 0]}},
                    "em_junho": {"$max": {"$cond": [{"$eq": ["$mes", 6]}, 1, 0]}},
                    "em_julho": {"$max": {"$cond": [{"$eq": ["$mes", 7]}, 1, 0]}}}},
        {"$match": {"em_junho": 1}},
        {"$set": {"saiu": {"$subtract": [1, "$em_julho"]}}},
        {"$lookup": {"from": "dim_faixa_valor", "let": {"v": "$valor_junho"}, "as": "f", "pipeline": [
            {"$match": {"$expr": {"$and": [
                {"$or": [{"$eq": ["$valor_min", None]}, {"$gte": ["$$v", "$valor_min"]}]},
                {"$or": [{"$eq": ["$valor_max", None]}, {"$lt": ["$$v", "$valor_max"]}]}]}}}]}},
        {"$unwind": "$f"},
        {"$group": {"_id": {"sk": "$f._id", "faixa": "$f.faixa"}, "familias_em_junho": {"$sum": 1},
                    "sairam_em_julho": {"$sum": "$saiu"}, "fracao_que_saiu": {"$avg": "$saiu"}}},
        {"$setWindowFields": {"output": {"total_saidas": {"$sum": "$sairam_em_julho"}}}},
        {"$sort": {"_id.sk": 1}},
        {"$project": {"_id": 0, "sk_faixa_valor": "$_id.sk", "valor_em_junho": "$_id.faixa", "familias_em_junho": 1,
                      "sairam_em_julho": 1,
                      "pct_da_faixa_que_saiu": {"$round": [{"$multiply": [100, "$fracao_que_saiu"]}, 1]},
                      "pct_das_saidas": pct("$sairam_em_julho", "$total_saidas", 1)}},
    ], ["sk_faixa_valor", "valor_em_junho", "familias_em_junho", "sairam_em_julho", "pct_da_faixa_que_saiu",
        "pct_das_saidas"])

    soma_pobreza = {"familias": {"$sum": "$familias_media_mensal"}, "populacao": {"$sum": "$populacao"},
                    "pobres": {"$sum": "$pobres"}}
    p["C08"] = ("Cobertura × pobreza por UF em 2024, com o total de cada região (Sul × Nordeste)", "agg_uf_ano", [
        {"$match": {"ano": 2024}},
        {"$set": {"pobres": {"$multiply": ["$populacao", {"$divide": ["$pct_pobreza_linha_nacional", 100]}]}}},
        {"$facet": {"ufs": [{"$group": {"_id": {"regiao": "$regiao", "uf": "$uf"}, **soma_pobreza}},
                            {"$set": {"total_da_regiao": 0}}],
                    "regioes": [{"$group": {"_id": {"regiao": "$regiao", "uf": None}, **soma_pobreza}},
                                {"$set": {"total_da_regiao": 1}}]}},
        {"$project": {"linhas": {"$concatArrays": ["$ufs", "$regioes"]}}},
        {"$unwind": "$linhas"},
        {"$replaceWith": "$linhas"},
        {"$set": {"cobertura": {"$divide": [{"$multiply": [1e5, "$familias"]}, "$populacao"]},
                  "pct_pobres": {"$divide": [{"$multiply": [100, "$pobres"]}, "$populacao"]},
                  "familias_por_100_pobres": {"$divide": [{"$multiply": [100, "$familias"]}, "$pobres"]}}},
        {"$sort": {"_id.regiao": 1, "total_da_regiao": 1, "cobertura": -1}},
        {"$project": {"_id": 0, "regiao": "$_id.regiao", "uf_ou_total": {"$ifNull": ["$_id.uf", "total"]},
                      "cobertura": {"$round": ["$cobertura", 0]}, "pct_pobres": {"$round": ["$pct_pobres", 1]},
                      "familias_por_100_pobres": {"$round": ["$familias_por_100_pobres", 1]}}},
    ], ["regiao", "uf_ou_total", "cobertura", "pct_pobres", "familias_por_100_pobres"])

    sem_piso = {"$eq": [{"$ifNull": ["$t.piso_auxilio_brasil", None]}, None]}
    p["C09"] = ("Auxílio Brasil: total na base do Portal × piso legal e totais oficiais, por mês", "agg_brasil_mes", [
        {"$match": {"fase_vigente": "Auxílio Brasil"}},
        {"$lookup": {"from": "dim_tempo", "localField": "sk_tempo", "foreignField": "_id", "as": "t"}},
        {"$unwind": "$t"},
        # famílias do mês na fato (valor do mês corrente) e quantas ficaram abaixo do piso: $lookup correlacionado,
        # que usa o índice ix_fato_ano_mes
        {"$lookup": {"from": "fato_pagamento", "let": {"ano": "$ano", "mes": "$mes", "piso": "$t.piso_auxilio_brasil"},
                     "as": "a", "pipeline": [
                         {"$match": {"$expr": {"$and": [{"$eq": ["$ano", "$$ano"]}, {"$eq": ["$mes", "$$mes"]}]},
                                     "sk_programa": 2, "meses_atraso": 0, "id_familia": {"$ne": None}}},
                         {"$group": {"_id": "$id_familia", "valor_corrente": {"$sum": "$valor"}}},
                         {"$group": {"_id": None, "familias_na_fato": {"$sum": 1}, "abaixo": {"$sum": {
                             "$cond": [{"$lt": ["$valor_corrente", "$$piso"]}, 1, 0]}}}}]}},
        {"$set": {"a": {"$first": "$a"},
                  "o": {"$first": {"$filter": {"input": {"$literal": oficiais()}, "cond": {"$and": [
                      {"$eq": ["$$this.ano", "$ano"]}, {"$eq": ["$$this.mes", "$mes"]}]}}}}}},
        {"$sort": {"ano": 1, "mes": 1}},
        {"$project": {"_id": 0, "periodo": periodo(), "piso": "$t.piso_auxilio_brasil",
                      "familias": "$familias_mes_corrente",
                      "valor_base_bi": {"$round": [{"$divide": ["$valor_total", 1e9]}, 3]},
                      "valor_por_familia": {"$round": ["$valor_por_familia", 2]},
                      "familias_abaixo_do_piso": {"$cond": [sem_piso, None, "$a.abaixo"]},
                      "pct_abaixo_do_piso": {"$cond": [sem_piso, None, pct("$a.abaixo", "$a.familias_na_fato", 1)]},
                      "valor_oficial_bi": {"$round": [{"$divide": ["$o.valor_oficial", 1e9]}, 1]},
                      "familias_oficial": "$o.familias_oficial",
                      "pct_fora_da_base": pct({"$subtract": ["$o.valor_oficial", "$valor_total"]}, "$o.valor_oficial", 1),
                      "fonte": "$o.fonte"}},
    ], ["periodo", "piso", "familias", "valor_base_bi", "valor_por_familia", "familias_abaixo_do_piso",
        "pct_abaixo_do_piso", "valor_oficial_bi", "familias_oficial", "pct_fora_da_base", "fonte"])

    def se(marca: str, campo: str) -> dict:
        return {"$sum": {"$cond": [f"$s.{marca}", campo, 0]}}

    p["C10"] = ("Peso dos pagamentos retroativos e dos valores extremos por fase e UF", "fato_pagamento", [
        # agrega primeiro (programa, UF, situação: ~800 grupos) e só depois junta as dimensões
        {"$group": {"_id": {"sk_programa": "$sk_programa", "uf": "$uf", "sk_situacao": "$sk_situacao"},
                    "parcelas": {"$sum": 1}, "valor": {"$sum": "$valor"}}},
        {"$lookup": {"from": "dim_situacao", "localField": "_id.sk_situacao", "foreignField": "_id", "as": "s"}},
        {"$unwind": "$s"},
        {"$group": {"_id": {"sk_programa": "$_id.sk_programa", "uf": "$_id.uf"},
                    "parcelas": {"$sum": "$parcelas"}, "valor": {"$sum": "$valor"},
                    "parcelas_retro": se("retroativo", "$parcelas"), "valor_retro": se("retroativo", "$valor"),
                    "parcelas_extremo": se("valor_extremo", "$parcelas"), "valor_extremo": se("valor_extremo", "$valor")}},
        {"$lookup": {"from": "dim_programa", "localField": "_id.sk_programa", "foreignField": "_id", "as": "p"}},
        {"$unwind": "$p"},
        {"$sort": {"_id.sk_programa": 1, "_id.uf": 1}},
        {"$project": {"_id": 0, "fase": "$p.programa", "uf": "$_id.uf", "parcelas": 1,
                      "valor_total_mi": {"$round": [{"$divide": ["$valor", 1e6]}, 1]},
                      "pct_parcelas_retroativas": pct("$parcelas_retro", "$parcelas", 2),
                      "pct_valor_retroativo": pct("$valor_retro", "$valor", 2),
                      "pct_parcelas_valor_extremo": pct("$parcelas_extremo", "$parcelas", 3),
                      "pct_valor_extremo": pct("$valor_extremo", "$valor", 3)}},
    ], ["fase", "uf", "parcelas", "valor_total_mi", "pct_parcelas_retroativas", "pct_valor_retroativo",
        "pct_parcelas_valor_extremo", "pct_valor_extremo"])
    return p


def python(valor):
    return valor.to_decimal() if isinstance(valor, Decimal128) else valor


def executar(db, colecao: str, pipeline: list[dict], colunas: list[str]) -> pd.DataFrame:
    docs = [{k: python(v) for k, v in d.items()} for d in db[colecao].aggregate(pipeline, allowDiskUse=True)]
    return pd.DataFrame(docs, columns=colunas)


def resumo_explain(plano: dict) -> dict:
    """Do explain('executionStats'): estágios de acesso (IXSCAN/COLLSCAN e índices), documentos e chaves lidos e o
    tempo de execução no servidor."""
    texto = json.dumps(plano, default=str)
    estagios, indices = set(), set()

    def andar(no):
        if isinstance(no, dict):
            for k, v in no.items():
                if k == "stage" and isinstance(v, str):
                    estagios.add(v)
                if k == "indexName":
                    indices.add(v)
                if k == "indexesUsed" and isinstance(v, list):  # índices usados dentro de um $lookup
                    indices.update(v)
                andar(v)
        elif isinstance(no, list):
            for x in no:
                andar(x)

    andar(plano)

    def maior(chave: str) -> int:
        valores = []

        def busca(no):
            if isinstance(no, dict):
                for k, v in no.items():
                    if k == chave and isinstance(v, (int, float)):
                        valores.append(v)
                    busca(v)
            elif isinstance(no, list):
                for x in no:
                    busca(x)
        busca(plano)
        return int(max(valores)) if valores else 0

    return {"estagios": sorted(estagios), "indices": sorted(indices), "docs": maior("totalDocsExamined"),
            "chaves": maior("totalKeysExamined"), "ms": maior("executionTimeMillis"),
            "ms_estimado": maior("executionTimeMillisEstimate"), "bytes": len(texto)}


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="Pipelines de agregação no MongoDB")
    parser.add_argument("--explicar", action="store_true", help=f"explain de {', '.join(PARA_EXPLICAR)}")
    parser.add_argument("--consultas", help="códigos separados por vírgula (padrão: todas)")
    args = parser.parse_args()
    todas = pipelines()
    cliente, db = conectar("MONGODB_URI_PAINEL")

    if args.explicar:
        secoes = []
        for cod in PARA_EXPLICAR:
            titulo, colecao, pipeline, _ = todas[cod]
            plano = db.command("explain", {"aggregate": colecao, "pipeline": pipeline, "cursor": {}},
                               verbosity="executionStats")
            r = resumo_explain(plano)
            print(cod, r, flush=True)
            secoes += [f"## {cod}. {titulo}", "",
                       f"Coleção `{colecao}`. Estágios: {', '.join(r['estagios'])}. Índices usados: "
                       f"{', '.join(r['indices']) or 'nenhum'}. Documentos lidos: {r['docs']:,}; chaves de índice "
                       f"lidas: {r['chaves']:,}; tempo no servidor: {r['ms'] or r['ms_estimado']} ms.".replace(",", "."),
                       "", "<details><summary>explain completo</summary>", "", "```json",
                       json.dumps(plano, default=str, indent=1, ensure_ascii=False)[:20000], "```", "", "</details>", ""]
        EXPLAIN.write_text("\n".join([
            "# explain() no MongoDB Atlas", "",
            f"Gerado em {agora()} por `mongodb/pipelines.py --explicar` (verbosidade executionStats), com os índices de "
            "`mongodb/carga.py` e a fato do recorte (550.294 documentos). IXSCAN é leitura pelo índice; COLLSCAN é "
            "leitura da coleção inteira.", ""] + secoes) + "\n", encoding="utf-8")
        print(f"Planos em {EXPLAIN.relative_to(RAIZ)}")
        cliente.close()
        return

    RESULTADOS.mkdir(parents=True, exist_ok=True)
    latencia = []
    for _ in range(5):
        inicio = time.perf_counter()
        db.command("ping")
        latencia.append((time.perf_counter() - inicio) * 1000)
    escolhidas = args.consultas.split(",") if args.consultas else list(todas)
    tempos, secoes = [], []
    for cod in escolhidas:
        titulo, colecao, pipeline, colunas = todas[cod]
        inicio = time.perf_counter()
        resultado = executar(db, colecao, pipeline, colunas)
        segundos = round(time.perf_counter() - inicio, 3)
        resultado.to_csv(RESULTADOS / f"{cod}.csv", index=False)
        tempos.append((cod, titulo, colecao, len(resultado), segundos))
        print(f"{cod} | {titulo}: {len(resultado)} linhas em {segundos} s", flush=True)
        secoes += [f"## {cod}. {titulo}", "", f"Coleção `{colecao}`, {len(pipeline)} estágios; {len(resultado)} "
                   f"linhas, {segundos} s.", "", resultado.to_markdown(index=False), ""]
    cliente.close()
    if args.consultas:
        return
    cabecalho = ["# Consultas no MongoDB Atlas (pipelines de agregação)", "",
                 f"Executadas em {agora()} com o usuário só leitura `painel`, no cluster M0 de São Paulo. A ida e volta de "
                 f"um `ping` levou {sorted(latencia)[2]:.0f} ms (mediana de 5). Os pipelines estão em "
                 "`mongodb/pipelines.py` e os resultados em `mongodb/resultados/`. C07, C09 e C10 leem a fato do recorte "
                 "(1 família em 3.000). Tempos de uma execução só, medidos no cliente (rede incluída).", "",
                 "| consulta | título | coleção | linhas | segundos |", "|---|---|---|---:|---:|"]
    cabecalho += [f"| {c} | {t} | `{col}` | {n} | {s} |" for c, t, col, n, s in tempos] + [""]
    RELATORIO.write_text("\n".join(cabecalho + secoes) + "\n", encoding="utf-8")
    print(f"Relatório em {RELATORIO.relative_to(RAIZ)}")


if __name__ == "__main__":
    main()
