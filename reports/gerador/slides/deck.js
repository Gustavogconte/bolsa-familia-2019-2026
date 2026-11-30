// Slides da apresentação (15 minutos): node deck.js  ->  reports/apresentacao.pptx
// Números de desempenho e tamanhos das figuras vêm de numeros.json (gerado por numeros.py a partir dos resultados).
const fs = require("fs");
const path = require("path");
const pptxgen = require("pptxgenjs");
const { aplicarTema } = require("./tema.js");

const RAIZ = path.resolve(__dirname, "../../..");
const FIG = process.env.FIGURAS_DIR || path.join(RAIZ, "reports", "figuras");
const SAIDA = process.env.SLIDES_SAIDA || path.join(RAIZ, "reports", "apresentacao.pptx");
const N = JSON.parse(fs.readFileSync(path.join(__dirname, "numeros.json"), "utf8"));

const THEME = {
  name: "Bolsa Familia 2019-2026",
  headFontFace: "Cambria",
  bodyFontFace: "Calibri",
  colors: {
    dk1: "1B1B1B", lt1: "FFFFFF", dk2: "14304E", lt2: "EEF3F8",
    accent1: "257DE0", accent2: "F47230", accent3: "00B894", accent4: "F2A600", accent5: "EE7FAC", accent6: "6A4CE2",
    hlink: "257DE0", folHlink: "6A4CE2",
  },
};

const pres = new pptxgen();
pres.layout = "LAYOUT_16x9"; // 10 x 5.625 pol.
pres.theme = { headFontFace: THEME.headFontFace, bodyFontFace: THEME.bodyFontFace };
pres.author = "Gustavo Conte";
pres.title = "Bolsa Família, Auxílio Brasil e Novo Bolsa Família (2019 a 2026)";
const C = pres.SchemeColor;
const CINZA = "666666";

// ---------------------------------------------------------------------------------------------------------------
// Layouts
// ---------------------------------------------------------------------------------------------------------------
pres.defineSlideMaster({
  title: "CAPA",
  background: { color: C.text2 },
  objects: [
    { placeholder: { options: { name: "title", type: "title", x: 0.6, y: 1.25, w: 8.8, h: 1.7, fontSize: 38, bold: true,
      color: C.background1, fontFace: "+mj-lt", valign: "bottom" }, text: "" } },
    { placeholder: { options: { name: "subtitulo", type: "body", x: 0.6, y: 3.05, w: 8.8, h: 0.9, fontSize: 18,
      color: C.background2, valign: "top" }, text: "" } },
    { placeholder: { options: { name: "autor", type: "body", x: 0.6, y: 4.55, w: 8.8, h: 0.6, fontSize: 13,
      color: C.background2, valign: "top" }, text: "" } },
  ],
});
pres.defineSlideMaster({
  title: "CONTEUDO",
  background: { color: C.background1 },
  margin: [0.4, 0.5, 0.5, 0.5],
  slideNumber: { x: 9.15, y: 5.2, w: 0.5, h: 0.3, fontSize: 10, color: CINZA, align: "right" },
  objects: [
    { placeholder: { options: { name: "title", type: "title", x: 0.5, y: 0.25, w: 9.0, h: 0.75, fontSize: 32, bold: true,
      color: C.text2, fontFace: "+mj-lt", valign: "middle", margin: 0 }, text: "" } },
    { text: { text: "Bolsa Família 2019–2026 · Gustavo Conte · UTFPR", options: { x: 0.5, y: 5.2, w: 6, h: 0.3,
      fontSize: 10, color: CINZA, margin: 0 } } },
  ],
});
pres.defineSlideMaster({
  title: "FECHO",
  background: { color: C.text2 },
  slideNumber: { x: 9.15, y: 5.2, w: 0.5, h: 0.3, fontSize: 10, color: "CADCFC", align: "right" },
  objects: [
    { placeholder: { options: { name: "title", type: "title", x: 0.6, y: 0.35, w: 8.8, h: 0.8, fontSize: 34, bold: true,
      color: C.background1, fontFace: "+mj-lt", margin: 0 }, text: "" } },
  ],
});

