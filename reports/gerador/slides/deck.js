// Slides da apresentação (15 minutos): node deck.js  ->  reports/apresentacao.pptx
// Os números e as séries dos gráficos vêm de numeros.json (gerado por numeros.py a partir da gold e dos experimentos).
// Os gráficos são nativos do PowerPoint, então dá para clicar e ver os dados no próprio arquivo.
const fs = require("fs");
const path = require("path");
const pptxgen = require("pptxgenjs");
const { aplicarTema } = require("./tema.js");

const RAIZ = path.resolve(__dirname, "../../..");
const FIG = process.env.FIGURAS_DIR || path.join(RAIZ, "reports", "figuras");
const SAIDA = process.env.SLIDES_SAIDA || path.join(RAIZ, "reports", "apresentacao.pptx");
const N = JSON.parse(fs.readFileSync(path.join(__dirname, "numeros.json"), "utf8"));

const THEME = {
  name: "Bolsa Familia 2019 a 2026",
  headFontFace: "Segoe UI Semibold",
  bodyFontFace: "Segoe UI",
  colors: {
    dk1: "1F2933", lt1: "FFFFFF", dk2: "16324F", lt2: "F3F5F8",
    accent1: "257DE0", accent2: "F47230", accent3: "00A383", accent4: "B8901F", accent5: "9AA5B1", accent6: "A0673A",
    hlink: "257DE0", folHlink: "16324F",
  },
};
// cores em hex para os lugares que só aceitam hex (gráficos, linhas)
const COR = {
  tinta: "1F2933", tinta2: "52606D", apagado: "8A96A3", cinza: "B4BDC7", linha: "E3E8ED", fundo: "F3F5F8",
  azul: "257DE0", laranja: "F47230", verde: "00A383", escuro: "16324F", claroNoEscuro: "C9D6E3",
  bronze: "A0673A", prata: "6F7D8C", ouro: "B8901F",
};
const FASE = { "Bolsa Família": COR.azul, "Auxílio Brasil": COR.laranja, "Novo Bolsa Família": COR.verde };
const FONTE = "+mn-lt";  // fonte do corpo do tema, nos gráficos

const pres = new pptxgen();
pres.layout = "LAYOUT_16x9"; // 10 x 5.625 pol.
pres.theme = { headFontFace: THEME.headFontFace, bodyFontFace: THEME.bodyFontFace };
pres.author = "Gustavo Conte";
pres.title = "Bolsa Família, Auxílio Brasil e Novo Bolsa Família (2019 a 2026)";
const C = pres.SchemeColor;

// ---------------------------------------------------------------------------------------------------------------
// Layouts: capa e fecho escuros, conteúdo claro com o nome da seção acima do título
// ---------------------------------------------------------------------------------------------------------------
pres.defineSlideMaster({
  title: "CAPA",
  background: { color: COR.escuro },
  objects: [
    { placeholder: { options: { name: "title", type: "title", x: 0.6, y: 0.9, w: 6.2, h: 2.1, fontSize: 34,
      color: C.background1, fontFace: "+mj-lt", align: "left", valign: "bottom", margin: 0 }, text: "" } },
    { placeholder: { options: { name: "subtitulo", type: "body", x: 0.6, y: 3.2, w: 6.2, h: 0.95, fontSize: 16,
      color: "D5DEE8", valign: "top", margin: 0 }, text: "" } },
    { placeholder: { options: { name: "autor", type: "body", x: 0.6, y: 4.75, w: 8.8, h: 0.4, fontSize: 11,
      color: "AFC0D3", valign: "top", margin: 0 }, text: "" } },
  ],
});
pres.defineSlideMaster({
  title: "CONTEUDO",
  background: { color: "FFFFFF" },
  slideNumber: { x: 8.95, y: 5.2, w: 0.5, h: 0.25, fontSize: 9, color: COR.apagado, align: "right" },
  objects: [
    { placeholder: { options: { name: "secao", type: "body", x: 0.55, y: 0.27, w: 6, h: 0.27, fontSize: 10.5,
      bold: true, color: C.accent1, charSpacing: 1.5, margin: 0, valign: "middle" }, text: "" } },
    { placeholder: { options: { name: "title", type: "title", x: 0.55, y: 0.55, w: 8.9, h: 0.8, fontSize: 24,
      color: C.text1, fontFace: "+mj-lt", align: "left", valign: "top", margin: 0 }, text: "" } },
    { line: { x: 0.55, y: 5.12, w: 8.9, h: 0, line: { color: COR.linha, width: 0.75 } } },
    { text: { text: "Bolsa Família 2019 a 2026 - Gustavo Conte - UTFPR Santa Helena", options: { x: 0.55, y: 5.2,
      w: 6, h: 0.25, fontSize: 9, color: COR.apagado, margin: 0 } } },
  ],
});
pres.defineSlideMaster({
  title: "FECHO",
  background: { color: COR.escuro },
  slideNumber: { x: 8.95, y: 5.2, w: 0.5, h: 0.25, fontSize: 9, color: "8FA3B8", align: "right" },
  objects: [
    { placeholder: { options: { name: "title", type: "title", x: 0.6, y: 0.45, w: 8.8, h: 0.7, fontSize: 30,
      color: C.background1, fontFace: "+mj-lt", align: "left", margin: 0 }, text: "" } },
  ],
});

// ---------------------------------------------------------------------------------------------------------------
// Peças
// ---------------------------------------------------------------------------------------------------------------
function conteudo(secao, titulo, nomeSecao) {
  const s = pres.addSlide({ masterName: "CONTEUDO", sectionTitle: nomeSecao });
  s.addText(secao.toUpperCase(), { placeholder: "secao" });
  s.addText(titulo, { placeholder: "title" });
  return s;
}

function texto(slide, t, x, y, w, h, extra = {}) {
  slide.addText(t, { x, y, w, h, fontSize: 12, color: COR.tinta2, margin: 0, valign: "top", isTextBox: true, ...extra });
}

function numero(slide, x, y, w, valor, rotulo, cor = COR.azul, tam = 26) {
  slide.addText(valor, { x, y, w, h: 0.5, fontSize: tam, color: cor, fontFace: "+mj-lt", margin: 0, valign: "bottom",
    isTextBox: true });
  slide.addText(rotulo, { x, y: y + 0.54, w, h: 0.62, fontSize: 11.5, color: COR.tinta2, margin: 0, valign: "top",
    isTextBox: true });
}

