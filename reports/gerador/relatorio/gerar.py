"""Gera reports/relatorio_final.docx a partir do modelo das atividades (cabeçalho da UTFPR, estilos e rodapé).

    docker compose exec jupyter python reports/gerador/relatorio/gerar.py

Mantém o cabeçalho, a tabela de identificação e o rodapé do modelo, troca o título e o corpo inteiro. O texto está
em texto.py (corpo) e desempenho.py (seção de desempenho, escrita depois dos experimentos).
"""

import html
import os
import importlib.util
import re
import shutil
import sys
import tempfile
import zipfile
from pathlib import Path

from PIL import Image

RAIZ = Path(__file__).resolve().parents[3]
AQUI = Path(__file__).resolve().parent
MODELO = RAIZ / "reports" / "modelo_relatorio.docx"
DISCIPLINA = "Introdução a Big Data e Data Analytics"
SAIDA = Path(os.environ.get("RELATORIO_SAIDA") or RAIZ / "reports" / "relatorio_final.docx")
FIG = Path(os.environ.get("FIGURAS_DIR") or RAIZ / "reports" / "figuras")
LARGURA_MAX_EMU = 5_700_000  # ~15,8 cm, a largura do texto (A4 com margens de 2,54 cm)


def esc(t: str) -> str:
    return html.escape(t, quote=False)


def runs(texto: str, tam: int = 22) -> str:
    """Texto com trechos em **negrito**."""
    saida = []
    for i, parte in enumerate(re.split(r"\*\*", texto)):
        if not parte:
            continue
        b = "<w:b/>" if i % 2 else '<w:b w:val="0"/>'
        saida.append(f'<w:r><w:rPr>{b}<w:sz w:val="{tam}"/></w:rPr><w:t xml:space="preserve">{esc(parte)}</w:t></w:r>')
    return "".join(saida)


