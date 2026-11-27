#!/usr/bin/env bash
# Uso: medir.sh ARQUIVO.gguf  -> E1/E2 (memória e execução) e E3 (llama-bench) na emulação
set -u
S="$(cd "$(dirname "$0")" && pwd)"; F="$1"; N="${F%.gguf}"; R="$S/resultados/$N"; mkdir -p "$R"
RUN="docker run --rm --platform linux/arm64 --cpus=4 --memory=3g --memory-swap=3g -v $S/modelos:/m:ro ia-local-pi4"
echo "arquivo=$F bytes=$(stat -f %z "$S/modelos/$F")" > "$R/info.txt"
$RUN sh -c "/usr/bin/time -v llama-completion -m /m/$F -t 4 -c 4096 -n 128 -no-cnv --temp 0 --seed 1 -p 'A escola fica longe da cidade e não tem internet. Os alunos estudam' 2>&1" > "$R/geracao.txt" 2>&1
echo "exit_geracao=$?" >> "$R/info.txt"
$RUN llama-bench -m /m/$F -t 4 -p 512 -n 128 -r 5 -o json > "$R/bench.json" 2> "$R/bench.err"
echo "exit_bench=$?" >> "$R/info.txt"
grep -E "Maximum resident|Elapsed|Exit status" "$R/geracao.txt" >> "$R/info.txt"
python3 -c "
import json,sys
for r in json.load(open('$R/bench.json')): print('pp' if r['n_prompt'] else 'tg', round(r['avg_ts'],2), '+-', round(r['stddev_ts'],2))
" >> "$R/info.txt"
cat "$R/info.txt"