// ---------------------------------------------------------------------------------------------------------------
// Peças
// ---------------------------------------------------------------------------------------------------------------
function figura(slide, arquivo, x, y, wMax, hMax) {
  if (!N.tamanhos[arquivo]) {  // figura ainda não gerada (rascunho)
    slide.addText(`figura pendente: ${arquivo}`, { x, y, w: wMax, h: hMax, fontSize: 14, color: CINZA, align: "center",
      fill: { color: "F2F2F2" }, isTextBox: true });
    return;
  }
  const [w, h] = N.tamanhos[arquivo];
  let largura = wMax, altura = wMax * h / w;
  if (altura > hMax) { altura = hMax; largura = hMax * w / h; }
  slide.addImage({ path: path.join(FIG, arquivo), x: x + (wMax - largura) / 2, y, w: largura, h: altura,
    altText: arquivo.replace(/_/g, " ").replace(".png", "") });
}

function numero(slide, x, y, w, valor, rotulo, cor = C.accent1) {
  slide.addText(valor, { x, y, w, h: 0.62, fontSize: 30, bold: true, color: cor, fontFace: "+mj-lt", margin: 0,
    isTextBox: true, valign: "bottom" });
  slide.addText(rotulo, { x, y: y + 0.64, w, h: 0.62, fontSize: 13, color: C.text1, margin: 0, isTextBox: true,
    valign: "top" });
}

function cartao(slide, x, y, w, h, titulo, valor, texto, cor) {
  slide.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y, w, h, rectRadius: 0.08, fill: { color: C.background2 },
    line: { color: C.background2 } });
  slide.addText(titulo, { x: x + 0.2, y: y + 0.15, w: w - 0.4, h: 0.4, fontSize: 16, bold: true, color: C.text2,
    margin: 0, isTextBox: true });
  slide.addText(valor, { x: x + 0.2, y: y + 0.55, w: w - 0.4, h: 0.65, fontSize: 30, bold: true, color: cor,
    fontFace: "+mj-lt", margin: 0, isTextBox: true });
  slide.addText(texto, { x: x + 0.2, y: y + 1.25, w: w - 0.4, h: h - 1.35, fontSize: 15, color: C.text1, margin: 0,
    isTextBox: true, valign: "top", paraSpaceAfter: 4 });
}

function lista(itens) {
  return itens.map((t, i) => ({ text: t, options: { bullet: true, breakLine: i < itens.length - 1 } }));
}

function conteudo(titulo, secao) {
  const s = pres.addSlide({ masterName: "CONTEUDO", sectionTitle: secao });
  s.addText(titulo, { placeholder: "title" });
  return s;
}

// ---------------------------------------------------------------------------------------------------------------
// Slides
// ---------------------------------------------------------------------------------------------------------------
pres.addSection({ title: "Abertura" });
let s = pres.addSlide({ masterName: "CAPA", sectionTitle: "Abertura" });
s.addText("Bolsa Família, Auxílio Brasil e Novo Bolsa Família (2019–2026)", { placeholder: "title" });
s.addText("1,65 bilhão de pagamentos, do Portal da Transparência ao painel: Spark, data warehouse e dois bancos na nuvem",
  { placeholder: "subtitulo" });
s.addText("Gustavo Conte · Introdução a Big Data e Data Analytics · UTFPR Santa Helena · dezembro de 2026",
  { placeholder: "autor" });
s.addNotes("Abrir com a pergunta: quantas famílias o programa atendeu, município a município, e quanto pagou, de 2019 a 2026. " +
  "Na Parte 1 respondi isso numa máquina; na Parte 2, construí a infraestrutura para processar e servir 1,65 bilhão de linhas e medi o custo de cada escolha.");

s = conteudo("O que está nos dados", "Abertura");
numero(s, 0.5, 1.2, 2.1, "1,65 bi", "pagamentos (uma linha por parcela paga)", C.accent1);
numero(s, 2.75, 1.2, 2.1, "93 meses", "jan/2019 a set/2026, em três fases do programa", C.accent2);
numero(s, 5.0, 1.2, 2.1, "183 GB", "de CSV; 15,9 GB em Parquet (8,7%)", C.accent3);
numero(s, 7.25, 1.2, 2.25, "5.570", "municípios, com população e renda do IBGE", C.text2);
s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x: 0.5, y: 3.1, w: 4.3, h: 1.6, rectRadius: 0.08,
  fill: { color: C.background2 }, line: { color: C.background2 } });
