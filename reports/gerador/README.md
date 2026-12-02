# Geradores do relatório, dos slides e dos notebooks da Parte 2

O texto do relatório está em `relatorio/texto.py` (contexto, dados, arquitetura, data warehouse, serviço e resultados)
e `relatorio/desempenho.py` (os 12 experimentos e a conclusão). Os números da seção de desempenho não são digitados:
saem de `benchmarks/resultados.csv` na hora de gerar, então o relatório, os slides e o notebook 06 contam a mesma
coisa. As figuras vêm de `src/figuras_parte2.py`.

Ordem, depois dos experimentos (os comandos em Python rodam no contêiner `jupyter`; o Node, no host):

```bash
docker compose exec jupyter python src/figuras_parte2.py                    # reports/figuras/fig10 a fig22
docker compose exec jupyter python reports/gerador/relatorio/gerar.py       # reports/relatorio_final.docx
docker compose exec jupyter python reports/gerador/slides/numeros.py        # números dos slides e recortes do mapa
python reports/gerador/slides/montar_html.py                                # reports/apresentacao.html e .pdf
cd reports/gerador/slides && npm install && node deck.js                    # reports/apresentacao.pptx (reserva)
docker compose exec jupyter python reports/gerador/notebooks/nb06.py        # notebooks/06 (nb04 e nb05 idem)
docker compose exec jupyter jupyter nbconvert --to notebook --execute --inplace notebooks/06_desempenho_visualizacoes.ipynb
```

Os slides são HTML. Cada slide é um arquivo em `slides/html/slides/`, a ordem está em `slides/html/deck.json` e o
estilo comum em `slides/html/deck.css`. São os mesmos arquivos do deck publicado no Claude, que abre no navegador e
baixa em PDF ou PPTX. O `montar_html.py` junta tudo em `reports/apresentacao.html`, que dá para apresentar direto no
navegador (setas ou clique para trocar de slide, N mostra as notas e F põe em tela cheia), e imprime o PDF pelo Edge,
uma página de 1920 x 1080 por slide. Os números e as séries dos gráficos foram tirados do `numeros.json`, então, se os
resultados mudarem, os slides em HTML precisam ser atualizados. O `.pptx` do `deck.js` ficou de reserva, com a versão
anterior dos slides.

O relatório parte de `reports/modelo_relatorio.docx`, o modelo das atividades, e mantém o cabeçalho da UTFPR, a tabela
de identificação (o gerador preenche a disciplina), os estilos e o rodapé; o PDF sai do Word (Salvar como PDF). `BENCHMARKS_CSV`, `FIGURAS_DIR`, `RELATORIO_SAIDA` e
`SLIDES_SAIDA` desviam a entrada e a saída, para gerar uma prévia com resultados parciais sem tocar nos arquivos da
entrega.