function cartao(slide, x, y, w, h, fill = COR.fundo, borda = null) {
  slide.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y, w, h, rectRadius: 0.08, fill: { color: fill },
    line: borda ? { color: borda, width: 1.25 } : { color: fill, width: 0 } });
}

function seta(slide, x, y, w, cor = COR.apagado) {
  slide.addShape(pres.shapes.LINE, { x, y, w, h: 0, line: { color: cor, width: 1.5, endArrowType: "triangle" } });
}

function imagem(slide, arquivo, x, y, wMax, hMax) {
  const tam = N.tamanhos[arquivo];
  if (!tam) {
    texto(slide, `figura pendente: ${arquivo}`, x, y, wMax, hMax, { align: "center", valign: "middle" });
    return { w: wMax, h: hMax };
  }
  let w = wMax, h = wMax * tam[1] / tam[0];
  if (h > hMax) { h = hMax; w = hMax * tam[0] / tam[1]; }
  slide.addImage({ path: path.join(FIG, arquivo), x, y, w, h, altText: arquivo.replace(/_/g, " ").replace(/\.\w+$/, "") });
  return { w, h };
}

// opções comuns dos gráficos (um objeto novo a cada chamada: a pptxgenjs altera o objeto que recebe)
function base(extra) {
  return {
    catAxisLabelFontSize: 11, catAxisLabelColor: COR.tinta2, catAxisLabelFontFace: FONTE, catAxisLineShow: false,
    valAxisLabelFontSize: 10, valAxisLabelColor: COR.apagado, valAxisLabelFontFace: FONTE, valAxisLineShow: false,
    valGridLine: { color: COR.linha, size: 0.75 }, catGridLine: { style: "none" },
    dataLabelFontSize: 11, dataLabelColor: COR.tinta, dataLabelFontFace: FONTE,
    legendFontSize: 11, legendFontFace: FONTE, legendColor: COR.tinta2, showLegend: false,
    ...extra,
  };
}

// "0","0" mostra 711 como 71,1 e "0","00" mostra 123 como 1,23, com vírgula em qualquer PowerPoint
const UMA_CASA = v => Math.round(v * 10), DUAS_CASAS = v => Math.round(v * 100);
const MILHAR = '[>=1000]#"."##0;0';

function br(x, casas = 0) {
  return x.toLocaleString("pt-BR", { minimumFractionDigits: casas, maximumFractionDigits: casas });
}

const linhaDoTempo = N.serie_mes;
const rotulosAno = linhaDoTempo.map(m => m.periodo.slice(0, 4));

// ---------------------------------------------------------------------------------------------------------------
// 1. Capa
// ---------------------------------------------------------------------------------------------------------------
pres.addSection({ title: "Abertura" });
let s = pres.addSlide({ masterName: "CAPA", sectionTitle: "Abertura" });
s.addText("Bolsa Família, Auxílio Brasil e Novo Bolsa Família", { placeholder: "title" });
s.addText("1,65 bilhão de pagamentos de 2019 a 2026, do Portal da Transparência até o painel", { placeholder: "subtitulo" });
s.addText("Gustavo Conte - Introdução a Big Data e Data Analytics - UTFPR Santa Helena - dezembro de 2026",
  { placeholder: "autor" });
s.addText("As três fases do programa", { x: 7.15, y: 0.72, w: 2.3, h: 0.28, fontSize: 10.5, bold: true,
  color: "AFC0D3", margin: 0, isTextBox: true });
[["Bolsa Família", "jan/2019 a out/2021"], ["Auxílio Brasil", "nov/2021 a fev/2023"],
  ["Novo Bolsa Família", "mar/2023 a set/2026"]].forEach(([nome, datas], i) => {
  const y = 1.05 + i * 0.97;
  s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x: 7.15, y, w: 2.3, h: 0.82, rectRadius: 0.08, fill: { color: FASE[nome] },
    line: { color: FASE[nome], width: 0 } });
  s.addText([{ text: nome, options: { bold: true, fontSize: 14, breakLine: true } }, { text: datas, options: { fontSize: 11 } }],
    { x: 7.3, y, w: 2.05, h: 0.82, color: "FFFFFF", valign: "middle", margin: 0, isTextBox: true });
});
s.addNotes("Começo pela pergunta do trabalho: quantas famílias o programa atendeu em cada município e quanto pagou, " +
  "de 2019 a 2026, passando pelas três fases. Na Parte 1 fiz isso numa máquina só, e na Parte 2 levei a mesma base " +
  "para um cluster, montei um data warehouse, publiquei na nuvem e medi quanto custa cada escolha.");

// ---------------------------------------------------------------------------------------------------------------
// 2. A base
// ---------------------------------------------------------------------------------------------------------------
s = conteudo("A base", "Quantas famílias o programa atendeu e quanto pagou", "Abertura");
[["1,65 bi", "pagamentos, uma linha por parcela paga"], ["93 meses", "de janeiro de 2019 a setembro de 2026"],
  ["5.570", "municípios, com população e renda do IBGE"], ["183 GB", "de CSV, que viraram 15,9 GB em Parquet"]]
  .forEach(([v, r], i) => numero(s, 0.55 + i * 2.25, 1.45, 2.05, v, r, i === 0 ? COR.azul : COR.escuro, 28));
texto(s, "As três fases, na proporção dos meses", 0.55, 3.08, 6, 0.28, { fontSize: 11, bold: true, color: COR.tinta2 });
let x = 0.55;
[["Bolsa Família", 34, "jan/2019 a out/2021"], ["Auxílio Brasil", 16, "nov/2021 a fev/2023"],
  ["Novo Bolsa Família", 43, "mar/2023 a set/2026"]].forEach(([nome, meses, datas]) => {
  const w = 8.9 * meses / 93 - 0.04;
  s.addShape(pres.shapes.RECTANGLE, { x, y: 3.42, w, h: 0.5, fill: { color: FASE[nome] }, line: { color: FASE[nome], width: 0 } });
  s.addText(nome, { x: x + 0.1, y: 3.42, w: w - 0.2, h: 0.5, fontSize: 12.5, bold: true, color: "FFFFFF", valign: "middle",
    margin: 0, isTextBox: true });
  texto(s, `${datas}, ${meses} meses`, x, 3.98, w, 0.28, { fontSize: 10.5 });
  x += w + 0.04;
});
texto(s, "Na Parte 1, a coleta, a limpeza e a análise foram feitas numa máquina, com DuckDB. Na Parte 2, a mesma base " +
  "passou por um cluster Spark, virou um data warehouse e foi para dois bancos na nuvem.", 0.55, 4.45, 8.9, 0.55,
  { fontSize: 11.5 });
