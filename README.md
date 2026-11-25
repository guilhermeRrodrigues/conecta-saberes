# Rede Conecta Saberes: protótipo com um Raspberry Pi 4

Este é o protótipo do paper de Mérito Científico (TBR 2026, Overclock). A **Central** cria uma rede Wi-Fi própria, sem internet. Ela serve o Kolibri e uma página inicial acessível, organizada pela BNCC. O **Mensageiro** leva as atualizações até ela. Por enquanto o Mensageiro roda no Mac; quando houver o segundo Pi, o mesmo script roda nele.

| Pasta | O que é |
|---|---|
| `central/` | Instalação, serviços, hotspot (`modo.sh`), medição (`medir.sh`), API e `aplicar.sh` |
| `site/` | Gerador da página inicial (`gerar.py`) e modelo (HTML, CSS e JS sem CDN) |
| `conteudo/` | `conteudo.json` de exemplo e os `arquivos/` (PDFs, vídeos, Libras) |
| `mensageiro/` | `mensageiro.sh preparar` e `entregar` |
| `testes/` | `python3 -m unittest discover -s testes -p 'teste_*.py'` |

## 1. Gravar o cartão

Use o Raspberry Pi Imager e escolha **Raspberry Pi OS (other) → Raspberry Pi OS Lite (Legacy, 64-bit)**, que é a versão Bookworm. Use o microSD de 64 GB.

Na engrenagem de personalização, defina:
- hostname `central`;
- usuário e senha;
- SSH ligado;
- o Wi-Fi de casa;
- o fuso `America/Sao_Paulo`.

## 2. Instalar a Central

Ainda no Wi-Fi de casa:

```sh
rsync -a --exclude .git ~/dev/conecta-saberes/ USUARIO@central.local:conecta-saberes/
ssh USUARIO@central.local
cd conecta-saberes && sudo ./central/instalar.sh          # rede aberta
# ou: sudo SENHA_WIFI='escola123' ./central/instalar.sh    # rede com senha (WPA2)
```

Depois da instalação:
1. Abra `http://central.local:8080`, crie a instituição no assistente do Kolibri e permita **acesso sem login**.
2. Em *Dispositivo → Canais*, importe os canais em português.
3. Confira a página inicial em `http://central.local`.

## 3. Ligar a rede da escola

```sh
sudo /opt/conecta/central/modo.sh escola     # o SSH pelo Wi-Fi de casa cai
```

Conecte o celular (ou o Mac) em **ConectaSaberes**. O celular costuma abrir sozinho o aviso "entrar na rede", que leva à página inicial. Se não abrir, digite `10.42.0.1`. Pelo Mac, o acesso é `ssh USUARIO@10.42.0.1`. Para voltar à internet de casa, rode `sudo /opt/conecta/central/modo.sh casa`.

## 4. Conteúdo

A página é gerada a partir de `/srv/conecta/conteudo/conteudo.json`. Cada item tem um tipo:

| Tipo | Campos obrigatórios |
|---|---|
| `texto` | `titulo` |
| `pdf`, `video`, `audio` | `titulo` e `arquivo` |
| `kolibri` | `titulo` e `url` (caminho dentro do Kolibri) |
| `link` | `titulo` e `url` |

Os campos opcionais são `descricao`, `habilidade` (código BNCC), `fonte` e `libras` (MP4). Os arquivos ficam sempre em `arquivos/`.

O botão **Ouvir** é um MP3 gerado no Pi pelo espeak-ng. Para uma voz mais natural, instale o Piper e defina `PIPER_MODELO=/caminho/pt_BR-....onnx`. Depois de editar, rode:

```sh
python3 /opt/conecta/site/gerar.py --conteudo /srv/conecta/conteudo --saida /srv/conecta/www
```

Só use material de licença aberta ou autorizado, sempre com a fonte.

## 5. Mensageiro (H2: tempo de atualização)

Monte o pacote no Mac:
- `mensageiro/pacote/conteudo/` tem o mesmo formato de `conteudo/`;
- `mensageiro/pacote/kolibri/canais.txt` é opcional e lista um ID de canal por linha.

Para entregar:

```sh
./mensageiro/mensageiro.sh preparar                          # em casa (exporta canais, se houver)
# conecte o Mac no Wi-Fi ConectaSaberes
DISTANCIA_M=10 ./mensageiro/mensageiro.sh entregar USUARIO@10.42.0.1
```

