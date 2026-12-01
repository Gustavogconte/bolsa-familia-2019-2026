"""Seção de desempenho do relatório final. Os números vêm de benchmarks/resultados.csv na hora de gerar."""

import os
from pathlib import Path

import pandas as pd

RES = Path(os.environ.get("BENCHMARKS_CSV") or Path(__file__).resolve().parents[3] / "benchmarks" / "resultados.csv")
FONTE_BENCH = "Fonte: Elaborado pelo autor (2026), a partir de benchmarks/resultados.csv."


def br(x: float, casas: int = 1) -> str:
    if x != x:  # NaN: experimento ainda sem resultado
        return "-"
    return f"{x:,.{casas}f}".replace(",", "_").replace(".", ",").replace("_", ".")


def dados():
    r = pd.read_csv(RES)
    q = r[(r.status == "ok") & (r.fria.astype(str).str.lower() == "false")]
    return r, q


def med(q, exp, tec=None, var=None, col="segundos", comeca=None, contem=None):
    s = q[q.experimento == exp]
    if exp == "E9":  # o E9 também mediu o agg_municipio_mes no Supabase; o texto fala da carga da fato
        s = s[s.tamanho.str.startswith("fato_pagamento")]
    if tec:
        s = s[s.tecnologia == tec]
    if var:
        s = s[s.variacao == var]
    if comeca:
        s = s[s.variacao.str.startswith(comeca)]
    if contem:
        s = s[s.variacao.str.contains(contem, regex=False)]
    return float(s[col].median()) if len(s) else float("nan")


def ms(x: float) -> str:
    return f"{br(x * 1000, 0)} ms"


def tabela_comparacao(doc):
    _, q = dados()
    copy_sem = med(q, "E9", "Supabase", "COPY sem chaves estrangeiras nem índices", comeca=None)
    copy_com = med(q, "E9", "Supabase", "COPY", contem=None)
    mongo = med(q, "E9", "MongoDB", "insert_many, lotes de 10.000")
    leve_sb = med(q, "E10", "Supabase", "C01, cliente")
    leve_mg = med(q, "E10", "MongoDB", "C01, cliente")
    leve_sp = med(q, "E10", "Spark SQL", "C01, cliente")
    fato = {t: [med(q, "E10", t, f"{c}, cliente") for c in ["C07", "C09", "C10"]] for t in ["Spark SQL", "Supabase", "MongoDB"]}
    faixa = {t: f"{br(min(v), 2)} a {br(max(v), 2)} s" for t, v in fato.items()}
    carga_sb = (f"{br(copy_sem, 1)} s com COPY antes das chaves e índices e {br(copy_com, 0)} s depois deles"
                if copy_sem == copy_sem else f"{br(copy_com, 0)} s com COPY, com chaves e índices")
    doc.tabela("Spark SQL, Supabase e MongoDB Atlas no projeto",
               ["", "Spark SQL (gold no HDFS)", "Supabase (PostgreSQL 17)", "MongoDB Atlas (M0)"],
               [["Papel", "processar a base inteira e guardar o data warehouse", "servir o painel com SQL",
                 "servir o painel com documentos"],
                ["Modelo", "Parquet particionado, catálogo Hive", "esquema estrela com chaves estrangeiras",
                 "documentos com UF e região dentro da fato, e $jsonSchema"],
                ["Volume", "17,6 GB só na fato", "209 MB de 500 MB", "167 MB de dados e 32 MB de índices de 512 MB"],
                ["Carga do recorte da fato (550 mil parcelas)", "não se aplica", carga_sb,
                 f"{br(mongo, 0)} s com insert_many (o M0 limita a vazão)"],
                ["Consulta em agregado (C01)", f"{br(leve_sp, 2)} s, quase tudo agendamento", ms(leve_sb), ms(leve_mg)],
                ["Consultas na fato do recorte (C07, C09, C10)", faixa["Spark SQL"], faixa["Supabase"], faixa["MongoDB"]],
                ["Índices", "não tem, usa as partições e as estatísticas do Parquet", "B-tree, conferidos com EXPLAIN ANALYZE",
                 "B-tree, conferidos com explain()"],
                ["Agregado pronto", "tabela da gold", "visão materializada (REFRESH)", "coleção atualizada com $merge"]],
               [2000, 2300, 2300, 2300],
               fonte="Fonte: Elaborado pelo autor (2026). Tempos: mediana das execuções quentes dos experimentos E9 e E10.")


def escrever(doc):
    r, q = dados()
    doc.h1("Desempenho")
    doc.p("""Os 12 experimentos seguem o mesmo protocolo: 5 execuções por configuração, a primeira fria e analisada à
    parte, mediana e desvio-padrão das outras quatro, limite de 30 minutos por execução, falhas registradas como
    resultado e uma linha por execução em benchmarks/resultados.csv, com o tempo, o tempo no servidor ou no cluster, a
    memória máxima, a CPU, o tamanho em disco e, no Spark, as tarefas, a entrada e o shuffle lidos da API do Spark UI.
    Tudo rodou no mesmo PC, um experimento de cada vez: quando rodei a carga do MongoDB junto com o Spark, a máquina
    virtual do Docker entrou no swap e o Spark ficou 40% mais lento, então refiz essas medidas. O Windows também
    travou duas vezes sem memória durante o E2, com a máquina virtual em 12,7 GiB, então refiz o E2 e o E1 inteiros
    com ela em 10,7 GiB (a coluna maquina do CSV registra isso). Para a rodada caber
    numa noite, os tamanhos de 50% e 100% do E1 rodaram 3 vezes, as cargas do MongoDB, que levam minutos cada, 2 ou 3
    vezes, e as gravações do E3 e do E6, que são preparo, uma vez só.""")
    escrever_spark(doc, r, q)
    escrever_servico(doc, r, q)