s.addNotes("A base são os pagamentos mensais do Portal da Transparência: cada linha é uma parcela paga a uma família " +
  "num mês, com o NIS, o município e o valor. São 1,65 bilhão de linhas em 93 meses. A segunda fonte é o IBGE, com " +
  "população, renda, pobreza e o IPCA para corrigir os valores. O programa mudou de nome duas vezes, e as três fases " +
  "aparecem nessa barra.");

// ---------------------------------------------------------------------------------------------------------------
// 3. O caminho dos dados
// ---------------------------------------------------------------------------------------------------------------
pres.addSection({ title: "Arquitetura" });
s = conteudo("Arquitetura", "O caminho dos dados, da fonte até o painel", "Arquitetura");
const etapas = [
  ["Portal da Transparência", "94 arquivos mensais em CSV, 183 GB", COR.prata],
  ["Bronze no HDFS", "1,65 bi de linhas, conferidas contra a origem", COR.bronze],
  ["Silver em PySpark", "1,63 bi de linhas limpas, em Parquet por ano e mês", COR.prata],
  ["Gold em Spark SQL", "esquema estrela com 15 tabelas no Hive", COR.ouro],
  ["Supabase e MongoDB", "agregados inteiros e um recorte da fato", COR.azul],
  ["Painel no Streamlit", "lê os dois bancos, com filtros na consulta", COR.verde],
];
const bw = 1.3, bg = 0.22;
etapas.forEach(([nome, desc, cor], i) => {
  const bx = 0.55 + i * (bw + bg);
  cartao(s, bx, 1.5, bw, 1.6, "FFFFFF", cor);
  s.addText(nome, { x: bx + 0.1, y: 1.58, w: bw - 0.2, h: 0.55, fontSize: 12, bold: true, color: COR.tinta, valign: "top",
    margin: 0, isTextBox: true });
  s.addText(desc, { x: bx + 0.1, y: 2.15, w: bw - 0.2, h: 0.9, fontSize: 10.5, color: COR.tinta2, valign: "top",
    margin: 0, isTextBox: true });
  if (i < etapas.length - 1) seta(s, bx + bw + 0.02, 2.3, bg - 0.04);
});
cartao(s, 0.55 + (bw + bg), 3.35, 3 * bw + 2 * bg, 1.55, COR.fundo);
s.addText([{ text: "Cluster em Docker Compose no PC", options: { bold: true, color: COR.tinta, breakLine: true } },
  { text: "HDFS e YARN com 2 workers, Spark 4.0.5 e Hadoop 3.4.3, 4 executores de 2 núcleos e 1 GB. O NIS nunca sai " +
    "daqui: na gold ele vira o id_familia, um hash com sal.", options: { color: COR.tinta2 } }],
  { x: 0.55 + (bw + bg) + 0.15, y: 3.45, w: 3 * bw + 2 * bg - 0.3, h: 1.35, fontSize: 11.5, valign: "top", margin: 0,
    isTextBox: true, paraSpaceAfter: 4 });
cartao(s, 0.55 + 4 * (bw + bg), 3.35, 2 * bw + bg, 1.55, COR.fundo);
s.addText([{ text: "Nuvem, planos grátis", options: { bold: true, color: COR.tinta, breakLine: true } },
  { text: "Os dois em São Paulo, e o painel entra com usuários só de leitura.", options: { color: COR.tinta2 } }],
  { x: 0.55 + 4 * (bw + bg) + 0.15, y: 3.45, w: 2 * bw + bg - 0.3, h: 1.35, fontSize: 11.5, valign: "top", margin: 0,
    isTextBox: true, paraSpaceAfter: 4 });
texto(s, "Parte 1: baixado, convertido e limpo com DuckDB", 0.55, 3.45, bw, 1.3, { fontSize: 10.5, color: COR.apagado });
s.addNotes("Os dados saem do Portal, entram no HDFS como bronze, sem mudar nada, só com as colunas de origem e data " +
  "de ingestão. O Spark limpa e grava a silver em Parquet, particionada por ano e mês. A gold é o data warehouse em " +
  "esquema estrela. Da gold, uma parte vai para o Supabase e o MongoDB, e o painel lê esses bancos. Tudo até a gold " +
  "roda no cluster em Docker no meu PC.");

// ---------------------------------------------------------------------------------------------------------------
// 4. As três camadas
// ---------------------------------------------------------------------------------------------------------------
s = conteudo("Arquitetura", "Cada camada foi conferida contra a Parte 1", "Arquitetura");
[["Bronze no HDFS", "14 min", ["1.647.824.350 linhas conferidas contra a origem", "2 cópias de cada bloco nos dois DataNodes", "fsck sem nenhum bloco faltando"], COR.bronze],
  ["Silver em PySpark", "152 min", ["as 16 regras da limpeza da Parte 1", "18 contagens por mês batendo nos 93 meses", "achou um erro da Parte 1 (UNION ALL)"], COR.prata],
  ["Gold em Spark SQL", "196 min", ["fato, 5 dimensões e 9 agregados", "agregado de município e mês igual ao da Parte 1", "518.022 linhas sem nenhuma diferença"], COR.ouro]]
  .forEach(([nome, tempo, linhas, cor], i) => {
    const cx = 0.55 + i * 3.02;
    cartao(s, cx, 1.5, 2.86, 3.4, COR.fundo);
    s.addShape(pres.shapes.RECTANGLE, { x: cx, y: 1.5, w: 2.86, h: 0.09, fill: { color: cor }, line: { color: cor, width: 0 } });
    s.addText(nome, { x: cx + 0.2, y: 1.72, w: 2.5, h: 0.35, fontSize: 14, bold: true, color: COR.tinta, margin: 0,
      isTextBox: true });
    s.addText(tempo, { x: cx + 0.2, y: 2.1, w: 2.5, h: 0.6, fontSize: 30, color: cor, fontFace: "+mj-lt", margin: 0,
      isTextBox: true });
    s.addText(linhas.map((t, k) => ({ text: t, options: { bullet: true, breakLine: k < linhas.length - 1 } })),
      { x: cx + 0.2, y: 2.85, w: 2.5, h: 1.9, fontSize: 12, color: COR.tinta2, valign: "top", margin: 0,
        paraSpaceAfter: 6, isTextBox: true });
  });
