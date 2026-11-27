# llama.cpp compilado para o processador do Raspberry Pi 4 (Cortex-A72, ARMv8.0-A, sem dotprod/i8mm/sve)
FROM debian:bookworm-slim AS build
RUN apt-get update && apt-get install -y --no-install-recommends git cmake build-essential ca-certificates binutils && rm -rf /var/lib/apt/lists/*
ARG TAG=b12816
RUN git clone --depth 1 --branch ${TAG} https://github.com/ggml-org/llama.cpp /src
WORKDIR /src
RUN cmake -B build -DGGML_NATIVE=OFF -DGGML_CPU_ARM_ARCH=armv8-a+crc -DLLAMA_CURL=OFF -DLLAMA_BUILD_SERVER=OFF -DBUILD_SHARED_LIBS=OFF \
      -DCMAKE_C_FLAGS="-mcpu=cortex-a72" -DCMAKE_CXX_FLAGS="-mcpu=cortex-a72" \
 && cmake --build build -j8 --target llama-bench llama-completion
# Confere que o binário não usa instruções que o Cortex-A72 não tem
RUN for b in llama-bench llama-completion; do printf '%s proibidas=' $b; objdump -d build/bin/$b | grep -cE '\s(sdot|udot|usdot|smmla|ummla|bfmmla|bfdot)\s' || true; printf '%s controle_fmla=' $b; objdump -d build/bin/$b | grep -cE '\sfmla\s'; done > /src/instr-proibidas.txt; cat /src/instr-proibidas.txt
FROM debian:bookworm-slim
RUN apt-get update && apt-get install -y --no-install-recommends procps time libgomp1 && rm -rf /var/lib/apt/lists/*
COPY --from=build /src/build/bin/ /usr/local/bin/
COPY --from=build /src/instr-proibidas.txt /instr-proibidas.txt