class Doc:
    def __init__(self):
        self.blocos: list[str] = []
        self.imagens: list[tuple[str, Path]] = []
        self.n_fig = 0
        self.n_tab = 0
        self.prox_id = 100
        self.rotulos: dict[str, int] = {}  # rótulo da figura -> número, para trocar os [[fig:rotulo]] do texto

    def titulo(self, t: str):
        self.blocos.append('<w:p><w:pPr><w:spacing w:after="200" w:line="276" w:lineRule="auto" w:before="240"/>'
                           f'<w:jc w:val="center"/></w:pPr><w:r><w:rPr><w:b/><w:sz w:val="26"/></w:rPr>'
                           f'<w:t xml:space="preserve">{esc(t)}</w:t></w:r></w:p>')

    def h1(self, t: str):
        self.blocos.append(f'<w:p><w:pPr><w:pStyle w:val="Heading1"/></w:pPr><w:r><w:t xml:space="preserve">{esc(t)}'
                           '</w:t></w:r></w:p>')

    def h2(self, t: str):
        self.blocos.append(f'<w:p><w:pPr><w:pStyle w:val="Heading2"/></w:pPr><w:r><w:t xml:space="preserve">{esc(t)}'
                           '</w:t></w:r></w:p>')

    def p(self, t: str):
        self.blocos.append('<w:p><w:pPr><w:spacing w:after="120" w:line="276" w:lineRule="auto"/><w:jc w:val="both"/>'
                           f'</w:pPr>{runs(" ".join(t.split()))}</w:p>')

    def referencia(self, t: str):
        """Referência no padrão ABNT: alinhada à esquerda, sem justificar."""
        self.blocos.append('<w:p><w:pPr><w:spacing w:after="120" w:line="240" w:lineRule="auto"/><w:jc w:val="left"/>'
                           f'</w:pPr>{runs(" ".join(t.split()))}</w:p>')

    def legenda(self, t: str):
        self.blocos.append('<w:p><w:pPr><w:keepNext/><w:spacing w:after="40" w:line="276" w:lineRule="auto"/>'
                           f'<w:jc w:val="center"/></w:pPr>{runs(t, 20)}</w:p>')

    def fonte(self, t: str = "Fonte: Elaborado pelo autor (2026), com dados do Portal da Transparência (CGU) e do IBGE."):
        self.blocos.append('<w:p><w:pPr><w:spacing w:after="200" w:line="276" w:lineRule="auto"/><w:jc w:val="center"/>'
                           f'</w:pPr>{runs(t, 18)}</w:p>')

    def figura(self, arquivo: str, legenda: str, fonte: str | None = None, largura: float = 1.0,
               rotulo: str | None = None) -> int:
        """Figura com legenda em cima e fonte embaixo, como na Parte 1. `largura` é a fração da largura do texto.
        Com `rotulo`, o texto cita a figura como [[fig:rotulo]] e o número entra no fim, na ordem em que ela aparece."""
        self.n_fig += 1
        if rotulo:
            self.rotulos[rotulo] = self.n_fig
        caminho = FIG / arquivo
        w, h = Image.open(caminho).size
        cx = int(LARGURA_MAX_EMU * largura)
        cy = int(cx * h / w)
        rid = f"rIdF{self.n_fig}"
        self.imagens.append((rid, caminho))
        self.prox_id += 1
        self.legenda(f"Figura {self.n_fig} - {legenda}")
        self.blocos.append(
            '<w:p><w:pPr><w:keepNext/><w:jc w:val="center"/></w:pPr><w:r><w:drawing><wp:inline>'
            f'<wp:extent cx="{cx}" cy="{cy}"/><wp:docPr id="{self.prox_id}" name="Figura {self.n_fig}"/>'
            '<wp:cNvGraphicFramePr><a:graphicFrameLocks noChangeAspect="1"/></wp:cNvGraphicFramePr><a:graphic>'
            '<a:graphicData uri="http://schemas.openxmlformats.org/drawingml/2006/picture"><pic:pic><pic:nvPicPr>'
            f'<pic:cNvPr id="0" name="{esc(arquivo)}"/><pic:cNvPicPr/></pic:nvPicPr><pic:blipFill>'
            f'<a:blip r:embed="{rid}"/><a:stretch><a:fillRect/></a:stretch></pic:blipFill><pic:spPr><a:xfrm>'
            f'<a:off x="0" y="0"/><a:ext cx="{cx}" cy="{cy}"/></a:xfrm><a:prstGeom prst="rect"/></pic:spPr></pic:pic>'
            '</a:graphicData></a:graphic></wp:inline></w:drawing></w:r></w:p>')
        if fonte is None:
            self.fonte()
        else:
            self.fonte(fonte)
        return self.n_fig

    def tabela(self, legenda: str, cabecalho: list[str], linhas: list[list[str]], larguras: list[int],
               direita: set[int] = frozenset(), fonte: str = "Fonte: Elaborado pelo autor (2026).") -> int:
        """Tabela no formato da Parte 1 (bordas cinza, corpo 9 pt). `larguras` em twips; `direita` = colunas numéricas."""
        self.n_tab += 1
        self.legenda(f"Tabela {self.n_tab} - {legenda}")
        borda = "".join(f'<w:{b} w:val="single" w:sz="4" w:color="A6A6A6"/>'
                        for b in ["top", "left", "bottom", "right", "insideH", "insideV"])
        grade = "".join(f'<w:gridCol w:w="{w}"/>' for w in larguras)
        xml = [f'<w:tbl><w:tblPr><w:tblW w:type="dxa" w:w="{sum(larguras)}"/><w:jc w:val="center"/>'
               '<w:tblLayout w:type="fixed"/><w:tblCellMar><w:left w:w="70" w:type="dxa"/><w:right w:w="70" '
               f'w:type="dxa"/></w:tblCellMar><w:tblBorders>{borda}</w:tblBorders></w:tblPr><w:tblGrid>{grade}'
               '</w:tblGrid>']
        for k, linha in enumerate([cabecalho] + linhas):
            celulas = []
            for j, (texto, w) in enumerate(zip(linha, larguras)):
                alinha = '<w:jc w:val="right"/>' if j in direita and k > 0 else ""
                sombra = '<w:shd w:val="clear" w:color="auto" w:fill="F2F2F2"/>' if k == 0 else ""
                conteudo = runs(f"**{texto}**" if k == 0 else texto, 18)
                celulas.append(f'<w:tc><w:tcPr><w:tcW w:type="dxa" w:w="{w}"/>{sombra}</w:tcPr><w:p><w:pPr>'
                               f'<w:keepNext/><w:spacing w:after="0" w:line="240" w:lineRule="auto"/>{alinha}</w:pPr>'
                               f'{conteudo}</w:p></w:tc>')
            cab = "<w:tblHeader/>" if k == 0 else ""
            xml.append(f'<w:tr><w:trPr><w:cantSplit/>{cab}</w:trPr>{"".join(celulas)}</w:tr>')
        xml.append("</w:tbl>")
        self.blocos.append("".join(xml))
        self.fonte(fonte)
        return self.n_tab

    def link(self, url: str, rid: str = "rId11"):
        self.blocos.append('<w:p><w:pPr><w:spacing w:after="120" w:line="276" w:lineRule="auto"/><w:jc w:val="center"/>'
                           f'</w:pPr><w:hyperlink r:id="{rid}"><w:r><w:rPr><w:color w:val="0563C1"/><w:sz w:val="22"/>'
                           f'<w:u w:val="single"/></w:rPr><w:t>{esc(url)}</w:t></w:r></w:hyperlink></w:p>')