s.addNotes("A bronze levou 14 minutos para os 94 pares de base e mês, com 4 em paralelo, e cada mês tem a contagem " +
  "conferida contra o arquivo de origem. A silver reescreve em PySpark as regras de limpeza da Parte 1 e levou 152 " +
  "minutos em lotes de 3 meses. Comparando as contagens com a Parte 1, achei um erro dela: o UNION ALL do DuckDB junta " +
  "as colunas pela posição e desfazia a troca dos rótulos em novembro de 2021. A gold levou 196 minutos e o agregado de " +
  "município e mês bate com o da Parte 1.");

// ---------------------------------------------------------------------------------------------------------------
// 5. Data warehouse
// ---------------------------------------------------------------------------------------------------------------
s = conteudo("Data warehouse", "A gold é um esquema estrela com uma linha por parcela", "Arquitetura");
const fato = { x: 1.95, y: 2.75, w: 2.2, h: 0.95 };
const dims = [["dim_tempo", "mês, IPCA e piso", 0.55, 1.5], ["dim_municipio", "UF, porte e renda", 3.55, 1.5],
  ["dim_programa", "as 3 fases", 0.55, 4.1], ["dim_situacao", "5 marcas da limpeza", 3.55, 4.1],
  ["dim_faixa_valor", "9 faixas de valor", 4.4, 2.82]];
for (const [, , dx, dy] of dims) {
  const x1 = dx + 0.9, y1 = dy + 0.33, x2 = fato.x + fato.w / 2, y2 = fato.y + fato.h / 2;
  s.addShape(pres.shapes.LINE, { x: Math.min(x1, x2), y: Math.min(y1, y2), w: Math.abs(x1 - x2), h: Math.abs(y1 - y2),
    flipH: (x1 > x2) !== (y1 > y2), line: { color: COR.cinza, width: 1.25 } });
}
s.addShape(pres.shapes.ROUNDED_RECTANGLE, { ...fato, rectRadius: 0.08, fill: { color: COR.escuro }, line: { color: COR.escuro, width: 0 } });
s.addText([{ text: "fato_pagamento", options: { bold: true, breakLine: true, fontSize: 13 } },
  { text: "1,63 bi de parcelas", options: { fontSize: 11 } }],
  { ...fato, color: "FFFFFF", align: "center", valign: "middle", margin: 0, isTextBox: true });
for (const [nome, desc, dx, dy] of dims) {
  s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x: dx, y: dy, w: 1.8, h: 0.66, rectRadius: 0.08, fill: { color: "FFFFFF" },
    line: { color: COR.azul, width: 1.25 } });
  s.addText([{ text: nome, options: { bold: true, breakLine: true } }, { text: desc }],
    { x: dx, y: dy, w: 1.8, h: 0.66, fontSize: 10.5, color: COR.tinta, align: "center", valign: "middle", margin: 0,
      isTextBox: true });
}
cartao(s, 6.45, 1.5, 3.0, 3.4, COR.fundo);
s.addText("10 consultas sobre a gold", { x: 6.65, y: 1.65, w: 2.6, h: 0.35, fontSize: 13, bold: true, color: COR.tinta,
  margin: 0, isTextBox: true });
const consultas = ["famílias por 100 mil habitantes por fase", "ranking das UFs por cobertura", "entradas e saídas de famílias por mês",
  "cobertura contra pobreza por UF", "Auxílio Brasil contra os totais oficiais"];
s.addText(consultas.map((t, k) => ({ text: t, options: { bullet: true, breakLine: k < consultas.length - 1 } })),
  { x: 6.65, y: 2.08, w: 2.65, h: 2.0, fontSize: 11.5, color: COR.tinta2, valign: "top", margin: 0, paraSpaceAfter: 5,
    isTextBox: true });
texto(s, "Nos agregados elas levam de 0,5 a 10 s, e na fato, de 46 s a 4 min.", 6.65, 4.2, 2.6, 0.6,
  { fontSize: 11, color: COR.tinta });
s.addNotes("O processo de negócio é o pagamento mensal, e o grão é uma parcela paga a uma família num mês. A fato " +
  "guarda as chaves substitutas das cinco dimensões, o id_familia como dimensão degenerada, o valor e o valor real, " +
  "que são aditivos, e os meses de atraso, que não são. A dimensão de situação junta as 5 marcas da limpeza em 32 " +
  "combinações. Em cima disso escrevi 10 consultas, que voltam no Supabase, no MongoDB e nos testes de desempenho.");

// ---------------------------------------------------------------------------------------------------------------
// 6. Supabase e MongoDB
// ---------------------------------------------------------------------------------------------------------------
pres.addSection({ title: "Nuvem e painel" });
s = conteudo("Nuvem", "Os dois bancos dão o mesmo resultado, mas o Supabase carrega e consulta mais rápido", "Nuvem e painel");
const faixa = t => {
  const v = ["C07", "C09", "C10"].map(c => N.e10[c][t]);
  return `${br(Math.min(...v), 2)} a ${br(Math.max(...v), 2)} s`;
};
[["Supabase", "PostgreSQL 17, esquema estrela com chaves estrangeiras", COR.azul,
  [["Espaço usado no plano grátis", "209 de 500 MB"], ["Carga do recorte da fato (COPY)", `${br(N.carga.Supabase)} s`],
    ["Consultas na fato do recorte", faixa("Supabase")]]],
  ["MongoDB Atlas", "documentos, com a UF e a região dentro de cada parcela", COR.verde,
    [["Espaço usado no plano grátis", "199 de 512 MB"], ["Carga do recorte da fato (insert_many)", `${br(N.carga.MongoDB / 60, 1)} min`],
      ["Consultas na fato do recorte", faixa("MongoDB")]]]]
  .forEach(([nome, modelo, cor, linhas], i) => {
    const cx = 0.55 + i * 4.55;
    cartao(s, cx, 1.5, 4.35, 2.95, COR.fundo);
    s.addShape(pres.shapes.RECTANGLE, { x: cx, y: 1.5, w: 0.09, h: 2.95, fill: { color: cor }, line: { color: cor, width: 0 } });
    s.addText(nome, { x: cx + 0.3, y: 1.62, w: 3.9, h: 0.38, fontSize: 16, bold: true, color: COR.tinta, margin: 0,
      isTextBox: true });
    texto(s, modelo, cx + 0.3, 2.0, 3.9, 0.3, { fontSize: 11 });
    linhas.forEach(([rot, val], k) => {
      const ly = 2.45 + k * 0.62;
      texto(s, rot, cx + 0.3, ly, 2.2, 0.5, { fontSize: 11, valign: "middle" });
      s.addText(val, { x: cx + 2.2, y: ly, w: 2.0, h: 0.5, fontSize: 15, color: cor, fontFace: "+mj-lt", align: "right",
        valign: "middle", margin: 0, isTextBox: true });
    });
  });