def linhas_mi(tamanho: pd.Series) -> pd.Series:
    return tamanho.str.extract(r"([\d.]+) mi de linhas")[0].astype(float)


def fig(doc, k: int = 1) -> str:
    """Número da k-ésima figura a partir da próxima (para citar antes de inserir)."""
    return f"Figura {doc.n_fig + k}"


NAN = float("nan")


def escrever_spark(doc, r, q):
    doc.h2("Spark no cluster")
    # ---- E1: tempo × tamanho
    e1 = r[r.experimento == "E1"].copy()
    e1["mi"] = linhas_mi(e1["tamanho"])
    e1q = q[q.experimento == "E1"].copy()
    e1q["mi"] = linhas_mi(e1q["tamanho"])
    t = e1q.groupby(["tecnologia", "mi"])["segundos"].median().unstack(0)
    menor, maior = e1["mi"].min(), e1["mi"].max()

    def em(tec, mi):
        return t.loc[mi, tec] if tec in t and mi in t.index else NAN

    s = situacao_e1(r)
    textos = []
    pdx = s.get("pandas", {})
    if pdx.get("falha") == pdx.get("falha"):
        textos.append(f"""O pandas, que carrega as colunas inteiras na memória antes de agrupar,
        {"passou dos 5 GB que dei a ele" if pdx["motivo"] == "ficou sem memória" else pdx["motivo"]} a partir de
        {br(pdx["falha"], 0)} milhões de linhas ({pdx["fracao_falha"]} da silver).""")
    dk = s.get("DuckDB", {})
    if dk.get("falha") == dk.get("falha"):
        textos.append(f"""O DuckDB foi o mais rápido até {br(dk["maior_ok"], 0)} milhões de linhas
        ({br(dk["t_maior_ok"], 0)} segundos, contra {br(em('PySpark no YARN', dk["maior_ok"]), 0)} do Spark no YARN) e
        {dk["motivo"]} a partir de {dk["fracao_falha"]} da silver, com o limite de 4 GB, porque a contagem de
        famílias distintas guarda cada par de mês, UF e NIS e isso não coube na memória.""")
        for fr, n_ok, n in dk.get("parcial", []):
            textos.append(f"""Com {fr} ele já fica no limite, terminou {n_ok} das {n} execuções e ficou sem memória
            nas outras {n - n_ok} logo no começo, mesmo abrindo uma conexão nova em cada uma.""")
    else:
        textos.append(f"""Na base inteira o DuckDB levou {br(em('DuckDB', maior), 0)} segundos.""")
    lc = s.get("PySpark local", {})
    if lc.get("falha") == lc.get("falha"):
        textos.append(f"""O Spark local fez {br(lc["maior_ok"], 0)} milhões de linhas em
        {br(lc["t_maior_ok"], 0)} segundos e {lc["motivo"]} na base inteira, provavelmente porque as 12 tarefas
        dividem os 4 GB de heap de uma JVM só (um terço de GB para cada), enquanto no YARN cada executor tem 1 GB para 2
        tarefas.""")
    else:
        textos.append(f"""O Spark local, com os 12 núcleos numa JVM só, levou {br(em('PySpark local', maior), 0)}
        segundos na base inteira.""")
    yn = s.get("PySpark no YARN", {})
    if yn.get("maior_ok") == maior:
        metade = t.index[t.index < maior].max()
        textos.append(f"""O Spark no YARN fez a base inteira em {br(yn["t_maior_ok"], 0)} segundos
        ({br(yn["t_maior_ok"] / 60, 0)} minutos), e o tempo dele cresce em linha reta com o tamanho
        ({br(em('PySpark no YARN', metade), 0)} segundos com metade).""")
    doc.p(f"""O E1 ({fig(doc)}) mede o mesmo agregado, parcelas, valor e famílias distintas por mês e UF, em quatro
    motores e em frações da silver de {br(menor, 1)} milhões a {br(maior / 1000, 2)} bilhão de linhas. Com um mês, o
    DuckDB responde em {br(em('DuckDB', menor), 1)} segundos, o pandas em {br(em('pandas', menor), 0)}, o Spark no YARN
    em {br(em('PySpark no YARN', menor), 0)} e o Spark local em {br(em('PySpark local', menor), 0)}: no Spark quase
    tudo é subir a aplicação e agendar as tarefas. {" ".join(textos)}""")
    doc.figura("fig16_e1_tempo_tamanho.png", "Tempo conforme o tamanho dos dados, com o mesmo agregado em quatro motores",
               FONTE_BENCH, 0.85)

    # ---- E2: executores
    e2 = q[q.experimento == "E2"].copy()
    e2["n"] = e2.variacao.str.extract(r"^(\d+)")[0].astype(float)
    t2 = e2.groupby("n")["segundos"].median()
    if len(t2) >= 2:
        n0, n1 = t2.index.min(), t2.index.max()
        sp = t2.loc[n0] / t2.loc[n1]
        doc.p(f"""No E2 ({fig(doc)}), o agregado do E1 em 25% da silver levou {br(t2.loc[n0], 0)} segundos com
        {int(n0)} executor e {br(t2.loc[n1], 0)} com {int(n1)}, um speedup de {br(sp, 1)} vezes, ou
        {br(100 * sp / (n1 / n0), 0)}% de eficiência. A perda vem do que os executores dividem: os dois workers estão no
        mesmo PC, com o mesmo disco e os mesmos 12 threads, que também atendem os DataNodes, os NodeManagers e o
        driver.""")
        doc.figura("fig17_e2_executores.png", "Escalabilidade com o número de executores", FONTE_BENCH, 0.85)

    # ---- E3: formatos
    e3 = r[r.experimento == "E3"].copy()
    grav = e3[e3.variacao.str.endswith("gravar") & (e3.status == "ok")]
    tam = grav.groupby(grav.variacao.str.replace(", gravar", ""))["bytes_disco"].median() / 2**20
    ler = q[(q.experimento == "E3") & q.variacao.str.endswith("ler e agregar")]
    chave = ler.variacao.str.replace(", ler e agregar", "")
    tl = ler.groupby(chave)["segundos"].median()
    tarefas = ler.groupby(chave)["tarefas"].median()
    if len(tam) and len(tl):
        colunares = tl[[c for c in ["Parquet snappy", "Parquet zstd", "ORC zstd"] if c in tl.index]]
        mais_rapido = colunares.idxmin()
        doc.p(f"""No E3 ({fig(doc)}), os mesmos 3 meses da silver (45,6 milhões de linhas) ocupam
        {br(tam.get('CSV', NAN) / 1024, 1)} GB em CSV, {br(tam.get('CSV gzip', NAN), 0)} MB em CSV com gzip,
        {br(tam.get('Parquet snappy', NAN), 0)} MB em Parquet com snappy, {br(tam.get('Parquet zstd', NAN), 0)} MB em
        Parquet com zstd e {br(tam.get('ORC zstd', NAN), 0)} MB em ORC com zstd. Ler e agregar leva
        {br(tl.get('CSV', NAN), 0)} segundos no CSV e {br(tl.get('Parquet zstd', NAN), 0)} no Parquet zstd: o formato
        colunar lê só as colunas da consulta, já tipadas, e o CSV obriga a ler e converter todas. O gzip encolhe o CSV
        e a leitura cai para {br(tl.get('CSV gzip', NAN), 0)} segundos, porque aqui o gargalo é o disco. Como o gzip
        não se divide, cada arquivo vira uma tarefa ({br(tarefas.get('CSV gzip', NAN), 0)}, contra
        {br(tarefas.get('CSV', NAN), 0)} no CSV puro), o que não pesou porque a gravação gerou 24 arquivos, mas um
        arquivo grande seria lido por um núcleo só. Entre os colunares, o {mais_rapido} leu mais rápido
        ({br(colunares.min(), 0)} segundos) e o Parquet zstd é o menor. Fiquei com o Parquet zstd na silver e na gold,
        porque o DuckDB e o pandas também o leem direto.""")
        doc.figura("fig18_e3_formatos.png", "Formatos de arquivo: espaço, gravação e leitura", FONTE_BENCH, 0.95)

    # ---- E4
    e4 = q[q.experimento == "E4"].groupby("variacao").agg(s=("segundos", "median"), mb=("entrada_mb", "median"))
    if len(e4):
        def v4(var, col="s"):
            return e4.loc[var, col] if var in e4.index else NAN
        fria4 = r[(r.experimento == "E4") & (r.fria.astype(str).str.lower() == "true")].set_index("variacao")
        doc.p(f"""No E4, ler os três CSV originais do Portal (4,7 GB) e contar por UF leva
        {br(v4('CSV, schema explícito (StructType)'), 0)} segundos com o schema declarado,
        {br(v4('CSV, inferSchema'), 0)} com inferSchema e {br(v4('CSV, inferSchema com amostra de 10%'), 0)} com
        inferSchema numa amostra de 10%. A inferência lê os arquivos uma vez a mais só para descobrir os tipos
        ({br(v4('CSV, inferSchema', 'mb') / 1024, 1)} GB lidos, contra
        {br(v4('CSV, schema explícito (StructType)', 'mb') / 1024, 1)} GB), e a amostra não diminui essa leitura,
        só o trabalho de deduzir os tipos. As execuções quentes leem os CSV do cache de páginas do sistema, e a primeira,
        fria, levou {br(fria4.loc['CSV, schema explícito (StructType)', 'segundos'], 0)} segundos. No Parquet da bronze
        o schema vem do rodapé dos arquivos e a mesma contagem leva {br(v4('Parquet, schema do rodapé'), 0)} segundos,
        lendo {br(v4('Parquet, schema do rodapé', 'mb'), 0)} MB, contra 4,7 GB dos CSV.""")

    # ---- E5
    e5 = q[q.experimento == "E5"].groupby("variacao").agg(s=("segundos", "median"),
                                                          sh=("shuffle_escrita_mb", "median"))
    if len(e5) == 2:
        doc.p(f"""No E5, juntar a silver de 2024 com os 5.571 municípios e as 44.562 linhas de população leva
        {br(e5.loc['broadcast join', 's'], 0)} segundos com broadcast join, em que as tabelas pequenas vão inteiras
        para cada executor, e {br(e5.loc['sort-merge join', 's'], 0)} com sort-merge join, que embaralha e ordena as
        linhas da silver pela chave ({br(e5.loc['sort-merge join', 'sh'] / 1024, 1)} GB escritos no shuffle, contra
        {br(e5.loc['broadcast join', 'sh'], 1)} MB). Por isso a silver e a gold juntam as dimensões por broadcast.""")

    # ---- E6
    e6 = q[q.experimento == "E6"].groupby("variacao").agg(s=("segundos", "median"), mb=("entrada_mb", "median"))
    copia = r[(r.experimento == "E6") & (r.variacao == "gravar a cópia sem partição") & (r.status == "ok")].tail(1)
    if len(e6) >= 4:
        def v6(c, lay, col="s"):
            return e6.loc[f"{c}, {lay}", col] if f"{c}, {lay}" in e6.index else NAN
        mes, uf, ano = "um mês (jul/2025)", "uma UF (RR), todos os meses", "tudo, por ano"
        p_, s_ = "particionada por ano/mês", "sem partição"
        ano_txt = (f"{br(v6(ano, p_), 0)} segundos nas duas" if br(v6(ano, p_), 0) == br(v6(ano, s_), 0)
                   else f"{br(v6(ano, p_), 0)} e {br(v6(ano, s_), 0)} segundos")
        copia_txt = (f"""(a cópia levou {br(float(copia.segundos.iloc[0]) / 60, 0)} minutos e
            {br(float(copia.shuffle_escrita_mb.iloc[0]) / 1024, 0)} GB de shuffle)""" if len(copia) else "")
        doc.p(f"""No E6, comparei a silver particionada por ano e mês com uma cópia sem partição, gravada com
        repartition(96) para espalhar as linhas de cada mês por 96 arquivos {copia_txt}. O resultado não foi o que eu
        esperava. Filtrar um mês leva {br(v6(mes, p_), 1)} segundos na particionada, que só abre a pasta do mês e lê
        {br(v6(mes, p_, 'mb'), 0)} MB, e {br(v6(mes, s_), 1)} na cópia, que lê {br(v6(mes, s_, 'mb'), 0)} MB: cada
        arquivo da cópia junta pedaços de cerca de 170 mil linhas de um mesmo mês (o repartition distribui as linhas
        de cada arquivo de entrada em sequência), e o Parquet guarda o mínimo e o máximo de cada coluna por grupo de
        linhas e por página, o que deixa o filtro pular as páginas dos outros meses. Filtrar uma UF em todos os meses
        não aproveita nem a partição nem essas estatísticas e lê mais de 2 GB nas duas ({br(v6(uf, p_), 0)} e
        {br(v6(uf, s_), 0)} segundos, com muita variação na cópia), e somar tudo por ano leva {ano_txt}. Neste volume,
        o formato já poupa quase toda a leitura que a partição pouparia, e o tempo que sobra é de agendamento. A
        partição por mês vale pelo que organiza, já que gravar ou refazer um mês é trocar uma pasta sem tocar nas
        outras.""")

    # ---- E7
    e7 = q[q.experimento == "E7"].copy()
    e7r = r[r.experimento == "E7"]
    if len(e7) and "C10" in set(e7.variacao.str.slice(0, 3)):
        e7["c"] = e7.variacao.str.slice(0, 3)
        e7["camada"] = e7.variacao.str.extract(r"na (\w+)$")[0]
        t7 = e7.pivot_table(index="c", columns="camada", values="segundos", aggfunc="median")
        mb7 = e7.pivot_table(index="c", columns="camada", values="entrada_mb", aggfunc="median")
        no_limite = set(e7r[e7r.status == "limite"].variacao)

        def tempo(x):
            return f"{br(x / 60, 0)} min" if x >= 600 else f"{br(x, 0 if x >= 10 else 1)} s"

        def par(c):
            g = t7.loc[c, "gold"] if c in t7.index else NAN
            s_ = t7.loc[c, "silver"] if c in t7.index and "silver" in t7 else NAN
            silver_txt = "mais de 30 min" if f"{c} na silver" in no_limite else tempo(s_)
            return f"{c} ({tempo(g)} na gold e {silver_txt} na silver)"
        c09g, c09s = t7.loc["C09", "gold"], t7.loc["C09", "silver"]
        c10g, c10s = t7.loc["C10", "gold"], t7.loc["C10", "silver"]
        c10_txt = ("a silver ganha" if c10s < c10g else "a gold ganha por pouco")
        doc.p(f"""No E7, cinco consultas rodaram na silver e na gold, e as quatro que terminaram nas duas deram o mesmo
        resultado, comparado célula a célula: {", ".join(par(c) for c in ["C01", "C02", "C07", "C09"])} e {par("C10")}. Onde a gold tem um agregado pronto,
        a diferença é enorme: na C01 e na C02 ela lê umas poucas linhas, e a silver varre 1,6 bilhão. Nas que leem a
        fato, as duas ficam perto. A C07, dois meses agrupados por família, leva o mesmo tempo. A C09 é mais rápida na
        gold ({tempo(c09g)} contra {tempo(c09s)}) porque os totais e as famílias de cada mês vêm do agregado, e só a
        parte por família lê a fato, enquanto na silver ela ainda conta famílias distintas mês a mês. Na C10, que soma a fato
        inteira, {c10_txt} ({tempo(c10s)} contra {tempo(c10g)}), e a gold lê mais bytes
        ({br(mb7.loc['C10', 'gold'] / 1024, 1)} GB contra {br(mb7.loc['C10', 'silver'] / 1024, 1)} GB). Em julho de
        2025, por exemplo, a fato tem 205 MB contra 129 MB da silver, e quase toda a diferença é o id_familia, um hash de
        64 bits que não comprime (8 bytes por linha, contra 2,3 do NIS na silver), e a chave do município também ocupa
        mais que a sigla da UF. A gold ganha onde o trabalho já foi feito, nos agregados, e não na leitura da fato.""")

    # ---- E8
    e8 = q[q.experimento == "E8"].groupby("variacao")["segundos"].median()
    fria8 = r[(r.experimento == "E8") & (r.fria.astype(str).str.lower() == "true")].set_index("variacao")["segundos"]
    cache_mb = r[(r.experimento == "E8") & r.variacao.str.startswith("com cache")]["bytes_disco"].median() / 2**20
    com = "com cache() (a 1ª execução preenche)"
    entrada8 = q[q.experimento == "E8"].groupby("variacao")["entrada_mb"].median()
    if len(e8) == 2:
        ganho = e8["sem cache"] / e8[com]
        efeito = (f"""O ganho foi de {br(100 * (ganho - 1), 0)}%: ler {br(entrada8.get('sem cache', NAN), 0)} MB
            de Parquet já é rápido, e quase todo o tempo é o agendamento dos jobs, que o cache não evita."""
                  if ganho < 1.5 else f"""O cache deixou a consulta {br(ganho, 1)} vezes mais rápida.""")
        doc.p(f"""No E8, repetir uma consulta sobre o primeiro trimestre de 2025 da fato leva {br(e8['sem cache'], 1)}
        segundos lendo o Parquet e {br(e8[com], 1)} com cache(), depois que a primeira execução preenche o cache
        ({br(fria8.get(com, NAN), 1)} segundos). {efeito} E o cache ocupa {br(cache_mb, 0)} MB na memória dos
        executores, {br(cache_mb / entrada8.get('sem cache', NAN), 1)} vezes o Parquet que ele guarda, uma memória que,
        com 1 GB por executor, faz falta no shuffle: só compensa quando os mesmos dados são lidos muitas vezes na mesma
        aplicação e a leitura é cara.""")
    doc.figura("fig20_tecnicas.png", "Quanto cada técnica poupa: mediana sem a técnica dividida pela mediana com ela",
               FONTE_BENCH, 0.9)


