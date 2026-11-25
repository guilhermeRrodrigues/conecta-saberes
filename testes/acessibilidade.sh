#!/usr/bin/env bash
# M4 do protocolo: conformidade técnica WCAG da página inicial (não é a H3).
#     testes/acessibilidade.sh http://central.local
set -u
BASE="${1:-http://central.local}"
PASTA="$(cd "$(dirname "$0")" && pwd)/resultados"; mkdir -p "$PASTA"
D=$(date +%Y%m%d-%H%M%S)
for pag in / /etapa-ef-anos-finais.html /painel.html; do
  nome=$(echo "$pag" | tr '/.' '__')
  npx -y @axe-core/cli "$BASE$pag" --tags wcag2a,wcag2aa,wcag21aa --save "$PASTA/axe-$D$nome.json" --exit >/dev/null 2>&1
  echo "axe $pag: código $?"
  npx -y lighthouse "$BASE$pag" --only-categories=accessibility --output=json \
    --output-path="$PASTA/lighthouse-$D$nome.json" --chrome-flags="--headless=new" --quiet
done
npx -y lighthouse "${BASE}:8080/" --only-categories=accessibility --output=json \
  --output-path="$PASTA/lighthouse-$D-kolibri.json" --chrome-flags="--headless=new" --quiet
echo "resultados em $PASTA"
