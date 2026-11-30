"""Dicionário de dados e diagrama do data warehouse (camada gold), gerados a partir do catálogo Hive (banco `dw`).

    docker compose exec jupyter spark-submit warehouse/dicionario_gold.py

Nomes, tipos, comentários das tabelas, linhas e tamanho vêm do catálogo e do HDFS; a descrição e o papel de cada
coluna vêm de DESCRICOES abaixo. Gera docs/dicionario_gold.md, docs/dicionario_gold.csv e docs/modelo_dimensional.md
(diagrama em Mermaid, que o GitHub desenha).
"""

from __future__ import annotations

import csv
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from spark.comum import GOLD, RAIZ, sessao, tamanho_bytes  # noqa: E402

DIMENSOES = ["dim_tempo", "dim_municipio", "dim_programa", "dim_situacao", "dim_faixa_valor"]
FATOS = ["fato_pagamento", "fato_pagamento_recorte"]
AGREGADOS = ["agg_brasil_mes", "agg_uf_mes", "agg_municipio_mes", "agg_dinamica_mes", "agg_saidas_perfil",
             "agg_uf_ano", "agg_municipio_ano"]
APOIO = ["populacao_municipio_ano"]
ORDEM = DIMENSOES + FATOS + AGREGADOS + APOIO

# fato: chave estrangeira -> (dimensão, papel)
CHAVES_FATO = {"sk_tempo_pagamento": ("dim_tempo", "mês do pagamento"),
               "sk_tempo_referencia": ("dim_tempo", "mês de referência"),
               "sk_municipio": ("dim_municipio", "município"), "sk_programa": ("dim_programa", "programa"),
               "sk_situacao": ("dim_situacao", "situação"), "sk_faixa_valor": ("dim_faixa_valor", "faixa de valor")}

