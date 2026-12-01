# Geradores do relatório, dos slides e dos notebooks da Parte 2

O texto do relatório está em `relatorio/texto.py` (contexto, dados, arquitetura, data warehouse, serviço e resultados)
e `relatorio/desempenho.py` (os 12 experimentos e a conclusão). Os números da seção de desempenho não são digitados:
saem de `benchmarks/resultados.csv` na hora de gerar, então o relatório, os slides e o notebook 06 contam a mesma
coisa. As figuras vêm de `src/figuras_parte2.py`.

Ordem, depois dos experimentos (os comandos em Python rodam no contêiner `jupyter`; o Node, no host):

```bash
docker compose exec jupyter python src/figuras_parte2.py                    # reports/figuras/fig10 a fig22
docker compose exec jupyter python reports/gerador/relatorio/gerar.py       # reports/relatorio_final.docx
docker compose exec jupyter python reports/gerador/slides/numeros.py        # números e tamanhos das figuras
cd reports/gerador/slides && npm install && node deck.js                    # reports/apresentacao.pptx
docker compose exec jupyter python reports/gerador/notebooks/nb06.py        # notebooks/06 (nb04 e nb05 idem)
docker compose exec jupyter jupyter nbconvert --to notebook --execute --inplace notebooks/06_desempenho_visualizacoes.ipynb
```

O relatório parte de `reports/modelo_relatorio.docx`, o modelo das atividades, e mantém o cabeçalho da UTFPR, a tabela
de identificação (o gerador preenche a disciplina), os estilos e o rodapé; o PDF sai do Word (Salvar como PDF). `BENCHMARKS_CSV`, `FIGURAS_DIR`, `RELATORIO_SAIDA` e
`SLIDES_SAIDA` desviam a entrada e a saída, para gerar uma prévia com resultados parciais sem tocar nos arquivos da
entrega.
