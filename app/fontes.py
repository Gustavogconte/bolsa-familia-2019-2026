"""Consultas do painel nas duas fontes da camada de serviço: Supabase (SQL) e MongoDB Atlas (pipelines).

Cada função recebe os filtros do painel e devolve um DataFrame. Os filtros vão para a consulta (WHERE no Supabase,
$match no MongoDB), e não para o pandas: só volta o que a tela mostra. As duas fontes devolvem as mesmas colunas.
"""

from __future__ import annotations

import time
from dataclasses import dataclass
from decimal import Decimal

import pandas as pd

FASES = ["Bolsa Família", "Auxílio Brasil", "Novo Bolsa Família"]
REGIOES = {"Norte": ["AC", "AM", "AP", "PA", "RO", "RR", "TO"],
           "Nordeste": ["AL", "BA", "CE", "MA", "PB", "PE", "PI", "RN", "SE"],
           "Sudeste": ["ES", "MG", "RJ", "SP"], "Sul": ["PR", "RS", "SC"],
           "Centro-Oeste": ["DF", "GO", "MS", "MT"]}
UFS = sorted(uf for ufs in REGIOES.values() for uf in ufs)


@dataclass
class Resultado:
    dados: pd.DataFrame
    segundos: float
    fonte: str
    descricao: str


def _numeros(df: pd.DataFrame) -> pd.DataFrame:
    """Decimal (PostgreSQL numeric) e Decimal128 (MongoDB) viram float, para o pandas e o Plotly."""
    for c in df.columns:
        if df[c].dtype == object and df[c].map(lambda v: isinstance(v, Decimal) or hasattr(v, "to_decimal")).any():
            df[c] = df[c].map(lambda v: float(v.to_decimal()) if hasattr(v, "to_decimal")
                              else (float(v) if isinstance(v, Decimal) else v))
    return df


# ---------------------------------------------------------------------------------------------------------------
# Supabase
# ---------------------------------------------------------------------------------------------------------------