s.addText([{ text: "Parte 1: o que os dados mostram", options: { bold: true, breakLine: true } },
  { text: "Cobertura, valores, UFs, porte dos municípios e crescimento, numa máquina só, com DuckDB." }],
  { x: 0.7, y: 3.25, w: 3.9, h: 1.35, fontSize: 15, color: C.text1, margin: 0, valign: "top", isTextBox: true });
s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x: 5.2, y: 3.1, w: 4.3, h: 1.6, rectRadius: 0.08,
  fill: { color: C.background2 }, line: { color: C.background2 } });
s.addText([{ text: "Parte 2: como processar e servir", options: { bold: true, breakLine: true } },
  { text: "Cluster Hadoop e Spark, data warehouse, Supabase e MongoDB, painel e 12 experimentos; mais quatro análises novas." }],
  { x: 5.4, y: 3.25, w: 3.9, h: 1.35, fontSize: 15, color: C.text1, margin: 0, valign: "top", isTextBox: true });
s.addNotes("Fonte: arquivos mensais do Portal da Transparência (CGU), um registro por parcela, com NIS, município e valor. " +
  "Segunda fonte: IBGE (população, Censo 2022, malhas, PNAD, IPCA). As três fases: Bolsa Família até out/2021, Auxílio Brasil até fev/2023, Novo Bolsa Família desde mar/2023.");

pres.addSection({ title: "Arquitetura" });
s = conteudo("Arquitetura", "Arquitetura");
figura(s, "fig22_arquitetura.png", 0.5, 1.05, 9.0, 4.05);
s.addNotes("O cluster roda em Docker Compose no PC: NameNode, ResourceManager, dois workers, History Server, PostgreSQL do catálogo Hive e o Jupyter como driver. " +
  "O mesmo compose serve no notebook (testes com 1 a 3 meses) e no PC (base inteira), porque a memória vem do .env. Na nuvem vão só os agregados e um recorte de 1 família em 3.000; o NIS nunca sai do cluster (vira id_familia, um hash com sal).");

s = conteudo("Três camadas no cluster", "Arquitetura");
cartao(s, 0.5, 1.3, 2.85, 3.2, "Bronze (HDFS)", "14 min", "1.647.824.350 linhas conferidas contra a origem\nfator de replicação 2\nhdfs fsck saudável", C.accent1);
cartao(s, 3.575, 1.3, 2.85, 3.2, "Silver (PySpark)", "152 min", "1.633.465.096 linhas\n18 contagens × 93 meses iguais à Parte 1\nachou um erro da Parte 1 (UNION ALL)", C.accent2);
cartao(s, 6.65, 1.3, 2.85, 3.2, "Gold (Spark SQL)", "196 min", "esquema estrela, 15 tabelas no Hive\n518.022 linhas município × mês sem nenhuma diferença", C.accent3);
s.addNotes("Bronze: um Parquet por base e mês, com linhagem; 94 pares em 14 minutos, 4 em paralelo. Silver: as 16 regras da limpeza reescritas em PySpark; dois executores caíram por falta de memória na gravação (um mês inteiro numa tarefa) e o Spark refez sozinho. " +
  "A validação achou um erro da Parte 1: o UNION ALL do DuckDB é posicional e desfez a troca de rótulos em 1.812 parcelas de nov/2021; corrigido com UNION ALL BY NAME. Gold: 10 min a fato, 145 min os agregados, 38 min a dinâmica.");

s = conteudo("Data warehouse em esquema estrela", "Arquitetura");
// diagrama da estrela, nativo
const fato = { x: 1.55, y: 2.55, w: 2.3, h: 1.0 };
const dims = [["dim_tempo", "IPCA e piso", 0.5, 1.25], ["dim_municipio", "porte e renda", 2.95, 1.25],
  ["dim_programa", "3 fases", 0.5, 3.95], ["dim_situacao", "junk: 5 marcas", 2.95, 3.95],
  ["dim_faixa_valor", "9 faixas", 4.1, 2.6]];