def escrever_servico(doc, r, q):
    doc.h2("Camada de serviço")
    copy_com = med(q, "E9", "Supabase", "COPY")
    jdbc1 = med(q, "E9", "Supabase", "JDBC, 1 conexão", contem=None)
    jdbc4 = med(q, "E9", "Supabase", "JDBC, 4 conexões")
    copy_sem = med(q, "E9", "Supabase", "COPY sem chaves estrangeiras nem índices")
    criar = med(q, "E9", "Supabase", "criar as chaves e os índices depois do COPY")
    mg1 = med(q, "E9", "MongoDB", "insert_many, lotes de 1.000")
    mg10 = med(q, "E9", "MongoDB", "insert_many, lotes de 10.000")
    mg10o = med(q, "E9", "MongoDB", "insert_many, lotes de 10.000, ordenado")
    texto = [f"""Na carga (E9), recarregar o recorte da fato no Supabase com as 6 chaves estrangeiras e os 3 índices
    já criados leva {br(copy_com, 0)} segundos com COPY, {br(jdbc1, 0)} com o JDBC do Spark numa conexão e
    {br(jdbc4, 0)} com quatro conexões em paralelo."""]
    if copy_sem == copy_sem:
        texto.append(f"""Sem as chaves e os índices, o mesmo COPY leva {br(copy_sem, 1)} segundos, e criá-los depois,
        com a tabela cheia, leva mais {br(criar, 1)}: no PostgreSQL cada chave estrangeira é conferida linha a linha
        por um gatilho, então carregar primeiro e criar as restrições depois é {br(copy_com / (copy_sem + criar), 1)}
        vezes mais rápido.""")
    if mg10 == mg10:
        # na carga do MongoDB todas as execuções contam (cada uma recria a coleção); o intervalo mostra a variação
        todas = r[(r.experimento == "E9") & (r.tecnologia == "MongoDB") & (r.status == "ok")
                  & r.tamanho.str.startswith("fato_pagamento")]
        t10 = todas[todas.variacao.str.startswith("insert_many, lotes de 10.000")]["segundos"] / 60
        t1 = todas[todas.variacao == "insert_many, lotes de 1.000"]["segundos"].sort_values() / 60
        um = " e ".join(br(x, 0) for x in t1)
        ordenadas = todas[todas.variacao == "insert_many, lotes de 10.000, ordenado"]["segundos"]
        texto.append(f"""No MongoDB, cada carga do recorte com insert_many levou de {br(t10.min(), 1)} a
        {br(t10.max(), 1)} minutos em lotes de 10 mil documentos e {um} minutos em lotes de mil. A rede não explica a
        diferença: são 551 comandos contra 56, com {ms(med(q, 'E10', 'MongoDB', 'latência (ping)'))} de ida e volta, e um
        insert de um documento leva de 30 a 40 ms, com ou sem a confirmação da maioria das réplicas. As cargas com
        lotes de mil rodaram logo depois de outras cargas e junto com testes do Spark, e a vazão do M0, que é
        compartilhado, oscila: a mesma configuração variou de {br(ordenadas.min(), 0)} a {br(ordenadas.max(), 0)}
        segundos de uma carga para a seguinte, e a diferença entre o insert ordenado e o não ordenado (mediana de
        {br(mg10o, 0)} contra {br(mg10, 0)} segundos) fica dentro dessa oscilação. Nesse plano, a mesma carga leva
        minutos no MongoDB e segundos no Supabase.""")
    doc.p(" ".join(texto))

    rtt_sb = med(q, "E10", "Supabase", "latência (SELECT 1)")
    rtt_mg = med(q, "E10", "MongoDB", "latência (ping)")
    c10 = {t: med(q, "E10", t, "C10, cliente") for t in ["Spark SQL", "Supabase", "MongoDB"]}
    c10s = {"Supabase": med(q, "E10", "Supabase", "C10, servidor (EXPLAIN ANALYZE)", col="segundos_servidor"),
            "MongoDB": med(q, "E10", "MongoDB", "C10, servidor (explain)", col="segundos_servidor")}
    c04 = med(q, "E10", "MongoDB", "C04, cliente")
    cli = {t: {f"C{i:02d}": med(q, "E10", t, f"C{i:02d}, cliente") for i in range(1, 11)}
           for t in ["Spark SQL", "Supabase", "MongoDB"]}
    agregados, na_fato = ["C01", "C02", "C03", "C05", "C06", "C08"], ["C04", "C07", "C09", "C10"]
    razao_agg = [cli["Spark SQL"][c] / cli["Supabase"][c] for c in agregados]
    razao_fato = [cli["Spark SQL"][c] / cli["Supabase"][c] for c in na_fato]
    spark = list(cli["Spark SQL"].values())
    doc.p(f"""Nas consultas (E10, {fig(doc)}), a ida e volta até São Paulo leva {ms(rtt_sb)} no Supabase e
    {ms(rtt_mg)} no MongoDB, e as consultas sobre agregados respondem praticamente nesse tempo nos dois bancos: o
    servidor gasta cerca de 1 ms nelas. As que leem o recorte da fato separam os dois: a C10 leva {ms(c10["Supabase"])}
    no Supabase ({ms(c10s["Supabase"])} no servidor) e {ms(c10["MongoDB"])} no MongoDB ({ms(c10s["MongoDB"])} no
    servidor), e pipelines com $lookup, como a C04, ficam mais caros no MongoDB ({ms(c04)}, contra
    {ms(cli["Supabase"]["C04"])} no Supabase). O Spark não tem rede no caminho, mas leva de {br(min(spark), 2)} a
    {br(max(spark), 2)} segundos em qualquer consulta, porque cada uma vira jobs agendados no YARN. Nas consultas sobre
    agregados o Supabase responde de {br(min(razao_agg), 0)} a {br(max(razao_agg), 0)} vezes mais rápido que o Spark, e
    nas que leem a fato, de {br(min(razao_fato), 0)} a {br(max(razao_fato), 0)} vezes: para o painel servem os bancos,
    e o Spark fica com o processamento da base inteira, que nos planos grátis nem caberia.""")
    doc.figura("fig19_e10_bancos.png", "As 10 consultas no recorte, no Spark SQL, no Supabase e no MongoDB", FONTE_BENCH, 0.95)

    e11 = q[q.experimento == "E11"].copy()
    e11["c"] = e11.variacao.str.slice(0, 3)
    e11["sit"] = e11.variacao.str.slice(5)
    t = e11.pivot_table(index=["tecnologia", "c"], columns="sit", values="segundos_servidor", aggfunc="median")
    mg09 = t.loc[("MongoDB", "C09")]
    sb07 = t.loc[("Supabase", "C07")]
    doc.p(f"""Os índices (E11) pesam onde a consulta filtra a fato. No MongoDB, a C09, que entra na fato por um $lookup
    para cada um dos 16 meses do Auxílio Brasil, cai de {br(mg09['sem índices'], 1)} para
    {br(mg09['com índices'], 2)} segundos no servidor com o índice de ano e mês: sem ele, cada $lookup lê a coleção
    inteira. No Supabase a C07, que pega dois meses, fica {br(sb07['sem índices'] / sb07['com índices'], 1)} vezes mais
    rápida, mas a C09 não muda, porque 16 meses são 17% da tabela e o PostgreSQL prefere ler tudo em sequência. Nas
    consultas sobre agregados, que têm poucas linhas, os índices não fazem diferença.""")

    sp_fato = med(q, "E12", "Spark SQL", "C10 na fato, cliente")
    sp_agg = med(q, "E12", "Spark SQL", "C10 no agregado, cliente")
    criar_agg = float(r[(r.experimento == "E12") & (r.tecnologia == "Spark SQL") & (r.variacao == "criar o agregado na gold")]["segundos"].median())
    sb_fato = med(q, "E12", "Supabase", "C10 na fato, servidor", col="segundos_servidor")
    sb_mv = med(q, "E12", "Supabase", "C10 na visão materializada, servidor", col="segundos_servidor")
    refresh = med(q, "E12", "Supabase", "atualizar a visão materializada (REFRESH)")
    mg_fato = med(q, "E12", "MongoDB", "C10 na fato, cliente")
    mg_agg = med(q, "E12", "MongoDB", "C10 na coleção de agregados, cliente")
    merge = med(q, "E12", "MongoDB", "atualizar a coleção de agregados ($merge)")
    doc.p(f"""O agregado pronto (E12) é a maior economia da Parte 2. A C10, que soma a fato inteira por fase, UF e
    situação, leva {br(sp_fato, 0)} segundos no Spark e {br(sp_agg, 1)} num agregado da gold com o grão da consulta,
    que custa {br(criar_agg, 0)} segundos para criar uma vez. No recorte, o Supabase responde a mesma consulta em
    {ms(sb_fato)} no servidor lendo a fato e em {br(sb_mv * 1000, 1)} ms na visão materializada (o REFRESH leva
    {ms(refresh)}), e o MongoDB em {ms(mg_fato)} lendo a fato e {ms(mg_agg)} na coleção de agregados mantida com $merge
    ({br(merge, 1)} s para atualizar). É o mesmo princípio da gold: calcular uma vez e consultar muitas.""")