texto(s, "Na nuvem vão os agregados inteiros e um recorte de 1 família em 3.000 (550 mil parcelas). As 10 consultas " +
  "dão o mesmo resultado no Spark, no Supabase e no MongoDB, comparadas célula a célula.", 0.55, 4.6, 8.9, 0.45,
  { fontSize: 11.5, color: COR.tinta });
s.addNotes("Os planos grátis têm 500 MB no Supabase e 512 MB no MongoDB, e a fato inteira tem 17,6 GB, então mandei " +
  "os agregados inteiros e um recorte sorteado pelo hash da família, o mesmo nos dois bancos. No Supabase a carga com " +
  "COPY levou 55 segundos, e no MongoDB, com insert_many em lotes de 10 mil, uns 5 minutos, porque o M0 limita a " +
  "vazão. No MongoDB a fato é desnormalizada, com a UF e a região dentro do documento, porque quase toda consulta " +
  "agrupa por elas.");

// ---------------------------------------------------------------------------------------------------------------
// 7. Painel
// ---------------------------------------------------------------------------------------------------------------
s = conteudo("Painel", "O painel lê o Supabase ou o MongoDB, com os filtros dentro da consulta", "Nuvem e painel");
const tela = imagem(s, "painel_visao_geral.jpg", 0.55, 1.5, 5.9, 3.45);
s.addShape(pres.shapes.RECTANGLE, { x: 0.55, y: 1.5, w: tela.w, h: tela.h, fill: { color: "FFFFFF", transparency: 100 },
  line: { color: COR.linha, width: 0.75 } });
s.addText("Demonstração ao vivo", { x: 6.75, y: 1.5, w: 2.7, h: 0.4, fontSize: 16, bold: true, color: COR.tinta,
  margin: 0, isTextBox: true });
const painel = ["troco a fonte e os números continuam iguais", "filtro por período, região, UF e programa",
  "cada gráfico mostra o banco e o tempo da consulta"];
s.addText(painel.map((t, k) => ({ text: t, options: { bullet: true, breakLine: k < painel.length - 1 } })),
  { x: 6.75, y: 2.0, w: 2.7, h: 1.9, fontSize: 12, color: COR.tinta2, valign: "top", margin: 0, paraSpaceAfter: 6,
    isTextBox: true });
s.addText("bolsa-familia-2019-2026.streamlit.app", { x: 6.75, y: 4.3, w: 2.7, h: 0.5, fontSize: 11.5, bold: true,
  color: COR.azul, margin: 0, isTextBox: true, hyperlink: { url: "https://bolsa-familia-2019-2026.streamlit.app" } });
s.addNotes("Aqui eu abro o painel e mostro ao vivo, uns 2 ou 3 minutos. Troco a fonte de Supabase para MongoDB, " +
  "filtro a região Sul e mostro que os números batem, depois abro as análises, com o mapa e o Auxílio Brasil, e a aba " +
  "de desempenho. Se a internet falhar, uso o mesmo painel rodando no PC pelo ngrok.");

// ---------------------------------------------------------------------------------------------------------------
// 8. E1: até onde cada ferramenta chegou
// ---------------------------------------------------------------------------------------------------------------
pres.addSection({ title: "Desempenho" });
s = conteudo("Desempenho", N.e1_titulo, "Desempenho");
const alc = N.e1_alcance;
texto(s, "Maior parte da base em que cada ferramenta terminou o mesmo agregado (milhões de linhas)", 0.55, 1.45, 5.6, 0.3,
  { fontSize: 11, bold: true });
s.addChart(pres.charts.BAR, [{ name: "milhões de linhas", labels: alc.map(a => `${a.motor} (${a.fracao})`),
  values: alc.map(a => Math.round(a.mi)) }], base({
  x: 0.45, y: 1.75, w: 5.8, h: 3.2, barDir: "bar", catAxisOrientation: "maxMin", barGapWidthPct: 45,
  chartColors: alc.map(a => (a.motor === "Spark no YARN" ? COR.azul : COR.cinza)),
  showValue: true, dataLabelPosition: "outEnd", dataLabelFormatCode: '[>=1000]#"."##0" mi";0" mi"', dataLabelFontSize: 12,
  catAxisLabelFontSize: 12, catAxisLabelColor: COR.tinta, valAxisHidden: true, valGridLine: { style: "none" },
  valAxisMinVal: 0, valAxisMaxVal: Math.max(...alc.map(a => a.mi)) * 1.25,
}));
const yarn = alc.find(a => a.motor === "Spark no YARN"), duck = alc.find(a => a.motor === "DuckDB");
numero(s, 6.75, 1.5, 2.7, `${br(yarn.segundos / 60)} min`, "para o Spark no YARN agregar a base inteira, 1,63 bilhão de linhas");
numero(s, 6.75, 2.8, 2.7, `${br(duck.segundos)} s`, `para o DuckDB com ${br(duck.mi)} milhões de linhas, o mais rápido até onde coube na memória`, COR.escuro);
texto(s, "O pandas, o DuckDB e o Spark local pararam por falta de memória.", 6.75, 4.2, 2.7, 0.7,
  { fontSize: 11.5, color: COR.tinta });
s.addNotes(N.e1_notas);

// ---------------------------------------------------------------------------------------------------------------
// 9. Técnicas
// ---------------------------------------------------------------------------------------------------------------
s = conteudo("Desempenho", "Não refazer trabalho foi o que mais economizou tempo", "Desempenho");
const tec = N.tecnicas;
texto(s, "Quantas vezes mais rápido com a técnica (mediana sem a técnica dividida pela mediana com ela)", 0.55, 1.45,
  6.2, 0.3, { fontSize: 11, bold: true });
s.addChart(pres.charts.BAR, [{ name: "vezes mais rápido (x10)", labels: tec.map(t => t.tecnica), values: tec.map(t => UMA_CASA(t.vezes)) }],
  base({
    x: 0.45, y: 1.75, w: 6.3, h: 3.3, barDir: "bar", catAxisOrientation: "maxMin", barGapWidthPct: 35,
    chartColors: tec.map((t, i) => (i === 0 ? COR.azul : COR.cinza)),
    showValue: true, dataLabelPosition: "outEnd", dataLabelFormatCode: '0","0"×"', dataLabelFontSize: 11.5,
    catAxisLabelFontSize: 11.5, catAxisLabelColor: COR.tinta, valAxisHidden: true, valGridLine: { style: "none" },
    valAxisMinVal: 0, valAxisMaxVal: UMA_CASA(tec[0].vezes) * 1.18,
  }));