def preencher_disciplina(tabela: str) -> str:
    """O modelo vem com o campo Disciplina vazio: põe o nome no run vazio da célula ao lado."""
    i = tabela.index("Disciplina:")
    fim_celula = tabela.index("</w:tc>", tabela.index("</w:tc>", i) + 1)
    if re.search(r"<w:t[ >]", tabela[tabela.index("</w:tc>", i):fim_celula]):
        return tabela  # já preenchido (só <w:t>, que é o texto; <w:tcPr> e <w:top> não contam)
    vazio = '<w:rPr><w:rtl w:val="0"/></w:rPr></w:r>'
    j = tabela.index(vazio, i)
    return (tabela[:j] + f'<w:rPr><w:rtl w:val="0"/></w:rPr><w:t xml:space="preserve">{esc(DISCIPLINA)}</w:t></w:r>'
            + tabela[j + len(vazio):])


def carregar(nome: str):
    spec = importlib.util.spec_from_file_location(nome, AQUI / f"{nome}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def montar() -> None:
    doc = Doc()
    texto = carregar("texto")
    texto.escrever(doc, carregar("desempenho") if (AQUI / "desempenho.py").exists() else None)

    # troca as citações [[fig:rotulo]] pelo número da figura
    def numero_fig(m):
        if m.group(1) not in doc.rotulos:
            raise KeyError(f"figura sem rótulo: {m.group(1)}")
        return f"Figura {doc.rotulos[m.group(1)]}"
    doc.blocos = [re.sub(r"\[\[fig:([a-z0-9_]+)\]\]", numero_fig, b) for b in doc.blocos]

    tmp = Path(tempfile.mkdtemp())
    with zipfile.ZipFile(MODELO) as z:
        z.extractall(tmp)
    d = (tmp / "word" / "document.xml").read_text(encoding="utf-8")
    ini, fim = d.index("<w:body>") + len("<w:body>"), d.index("</w:body>")
    corpo = d[ini:fim]
    blocos = re.findall(r"<w:p[ >].*?</w:p>|<w:tbl>.*?</w:tbl>|<w:sectPr.*?</w:sectPr>", corpo, flags=re.S)
    tabela = preencher_disciplina(blocos[1])
    novo = blocos[0] + tabela + "".join(doc.blocos) + blocos[-1]  # parágrafo inicial, identificação, corpo, seção
    (tmp / "word" / "document.xml").write_text(d[:ini] + novo + d[fim:], encoding="utf-8")

    # relações: tira as figuras da Parte 1 e põe as novas
    rels = tmp / "word" / "_rels" / "document.xml.rels"
    r = rels.read_text(encoding="utf-8")
    for alvo in re.findall(r'<Relationship [^>]*Target="media/(image[3-8]\.png)"[^>]*/>', r):
        (tmp / "word" / "media" / alvo).unlink(missing_ok=True)
    r = re.sub(r'<Relationship [^>]*Target="media/image[3-8]\.png"[^>]*/>', "", r)
    novas = []
    for rid, caminho in doc.imagens:
        destino = f"media/{caminho.name}"
        shutil.copy(caminho, tmp / "word" / destino)
        novas.append(f'<Relationship Id="{rid}" Type="http://schemas.openxmlformats.org/officeDocument/2006/'
                     f'relationships/image" Target="{destino}"/>')
    r = r.replace("</Relationships>", "".join(novas) + "</Relationships>")
    rels.write_text(r, encoding="utf-8")
    tipos = tmp / "[Content_Types].xml"  # o modelo só declara PNG
    t = tipos.read_text(encoding="utf-8")
    for ext, tipo in [("jpg", "image/jpeg"), ("jpeg", "image/jpeg")]:
        if any(c.suffix.lower() == f".{ext}" for _, c in doc.imagens) and f'Extension="{ext}"' not in t:
            t = t.replace("<Default ", f'<Default ContentType="{tipo}" Extension="{ext}"/><Default ', 1)
    tipos.write_text(t, encoding="utf-8")
    core = tmp / "docProps" / "core.xml"
    if core.exists():
        c = core.read_text(encoding="utf-8")
        c = re.sub(r"<dc:title>[^<]*</dc:title>", "<dc:title>Relatório final - Bolsa Família 2019 a 2026</dc:title>", c)
        core.write_text(c, encoding="utf-8")

    SAIDA.unlink(missing_ok=True)
    with zipfile.ZipFile(SAIDA, "w", zipfile.ZIP_DEFLATED) as z:
        for arq in sorted(tmp.rglob("*")):
            if arq.is_file():
                z.write(arq, arq.relative_to(tmp).as_posix())
    shutil.rmtree(tmp)
    print(f"{SAIDA.relative_to(RAIZ)}: {doc.n_fig} figuras, {doc.n_tab} tabelas, "
          f"{sum(len(re.sub('<[^>]+>', '', b).split()) for b in doc.blocos)} palavras")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    montar()