# coluna -> (papel, descrição); "tabela.coluna" sobrescreve a descrição geral
DESCRICOES = {
    # chaves
    "sk_tempo": ("chave", "Chave substituta do mês (1 = jan/2018)."),
    "sk_municipio": ("chave", "Chave substituta do município, na ordem do código IBGE."),
    "sk_programa": ("chave", "Chave substituta do programa: 1 Bolsa Família, 2 Auxílio Brasil, 3 Novo Bolsa Família."),
    "sk_situacao": ("chave", "Chave substituta da combinação de marcas: 1 + soma dos bits (retroativo 16, chave "
                             "repetida 8, valor extremo 4, CPF ausente 2, NIS ausente 1)."),
    "sk_faixa_valor": ("chave", "Chave substituta da faixa de valor da parcela (1 a 9)."),
    "sk_tempo_pagamento": ("chave estrangeira", "Mês da folha em que a parcela foi paga (dim_tempo)."),
    "sk_tempo_referencia": ("chave estrangeira", "Mês a que a parcela se refere (dim_tempo); anterior ao pagamento "
                                                 "nas parcelas retroativas."),
    "fato_pagamento.sk_municipio": ("chave estrangeira", "Município do pagamento (dim_municipio); nulo quando o "
                                                         "código SIAFI não tem correspondente no IBGE."),
    "fato_pagamento.sk_programa": ("chave estrangeira", "Programa da base do Portal que trouxe a parcela."),
    "fato_pagamento.sk_situacao": ("chave estrangeira", "Marcas da limpeza da parcela (dim_situacao)."),
    "fato_pagamento.sk_faixa_valor": ("chave estrangeira", "Faixa do valor da parcela (dim_faixa_valor)."),
    "id_familia": ("dimensão degenerada", "Família: hash xxhash64 do sal (SAL_ID_FAMILIA, no .env) com o NIS do "
                                          "responsável. Nulo quando o NIS falta. O NIS não vai para a nuvem."),
    # dim_tempo
    "data": ("atributo", "Primeiro dia do mês."),
    "periodo": ("atributo", "Ano e mês no formato AAAAMM."),
    "ano": ("atributo", "Ano."),
    "mes": ("atributo", "Mês (1 a 12)."),
    "nome_mes": ("atributo", "Nome do mês."),
    "trimestre": ("atributo", "Trimestre do ano (1 a 4)."),
    "semestre": ("atributo", "Semestre do ano (1 ou 2)."),
    "fase_vigente": ("atributo", "Programa vigente no mês: Bolsa Família até out/2021, Auxílio Brasil de nov/2021 a "
                                 "fev/2023 e Novo Bolsa Família desde mar/2023."),
    "piso_auxilio_brasil": ("atributo", "Piso legal por família do Auxílio Brasil no mês: R$ 400 de dez/2021 a "
                                        "jul/2022 e R$ 600 de ago/2022 a fev/2023; nulo nos outros meses."),
    "ipca_indice": ("atributo", "Número-índice do IPCA no mês (IBGE, SIDRA 1737)."),
    "fator_real": ("atributo", "Índice do IPCA de set/2026 dividido pelo do mês: multiplica um valor nominal para "
                               "levá-lo a reais de set/2026."),
    "periodo_base_real": ("atributo", "Mês-base dos valores reais (202609)."),
    # dim_municipio
    "cod_ibge": ("atributo", "Código IBGE do município (7 dígitos)."),
    "municipio": ("atributo", "Nome do município (IBGE)."),
    "uf": ("atributo", "Sigla da UF."),
    "nome_uf": ("atributo", "Nome da UF."),
    "cod_uf": ("atributo", "Código IBGE da UF (2 dígitos)."),
    "regiao": ("atributo", "Grande região (IBGE)."),
    "regiao_imediata": ("atributo", "Região geográfica imediata (IBGE, 2017)."),
    "regiao_intermediaria": ("atributo", "Região geográfica intermediária (IBGE, 2017)."),
    "cod_siafi": ("atributo", "Código do município no SIAFI (4 dígitos), o que vem nos arquivos do Portal."),
    "capital": ("atributo", "Verdadeiro para as capitais."),
    "latitude": ("atributo", "Latitude da sede do município."),
    "longitude": ("atributo", "Longitude da sede do município."),
    "populacao_censo2022": ("atributo", "População residente no Censo 2022."),
    "renda_pc_media_2022": ("atributo", "Rendimento nominal mensal domiciliar per capita médio, Censo 2022 "
                                        "(SIDRA 10295), em R$."),
    "renda_pc_mediana_2022": ("atributo", "Rendimento nominal mensal domiciliar per capita mediano, Censo 2022 "
                                          "(SIDRA 10295), em R$."),
    "pct_ate_1_4_sm_2022": ("atributo", "% dos moradores com rendimento domiciliar per capita de até 1/4 de salário "
                                        "mínimo ou sem rendimento, Censo 2022 (SIDRA 10296)."),
    "pct_ate_1_2_sm_2022": ("atributo", "% dos moradores com rendimento domiciliar per capita de até 1/2 salário "
                                        "mínimo ou sem rendimento, Censo 2022 (SIDRA 10296)."),
    "porte": ("atributo", "Porte pela população do Censo 2022 (até 10 mil, 10 a 50 mil, 50 a 100 mil, 100 a 500 mil, "
                          "mais de 500 mil); nulo para município sem população no Censo."),
    # dim_programa
    "programa": ("atributo", "Nome do programa."),
    "base_portal": ("atributo", "Nome da base no Portal da Transparência."),
    "inicio": ("atributo", "Início do programa."),
    "fim": ("atributo", "Fim do programa (nulo se vigente)."),
    "lei": ("atributo", "Lei que criou o programa."),
    "piso_legal": ("atributo", "Piso legal por família, em texto."),
    # dim_situacao
    "retroativo": ("atributo", "Parcela paga numa folha posterior ao mês a que se refere (meses_atraso > 0)."),
    "chave_repetida": ("atributo", "Mais de uma parcela do mesmo NIS com o mesmo mês de referência na mesma folha "
                                   "(depois de tirar os duplicados exatos)."),
    "valor_extremo": ("atributo", "Parcela abaixo de R$ 20 ou de R$ 3.000 ou mais (fica na base, só marcada)."),
    "cpf_ausente": ("atributo", "CPF do favorecido vazio no arquivo."),
    "nis_ausente": ("atributo", "NIS do favorecido vazio no arquivo (a parcela fica sem id_familia)."),
    "descricao": ("atributo", "Marcas da combinação, em texto ('regular' quando não há nenhuma)."),
    # dim_faixa_valor
    "faixa": ("atributo", "Faixa do valor, em texto."),
    "valor_min": ("atributo", "Limite inferior da faixa, inclusive (nulo na primeira)."),
    "valor_max": ("atributo", "Limite superior da faixa, exclusive (nulo na última)."),
    # fato
    "valor": ("medida aditiva", "Valor nominal da parcela, em R$."),
    "valor_real": ("medida aditiva", "Valor da parcela em R$ de set/2026 (valor × fator_real do mês do pagamento)."),
    "meses_atraso": ("medida não aditiva", "Meses entre o mês de referência e o mês do pagamento (0 no mês "
                                           "corrente)."),
    "fato_pagamento.ano": ("partição", "Ano do pagamento (pasta ano= no HDFS)."),
    "fato_pagamento.mes": ("partição", "Mês do pagamento (pasta mes= no HDFS)."),
    "fato_pagamento_recorte.ano": ("partição", "Ano do pagamento."),
    "fato_pagamento_recorte.mes": ("partição", "Mês do pagamento."),
    # agregados mensais
    "parcelas": ("medida aditiva", "Número de parcelas pagas."),
    "valor_total": ("medida aditiva", "Soma dos valores pagos, em R$ nominais (inclui retroativos)."),
    "valor_mes_corrente": ("medida aditiva", "Soma das parcelas do mês corrente (meses_atraso = 0), em R$."),
    "valor_retroativo": ("medida aditiva", "Soma das parcelas retroativas (meses_atraso > 0), em R$."),
    "valor_real_total": ("medida aditiva", "valor_total em R$ de set/2026."),
    "valor_real_mes_corrente": ("medida aditiva", "valor_mes_corrente em R$ de set/2026."),
    "familias": ("medida não aditiva", "Famílias distintas (id_familia não nulo) com pelo menos uma parcela."),
    "familias_mes_corrente": ("medida não aditiva", "Famílias com parcela do mês corrente."),
    "populacao": ("atributo", "População do ano (estimativa do IBGE; 2022 e 2023 interpolados entre 2021 e 2024)."),
    "familias_100mil_hab": ("medida não aditiva", "Cobertura: famílias por 100 mil habitantes."),
    "valor_por_familia": ("medida não aditiva", "valor_mes_corrente / familias_mes_corrente, em R$."),
    "valor_real_por_familia": ("medida não aditiva", "valor_real_mes_corrente / familias_mes_corrente, em R$ de "
                                                     "set/2026."),
    "agg_municipio_mes.ano": ("partição", "Ano do pagamento."),
    "agg_municipio_mes.mes": ("partição", "Mês do pagamento."),
    "agg_uf_mes.ano": ("partição", "Ano do pagamento."),
    "agg_uf_mes.mes": ("partição", "Mês do pagamento."),
    "agg_brasil_mes.ano": ("partição", "Ano do pagamento."),
    "agg_brasil_mes.mes": ("partição", "Mês do pagamento."),
    # dinâmica
    "agg_dinamica_mes.familias": ("medida aditiva", "Famílias com pagamento no mês (cada família conta numa UF só, "
                                                    "a do menor sk_municipio)."),
    "novas": ("medida aditiva", "Famílias sem nenhum pagamento antes no recorte (em jan/2019, todas)."),
    "retornos": ("medida aditiva", "Famílias que voltam depois de pelo menos um mês sem pagamento."),
    "permanecem": ("medida aditiva", "Famílias que também receberam no mês anterior."),
    "saidas": ("medida aditiva", "Famílias que receberam no mês anterior e não neste."),
    "tempo_no_programa": ("atributo", "Meses com pagamento até a saída, em faixas."),
    "valor_ultimo_mes": ("atributo", "Valor recebido no último mês antes da saída, em faixas."),
    "agg_saidas_perfil.familias": ("medida aditiva", "Famílias que saíram no mês, no perfil da linha."),
    # anuais
    "familias_media_mensal": ("medida não aditiva", "Média das famílias por mês no ano."),
    "agg_uf_ano.familias_100mil_hab": ("medida não aditiva", "Média da cobertura mensal no ano."),
    "agg_municipio_ano.familias_100mil_hab": ("medida não aditiva", "Média da cobertura mensal no ano."),
    "agg_uf_ano.valor_real_por_familia": ("medida não aditiva", "Média mensal do valor real por família no ano."),
    "agg_municipio_ano.valor_real_por_familia": ("medida não aditiva", "Média mensal do valor real por família no "
                                                                       "ano."),
    "agg_uf_ano.populacao": ("atributo", "População da UF no ano."),
    "agg_municipio_ano.populacao": ("atributo", "População do município no ano."),
    "meses": ("atributo", "Meses com dado no ano (2026 vai até setembro)."),
    "pct_pobreza_linha_nacional": ("atributo", "% da população abaixo da linha de pobreza nacional, PNAD Contínua "
                                               "(ODS 1.2.1, SIDRA 5877)."),
    "pct_pobreza_linha_internacional": ("atributo", "% da população abaixo da linha de pobreza internacional, PNAD "
                                                    "Contínua (ODS 1.1.1, SIDRA 5817)."),
    # população
    "fonte": ("atributo", "Origem do número: estimativa do IBGE ou interpolação entre 2021 e 2024."),
}