const top = tec[0];
numero(s, 7.0, 1.5, 2.45, `${br(top.sem)} s para ${br(top.com)} s`, "a mesma consulta (C10) no Spark, lendo o agregado pronto em vez da fato", COR.azul, 22);
texto(s, "O cache e a partição por mês quase não mudaram o tempo: o Parquet já pula, pelas estatísticas de cada " +
  "arquivo, os meses que o filtro não pede.", 7.0, 2.95, 2.45, 1.9, { fontSize: 11.5, color: COR.tinta });
s.addNotes(N.tecnicas_notas);

// ---------------------------------------------------------------------------------------------------------------
// 10. Bancos e Spark nas consultas
// ---------------------------------------------------------------------------------------------------------------
s = conteudo("Desempenho", "Nos agregados, os bancos respondem no tempo da rede", "Desempenho");
const cons = [["C01", "Agregado (C01)"], ["C07", "Fato, 2 meses (C07)"], ["C10", "Fato inteira (C10)"]];
const motores = [["Spark SQL", "Spark SQL, no PC", COR.cinza], ["Supabase", "Supabase", COR.azul], ["MongoDB", "MongoDB Atlas", COR.verde]];
texto(s, "Tempo de cada consulta no recorte, visto pelo cliente (segundos, mediana de 4 execuções)", 0.55, 1.45, 6.2, 0.3,
  { fontSize: 11, bold: true });
s.addChart(pres.charts.BAR, motores.map(([k, nome]) => ({ name: nome, labels: cons.map(c => c[1]),
  values: cons.map(c => DUAS_CASAS(N.e10[c[0]][k])) })), base({
  x: 0.45, y: 1.75, w: 6.3, h: 3.3, barDir: "col", barGrouping: "clustered", barGapWidthPct: 60,
  chartColors: motores.map(m => m[2]), showLegend: true, legendPos: "t",
  showValue: true, dataLabelPosition: "outEnd", dataLabelFormatCode: '0","00" s"', dataLabelFontSize: 10,
  catAxisLabelFontSize: 11.5, catAxisLabelColor: COR.tinta, valAxisHidden: true, valGridLine: { style: "none" },
}));
const rede = N.e10.C01.Supabase * 1000;
numero(s, 7.0, 1.5, 2.45, `${br(rede)} ms`, "uma consulta leve nos dois bancos, praticamente a ida e volta na rede até São Paulo");
numero(s, 7.0, 2.85, 2.45, `${br(N.carga.Supabase)} s e ${br(N.carga.MongoDB / 60, 1)} min`, "para carregar o recorte da fato no Supabase e no MongoDB", COR.escuro, 22);
texto(s, "O Spark leva quase 1 s em qualquer consulta só para agendar os jobs, então fica para o processamento pesado.",
  7.0, 4.2, 2.45, 0.85, { fontSize: 11, color: COR.tinta });
s.addNotes("Aqui são as mesmas consultas no recorte, nos três. Numa consulta sobre um agregado, os dois bancos " +
  "respondem em uns 22 ms, que é praticamente a ida e volta pela rede até São Paulo, e o Spark leva mais de 1 segundo, " +
  "só para agendar os jobs no YARN. Nas consultas que leem a fato, o Supabase foi o mais rápido. Na carga, o Supabase " +
  "levou 55 segundos com COPY e o MongoDB mais de 5 minutos com insert_many.");

// ---------------------------------------------------------------------------------------------------------------
// 11. Famílias e valor real
// ---------------------------------------------------------------------------------------------------------------
pres.addSection({ title: "Resultados" });
const fv = Object.fromEntries(N.fases_valor.map(f => [f.fase, f]));
s = conteudo("Resultados", `Em valor real, o Novo Bolsa Família paga ${br(fv["Novo Bolsa Família"].real / fv["Bolsa Família"].real, 1)} vezes o que o Bolsa Família pagava`, "Resultados");
const fases = Object.keys(FASE);
function seriePorFase(coluna, ponte) {
  // uma série por fase; com `ponte`, cada fase leva o primeiro mês da seguinte, para a linha não ter buraco
  return fases.map(fase => ({
    name: fase, labels: rotulosAno,
    values: linhaDoTempo.map((m, i) => {
      const dentro = m.fase === fase || (ponte && i > 0 && linhaDoTempo[i - 1].fase === fase);
      return dentro ? m[coluna] : null;
    }),
  }));
}
texto(s, "Famílias que receberam no mês (milhões)", 0.55, 1.42, 5.9, 0.28, { fontSize: 11, bold: true });
s.addChart(pres.charts.LINE, seriePorFase("familias_mi", true), base({
  x: 0.45, y: 1.68, w: 6.0, h: 1.62, chartColors: fases.map(f => FASE[f]), lineSize: 2.25, lineDataSymbol: "none",
  displayBlanksAs: "gap", showLegend: true, legendPos: "t", legendFontSize: 10, catAxisLabelFrequency: 12,
  catAxisLabelFontSize: 10, valAxisMinVal: 0, valAxisMaxVal: 25, valAxisMajorUnit: 10, valAxisLabelFormatCode: "0",
}));
texto(s, "Valor médio por família no mês, em reais de set/2026", 0.55, 3.35, 5.9, 0.28, { fontSize: 11, bold: true });
s.addChart(pres.charts.LINE, seriePorFase("valor_real", false), base({
  x: 0.45, y: 3.6, w: 6.0, h: 1.5, chartColors: fases.map(f => FASE[f]), lineSize: 2.25, lineDataSymbol: "none",
  displayBlanksAs: "gap", catAxisLabelFrequency: 12, catAxisLabelFontSize: 10, valAxisMinVal: 0, valAxisMaxVal: 900,
  valAxisMajorUnit: 300, valAxisLabelFormatCode: '"R$ "#,##0',
}));
numero(s, 6.85, 1.5, 2.6, `R$ ${br(fv["Novo Bolsa Família"].real)}`, `por família no Novo Bolsa Família, contra R$ ${br(fv["Bolsa Família"].real)} no Bolsa Família (reais de set/2026)`, COR.verde);
numero(s, 6.85, 2.85, 2.6, "9.641", "famílias por 100 mil habitantes em 2024, contra 6.559 em 2019", COR.azul);
texto(s, "No Auxílio Brasil a linha fica baixa porque a base do Portal não traz o benefício extraordinário.", 6.85, 4.15,
  2.6, 0.9, { fontSize: 11, color: COR.tinta });
