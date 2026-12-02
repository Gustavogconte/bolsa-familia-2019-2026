"""Monta reports/apresentacao.html com os slides em HTML e gera reports/apresentacao.pdf.

    python reports/gerador/slides/montar_html.py            # HTML e PDF
    python reports/gerador/slides/montar_html.py --sem-pdf  # só o HTML

Os slides ficam em html/slides/<id>.html, na ordem de html/deck.json, com o estilo comum em html/deck.css. São os
mesmos arquivos do deck publicado no Claude. Lá as imagens são assets (/_blob/<id>), e aqui viram as figuras de
reports/figuras. O PDF sai do Edge (ou do Chrome) sem janela, com uma página de 1920 x 1080 por slide.

Para apresentar pelo arquivo local: setas ou clique para trocar de slide, N mostra as notas e F põe em tela cheia.
"""
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

AQUI = Path(__file__).resolve().parent
RAIZ = AQUI.parents[2]
DECK = AQUI / "html"
SAIDA_HTML = RAIZ / "reports" / "apresentacao.html"
SAIDA_PDF = RAIZ / "reports" / "apresentacao.pdf"

# asset do deck publicado -> figura do repositório, relativa a reports/
IMAGENS = {
    "/_blob/927f868cd3df69d88cd934baf46088e5": "figuras/painel_visao_geral.jpg",
    "/_blob/f62af49a4302ce7e91c3dfc999e482f8": "figuras/slide_mapa_municipios_2025.png",
}

VISOR_CSS = """
html, body { margin: 0; height: 100%; }
body { background: #0B1622; overflow: hidden; counter-reset: page; }
.palco { position: fixed; inset: 0; display: flex; align-items: center; justify-content: center; }
.deck { position: relative; width: 1920px; height: 1080px; flex: none; }
.deck > section { position: absolute; left: 0; top: 0; width: 1920px; height: 1080px; box-sizing: border-box;
  overflow: hidden; visibility: hidden; }
.deck > section.atual { visibility: visible; }
section h1, section h2, section h3, section p, section ul, section ol { margin: 0; }
section img, section svg { display: block; }
section aside { display: none; }
.deck > section:not(.vivo) .surge { animation: none; }
.notas { position: fixed; left: 0; right: 0; bottom: 0; max-height: 34vh; overflow: auto; padding: 16px 24px;
  background: rgba(11, 22, 34, 0.94); color: #E6ECF3; font: 18px/1.5 'Public Sans', Arial, sans-serif;
  border-top: 1px solid #2E4B6B; }
@media print {
  @page { size: 1920px 1080px; margin: 0; }
  html, body { height: auto; overflow: visible; background: none; }
  .palco { position: static; display: block; }
  .deck { width: auto; height: auto; transform: none !important; }
  .deck > section { position: relative; visibility: visible; break-after: page; page-break-after: always; }
  .surge { animation: none !important; }
  .notas { display: none !important; }
  * { -webkit-print-color-adjust: exact; print-color-adjust: exact; }
}
"""

VISOR_JS = """
(function () {
  var slides = Array.prototype.slice.call(document.querySelectorAll('.deck > section'));
  var deck = document.querySelector('.deck');
  var notas = document.querySelector('.notas');
  var atual = 0;
  function escala() {
    var s = Math.min(window.innerWidth / 1920, window.innerHeight / 1080);
    deck.style.transform = 'scale(' + s + ')';
  }
  function mostrar(i) {
    atual = Math.max(0, Math.min(slides.length - 1, i));
    slides.forEach(function (sl, k) { sl.classList.toggle('atual', k === atual); sl.classList.remove('vivo'); });
    void slides[atual].offsetWidth;
    slides[atual].classList.add('vivo');
    var nota = slides[atual].querySelector('aside');
    notas.textContent = (atual + 1) + ' / ' + slides.length + '   ' + (nota ? nota.textContent : '');
    history.replaceState(null, '', '#' + (atual + 1));
  }
  document.addEventListener('keydown', function (e) {
    if (['ArrowRight', 'PageDown', ' ', 'Enter'].indexOf(e.key) >= 0) { mostrar(atual + 1); e.preventDefault(); }
    else if (['ArrowLeft', 'PageUp', 'Backspace'].indexOf(e.key) >= 0) { mostrar(atual - 1); e.preventDefault(); }
    else if (e.key === 'Home') { mostrar(0); }
    else if (e.key === 'End') { mostrar(slides.length - 1); }
    else if (e.key === 'n' || e.key === 'N') { notas.hidden = !notas.hidden; }
    else if (e.key === 'f' || e.key === 'F') {
      if (!document.fullscreenElement) { document.documentElement.requestFullscreen().catch(function () {}); }
      else { document.exitFullscreen(); }
    }
  });
  document.querySelector('.palco').addEventListener('click', function (e) {
    if (e.target.closest('a')) { return; }
    mostrar(e.clientX < window.innerWidth / 3 ? atual - 1 : atual + 1);
  });
  window.addEventListener('resize', escala);
  escala();
  var n = parseInt(location.hash.slice(1), 10);
  mostrar(isNaN(n) ? 0 : n - 1);
})();
"""


def montar():
    deck = json.loads((DECK / "deck.json").read_text(encoding="utf-8"))
    css = (DECK / "deck.css").read_text(encoding="utf-8")
    slides = []
    for ident in deck["order"]:
        html = (DECK / "slides" / f"{ident}.html").read_text(encoding="utf-8")
        for blob, arquivo in IMAGENS.items():
            html = html.replace(blob, arquivo)
        if "/_blob/" in html:
            sys.exit(f"o slide {ident} usa uma imagem que não está em IMAGENS")
        slides.append(html.strip())
    fontes = "\n".join(f'<link rel="stylesheet" href="{f["href"]}">' for f in deck["faces"].values() if "href" in f)
    corpo = "\n".join(slides)
    pagina = f"""<!doctype html>
<html lang="pt-BR">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{deck["title"]}</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
{fontes}
<style>
{css}
{VISOR_CSS}
</style>
</head>
<body>
<div class="palco"><div class="deck">
{corpo}
</div></div>
<div class="notas" hidden></div>
<script>
{VISOR_JS}
</script>
</body>
</html>
"""
    SAIDA_HTML.write_text(pagina, encoding="utf-8")
    print(f"{len(slides)} slides em {SAIDA_HTML}")


def gerar_pdf():
    candidatos = [Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"),
                  Path(r"C:\Program Files\Microsoft\Edge\Application\msedge.exe"),
                  Path(r"C:\Program Files\Google\Chrome\Application\chrome.exe")]
    navegador = next((str(c) for c in candidatos if c.exists()), None)
    navegador = navegador or shutil.which("msedge") or shutil.which("google-chrome") or shutil.which("chromium")
    if not navegador:
        sys.exit("Edge ou Chrome não encontrado: abra reports/apresentacao.html no navegador e imprima em PDF")
    with tempfile.TemporaryDirectory() as perfil:
        subprocess.run([navegador, "--headless=new", "--disable-gpu", f"--user-data-dir={perfil}",
                        "--no-pdf-header-footer", "--virtual-time-budget=20000",
                        f"--print-to-pdf={SAIDA_PDF}", SAIDA_HTML.as_uri()], check=True, timeout=300)
    print(f"PDF em {SAIDA_PDF}")


if __name__ == "__main__":
    montar()
    if "--sem-pdf" not in sys.argv:
        gerar_pdf()