def descrever(tabela: str, coluna: str) -> tuple[str, str]:
    papel, texto = DESCRICOES.get(f"{tabela}.{coluna}", DESCRICOES.get(coluna, ("", "")))
    if tabela in DIMENSOES and coluna.startswith("sk_") and coluna == next(iter(CHAVES_DIM[tabela])):
        papel = "chave primária (substituta)"
    elif tabela in FATOS and coluna in CHAVES_FATO:
        papel = "chave estrangeira"
    return papel, texto


CHAVES_DIM = {"dim_tempo": ["sk_tempo"], "dim_municipio": ["sk_municipio"], "dim_programa": ["sk_programa"],
              "dim_situacao": ["sk_situacao"], "dim_faixa_valor": ["sk_faixa_valor"]}


def tipo_mermaid(tipo: str) -> str:
    return tipo.split("(")[0]


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    spark = sessao("dicionario-gold")
    existentes = {r.tableName for r in spark.sql("SHOW TABLES IN dw").collect()}
    tabelas = [t for t in ORDEM if t in existentes] + sorted(existentes - set(ORDEM))
    linhas_csv, md, info = [], [], {}
    for t in tabelas:
        detalhes = {r.col_name: r.data_type for r in spark.sql(f"DESCRIBE TABLE EXTENDED dw.{t}").collect()}
        df = spark.table(f"dw.{t}")
        n = df.count()
        tamanho = tamanho_bytes(spark, f"{GOLD}/{t}")
        info[t] = {"campos": [(c.name, c.dataType.simpleString()) for c in df.schema.fields]}
        linhas_br = f"{n:,}".replace(",", ".")
        mb_br = f"{tamanho / 2**20:,.1f}".replace(",", "X").replace(".", ",").replace("X", ".")
        md += [f"## `{t}`", "", f"{detalhes.get('Comment', '')}. {linhas_br} linhas, {mb_br} MB no HDFS.", "",
               "| coluna | tipo | papel | descrição |", "|---|---|---|---|"]
        for nome, tipo in info[t]["campos"]:
            papel, texto = descrever(t, nome)
            md.append(f"| `{nome}` | {tipo} | {papel} | {texto} |")
            linhas_csv.append({"tabela": t, "coluna": nome, "tipo": tipo, "papel": papel, "descricao": texto,
                               "linhas_tabela": n, "bytes_tabela": tamanho})
        md.append("")
        print(f"{t}: {n:,} linhas, {len(info[t]['campos'])} colunas", flush=True)

    cabecalho = ["# Dicionário de dados da gold (data warehouse)", "",
                 "Gerado por `warehouse/dicionario_gold.py` a partir do catálogo Hive (banco `dw`): nomes, tipos, linhas "
                 "e tamanho vêm das tabelas gravadas no HDFS. Grão da fato: uma parcela paga a uma família num mês "
                 "(uma linha da silver). Medidas aditivas podem ser somadas em qualquer dimensão; as não aditivas "
                 "(famílias, taxas e médias) têm de ser recalculadas a partir do grão ou dos registros por família.", ""]
    (RAIZ / "docs" / "dicionario_gold.md").write_text("\n".join(cabecalho + md) + "\n", encoding="utf-8")
    with open(RAIZ / "docs" / "dicionario_gold.csv", "w", encoding="utf-8", newline="") as f:
        escritor = csv.DictWriter(f, fieldnames=list(linhas_csv[0]))
        escritor.writeheader()
        escritor.writerows(linhas_csv)

    # diagrama em Mermaid: a estrela (fato e dimensões) com todas as colunas
    er = ["erDiagram"]
    for chave, (dim, papel) in CHAVES_FATO.items():
        cardinalidade = "|o--o{" if chave == "sk_municipio" else "||--o{"
        er.append(f'    {dim} {cardinalidade} fato_pagamento : "{papel}"')
    for t in DIMENSOES + ["fato_pagamento"]:
        if t not in info:
            continue
        er.append(f"    {t} {{")
        for nome, tipo in info[t]["campos"]:
            marca = " PK" if t in CHAVES_DIM and nome in CHAVES_DIM[t] else (" FK" if nome in CHAVES_FATO else "")
            er.append(f"        {tipo_mermaid(tipo)} {nome}{marca}")
        er.append("    }")
    texto = ["# Modelo dimensional da gold", "",
             "Esquema estrela gerado por `warehouse/dicionario_gold.py` a partir do catálogo. Processo de negócio: o "
             "pagamento mensal do benefício. Grão da fato: uma parcela paga a uma família num mês. A `dim_tempo` "
             "aparece em dois papéis (mês do pagamento e mês de referência); `sk_municipio` pode ser nulo na fato "
             "(código SIAFI sem correspondente no IBGE); `id_familia` é dimensão degenerada.", "",
             "```mermaid", *er, "```", "",
             "Agregados (mesmas dimensões, grão mais grosso): `agg_municipio_mes` (sk_municipio × sk_tempo), "
             "`agg_uf_mes` (UF × sk_tempo), `agg_brasil_mes` (sk_tempo), `agg_dinamica_mes` e `agg_saidas_perfil` "
             "(UF × sk_tempo, a partir das janelas por família), `agg_municipio_ano` e `agg_uf_ano` (por ano, com os "
             "indicadores de pobreza). Detalhes de cada coluna em `docs/dicionario_gold.md`.", ""]
    (RAIZ / "docs" / "modelo_dimensional.md").write_text("\n".join(texto), encoding="utf-8")
    print("docs/dicionario_gold.md, docs/dicionario_gold.csv e docs/modelo_dimensional.md gravados")
    spark.stop()


if __name__ == "__main__":
    main()