Cada entrega grava uma linha em `mensageiro/atualizacoes.csv` com:
- o tamanho do pacote;
- os bytes copiados;
- o tempo da cópia, o tempo de aplicar e o tempo total;
- o sinal em dBm com que a Central ouviu o Mensageiro.

Repita a entrega em distâncias diferentes para chegar ao "tempo padrão" que o paper pede.

## 6. Medições (H1 e autonomia)

```sh
sudo systemctl start conecta-medir      # grava /srv/conecta/dados/medicao-*.csv a cada 10 s
curl http://10.42.0.1/api/status        # clientes, temperatura e carga agora
```

- **H1:** conecte 10, 12 e 15 celulares, cada um abrindo um vídeo. Veja a coluna `clientes_wifi`.
- **Autonomia:** ligue a Central no power bank com o `conecta-medir` rodando. A última linha do CSV marca a hora em que o Pi desligou.
- **Atenção:** o Wi-Fi interno do Pi 4 no modo ponto de acesso tem limite de clientes. Fóruns relatam algo perto de 8 a 10. Se o teste travar nesse número, o limite é do chip, não da Central. Nesse caso, teste com um adaptador Wi-Fi USB que suporte modo AP ou com um roteador ligado ao Pi.

## 7. Teste de uso (H3)

A ficha do Apêndice A fica em `http://10.42.0.1/teste-de-uso.html`. Ela tem cronômetro por tarefa, a nota de 1 a 5 e um comentário. As fichas são gravadas em `/srv/conecta/dados/teste-de-uso.jsonl`, e a planilha sai em `/api/teste-de-uso.csv`.

## 8. Painel de uso, volta do Mensageiro e aulas da comunidade

- **Painel de uso** (`/painel.html`, `/api/uso`, `/api/uso.csv`): conta quantas vezes cada material foi aberto, por dia. Não guarda IP, nome nem horário de ninguém, só contagens em `/srv/conecta/dados/uso.json`.
- **Aulas da comunidade** (`/professor.html`): o professor envia um PDF, MP4 ou MP3 de até 200 MB com o PIN. O envio só fica ligado se a instalação recebeu `PIN_PROFESSOR`; só o hash do PIN fica no Pi:
  ```sh
  sudo PIN_PROFESSOR='1234' ./central/instalar.sh
  ```
  A aula fica em `/srv/conecta/saida/aulas/`.
- **Volta do Mensageiro:** no fim de cada `entregar`, o `aplicar.sh` prepara `/srv/conecta/saida/` (uso agregado e última medição), e o Mensageiro traz tudo para `mensageiro/retorno/<data>-<escola>/`. As aulas só são apagadas da Central depois de chegarem inteiras. O CSV ganha as colunas `bytes_volta` e `s_volta`.
- **Levar as aulas para as outras escolas:** em casa, `./mensageiro/mensageiro.sh incorporar` coloca as aulas trazidas no pacote, no componente "Aulas da comunidade". A próxima entrega leva essas aulas a todas as Centrais.

## Medições e protocolo

O protocolo de cada rodada de medições é escrito e commitado **antes** dos testes, em `testes/PROTOCOLO-*.md`. Os resultados ficam em `testes/resultados/`, com data, máquina e comando. As fichas de alunos e os vídeos não entram no repositório.

| Script | Medição |
|---|---|
| `testes/carga.py` | M1: carga simulada (p50, p95, erros) |
| `mensageiro/mensageiro.sh entregar` | M2: tempo de entrega e de volta |
| `testes/boot.sh` | M3: da reinicialização até a página responder |
| `testes/acessibilidade.sh` | M4: axe e Lighthouse (conformidade WCAG, não é a H3) |
| `testes/wifi.sh` | M6: vazão do hotspot com o iperf3, rodado pela equipe |

## Licença e como citar

Código sob a licença MIT (veja `LICENSE`). Os conteúdos educacionais que você instalar na Central mantêm as licenças deles.

> OVERCLOCK ROBOTICS. **Rede Conecta Saberes**: protótipo de rede escolar sem internet com Raspberry Pi. 2026. Disponível em: https://github.com/guilhermeRrodrigues/conecta-saberes.

Projeto de Mérito Científico da equipe Overclock no Torneio Brasil de Robótica 2026.