for (const [nome, desc, x, y] of dims) {
  s.addShape(pres.shapes.LINE, { x: Math.min(x + 0.9, fato.x + fato.w / 2), y: Math.min(y + 0.35, fato.y + fato.h / 2),
    w: Math.abs((x + 0.9) - (fato.x + fato.w / 2)), h: Math.abs((y + 0.35) - (fato.y + fato.h / 2)),
    flipH: (x + 0.9) > (fato.x + fato.w / 2) !== (y + 0.35) > (fato.y + fato.h / 2) ? true : false,
    line: { color: "A6A6A6", width: 1 } });
}
s.addShape(pres.shapes.ROUNDED_RECTANGLE, { ...fato, rectRadius: 0.08, fill: { color: C.text2 }, line: { color: C.text2 } });
s.addText([{ text: "fato_pagamento", options: { bold: true, breakLine: true } }, { text: "1,63 bi de parcelas" }],
  { ...fato, fontSize: 13, color: C.background1, align: "center", valign: "middle", isTextBox: true });
for (const [nome, desc, x, y] of dims) {
  s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y, w: 1.8, h: 0.7, rectRadius: 0.06, fill: { color: C.background2 },
    line: { color: C.accent1, width: 1 } });
  s.addText([{ text: nome, options: { bold: true, breakLine: true } }, { text: desc }],
    { x, y, w: 1.8, h: 0.7, fontSize: 11, color: C.text1, align: "center", valign: "middle", isTextBox: true });
}
s.addText([{ text: "10 consultas em Spark SQL", options: { bold: true, breakLine: true } },
  ...lista(["RANK em janela (C03), PERCENTILE_CONT (C04)", "GROUPING SETS para totais de região (C05, C08)",
    "junção por intervalo e soma em janela (C07)", "nos agregados: 0,5 a 10 s; na fato: 46 s a 4 min",
    "dicionário e diagrama gerados do catálogo"])],
  { x: 6.15, y: 1.25, w: 3.35, h: 3.5, fontSize: 14, color: C.text1, valign: "top", paraSpaceAfter: 6, isTextBox: true });
s.addNotes("Processo: pagamento mensal; grão: uma parcela paga a uma família num mês. Chaves substitutas nas dimensões; id_familia como dimensão degenerada; valor e valor real aditivos; meses de atraso não aditivo. " +
  "A dimensão de situação junta as 5 marcas da limpeza em 32 combinações. Agregados por município, UF e Brasil; dinâmica de entradas e saídas por janelas lag/lead.");

pres.addSection({ title: "Nuvem e painel" });
s = conteudo("Supabase × MongoDB Atlas", "Nuvem e painel");
const linhasTab = [
  ["", "Supabase (PostgreSQL 17)", "MongoDB Atlas (M0)"],
  ["Modelo", "esquema estrela, chaves estrangeiras", "documentos, UF dentro da fato, $jsonSchema"],
  ["Volume (plano grátis)", "209 MB de 500 MB", "167 MB + 32 MB de índices de 512 MB"],
  ["Carga do recorte da fato", N.carga_supabase, N.carga_mongo],
  ["Consulta em agregado", N.leve_supabase, N.leve_mongo],
  ["Consulta na fato (C10)", N.c10_supabase, N.c10_mongo],
  ["Agregado pronto", "visão materializada", "coleção com $merge"],
];
s.addTable(linhasTab.map((l, i) => l.map((t, j) => ({ text: t, options: { bold: i === 0 || j === 0,
  fill: { color: i === 0 ? "14304E" : (i % 2 ? "FFFFFF" : "EEF3F8") }, color: i === 0 ? "FFFFFF" : "1B1B1B" } }))),
  { x: 0.5, y: 1.15, w: 9.0, colW: [2.4, 3.3, 3.3], fontSize: 13, border: { type: "solid", color: "D9D9D9", pt: 0.75 },
    rowH: 0.45, valign: "middle", margin: 0.06 });
