# Resultados do estudo de IA local (27/11/2026)

O protocolo está em `../PROTOCOLO-2026-11-27-IA-LOCAL.md` e foi publicado no commit `00d70d4`, às 14h08, antes destas medições.

**Isto é uma emulação no computador da equipe, não um teste no Raspberry Pi.** O ambiente é Docker `linux/arm64` no Apple M5, com 4 CPUs e 3 GB de memória. O llama.cpp b12816 foi compilado para o Cortex-A72, e o arquivo `instrucoes-cortex-a72.txt` mostra 0 instruções que o Pi 4 não tem.

Durante as medições, o computador rodava outros programas (carga média entre 7 e 21). Por isso, cada medição de velocidade tem 5 repetições. A rodada final, em `resultados/rodada-final/`, começa e termina com o TinyLlama, para conferir que a velocidade não mudou ao longo da rodada: deu 26,50 tokens/s no começo e 26,54 tokens/s no fim.

## E1 e E2: memória e execução (geração de 128 tokens, contexto de 4096)
Os modelos foram baixados com a quantização Q4_K_M (cerca de 4,9 bits por parâmetro), exceto o Granite 1B-A400M Q8_0.

| Modelo | Tipo | Parâmetros (total / ativos) | Arquivo | Pico de memória | Roda? |
|---|---|---|---|---|---|
| Granite 3.1 1B-A400M Q4_K_M | MoE | 1,3 bi / 400 mi | 784 MB | 1.008 MB | sim |
| Granite 3.1 1B-A400M Q8_0 | MoE | 1,3 bi / 400 mi | 1.356 MB | 2.864 MB (1.580 MB com `--no-repack`) | sim |
| Granite 3.1 3B-A800M Q4_K_M | MoE | 3,3 bi / 800 mi | 1.923 MB | 2.213 MB | sim |
| Granite 3.1 2B Q4_K_M | denso | 2,5 bi / 2,5 bi | 1.474 MB | 1.826 MB | sim |
| Qwen2.5 1.5B Q4_K_M (calibração) | denso | 1,5 bi | 1.066 MB | 1.241 MB | sim |
| TinyLlama 1.1B Q4_K_M (calibração) | denso | 1,1 bi | 638 MB | 746 MB | sim |
| OLMoE 1B-7B Q4_K_M | MoE | 7 bi / 1 bi | 4.018 MB | não baixado: o arquivo já é maior que 3 GB | não |

MB = 1.048.576 bytes. O pico de memória é o "Maximum resident set size" do `/usr/bin/time -v`.

Achados:
- **Contexto padrão.** O Granite 3.1 usa por padrão um contexto de 131.072 tokens (`max_position_embeddings` no `config.json` do modelo). Assim, o contêiner foi encerrado por falta de memória (sinal 9) ao carregar o modelo de 1B (`geracao-contexto-padrao-OOM.txt`). Com `-c 4096`, ele cabe com folga. Na Central, o contexto precisa ser limitado.
- **Q8 e reempacotamento.** No Q8_0, o llama.cpp reempacota os pesos para o ARM e mantém duas cópias na memória. Por isso o pico quase dobra. Com `--no-repack`, cai para 1.580 MB.

## E3: velocidade (llama-bench, 4 threads, pp512 e tg128, 5 repetições, rodada final)
| Modelo | Emulação: leitura do prompt (tokens/s) | Emulação: geração (tokens/s) | Pi 4 estimado: leitura | Pi 4 estimado: geração |
|---|---|---|---|---|
| Granite 1B-A400M Q4 (MoE) | 78,5 | 47,7 | ≈ 27 | ≈ 10 a 13 |
| Granite 3B-A800M Q4 (MoE) | 38,5 | 25,1 | ≈ 13 | ≈ 5 a 7 |
| Granite 2B Q4 (denso) | 14,4 | 10,6 | ≈ 5 | ≈ 2 a 3 |

**Calibração.** O benchmark público de Pi 4 (yosefdenham/pi-llm-bench, Pi 4 Model B de 4 GB a 1,5 GHz, llama.cpp b10991, mesmos parâmetros) mediu:
- TinyLlama Q4_K_M: 12,41 (leitura) e 5,54 (geração) tokens/s;
- Qwen2.5-1.5B Q4_K_M: 9,05 (leitura) e 3,76 (geração) tokens/s.

Na emulação, o TinyLlama deu 35,95 e 26,52 tokens/s (média das duas medidas da rodada), e o Qwen2.5 deu 26,47 e 14,35 tokens/s. A razão Pi ÷ emulação fica assim:
- **leitura do prompt:** 0,345 e 0,342, quase iguais;
- **geração:** 0,209 e 0,262, uma diferença de 25%, abaixo do limite de 30% do protocolo.

A estimativa usa as duas razões, e por isso a geração aparece como faixa. É uma estimativa, não uma medida no Pi.

**Leitura dos resultados.** O MoE de 3B tem mais parâmetros que o denso de 2B e usa um pouco mais de memória. Mesmo assim, gera texto cerca de 2,4 vezes mais rápido, porque usa só 800 milhões de parâmetros por palavra, contra 2,5 bilhões do denso.

## E4: exemplo de tradução (Granite 3B-A800M)
Três frases foram pedidas "em guarani". O modelo devolveu as frases em português, quase iguais (`resultados/e4-traducao/saida.txt`). O Granite não foi treinado em guarani: o model card lista 12 idiomas, e nenhum é indígena. Isso confirma que o limite para traduzir está no treino do modelo na língua, e não no aparelho.

## Desvios do protocolo
- **Granite 3.1 2B denso (Q4_K_M):** entrou depois do protocolo, como comparação com um modelo denso da mesma família.
- **Repetições:** foram 5, e não 3, porque o computador tinha outros programas rodando.
- **Contexto:** `-c 4096` foi acrescentado depois que o contexto padrão estourou a memória. A execução que falhou está guardada.
- **Execução extra:** uma rodada com `--no-repack` no Q8_0, para explicar o pico de memória.
- **Frases do E4:** foram escritas pela equipe e não tiradas de um material da Central.

## Limites
- Não é medida no Pi: a velocidade é estimada por calibração com um benchmark de terceiros, preliminar.
- O limite de 3 GB supõe que o Kolibri e o resto da Central caibam em 1 GB, e isso não foi medido.
- Temperatura e consumo de energia do Pi não foram medidos.