s.addNotes("A cobertura subiu com o Auxílio Brasil, que trouxe 3,27 milhões de famílias em janeiro de 2022, e vem " +
  "caindo devagar desde 2024. Corrigido pelo IPCA, o Novo Bolsa Família paga 2,7 vezes o que o Bolsa Família pagava, " +
  "e não 3,5 vezes como os valores nominais sugerem. Dentro do Bolsa Família o valor real caiu de uns R$ 280 para uns " +
  "R$ 240, porque não teve reajuste. A quebra no Auxílio Brasil é da base: o benefício extraordinário não está nela.");

// ---------------------------------------------------------------------------------------------------------------
// 12. A saída de julho de 2025
// ---------------------------------------------------------------------------------------------------------------
const saidas = N.saidas_mes;
const pico = saidas.reduce((a, b) => (b.mil > a.mil ? b : a));
s = conteudo("Resultados", `${br(pico.mil / 1000, 2)} milhão de famílias saíram em julho de 2025`, "Resultados");
texto(s, "Famílias que saíram do programa em cada mês (mil)", 0.55, 1.45, 5.6, 0.28, { fontSize: 11, bold: true });
s.addChart(pres.charts.BAR, [{ name: "saídas (mil)", labels: saidas.map(m => m.rotulo), values: saidas.map(m => m.mil) }],
  base({
    x: 0.45, y: 1.72, w: 5.75, h: 2.4, barDir: "col", barGapWidthPct: 35,
    chartColors: saidas.map(m => (m === pico ? COR.laranja : COR.cinza)),
    catAxisLabelFrequency: 3, catAxisLabelFontSize: 10, valAxisLabelFormatCode: MILHAR, valAxisMinVal: 0,
  }));
s.addText([{ text: `${pico.rotulo}: ${br(pico.mil)} mil`, options: { bold: true, color: COR.laranja, fontSize: 11, breakLine: true } },
  { text: "fim dos 24 meses da Regra de Proteção", options: { color: COR.tinta2, fontSize: 10 } }],
  { x: 4.0, y: 1.82, w: 2.3, h: 0.45, margin: 0, valign: "top", isTextBox: true });
const fx = N.saidas_faixa.filter(f => !f.faixa.includes("ou mais"));
texto(s, "Parte de cada faixa que saiu em jul/2025, pelo valor recebido em junho", 6.55, 1.45, 2.9, 0.5,
  { fontSize: 11, bold: true });
s.addChart(pres.charts.BAR, [{ name: "% da faixa (x10)", labels: fx.map(f => f.faixa), values: fx.map(f => UMA_CASA(f.pct)) }], base({
  x: 6.45, y: 1.95, w: 3.05, h: 2.15, barDir: "bar", catAxisOrientation: "maxMin", barGapWidthPct: 35,
  chartColors: fx.map(f => (f.pct > 10 ? COR.laranja : COR.cinza)), showValue: true, dataLabelPosition: "outEnd",
  dataLabelFormatCode: '0","0"%"', dataLabelFontSize: 10.5, catAxisLabelFontSize: 10, catAxisLabelColor: COR.tinta,
  valAxisHidden: true, valGridLine: { style: "none" }, valAxisMinVal: 0, valAxisMaxVal: 400,
}));
// o fato por trás do pico, com a fonte
cartao(s, 0.55, 4.2, 8.9, 0.86, COR.fundo);
s.addShape(pres.shapes.RECTANGLE, { x: 0.55, y: 4.2, w: 0.08, h: 0.86, fill: { color: COR.laranja }, line: { color: COR.laranja, width: 0 } });
s.addText([
  { text: "O que aconteceu: ", options: { bold: true, color: COR.tinta } },
  { text: "536 mil famílias completaram os 24 meses da Regra de Proteção, que paga metade do benefício a quem melhora " +
    "a renda, e outras 385 mil passaram de R$ 759 por pessoa. Desde a Portaria MDS nº 1.084, de maio de 2025, quem entra " +
    "na regra fica no máximo 12 meses.", options: { color: COR.tinta, breakLine: true } },
  { text: "Fontes: MDS, pela Agência Gov (18/07/2025), e Informe Bolsa Família nº 80 (16/05/2025)",
    options: { color: COR.apagado, fontSize: 9 } }],
  { x: 0.78, y: 4.26, w: 8.55, h: 0.76, fontSize: 11, margin: 0, valign: "middle", isTextBox: true, paraSpaceAfter: 2 });
s.addNotes("Seguindo cada família mês a mês com janelas lag e lead, contei 29 milhões de entradas e 24 milhões de " +
  "saídas desde 2019. Em julho de 2025 saíram 1,27 milhão de uma vez, quando nos outros meses saíam de 60 mil a 540 mil. " +
  "O MDS explicou o motivo: 536 mil famílias completaram os 24 meses da Regra de Proteção, que mantém metade do " +
  "benefício para quem melhorou a renda, e 385 mil passaram de meio salário mínimo por pessoa. Por isso a faixa de " +
  "R$ 200 a 399, que é onde fica quem recebe metade do benefício, perdeu 27,4% das famílias, e a de R$ 600 a 799, " +
  "só 3,4%. Fontes: nota do MDS na Agência Gov de 18/07/2025 e Informe Bolsa Família nº 80, de 16/05/2025.");

// ---------------------------------------------------------------------------------------------------------------
// 13. Cobertura e pobreza
// ---------------------------------------------------------------------------------------------------------------
s = conteudo("Resultados", "Por pessoa pobre, Nordeste e Sul têm a mesma cobertura", "Resultados");
const mapa = imagem(s, "slide_mapa_cobertura_2025.png", 0.55, 1.45, 4.6, 3.1);
texto(s, "Famílias por 100 mil habitantes em 2025, por município (mais escuro, mais cobertura)", 0.55, 1.5 + mapa.h, 4.6,
  0.45, { fontSize: 10, color: COR.apagado });
const reg = N.regioes;
texto(s, "Famílias atendidas para cada 100 pessoas pobres (2024)", 5.45, 1.45, 4.0, 0.28, { fontSize: 11, bold: true });
s.addChart(pres.charts.BAR, [{ name: "por 100 pobres (x10)", labels: reg.map(r => r.regiao), values: reg.map(r => UMA_CASA(r.por_100_pobres)) }],
  base({
    x: 5.35, y: 1.72, w: 4.15, h: 2.25, barDir: "bar", catAxisOrientation: "maxMin", barGapWidthPct: 40,
    chartColors: reg.map(r => (r.regiao === "Nordeste" || r.regiao === "Sul" ? COR.azul : COR.cinza)),
    showValue: true, dataLabelPosition: "outEnd", dataLabelFormatCode: '0","0', dataLabelFontSize: 11.5,
    catAxisLabelFontSize: 11, catAxisLabelColor: COR.tinta, valAxisHidden: true, valGridLine: { style: "none" },
    valAxisMinVal: 0, valAxisMaxVal: 450,
  }));