def situacao_e1(r) -> dict:
    """Para cada motor do E1: o maior tamanho que terminou, a mediana nele e o primeiro tamanho que falhou."""
    e1 = r[r.experimento == "E1"].copy()
    e1["mi"] = linhas_mi(e1["tamanho"])
    quentes = e1[(e1.status == "ok") & (e1.fria.astype(str).str.lower() == "false")]
    saida = {}
    for tec, g in e1.groupby("tecnologia"):
        ok = g[g.status == "ok"]
        maior_ok = ok["mi"].max() if len(ok) else NAN
        ruins = g[(g.status != "ok") & ~g["mi"].isin(ok["mi"])].sort_values("mi")
        falha, motivo = NAN, ""
        if len(ruins):
            f0 = ruins.iloc[0]
            falha = f0.mi
            texto = f"{f0.erro} {f0.observacao}"
            motivo = "passou dos 30 minutos" if f0.status == "limite" else (
                "ficou sem memória" if ("emória" in texto or "Memory" in texto) else "falhou")
        t = quentes[(quentes.tecnologia == tec) & (quentes.mi == maior_ok)]["segundos"].median()
        # tamanhos em que parte das execuções terminou e parte falhou: (fração, quantas ok, quantas no total)
        parcial = [(t_.split(" (")[0], int((h.status == "ok").sum()), len(h))
                   for t_, h in g.groupby("tamanho", sort=False) if 0 < (h.status == "ok").sum() < len(h)]
        saida[tec] = {"maior_ok": maior_ok, "t_maior_ok": t, "falha": falha, "motivo": motivo, "parcial": parcial,
                      "fracao_falha": (ruins.iloc[0].tamanho.split(" (")[0] if len(ruins) else "")}
    saida["_total"] = e1["mi"].max()
    return saida