class Supabase:
    nome = "Supabase"

    def __init__(self, url: str):
        import psycopg
        self._psycopg = psycopg
        self.url = url
        self.conn = psycopg.connect(url, autocommit=True, application_name="painel-bolsa-familia")

    def _sql(self, sql: str, params: dict | None = None) -> pd.DataFrame:
        for tentativa in range(2):
            try:
                with self.conn.cursor() as cur:
                    cur.execute(sql, params or {})
                    return _numeros(pd.DataFrame(cur.fetchall(), columns=[c.name for c in cur.description]))
            except self._psycopg.OperationalError:
                if tentativa:
                    raise
                self.conn = self._psycopg.connect(self.url, autocommit=True, application_name="painel-bolsa-familia")

    def serie(self, ini: int, fim: int, fases: list[str], ufs: list[str]) -> pd.DataFrame:
        if ufs:
            return self._sql("""
                SELECT t.periodo, t.data, t.fase_vigente,
                       SUM(u.familias) AS familias, SUM(u.familias_mes_corrente) AS familias_mes_corrente,
                       SUM(u.valor_total) AS valor_total, SUM(u.valor_real_total) AS valor_real_total,
                       SUM(u.valor_mes_corrente) AS valor_mes_corrente,
                       SUM(u.valor_real_mes_corrente) AS valor_real_mes_corrente, SUM(u.populacao) AS populacao
                FROM dw.agg_uf_mes u JOIN dw.dim_tempo t ON t.sk_tempo = u.sk_tempo
                WHERE u.ano * 100 + u.mes BETWEEN %(ini)s AND %(fim)s AND u.uf = ANY(%(ufs)s)
                  AND t.fase_vigente = ANY(%(fases)s)
                GROUP BY t.periodo, t.data, t.fase_vigente ORDER BY t.periodo""",
                             {"ini": ini, "fim": fim, "ufs": ufs, "fases": fases})
        return self._sql("""
            SELECT t.periodo, t.data, t.fase_vigente, b.familias, b.familias_mes_corrente, b.valor_total,
                   b.valor_real_total, b.valor_mes_corrente, b.valor_real_mes_corrente, b.populacao
            FROM dw.agg_brasil_mes b JOIN dw.dim_tempo t ON t.sk_tempo = b.sk_tempo
            WHERE b.ano * 100 + b.mes BETWEEN %(ini)s AND %(fim)s AND t.fase_vigente = ANY(%(fases)s)
            ORDER BY t.periodo""", {"ini": ini, "fim": fim, "fases": fases})

    def ufs_ano(self, ano: int) -> pd.DataFrame:
        return self._sql("""
            SELECT uf, nome_uf, regiao, familias_media_mensal, populacao, familias_100mil_hab,
                   valor_real_por_familia, pct_pobreza_linha_nacional
            FROM dw.agg_uf_ano WHERE ano = %(ano)s ORDER BY familias_100mil_hab DESC""", {"ano": ano})

    def municipios_ano(self, ano: int, ufs: list[str]) -> pd.DataFrame:
        return self._sql("""
            SELECT m.cod_ibge, m.municipio, m.uf, m.regiao, m.porte, a.familias_media_mensal, a.populacao,
                   a.familias_100mil_hab, a.valor_real_por_familia
            FROM dw.agg_municipio_ano a JOIN dw.dim_municipio m ON m.sk_municipio = a.sk_municipio
            WHERE a.ano = %(ano)s AND (cardinality(%(ufs)s::text[]) = 0 OR m.uf = ANY(%(ufs)s))""",
                         {"ano": ano, "ufs": ufs})

    def dinamica(self, ini: int, fim: int, ufs: list[str]) -> pd.DataFrame:
        return self._sql("""
            SELECT t.periodo, t.data, SUM(d.familias) AS familias, SUM(d.novas) AS novas,
                   SUM(d.retornos) AS retornos, SUM(d.saidas) AS saidas
            FROM dw.agg_dinamica_mes d JOIN dw.dim_tempo t ON t.sk_tempo = d.sk_tempo
            WHERE t.ano * 100 + t.mes BETWEEN %(ini)s AND %(fim)s AND t.periodo >= '201902'
              AND (cardinality(%(ufs)s::text[]) = 0 OR d.uf = ANY(%(ufs)s))
            GROUP BY t.periodo, t.data ORDER BY t.periodo""", {"ini": max(ini, 201902), "fim": fim, "ufs": ufs})

    def saidas_perfil(self, periodo: str, ufs: list[str]) -> pd.DataFrame:
        return self._sql("""
            SELECT s.tempo_no_programa, s.valor_ultimo_mes, SUM(s.familias) AS familias
            FROM dw.agg_saidas_perfil s JOIN dw.dim_tempo t ON t.sk_tempo = s.sk_tempo
            WHERE t.periodo = %(periodo)s AND (cardinality(%(ufs)s::text[]) = 0 OR s.uf = ANY(%(ufs)s))
            GROUP BY s.tempo_no_programa, s.valor_ultimo_mes""", {"periodo": periodo, "ufs": ufs})

    def auxilio_brasil(self) -> pd.DataFrame:
        return self._sql("""
            SELECT t.periodo, t.data, t.piso_auxilio_brasil AS piso, b.familias_mes_corrente AS familias,
                   b.valor_total, b.valor_mes_corrente / b.familias_mes_corrente AS valor_por_familia
            FROM dw.agg_brasil_mes b JOIN dw.dim_tempo t ON t.sk_tempo = b.sk_tempo
            WHERE b.fase_vigente = 'Auxílio Brasil' ORDER BY t.periodo""")


# ---------------------------------------------------------------------------------------------------------------
# MongoDB Atlas
# ---------------------------------------------------------------------------------------------------------------