s.addText("As 10 consultas dão o mesmo resultado no Spark, no Supabase e no MongoDB, comparadas célula a célula.",
  { x: 0.5, y: 4.55, w: 9.0, h: 0.5, fontSize: 14, italic: true, color: C.text2, margin: 0, isTextBox: true });
s.addNotes("Os agregados e as dimensões vão inteiros; da fato, um recorte de 1 família em 3.000 (550 mil parcelas), sorteado pelo hash, que segue as mesmas famílias no tempo. " +
  "No Supabase, carregar a fato antes de criar as chaves estrangeiras e os índices é 3,5 vezes mais rápido (16 s contra 55 s); no MongoDB a mesma carga leva de 5 a 7 minutos com lotes de 10 mil, porque o M0 limita a vazão. Usuários só leitura no painel.");

s = conteudo("Painel no Streamlit Community Cloud", "Nuvem e painel");
figura(s, "painel_visao_geral.jpg", 0.5, 1.1, 6.3, 3.9);
s.addText([...lista(["Supabase ou MongoDB, à escolha", "filtros de período, região, UF e programa dentro da consulta",
  "fonte e tempo de cada consulta na tela", "mapa, entradas e saídas, pobreza, Auxílio Brasil", "aba de desempenho"]),
  ], { x: 7.0, y: 1.15, w: 2.5, h: 3.0, fontSize: 13, color: C.text1, valign: "top", paraSpaceAfter: 6, isTextBox: true });
s.addText("bolsa-familia-2019-2026.streamlit.app", { x: 7.0, y: 4.3, w: 2.5, h: 0.6, fontSize: 12, bold: true,
  color: C.accent1, margin: 0, isTextBox: true, hyperlink: { url: "https://bolsa-familia-2019-2026.streamlit.app" } });
s.addNotes("DEMONSTRAÇÃO AO VIVO (2 a 3 minutos): trocar a fonte de Supabase para MongoDB, filtrar a região Sul e mostrar que os números batem; abrir Análises (mapa e Auxílio Brasil) e Desempenho. " +
  "Reserva: o mesmo painel rodando no PC e publicado pelo ngrok (ngrok http 8501).");

pres.addSection({ title: "Desempenho" });
s = conteudo("Escala: tempo × tamanho dos dados", "Desempenho");
figura(s, "fig16_e1_tempo_tamanho.png", 0.5, 1.05, 6.1, 4.05);
N.e1_numeros.forEach(([valor, rotulo], i) => numero(s, 6.8, 1.05 + i * 1.35, 2.7, valor, rotulo,
  i === 0 ? C.accent1 : C.text2));
s.addNotes(N.e1_notas);

s = conteudo("O que cada técnica poupa", "Desempenho");
figura(s, "fig20_tecnicas.png", 0.5, 1.05, 6.4, 4.05);
N.tecnicas_numeros.forEach(([valor, rotulo], i) => numero(s, 7.05, 1.05 + i * 1.35, 2.45, valor, rotulo,
  i === 0 ? C.accent1 : C.text2));
s.addNotes(N.tecnicas_notas);

s = conteudo("Spark × bancos na nuvem", "Desempenho");
figura(s, "fig19_e10_bancos.png", 0.5, 1.05, 9.0, 3.45);
s.addText(N.e10_texto, { x: 0.5, y: 4.55, w: 9.0, h: 0.55, fontSize: 14, color: C.text1, margin: 0, isTextBox: true });
s.addNotes(N.e10_notas);

pres.addSection({ title: "Resultados" });
s = conteudo("Mais famílias e valor real maior", "Resultados");
figura(s, "fig10_familias_e_valor_real.png", 0.5, 1.05, 5.9, 4.05);
numero(s, 6.7, 1.2, 2.8, "6.559 → 9.641", "famílias por 100 mil habitantes, 2019 → 2024", C.accent1);
numero(s, 6.7, 2.55, 2.8, "R$ 267 → 721", "por família, em reais de set/2026 (Bolsa Família → Novo Bolsa Família)", C.accent3);
s.addNotes("A cobertura subiu com o Auxílio Brasil (3,27 mi de famílias em jan/2022) e caiu devagar desde 2024 (8.783 em 2026). " +
  "Corrigido pelo IPCA, o Novo Bolsa Família paga 2,7 vezes o Bolsa Família, e não 3,5 vezes como os valores nominais sugerem; dentro do Bolsa Família o valor real caiu de ~R$ 280 para ~R$ 240 sem reajuste.");