def resumo(doc):
    r, q = dados()
    s = situacao_e1(r)
    total = s["_total"]
    so_yarn = all(s.get(t, {}).get("maior_ok", NAN) < total for t in ["pandas", "DuckDB", "PySpark local"])
    duck = s.get("DuckDB", {})
    yarn = s.get("PySpark no YARN", {})
    copy_com = med(q, "E9", "Supabase", "COPY")
    mg10 = med(q, "E9", "MongoDB", "insert_many, lotes de 10.000")
    rede = med(q, "E10", "Supabase", "latência (SELECT 1)")
    doc.h1("Resumo")
    doc.p("""O objetivo foi acompanhar as famílias atendidas e os valores pagos pelo Bolsa Família, pelo Auxílio Brasil
    e pelo Novo Bolsa Família em cada município, de janeiro de 2019 a setembro de 2026, com os pagamentos do Portal da
    Transparência (94 arquivos mensais e 1,65 bilhão de linhas) e a população, a renda e a pobreza do IBGE. Na Parte 2
    levei a base para um cluster Hadoop e Spark em Docker Compose, organizando os dados em camadas (bronze no HDFS,
    silver em Parquet particionado por ano e mês e gold em esquema estrela), publiquei um recorte da gold no Supabase
    e no MongoDB Atlas e montei um painel em Streamlit que lê os dois bancos. Com isso fiz doze experimentos,
    comparando os motores, os formatos de arquivo, as técnicas do Spark e os dois bancos.""")
    if so_yarn:
        proc = (f"""Sobre o processamento distribuído, numa máquina só o DuckDB é o mais rápido enquanto o dado cabe na
        memória ({br(duck.get('t_maior_ok', NAN), 0)} segundos com {br(duck.get('maior_ok', NAN), 0)} milhões de
        linhas), mas na base inteira só o Spark no YARN terminou o agregado, em
        {br(yarn.get('t_maior_ok', NAN) / 60, 0)} minutos, então o Spark vale a pena para montar a silver e a gold, e
        para consultar o que mais pesa é ter o agregado pronto.""")
    else:
        proc = (f"""Sobre o processamento distribuído, numa máquina só o DuckDB fez a base inteira em
        {br(duck.get('t_maior_ok', NAN), 0)} segundos e o Spark no YARN em {br(yarn.get('t_maior_ok', NAN), 0)}, então
        num PC o Spark não compensa pela velocidade, e sim por terminar o que não cabe na memória.""")
    doc.p(f"""Ficaram três conclusões principais. {proc} Sobre o armazenamento, o modelo relacional serviu melhor ao
    consumo analítico, porque o Supabase carregou o recorte da fato em {br(copy_com, 0)} segundos, contra
    {br(mg10 / 60, 0)} minutos do MongoDB no plano gratuito, e respondeu mais rápido às consultas sobre a fato,
    enquanto nos agregados os dois levam praticamente o tempo da rede ({ms(rede)}). Sobre o programa, corrigido pela
    inflação o Novo Bolsa Família paga 2,7 vezes o que o Bolsa Família pagava, a saída de 1,27 milhão de famílias em
    julho de 2025 veio da Regra de Proteção e a base do Portal subestima os valores do Auxílio Brasil em até 48%.""")


