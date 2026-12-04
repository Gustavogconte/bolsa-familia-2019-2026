"""Textos do notebook 06. A interpretação de cada experimento é o mesmo parágrafo do relatório (desempenho.py),
calculado de benchmarks/resultados.csv na hora de montar o notebook, sem as referências às figuras do relatório."""

import importlib.util
import re
from pathlib import Path

INTRO = """
# Desempenho e visualizações

Aluno: Gustavo Conte (RA 2576635), Introdução a Big Data e Data Analytics, UTFPR Santa Helena.

Nesse notebook estão os 12 experimentos de desempenho da Parte 2 e as visualizações analíticas novas. Os experimentos
rodaram com os scripts de `benchmarks/` e gravaram uma linha por execução em `benchmarks/resultados.csv`, e aqui eu leio
esse arquivo, resumo cada experimento e mostro as figuras (geradas por `src/figuras_parte2.py`, que também salva em
`reports/figuras/`).

Protocolo: 5 execuções por configuração, a primeira fria (analisada à parte), mediana e desvio-padrão das outras
quatro, limite de 30 minutos por execução e falhas registradas como resultado. Para a rodada caber numa noite, no E1
os tamanhos de 50% e 100% rodaram 3 vezes, no E9 do MongoDB, em que cada carga levou minutos no plano grátis, foram 2
ou 3 execuções, e a gravação de cada formato no E3 e a cópia sem partição do E6 foram medidas uma vez. Todas as
medidas são do mesmo PC (Ryzen 5 5600, 6 núcleos e 12 threads e 16 GB), com o Docker em 12 CPUs e 12,7 GiB, e 10,7 GiB
no E1 e no E2.
"""

RESUMO = """
## Resumo por configuração

Mediana e desvio-padrão das execuções quentes, o tempo da execução fria, o tempo no servidor (EXPLAIN ANALYZE no
PostgreSQL, explain no MongoDB e a duração dos jobs no Spark) e a memória máxima.
"""

TITULOS = {
    "E1": "E1. Tempo × tamanho dos dados", "E2": "E2. Escalabilidade com o número de executores",
    "E3": "E3. Formatos de arquivo", "E4": "E4. Schema explícito × inferência",
    "E5": "E5. Broadcast × sort-merge join", "E6": "E6. Particionamento", "E7": "E7. Silver × gold",
    "E8": "E8. Cache", "E9": "E9. Carga na nuvem", "E10": "E10. Spark SQL × Supabase × MongoDB",
    "E11": "E11. Índices", "E12": "E12. Agregado pronto × cálculo na hora",
}
FIGURAS = {"E1": "fig16", "E2": "fig17", "E3": "fig18", "E9": "fig21", "E10": "fig19", "E12": "fig20"}


class Coletor:
    """Faz o papel do documento do relatório: guarda os parágrafos e ignora figuras e tabelas."""

    def __init__(self):
        self.paragrafos: list[str] = []
        self.n_fig = 0

    def p(self, t: str):
        self.paragrafos.append(" ".join(t.split()))

    def figura(self, *a, **k):
        self.n_fig += 1

    def h1(self, *a, **k):
        pass

    h2 = tabela = legenda = fonte = h1


def paragrafos_por_experimento() -> dict[str, str]:
    caminho = Path(__file__).resolve().parents[1] / "relatorio" / "desempenho.py"
    spec = importlib.util.spec_from_file_location("desempenho", caminho)
    d = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(d)
    doc = Coletor()
    r, q = d.dados()
    d.escrever_spark(doc, r, q)
    d.escrever_servico(doc, r, q)
    saida: dict[str, str] = {}
    for texto in doc.paragrafos:
        m = re.search(r"\bE(\d{1,2})\b", texto)
        if not m:
            continue
        texto = re.sub(r" \(Figura \d+[^)]*\)", "", texto)
        texto = re.sub(r"\(Figura \d+\), ", "", texto)
        texto = re.sub(r", Figura \d+\)", ")", texto)
        chave = f"E{m.group(1)}"
        saida[chave] = (saida.get(chave, "") + "\n\n" + texto).strip()
    return saida


_TEXTOS = paragrafos_por_experimento()
SECOES = [(e, FIGURAS.get(e), f"## {TITULOS[e]}\n\n{_TEXTOS.get(e, '(sem resultados)')}")
          for e in ["E1", "E2", "E3", "E4", "E5", "E6", "E7", "E8", "E9", "E10", "E11", "E12"]]

VISUALIZACOES = """
## Visualizações analíticas

As seis figuras das análises novas da Parte 2, todas a partir da gold (base inteira) ou do Supabase.
"""

INTERATIVA = """
## Uma visualização interativa

Passe o mouse sobre as UFs: famílias atendidas para cada 100 pessoas abaixo da linha de pobreza (PNAD 2024). O painel
publicado (https://bolsa-familia-2019-2026.streamlit.app) tem as outras versões interativas, com filtros.
"""

FECHO = """
## O que fica

Os experimentos dizem onde cada tecnologia vale a pena neste projeto. Numa máquina só, o DuckDB é o mais rápido
enquanto o dado cabe na memória, mas na base inteira só o Spark no YARN terminou o agregado, e o pandas, o DuckDB e o
Spark local ficaram sem memória pelo caminho. Dentro do Spark, as maiores economias vêm de não refazer trabalho, com
os agregados prontos, o broadcast das dimensões e o Parquet com zstd, que pula pelas estatísticas o que o filtro não
pede (a ponto de a partição por mês não mudar o tempo de um filtro de mês). Na camada de serviço, os bancos grátis
respondem ao painel em dezenas de milissegundos nos agregados, com índices onde a consulta filtra a fato e um agregado pronto (visão materializada ou
coleção com `$merge`) para a consulta mais pesada.
"""
