#!/bin/sh
# Baixa um pacote da Apache (primeiro do CDN, depois do arquivo histórico) e confere o SHA-512 publicado.
# Uso: baixar_apache.sh <caminho depois de /dist> <arquivo de destino>
set -eu
rel="$1"
destino="$2"
for base in https://dlcdn.apache.org https://archive.apache.org/dist; do
  if curl -fsSL --retry 3 -o "$destino" "$base/$rel" && curl -fsSL --retry 3 -o "$destino.sha512" "$base/$rel.sha512"; then
    esperado="$(tr -d ' \n\r' < "$destino.sha512" | grep -oiE '[0-9a-f]{128}' | head -n 1 | tr 'A-F' 'a-f')"
    obtido="$(sha512sum "$destino" | cut -d ' ' -f 1)"
    rm -f "$destino.sha512"
    if [ -n "$esperado" ] && [ "$esperado" = "$obtido" ]; then
      echo "ok: $rel"
      exit 0
    fi
    echo "SHA-512 não confere para $rel em $base" >&2
  fi
done
echo "não consegui baixar $rel" >&2
exit 1