class MongoDB:
    nome = "MongoDB Atlas"

    def __init__(self, uri: str, banco: str):
        from pymongo import MongoClient
        self.cliente = MongoClient(uri, appname="painel-bolsa-familia", serverSelectionTimeoutMS=15000)
        self.db = self.cliente[banco]

    def _agg(self, colecao: str, pipeline: list[dict]) -> pd.DataFrame:
        return _numeros(pd.DataFrame(list(self.db[colecao].aggregate(pipeline))))

    @staticmethod
    def _periodo(ini: int, fim: int) -> dict:
        p = {"$add": [{"$multiply": ["$ano", 100]}, "$mes"]}
        return {"$expr": {"$and": [{"$gte": [p, ini]}, {"$lte": [p, fim]}]}}

    def _tempo(self) -> list[dict]:
        return [{"$lookup": {"from": "dim_tempo", "localField": "sk_tempo", "foreignField": "_id", "as": "t"}},
                {"$unwind": "$t"}]

    def serie(self, ini: int, fim: int, fases: list[str], ufs: list[str]) -> pd.DataFrame:
        campos = ["familias", "familias_mes_corrente", "valor_total", "valor_real_total", "valor_mes_corrente",
                  "valor_real_mes_corrente", "populacao"]
        if ufs:
            pipeline = [{"$match": {"uf": {"$in": ufs}, "fase_vigente": {"$in": fases}, **self._periodo(ini, fim)}},
                        {"$group": {"_id": "$sk_tempo", **{c: {"$sum": f"${c}"} for c in campos}}},
                        {"$set": {"sk_tempo": "$_id"}}]
            colecao = "agg_uf_mes"
        else:
            pipeline = [{"$match": {"fase_vigente": {"$in": fases}, **self._periodo(ini, fim)}}]
            colecao = "agg_brasil_mes"
        pipeline += self._tempo() + [
            {"$project": {"_id": 0, "periodo": "$t.periodo", "data": "$t.data", "fase_vigente": "$t.fase_vigente",
                          **{c: 1 for c in campos}}},
            {"$sort": {"periodo": 1}}]
        return self._agg(colecao, pipeline)

    def ufs_ano(self, ano: int) -> pd.DataFrame:
        return self._agg("agg_uf_ano", [
            {"$match": {"ano": ano}}, {"$sort": {"familias_100mil_hab": -1}},
            {"$project": {"_id": 0, "uf": 1, "nome_uf": 1, "regiao": 1, "familias_media_mensal": 1, "populacao": 1,
                          "familias_100mil_hab": 1, "valor_real_por_familia": 1, "pct_pobreza_linha_nacional": 1}}])

    def municipios_ano(self, ano: int, ufs: list[str]) -> pd.DataFrame:
        filtro = {"ano": ano, **({"uf": {"$in": ufs}} if ufs else {})}
        return self._agg("agg_municipio_ano", [
            {"$match": filtro},
            {"$lookup": {"from": "dim_municipio", "localField": "sk_municipio", "foreignField": "_id", "as": "m"}},
            {"$unwind": "$m"},
            {"$project": {"_id": 0, "cod_ibge": "$m.cod_ibge", "municipio": "$m.municipio", "uf": "$m.uf",
                          "regiao": "$m.regiao", "porte": "$m.porte", "familias_media_mensal": 1, "populacao": 1,
                          "familias_100mil_hab": 1, "valor_real_por_familia": 1}}])

    def dinamica(self, ini: int, fim: int, ufs: list[str]) -> pd.DataFrame:
        filtro = {**({"uf": {"$in": ufs}} if ufs else {})}
        return self._agg("agg_dinamica_mes", [
            {"$match": filtro},
            {"$group": {"_id": "$sk_tempo", "familias": {"$sum": "$familias"}, "novas": {"$sum": "$novas"},
                        "retornos": {"$sum": "$retornos"}, "saidas": {"$sum": "$saidas"}}},
            {"$set": {"sk_tempo": "$_id"}}, *self._tempo(),
            {"$match": {"t.periodo": {"$gte": str(max(ini, 201902)), "$lte": str(fim)}}},
            {"$project": {"_id": 0, "periodo": "$t.periodo", "data": "$t.data", "familias": 1, "novas": 1,
                          "retornos": 1, "saidas": 1}},
            {"$sort": {"periodo": 1}}])

    def saidas_perfil(self, periodo: str, ufs: list[str]) -> pd.DataFrame:
        sk = self.db.dim_tempo.find_one({"periodo": periodo}, {"_id": 1})["_id"]
        return self._agg("agg_saidas_perfil", [
            {"$match": {"sk_tempo": sk, **({"uf": {"$in": ufs}} if ufs else {})}},
            {"$group": {"_id": {"tempo_no_programa": "$tempo_no_programa", "valor_ultimo_mes": "$valor_ultimo_mes"},
                        "familias": {"$sum": "$familias"}}},
            {"$project": {"_id": 0, "tempo_no_programa": "$_id.tempo_no_programa",
                          "valor_ultimo_mes": "$_id.valor_ultimo_mes", "familias": 1}}])

    def auxilio_brasil(self) -> pd.DataFrame:
        return self._agg("agg_brasil_mes", [
            {"$match": {"fase_vigente": "Auxílio Brasil"}}, *self._tempo(),
            {"$project": {"_id": 0, "periodo": "$t.periodo", "data": "$t.data", "piso": "$t.piso_auxilio_brasil",
                          "familias": "$familias_mes_corrente", "valor_total": 1,
                          "valor_por_familia": {"$divide": ["$valor_mes_corrente", "$familias_mes_corrente"]}}},
            {"$sort": {"periodo": 1}}])


def medir(fonte, metodo: str, descricao: str, *args) -> Resultado:
    inicio = time.perf_counter()
    dados = getattr(fonte, metodo)(*args)
    return Resultado(dados, time.perf_counter() - inicio, fonte.nome, descricao)