def conclusao(doc):
    r, q = dados()
    s = situacao_e1(r)
    total = s["_total"]
    sp_fato = med(q, "E12", "Spark SQL", "C10 na fato, cliente")
    sp_agg = med(q, "E12", "Spark SQL", "C10 no agregado, cliente")
    c01_silver = med(q, "E7", "PySpark no YARN", "C01 na silver")
    c01_gold = med(q, "E7", "PySpark no YARN", "C01 na gold")
    leve = med(q, "E10", "Supabase", "C01, cliente")
    rede = med(q, "E10", "Supabase", "latência (SELECT 1)")
    copy_com = med(q, "E9", "Supabase", "COPY")
    mg10 = med(q, "E9", "MongoDB", "insert_many, lotes de 10.000")
    fato_sb = [med(q, "E10", "Supabase", f"{c}, cliente") for c in ["C07", "C09", "C10"]]
    fato_mg = [med(q, "E10", "MongoDB", f"{c}, cliente") for c in ["C07", "C09", "C10"]]
    e2 = q[q.experimento == "E2"].copy()
    e2["n"] = e2.variacao.str.extract(r"^(\d+)")[0].astype(float)
    t2 = e2.groupby("n")["segundos"].median()
    sp2 = t2.iloc[0] / t2.iloc[-1] if len(t2) >= 2 else NAN
    duck, yarn, local = s.get("DuckDB", {}), s.get("PySpark no YARN", {}), s.get("PySpark local", {})
    pdx = s.get("pandas", {})

    doc.h1("Discussão")
    doc.p("""A Parte 2 levou a base inteira, 1,65 bilhão de linhas, por um caminho que pode ser refeito e conferido
    em cada etapa, com a bronze no HDFS conferida linha a linha contra a origem, a silver em PySpark com as 18
    contagens de cada mês batendo com a Parte 1, a gold em esquema estrela com o agregado de município e mês igual ao
    da Parte 1 e a camada de serviço em dois bancos que dão o mesmo resultado que o Spark nas 10 consultas. No caminho
    também achei um erro da Parte 1, que estava escondido na ordem das colunas de um UNION ALL, e descobri que a base
    do Portal não traz o benefício extraordinário do Auxílio Brasil.""")

    falhas = []
    for nome, d in [("o pandas", pdx), ("o DuckDB", duck), ("o Spark local", local)]:
        if d and d.get("falha") == d.get("falha"):
            falhas.append(f"{nome} em {d['fracao_falha']}")
    if yarn.get("maior_ok", NAN) == total and falhas:
        quem = ", ".join(falhas[:-1]) + (" e " if len(falhas) > 1 else "") + falhas[-1]
        dist = (f"""Na base inteira, com a memória que dei a cada motor neste PC (5 GB para o pandas, 4 GB para o
        DuckDB e para o Spark local e quatro executores de 1 GB no YARN), só o Spark no YARN terminou, em
        {br(yarn['t_maior_ok'] / 60, 0)} minutos, e pararam sem memória {quem} da silver. Contar famílias distintas
        por mês e UF obriga a guardar cada par de mês, UF e família, e o Spark no YARN, que divide esse trabalho entre
        executores com memória própria e grava o shuffle no disco, foi o único que chegou ao fim.""")
    else:
        dist = (f"""Na base inteira o DuckDB levou {br(duck.get('t_maior_ok', NAN), 0)} segundos e o Spark no YARN
        {br(yarn.get('t_maior_ok', NAN), 0)}.""")
    doc.p(f"""Para esta base e estas consultas, vale a pena usar processamento distribuído quando o dado não cabe
    numa máquina. Até {br(duck.get('maior_ok', NAN), 0)} milhões de linhas o DuckDB é o mais rápido, sem cluster para
    subir nem manter, e é o que eu usaria para explorar a silver ou a gold de um período. {dist} O custo do Spark
    distribuído é montar e manter o cluster, pagar alguns segundos de agendamento em cada consulta pequena e, num PC
    com dois workers, ganhar pouco com mais executores ({br(sp2, 1)} vezes com quatro, no E2). Já o benefício é
    terminar o que não cabe na memória e usar o mesmo código quando a base crescer, então recomendo o Spark para
    montar a silver e a gold, que tocam a base inteira, e as tabelas agregadas para consultar.""")
    if leve - rede < 0.005:
        agregado_txt = f"em cerca de {ms(leve)}, que é praticamente o tempo de ida e volta na rede"
    else:
        agregado_txt = f"em {ms(leve)}, dos quais {ms(rede)} são a ida e volta na rede"
    doc.p(f"""O data warehouse foi a decisão que mais compensou, porque a C01 levou {br(c01_gold, 1)} segundo na gold
    contra {br(c01_silver / 60, 0)} minutos na silver e o agregado pronto levou a C10 de {br(sp_fato, 0)} para
    {br(sp_agg, 0)} segundos, e o custo é só gravar e manter as tabelas agregadas, que ocupam pouco perto da fato.
    Entre os bancos, o relacional serviu melhor ao consumo analítico. O Supabase carregou o recorte em
    {br(copy_com, 0)} segundos com COPY, contra {br(mg10 / 60, 0)} minutos do MongoDB com insert_many, respondeu às
    consultas sobre a fato em {br(min(fato_sb), 2)} a {br(max(fato_sb), 2)} segundo, contra {br(min(fato_mg), 2)} a
    {br(max(fato_mg), 2)} no MongoDB, e as 10 consultas ficaram em SQL quase igual ao do Spark. Nos agregados os dois
    respondem ao painel {agregado_txt}, então para o painel tanto faz o banco. O MongoDB deu mais trabalho (pipelines
    de agregação e $merge para atualizar o agregado) e depende do índice certo, que separa uma consulta de 10
    segundos de outra de meio segundo, e o Supabase pausa o projeto depois de 7 dias sem uso. Os dois couberam de
    graça com esse recorte.""")
