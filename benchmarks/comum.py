"""Peças comuns dos experimentos E1–E12: registro em benchmarks/resultados.csv, medida de memória e CPU e métricas do
Spark pela API do Spark UI.

Protocolo (docs/plano_parte2.md): 5 execuções por configuração, a primeira é a fria (marcada em `fria`), limite de 30
minutos, falhas registradas como resultado e uma linha por execução.
"""

from __future__ import annotations

import csv
import json
import os
import platform
import threading
import time
import urllib.request
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import psutil

RAIZ = Path(__file__).resolve().parents[1]
# BENCHMARKS_CSV desvia o registro para outro arquivo (testes rápidos dos scripts, sem misturar com as medidas)
RESULTADOS = Path(os.environ.get("BENCHMARKS_CSV") or RAIZ / "benchmarks" / "resultados.csv")
TMP = RAIZ / "benchmarks" / "_tmp"
LIMITE_S = 30 * 60
CAMPOS = ["experimento", "tecnologia", "variacao", "tamanho", "execucao", "fria", "status", "segundos",
          "segundos_servidor", "linhas", "memoria_max_mb", "cpu_pct", "bytes_disco", "tarefas", "entrada_mb",
          "shuffle_leitura_mb", "shuffle_escrita_mb", "erro", "inicio", "maquina", "observacao"]
MAQUINA = os.environ.get("MAQUINA_BENCHMARK", "PC Ryzen 5 5600 (6 núcleos, 12 threads), 16 GB, Docker com 12 CPUs e 12,7 GiB")


def agora() -> str:
    return datetime.now(ZoneInfo("America/Sao_Paulo")).replace(microsecond=0).isoformat()


def registrar(**campos) -> dict:
    """Acrescenta uma execução em benchmarks/resultados.csv, com as colunas sempre na mesma ordem."""
    linha = {c: campos.get(c, "") for c in CAMPOS}
    linha["maquina"] = linha["maquina"] or MAQUINA
    linha["inicio"] = linha["inicio"] or agora()
    extras = set(campos) - set(CAMPOS)
    if extras:
        raise ValueError(f"campos desconhecidos: {sorted(extras)}")
    RESULTADOS.parent.mkdir(parents=True, exist_ok=True)
    novo = not RESULTADOS.exists()
    with open(RESULTADOS, "a", encoding="utf-8", newline="") as f:
        escritor = csv.DictWriter(f, fieldnames=CAMPOS)
        if novo:
            escritor.writeheader()
        escritor.writerow(linha)
    return linha


class Monitor:
    """Amostra, a cada 0,2 s, a memória residente deste processo e dos filhos e o uso de CPU da máquina (contêiner).

    Serve para pandas e DuckDB, que rodam no próprio processo. No Spark no YARN a memória que importa é a dos
    executores, que vem de `metricas_spark`."""

    def __init__(self, intervalo: float = 0.2):
        self.intervalo = intervalo
        self.pico = 0
        self.cpu: list[float] = []
        self._parar = threading.Event()
        self._proc = psutil.Process()

    def _rss(self) -> int:
        total = self._proc.memory_info().rss
        for filho in self._proc.children(recursive=True):
            try:
                total += filho.memory_info().rss
            except psutil.Error:
                pass
        return total

    def _laco(self) -> None:
        psutil.cpu_percent(None)
        while not self._parar.wait(self.intervalo):
            self.pico = max(self.pico, self._rss())
            self.cpu.append(psutil.cpu_percent(None))

    def __enter__(self) -> "Monitor":
        self.pico = self._rss()
        self._thread = threading.Thread(target=self._laco, daemon=True)
        self._thread.start()
        return self

    def __exit__(self, *exc) -> None:
        self._parar.set()
        self._thread.join()

    @property
    def memoria_max_mb(self) -> float:
        return round(self.pico / 2**20, 1)

    @property
    def cpu_pct(self) -> float | str:
        return round(sum(self.cpu) / len(self.cpu), 1) if self.cpu else ""


def _api(spark, caminho: str):
    url = spark.sparkContext.uiWebUrl
    if not url:
        return None
    with urllib.request.urlopen(f"{url}/api/v1/applications/{spark.sparkContext.applicationId}/{caminho}",
                                timeout=30) as r:
        return json.load(r)


