# Protocolo das medições de 24/11/2026

Este protocolo foi escrito **antes** das medições e commitado no GitHub antes do primeiro resultado. O horário do commit prova a ordem. Os resultados ficam em `testes/resultados/`, um arquivo por medição, com a data, a máquina e o comando. Se um critério não for atingido, o resultado é registrado como falha e não muda o critério.

## Ambiente
- **Central:** Raspberry Pi 4 com o Raspberry Pi OS Lite 64-bit (Bookworm), Kolibri e nginx, como em `central/instalar.sh`.
- **Mensageiro e cliente de teste:** um MacBook (macOS), fazendo o papel do Mensageiro e dos alunos simulados.
- **Rede:** salvo indicação, as medições são feitas com a Central no **modo casa** (Wi-Fi da casa, acesso por `central.local`). O modo escola desliga o SSH. Por isso, os resultados medem o servidor e a lógica do Mensageiro, e **não** o hotspot da Central nem celulares reais.

## M1. Carga simulada (relacionada à H1)
- **Pergunta:** a Central responde rápido quando vários alunos pedem conteúdo ao mesmo tempo?
- **Método:** `python3 testes/carga.py --base http://central.local --clientes N --segundos 60`, com N = 10, 20 e 30.
  - Cada cliente simulado pede em laço a página inicial, `/api/status` e um arquivo de conteúdo.
  - Durante a carga, o `central/medir.sh 5` roda na Central e registra a carga da CPU, a temperatura e o throttling.
- **Critério de aceite:** com N = 10, o p95 do tempo de resposta fica abaixo de 2 s e a taxa de erro é de 0%.
- **Falha:** p95 de 2 s ou mais, ou qualquer erro HTTP ou de conexão com N = 10.
  - Com N = 20 e 30, o resultado é só registrado, sem critério, para achar o limite.
- **Limite:** isso não substitui o teste com 10 celulares reais no hotspot, e a H1 continua parcial.

## M2. Entrega do Mensageiro (H2) e entrega interrompida
- **Pergunta:** quanto tempo leva uma entrega e, se a cópia for interrompida, a Central fica com o conteúdo anterior?
- **Método, entrega completa:** 3 repetições de `mensageiro/mensageiro.sh entregar central@central.local` com o mesmo pacote. O tamanho e os tempos ficam em `atualizacoes.csv`.
- **Método, entrega interrompida:** o rsync é cortado com `timeout` antes do fim, e o `aplicar.sh` não é chamado. Depois, `curl http://central.local/` deve continuar servindo a versão anterior, conferida por um marcador na página.
- **Critério de aceite:**
  - as 3 entregas completas terminam sem erro;
  - na entrega interrompida, o marcador da página **não** muda.
- **Falha:** a página mostra conteúdo pela metade ou o marcador novo sem que o `aplicar.sh` tenha rodado.

## M3. Tempo de inicialização
- **Método:** `sudo reboot` na Central. Do Mac, um laço tenta `curl http://central.local/` a cada 1 s e registra o tempo até a primeira resposta 200. São 3 repetições.
- **Registro:** média, mínimo e máximo. Não há critério de aceite, porque é uma caracterização.

## M4. Acessibilidade técnica (conformidade, não é a H3)
- **Método:**
  - `npx @axe-core/cli http://central.local/`;
  - `npx lighthouse http://central.local/ --only-categories=accessibility`;
  - o mesmo na página do Kolibri, em `:8080`.
- **Critério de aceite:** a página inicial da Rede tem 0 violações `critical` ou `serious` no axe e nota de acessibilidade do Lighthouse ≥ 90.
- **Limite:** isso mede só a conformidade com a WCAG. A **H3 só pode ser testada com alunos com deficiência**, o que fica para a próxima rodada.
  - O Kolibri é software de terceiros, e o resultado dele é só registrado.

## M5. Volta do Mensageiro e painel de uso (demonstração)
- **Método:**
  1. Com o painel de uso ligado, abrir a página e 2 itens.
  2. Fazer 1 entrega.
  3. Conferir que voltaram para o Mac, em `mensageiro/retorno/<data>/`, as contagens agregadas de uso e as aulas locais enviadas.
- **Critério de aceite:**
  - o retorno contém as contagens;
  - **nenhum dado identifica o aluno** (sem IP, sem nome, sem horário individual);
  - uma aula local enviada com o PIN aparece na página depois da entrega seguinte.
- **Limite:** existe uma Central só. Por isso a ida "entre escolas" é demonstrada na mesma Central: a aula é enviada, recolhida pelo Mensageiro e reentregue.

## M6. Wi-Fi do hotspot (para a equipe)
- **Método:** `testes/wifi.sh`, com o Mac ligado à rede ConectaSaberes. Roda o `iperf3` a 1, 5 e 10 m da Central.
- **Situação:** só é feito com o hotspot ligado. Se não rodar, não entra no paper.