s = conteudo("A saída de julho de 2025", "Resultados");
figura(s, "fig11_entradas_e_saidas.png", 0.5, 1.05, 9.0, 2.8);
numero(s, 0.5, 3.85, 2.9, "1,27 milhão", "de famílias saíram em jul/2025", C.accent2);
numero(s, 3.55, 3.85, 2.9, "27,4%", "da faixa de R$ 200 a 399 saiu (551 mil)", C.accent2);
numero(s, 6.6, 3.85, 2.9, "3,4%", "da faixa de R$ 600 a 799 saiu", C.text2);
s.addNotes("Seguindo cada família mês a mês (janelas lag/lead): 29 milhões de entradas e 24 milhões de saídas desde 2019. " +
  "Em jul/2025 acabou o prazo da Regra de Proteção (metade do benefício por até 24 meses): o MDS informou ~1 milhão de saídas, 536 mil por fim do prazo e 385 mil por renda acima de R$ 759 per capita. A faixa de R$ 200 a 399 respondeu por 43% das saídas.");

s = conteudo("Cobertura × pobreza", "Resultados");
figura(s, "fig13_cobertura_pobreza_uf.png", 0.5, 1.05, 5.9, 4.05);
numero(s, 6.7, 1.2, 2.8, "36,5 × 36,4", "famílias atendidas por 100 pobres: Nordeste × Sul (2024)", C.accent1);
numero(s, 6.7, 2.55, 2.8, "0,86", "correlação de Spearman entre cobertura municipal e moradores com até 1/4 de salário mínimo", C.text2);
s.addNotes("O Nordeste atende 3,4 vezes mais famílias por habitante que o Sul, mas tem 3,4 vezes mais pessoas pobres: por pobre, as regiões quase se igualam (36,5 no Nordeste, 36,4 no Sul, 37,1 no Sudeste). " +
  "O Norte é a exceção (33,8), com Roraima, Acre e Amapá abaixo das UFs do Nordeste de mesma pobreza.");

s = conteudo("Auxílio Brasil: o que falta na base", "Resultados");
figura(s, "fig14_auxilio_brasil_base_x_oficial.png", 0.5, 1.05, 5.9, 4.05);
numero(s, 6.7, 1.2, 2.8, "48%", "do total divulgado falta na base em jan e fev/2022 (benefício extraordinário)", C.accent2);
numero(s, 6.7, 2.55, 2.8, "34 a 38%", "faltam de ago/2022 a jan/2023, com o piso de R$ 600", C.accent2);
numero(s, 6.7, 3.9, 2.8, "R$ 3,26 bi", "na base em nov/2021, contra R$ 3,25 bi divulgados", C.text2);
s.addNotes("Montei uma tabela com os totais divulgados pelo governo, com a fonte de cada número (7 dos 16 meses). Em nov/2021, antes do benefício extraordinário, bate. " +
  "Depois falta quase metade: a base do Portal não traz o extraordinário na maior parte dos meses, só em jul/2022. As famílias batem (17,3 mi na base contra 18 mi em fev/2022).");

pres.addSection({ title: "Conclusão" });
s = pres.addSlide({ masterName: "FECHO", sectionTitle: "Conclusão" });
s.addText("Conclusões", { placeholder: "title" });
s.addText(lista(N.conclusoes), { x: 0.6, y: 1.35, w: 8.8, h: 3.6, fontSize: 17, color: C.background1, valign: "top",
  paraSpaceAfter: 10, isTextBox: true });
s.addNotes(N.conclusoes_notas);

(async () => {
  await pres.writeFile({ fileName: SAIDA });
  await aplicarTema(SAIDA, THEME);
  console.log("slides gravados em", SAIDA);
})();