const ne = reg.find(r => r.regiao === "Nordeste"), sul = reg.find(r => r.regiao === "Sul");
texto(s, `Por habitante, o Nordeste atende ${br(ne.cobertura / sul.cobertura, 1)} vezes mais que o Sul ` +
  `(${br(ne.cobertura)} contra ${br(sul.cobertura)} famílias por 100 mil), porque tem ${br(ne.pct_pobres / sul.pct_pobres, 1)} ` +
  `vezes mais gente abaixo da linha de pobreza (${br(ne.pct_pobres, 1)}% contra ${br(sul.pct_pobres, 1)}%).`,
  5.45, 4.05, 4.0, 1.0, { fontSize: 11, color: COR.tinta });
s.addNotes("No mapa, quanto mais escuro, mais famílias por habitante: o Norte e o Nordeste se destacam, e o Sul fica " +
  "claro. Só que, quando a gente divide pelo número de pessoas pobres de cada região, a diferença some: o Nordeste " +
  "atende 36,5 famílias para cada 100 pessoas pobres e o Sul, 36,4. O Norte é a exceção, com 33,8, puxado por " +
  "Roraima, Acre e Amapá.");

// ---------------------------------------------------------------------------------------------------------------
// 14. Auxílio Brasil
// ---------------------------------------------------------------------------------------------------------------
s = conteudo("Resultados", "Falta quase metade do valor do Auxílio Brasil na base", "Resultados");
const aux = N.auxilio;
texto(s, "Valor pago no mês, em R$ bilhões: na base do Portal e o total divulgado pelo governo", 0.55, 1.45, 6.2, 0.28,
  { fontSize: 11, bold: true });
s.addChart(pres.charts.BAR, [
  { name: "na base do Portal", labels: aux.map(a => a.rotulo), values: aux.map(a => UMA_CASA(a.base)) },
  { name: "divulgado pelo governo", labels: aux.map(a => a.rotulo), values: aux.map(a => UMA_CASA(a.oficial)) }], base({
  x: 0.45, y: 1.72, w: 6.3, h: 3.35, barDir: "col", barGrouping: "clustered", barGapWidthPct: 55,
  chartColors: [COR.cinza, COR.laranja], showLegend: true, legendPos: "t", showValue: true,
  dataLabelPosition: "outEnd", dataLabelFormatCode: '0","0', dataLabelFontSize: 10, catAxisLabelFontSize: 11,
  catAxisLabelColor: COR.tinta, valAxisHidden: true, valGridLine: { style: "none" },
}));
const maiorFalta = aux.reduce((a, b) => (b.falta_pct > a.falta_pct ? b : a));
numero(s, 7.0, 1.5, 2.45, `${br(maiorFalta.falta_pct)}%`, "do valor divulgado falta na base em jan e fev/2022", COR.laranja, 30);
numero(s, 7.0, 2.85, 2.45, "R$ 3,26 bi", "na base em nov/2021, contra R$ 3,3 bi divulgados, antes do benefício extraordinário", COR.escuro, 24);
texto(s, "As famílias batem: 17,3 milhões na base contra 18 milhões divulgadas em fev/2022.", 7.0, 4.2, 2.45, 0.85,
  { fontSize: 11, color: COR.tinta });
s.addNotes("Montei uma tabela com os totais divulgados pelo governo, com a fonte de cada número, para 7 dos 16 meses " +
  "do Auxílio Brasil. Em novembro de 2021, antes do benefício extraordinário, a base bate com o divulgado. Depois " +
  "falta quase metade, porque o extraordinário, que completava o valor até o piso de R$ 400 e depois R$ 600, não está " +
  "na base do Portal na maior parte dos meses. As famílias batem, então o problema é só o valor.");

// ---------------------------------------------------------------------------------------------------------------
// 15. Conclusões
// ---------------------------------------------------------------------------------------------------------------
pres.addSection({ title: "Conclusão" });
s = pres.addSlide({ masterName: "FECHO", sectionTitle: "Conclusão" });
s.addText("O que fica", { placeholder: "title" });
const fechos = [
  ["Processamento distribuído", `Vale quando o dado não cabe numa máquina. Só o Spark no YARN fez a base inteira, em ${br(yarn.segundos / 60)} minutos.`, COR.azul],
  ["Armazenamento", `O relacional serviu melhor: o Supabase carregou o recorte em ${br(N.carga.Supabase)} s e respondeu mais rápido na fato.`, COR.verde],
  ["O programa", "O Novo Bolsa Família paga 2,7 vezes o Bolsa Família em valor real, e 1,27 milhão de famílias saíram em jul/2025.", COR.laranja],
];
fechos.forEach(([titulo, corpo, cor], i) => {
  const cx = 0.6 + i * 3.0;
  s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x: cx, y: 1.45, w: 2.8, h: 2.25, rectRadius: 0.08, fill: { color: "21456B" },
    line: { color: "21456B", width: 0 } });
  s.addShape(pres.shapes.RECTANGLE, { x: cx, y: 1.45, w: 2.8, h: 0.09, fill: { color: cor }, line: { color: cor, width: 0 } });
  s.addText(titulo, { x: cx + 0.2, y: 1.68, w: 2.4, h: 0.5, fontSize: 15, bold: true, color: "FFFFFF", margin: 0,
    valign: "top",
    isTextBox: true });
  s.addText(corpo, { x: cx + 0.2, y: 2.25, w: 2.4, h: 1.35, fontSize: 13, color: COR.claroNoEscuro, valign: "top",
    margin: 0, isTextBox: true });
});
s.addText("Obrigado. O painel fica em bolsa-familia-2019-2026.streamlit.app", { x: 0.6, y: 4.05, w: 8.8, h: 0.4,
  fontSize: 13, color: "FFFFFF", margin: 0, isTextBox: true });
s.addNotes(N.conclusoes_notas);

(async () => {
  await pres.writeFile({ fileName: SAIDA });
  await aplicarTema(SAIDA, THEME);
  console.log("slides gravados em", SAIDA);
})();
