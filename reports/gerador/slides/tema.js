// Grava as cores e o nome do tema no .pptx. O pptxgenjs escreve as fontes do tema (pres.theme), mas deixa a paleta
// padrão do Office em ppt/theme/theme1.xml; sem isto, as cores de esquema (accent1, text1...) sairiam azul e laranja
// do Office. Usa o JSZip que vem com o pptxgenjs.
const fs = require("fs");

const JSZip = require(require.resolve("jszip", { paths: [require.resolve("pptxgenjs")] }));
const CORES = ["dk1", "lt1", "dk2", "lt2", "accent1", "accent2", "accent3", "accent4", "accent5", "accent6", "hlink",
  "folHlink"];

async function aplicarTema(arquivo, tema) {
  for (const k of CORES) {
    if (!/^[0-9A-Fa-f]{6}$/.test(String(tema.colors[k]))) throw new Error(`cor ${k} inválida: ${tema.colors[k]}`);
  }
  const nome = String(tema.name).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/"/g, "&quot;");
  const esquema = `<a:clrScheme name="${nome}">` +
    CORES.map((k) => `<a:${k}><a:srgbClr val="${tema.colors[k].toUpperCase()}"/></a:${k}>`).join("") +
    "</a:clrScheme>";
  const zip = await JSZip.loadAsync(fs.readFileSync(arquivo));
  const parte = "ppt/theme/theme1.xml";
  const xml = (await zip.file(parte).async("string"))
    .replace(/<a:clrScheme\b[\s\S]*?<\/a:clrScheme>/, () => esquema)
    .replace(/(<a:(?:theme|fontScheme)\b[^>]*?\bname=")[^"]*"/g, (_, cabeca) => `${cabeca}${nome}"`);
  if (!xml.includes(esquema)) throw new Error(`${parte} não tem <a:clrScheme> para trocar`);
  zip.file(parte, xml);
  for (const n of Object.keys(zip.files)) if (zip.files[n].dir) delete zip.files[n];  // sem entradas de pasta
  fs.writeFileSync(arquivo, await zip.generateAsync({ type: "nodebuffer", compression: "DEFLATE" }));
}

module.exports = { aplicarTema };