def metricas_spark(spark, grupo: str) -> dict:
    """Tarefas, entrada e shuffle dos jobs de um grupo (setJobGroup) e o pico de memória dos executores na aplicação."""
    try:
        jobs = [j for j in _api(spark, "jobs") if j.get("jobGroup") == grupo]
        # tempo no cluster: do primeiro job submetido ao último concluído (jobs do mesmo grupo podem rodar em
        # paralelo, então a soma das durações passaria do tempo real); fica de fora o planejamento e a coleta no driver
        inicios, fins = [], []
        for j in jobs:
            if j.get("submissionTime") and j.get("completionTime"):
                inicios.append(datetime.strptime(j["submissionTime"].replace("GMT", ""), "%Y-%m-%dT%H:%M:%S.%f"))
                fins.append(datetime.strptime(j["completionTime"].replace("GMT", ""), "%Y-%m-%dT%H:%M:%S.%f"))
        duracao = (max(fins) - min(inicios)).total_seconds() if inicios else 0.0
        estagios = {s for j in jobs for s in j.get("stageIds", [])}
        tarefas = entrada = leitura = escrita = 0
        for est in _api(spark, "stages?status=complete") + _api(spark, "stages?status=failed"):
            if est["stageId"] in estagios:
                tarefas += est.get("numCompleteTasks", 0) + est.get("numFailedTasks", 0)
                entrada += est.get("inputBytes", 0)
                leitura += est.get("shuffleReadBytes", 0)
                escrita += est.get("shuffleWriteBytes", 0)
        pico = pico_driver = 0
        for ex in _api(spark, "allexecutors"):
            m = ex.get("peakMemoryMetrics") or {}
            uso = m.get("JVMHeapMemory", 0) + m.get("JVMOffHeapMemory", 0)
            if ex.get("id") == "driver":
                pico_driver = uso
            else:
                pico = max(pico, uso)
        pico = pico or pico_driver  # em modo local o driver é quem executa as tarefas
        return {"segundos_servidor": round(duracao, 3), "tarefas": tarefas, "entrada_mb": round(entrada / 2**20, 1),
                "shuffle_leitura_mb": round(leitura / 2**20, 1), "shuffle_escrita_mb": round(escrita / 2**20, 1),
                "memoria_max_mb": round(pico / 2**20, 1) if pico else ""}
    except Exception as erro:  # a métrica não pode derrubar a medida
        return {"observacao": f"sem métricas do Spark UI: {erro}"[:200]}


@contextmanager
def grupo_spark(spark, grupo: str, limite_s: int = LIMITE_S):
    """Põe os jobs do bloco num grupo (para as métricas) e cancela o grupo se passar do limite de tempo."""
    sc = spark.sparkContext
    sc.setJobGroup(grupo, grupo, interruptOnCancel=True)
    timer = threading.Timer(limite_s, lambda: sc.cancelJobGroup(grupo))
    timer.start()
    try:
        yield
    finally:
        timer.cancel()
        sc.setLocalProperty("spark.jobGroup.id", None)


def medir(funcao, *, experimento: str, tecnologia: str, variacao: str, tamanho="", execucoes: int = 5,
          spark=None, limite_s: int = LIMITE_S, **extra) -> list[dict]:
    """Roda `funcao` `execucoes` vezes e registra cada uma. `funcao` devolve o número de linhas do resultado (ou um
    dict com campos de CAMPOS, como `linhas`, `segundos_servidor` e `bytes_disco`)."""
    linhas_registradas = []
    for i in range(1, execucoes + 1):
        grupo = f"{experimento}|{tecnologia}|{variacao}|{tamanho}|{i}|{time.time_ns()}"
        campos = {"experimento": experimento, "tecnologia": tecnologia, "variacao": variacao, "tamanho": tamanho,
                  "execucao": i, "fria": i == 1, "inicio": agora(), **extra}
        with Monitor() as mon:
            inicio = time.perf_counter()
            try:
                if spark is not None:
                    with grupo_spark(spark, grupo, limite_s):
                        saida = funcao()
                else:
                    saida = funcao()
                campos["status"] = "ok"
            except Exception as erro:
                saida = None
                campos["status"] = "limite" if time.perf_counter() - inicio >= limite_s else "falha"
                campos["erro"] = f"{type(erro).__name__}: {erro}".replace("\n", " ")[:300]
            segundos = time.perf_counter() - inicio
        campos.update(segundos=round(segundos, 3), memoria_max_mb=mon.memoria_max_mb, cpu_pct=mon.cpu_pct)
        if isinstance(saida, dict):
            campos.update(saida)
        elif saida is not None:
            campos["linhas"] = saida
        if spark is not None:
            metricas = metricas_spark(spark, grupo)
            if campos.get("segundos_servidor") not in ("", None):  # a função já mediu o servidor
                metricas.pop("segundos_servidor", None)
            campos.update(metricas)
        linhas_registradas.append(registrar(**campos))
        print(f"{experimento} {tecnologia} {variacao} {tamanho} #{i}: {campos['status']} em {segundos:.2f} s",
              flush=True)
        if campos["status"] == "limite":  # repetir só gastaria mais 30 min por execução com o mesmo resultado
            print(f"  passou do limite de {limite_s / 60:.0f} min; as outras execuções desta configuração ficam de fora",
                  flush=True)
            break
    return linhas_registradas


def maquina_resumo() -> str:
    return f"{platform.node()} {os.cpu_count()} CPUs {psutil.virtual_memory().total / 2**30:.1f} GiB"
