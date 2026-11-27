# Protocolo do estudo de IA local (27/11/2026)

Este protocolo foi escrito **antes** das medições. O estudo é uma **emulação**, não um teste no Raspberry Pi. Os resultados ficam em `testes/ia-local/`, com o comando e a saída de cada medição.

## Pergunta
Um modelo de IA do tipo *Mixture of Experts* (MoE), quantizado, cabe na memória da Central (Raspberry Pi 4, 4 GB) junto com o Kolibri? Com que velocidade ele deve gerar texto?

O uso pensado é ajudar a traduzir materiais para línguas indígenas. **A qualidade da tradução não é medida aqui.** Nenhum dos modelos testados foi treinado em língua indígena, e só falantes podem avaliar uma tradução.

## Ambiente (emulação)
- **Computador:** MacBook da equipe (Apple M5), com Docker `linux/arm64`.
- **Limites do contêiner:** 4 CPUs e **3 GB** de memória. O limite fica abaixo de 4 GB porque, na Central, o Kolibri, o nginx e o ponto de acesso também usam memória.
- **Runtime:** llama.cpp b12816, compilado com `-mcpu=cortex-a72` e `GGML_CPU_ARM_ARCH=armv8-a+crc`, sem instruções que o processador do Pi 4 não tem (dotprod, i8mm, SVE). O binário é conferido com `objdump`.
- **Parâmetros:** `llama-bench -t 4 -p 512 -n 128 -r 3`, os mesmos do benchmark público de Pi 4 usado na calibração (DENHAM, 2026).

## Modelos
- **MoE:** IBM Granite 3.1 1B-A400M (1,3 bilhão de parâmetros, 400 milhões ativos por token) em Q8_0 e Q4_K_M, e Granite 3.1 3B-A800M (3,3 bilhões, 800 milhões ativos) em Q4_K_M.
- **Densos:**
  - para comparação: Qwen2.5-1.5B-Instruct Q4_K_M;
  - para calibração: TinyLlama 1.1B Q4_K_M.
- **Não baixado:** OLMoE-1B-7B Q4_K_M, com 4,21 GB, porque já é maior que a memória da Central. Fica registrado só pelo tamanho do arquivo.

## Medições
- **E1. Cabe na memória?** Pico de memória do processo (`/usr/bin/time -v`, "Maximum resident set size") numa geração de 128 tokens, com o limite de 3 GB.
  - **Critério:** o modelo "cabe" se o pico ficar abaixo de 3 GB sem o contêiner ser encerrado por falta de memória.
- **E2. Roda no processador do Pi?** O binário compilado para o Cortex-A72 executa o modelo até o fim.
  - **Critério:** termina sem erro.
- **E3. Velocidade estimada no Pi 4.** São medidos os tokens/s de geração (tg128) e de leitura do prompt (pp512) na emulação. A estimativa para o Pi multiplica o valor emulado pela razão "Pi real ÷ emulação" do TinyLlama e do Qwen2.5-1.5B, que têm medida pública em Pi 4 (DENHAM, 2026).
  - **Registro:** as duas razões e a estimativa. Se as duas razões diferirem mais de 30%, a estimativa é registrada como pouco confiável.
  - **Sem critério de aceite:** é uma estimativa, não uma medida.
- **E4. Exemplo de tradução.** Três frases curtas de material da Central são pedidas em guarani ao Granite 3B-A800M. A saída é só registrada, **sem avaliação de qualidade**.

## Limites
- Velocidade e temperatura do Pi real não são medidas, e a emulação não reproduz o processador do Pi: a estimativa de E3 depende da calibração.
- A medição no próprio Pi é o próximo passo, com os mesmos comandos.
