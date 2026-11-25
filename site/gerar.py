#!/usr/bin/env python3
"""Gera o site estático da Central a partir de conteudo.json.

    python3 gerar.py --conteudo /srv/conecta/conteudo --saida /srv/conecta/www

Só usa a biblioteca padrão (roda no Python 3.9 do Mac e no 3.11 do Pi).
O áudio do botão "ouvir" é gerado aqui, no Pi, com Piper (se PIPER_MODELO
apontar para um modelo .onnx) ou espeak-ng, e convertido para MP3 com lame.
Sem nenhum desses programas o site é gerado sem os botões "ouvir".
"""
import argparse
import hashlib
import html
import json
import os
import shutil
import subprocess
import sys
import tempfile
import urllib.parse

AQUI = os.path.dirname(os.path.abspath(__file__))
MODELO = os.path.join(AQUI, "modelo")

TIPOS = ("texto", "pdf", "video", "audio", "kolibri", "link")
ROTULO_TIPO = {
    "texto": "Texto",
    "pdf": "Livro ou apostila (PDF)",
    "video": "Vídeo",
    "audio": "Áudio",
    "kolibri": "Aula no Kolibri",
    "link": "Página",
}


class ErroConteudo(Exception):
    pass


# ---------------------------------------------------------------- conteúdo

def carregar(pasta):
    caminho = os.path.join(pasta, "conteudo.json")
    try:
        with open(caminho, encoding="utf-8") as f:
            dados = json.load(f)
    except FileNotFoundError:
        raise ErroConteudo("não achei %s" % caminho)
    except json.JSONDecodeError as e:
        raise ErroConteudo("%s: JSON inválido na linha %d: %s" % (caminho, e.lineno, e.msg))
    validar(dados, pasta)
    return dados


def validar(dados, pasta):
    """Confere o formato; levanta ErroConteudo apontando onde está o problema."""
    if not isinstance(dados.get("titulo"), str):
        raise ErroConteudo("falta \"titulo\" no conteudo.json")
    etapas = dados.get("etapas")
    if not isinstance(etapas, list) or not etapas:
        raise ErroConteudo("\"etapas\" precisa ser uma lista com pelo menos uma etapa")
    ids = set()
    for e in etapas:
        _id(e, "etapa", ids)
        for c in e.get("componentes", []):
            _id(c, "componente da etapa %s" % e["id"], set())
            for n, item in enumerate(c.get("itens", []), 1):
                onde = "%s/%s item %d" % (e["id"], c["id"], n)
                if not item.get("titulo"):
                    raise ErroConteudo("%s: falta \"titulo\"" % onde)
                tipo = item.get("tipo")
                if tipo not in TIPOS:
                    raise ErroConteudo("%s: tipo %r inválido (use %s)" % (onde, tipo, ", ".join(TIPOS)))
                if tipo in ("pdf", "video", "audio") and not item.get("arquivo"):
                    raise ErroConteudo("%s: tipo %s precisa de \"arquivo\"" % (onde, tipo))
                if tipo in ("kolibri", "link") and not item.get("url"):
                    raise ErroConteudo("%s: tipo %s precisa de \"url\"" % (onde, tipo))
                for chave in ("arquivo", "libras"):
                    if item.get(chave):
                        _arquivo_seguro(item[chave], onde)


def _id(obj, oque, vistos):
    i = obj.get("id")
    if not isinstance(i, str) or not i or not all(ch.isalnum() or ch in "-_" for ch in i):
        raise ErroConteudo("%s sem \"id\" válido (letras, números, - e _): %r" % (oque, i))
    if i in vistos:
        raise ErroConteudo("%s: id repetido %r" % (oque, i))
    vistos.add(i)
    if not obj.get("nome"):
        raise ErroConteudo("%s %s: falta \"nome\"" % (oque, i))


def _arquivo_seguro(rel, onde):
    norm = os.path.normpath(rel)
    if os.path.isabs(rel) or not norm.startswith("arquivos" + os.sep):
        raise ErroConteudo("%s: o arquivo %r precisa estar dentro de arquivos/" % (onde, rel))


def faltando(dados, pasta):
    falta = []
    for e in dados["etapas"]:
        for c in e.get("componentes", []):
            for item in c.get("itens", []):
                for chave in ("arquivo", "libras"):
                    rel = item.get(chave)
                    if rel and not os.path.isfile(os.path.join(pasta, rel)):
                        falta.append(rel)
    return falta


# ------------------------------------------------------------------- áudio

class Voz:
    """Transforma texto em MP3 (ou WAV, se não houver lame), com cache por hash."""

    def __init__(self, pasta_audio, motor=None):
        self.pasta = pasta_audio
        self.motor = motor if motor is not None else self._detectar()
        self.lame = shutil.which("lame")
        self.gerados = 0

    @staticmethod
    def _detectar():
        modelo = os.environ.get("PIPER_MODELO")
        if modelo and shutil.which("piper") and os.path.isfile(modelo):
            return "piper"
        if shutil.which("espeak-ng"):
            return "espeak-ng"
        return ""

    def arquivo(self, texto):
        """Devolve o caminho relativo do áudio, ou None se não há motor de voz."""
        if not self.motor or not texto.strip():
            return None
        h = hashlib.sha1(("%s|%s" % (self.motor, texto)).encode("utf-8")).hexdigest()[:16]
        ext = "mp3" if self.lame else "wav"
        nome = "%s.%s" % (h, ext)
        destino = os.path.join(self.pasta, nome)
        if not os.path.exists(destino):
            os.makedirs(self.pasta, exist_ok=True)
            self._sintetizar(texto, destino, ext)
            self.gerados += 1
        return "/audio/" + nome

    def _sintetizar(self, texto, destino, ext):
        with tempfile.TemporaryDirectory() as tmp:
            wav = os.path.join(tmp, "voz.wav")
            if self.motor == "piper":
                subprocess.run(
                    ["piper", "--model", os.environ["PIPER_MODELO"], "--output_file", wav],
                    input=texto.encode("utf-8"), check=True, capture_output=True)
            else:
                subprocess.run(["espeak-ng", "-v", "pt-br", "-s", "150", "-w", wav, texto],
                               check=True, capture_output=True)
            if ext == "mp3":
                subprocess.run(["lame", "--quiet", "-V", "6", wav, destino], check=True)
            else:
                shutil.copyfile(wav, destino)


# -------------------------------------------------------------------- HTML

e = html.escape


def pagina(titulo_site, titulo, corpo):
    with open(os.path.join(MODELO, "pagina.html"), encoding="utf-8") as f:
        modelo = f.read()
    return (modelo
            .replace("{{titulo}}", e(titulo if titulo == titulo_site else "%s · %s" % (titulo, titulo_site)))
            .replace("{{site}}", e(titulo_site))
            .replace("{{corpo}}", corpo))


def botao_ouvir(voz, texto, rotulo):
    rel = voz.arquivo(texto)
    if not rel:
        return ""
    return ('<button type="button" class="ouvir" data-audio="%s" aria-label="Ouvir: %s">'
            '<span aria-hidden="true">🔊</span> Ouvir</button>' % (e(rel), e(rotulo)))


def _url(rel):
    """Caminho do conteúdo (relativo à pasta de conteúdo) como URL absoluta do site."""
    return "/" + "/".join(urllib.parse.quote(p) for p in os.path.normpath(rel).split(os.sep))


def html_item(item, voz, chave=""):
    tipo = item["tipo"]
    titulo = item["titulo"]
    desc = item.get("descricao", "")
    partes = ['<article class="item item-%s" data-item="%s">' % (tipo, e(chave or titulo))]
    partes.append('<p class="tipo">%s</p>' % ROTULO_TIPO[tipo])
    partes.append("<h3>%s</h3>" % e(titulo))
    if desc:
        partes.append("<p>%s</p>" % e(desc))
    acoes = [botao_ouvir(voz, "%s. %s" % (titulo, desc) if desc else titulo, titulo)]
    if tipo == "pdf":
        acoes.append('<a class="botao" href="%s">Abrir o PDF</a>' % e(_url(item["arquivo"])))
    elif tipo == "video":
        partes.append('<video controls preload="none" src="%s"></video>' % e(_url(item["arquivo"])))
    elif tipo == "audio":
        partes.append('<audio controls preload="none" src="%s"></audio>' % e(_url(item["arquivo"])))
    elif tipo == "kolibri":
        acoes.append('<a class="botao" data-kolibri="%s" href="http://10.42.0.1:8080%s">Abrir no Kolibri</a>'
                     % (e(item["url"]), e(item["url"])))
    elif tipo == "link":
        acoes.append('<a class="botao" href="%s">Abrir</a>' % e(item["url"]))
    acoes = [a for a in acoes if a]
    if acoes:
        partes.append('<div class="acoes">%s</div>' % "".join(acoes))
    if item.get("libras"):
        partes.append('<details class="libras"><summary>Ver em Libras</summary>'
                      '<video controls preload="none" src="%s"></video></details>' % e(_url(item["libras"])))
    rodape = []
    if item.get("habilidade"):
        rodape.append('BNCC <abbr title="código da habilidade">%s</abbr>' % e(item["habilidade"]))
    if item.get("autor"):
        rodape.append("Aula da comunidade: %s" % e(item["autor"]))
    if item.get("fonte"):
        rodape.append("Fonte: %s" % e(item["fonte"]))
    if rodape:
        partes.append('<p class="fonte">%s</p>' % " · ".join(rodape))
    partes.append("</article>")
    return "\n".join(partes)


def gerar(pasta_conteudo, pasta_saida, motor=None):
    """Gera o site. Devolve um dicionário com estatísticas e avisos."""
    dados = carregar(pasta_conteudo)
    site = dados["titulo"]
    os.makedirs(pasta_saida, exist_ok=True)
    voz = Voz(os.path.join(pasta_saida, "audio"), motor)

    # arquivos estáticos do modelo
    titulos = {"teste-de-uso.html": "Teste de uso", "painel.html": "Painel de uso",
               "professor.html": "Enviar uma aula"}
    for nome in ("estilo.css", "app.js", "teste-de-uso.html", "teste.js",
                 "painel.html", "painel.js", "professor.html", "professor.js"):
        origem = os.path.join(MODELO, nome)
        if nome.endswith(".html"):
            with open(origem, encoding="utf-8") as f:
                corpo = f.read()
            _escrever(os.path.join(pasta_saida, nome), pagina(site, titulos[nome], corpo))
        else:
            shutil.copyfile(origem, os.path.join(pasta_saida, nome))

    # arquivos do conteúdo (PDFs, vídeos, Libras...)
    arquivos = os.path.join(pasta_conteudo, "arquivos")
    if os.path.isdir(arquivos):
        _espelhar(arquivos, os.path.join(pasta_saida, "arquivos"))

    # página inicial
    intro = dados.get("apresentacao", "")
    corpo = ["<h1>%s</h1>" % e(site)]
    if intro:
        corpo.append('<p class="intro">%s</p>' % e(intro))
        corpo.append(botao_ouvir(voz, intro, "apresentação"))
    corpo.append('<h2>Escolha a etapa</h2><ul class="cartoes">')
    for et in dados["etapas"]:
        n = sum(len(c.get("itens", [])) for c in et.get("componentes", []))
        corpo.append('<li><a href="/etapa-%s.html"><strong>%s</strong><span>%d materiais</span></a></li>'
                     % (e(et["id"]), e(et["nome"]), n))
    corpo.append("</ul>")
    corpo.append('<p class="fonte"><a href="/painel.html">Painel de uso</a> · '
                 '<a href="/professor.html">Professor: enviar uma aula</a></p>')
    _escrever(os.path.join(pasta_saida, "index.html"), pagina(site, site, "\n".join(corpo)))

    # uma página por etapa
    total = 0
    for et in dados["etapas"]:
        corpo = ['<p><a href="/">← Início</a></p>', "<h1>%s</h1>" % e(et["nome"])]
        comps = et.get("componentes", [])
        if len(comps) > 1:
            corpo.append('<nav aria-label="Componentes"><ul class="indice">')
            for c in comps:
                corpo.append('<li><a href="#%s">%s</a></li>' % (e(c["id"]), e(c["nome"])))
            corpo.append("</ul></nav>")
        for c in comps:
            corpo.append('<section id="%s"><h2>%s</h2>' % (e(c["id"]), e(c["nome"])))
            for item in c.get("itens", []):
                corpo.append(html_item(item, voz, "%s/%s/%s" % (et["id"], c["id"], item["titulo"])))
                total += 1
            corpo.append("</section>")
        _escrever(os.path.join(pasta_saida, "etapa-%s.html" % et["id"]),
                  pagina(site, et["nome"], "\n".join(corpo)))

    return {"itens": total, "audios_novos": voz.gerados, "motor_voz": voz.motor or "nenhum",
            "faltando": faltando(dados, pasta_conteudo)}


def _escrever(caminho, texto):
    tmp = caminho + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(texto)
    os.replace(tmp, caminho)


def _espelhar(origem, destino):
    """Copia só o que mudou (tamanho ou data), para não regravar vídeos grandes."""
    for raiz, _, nomes in os.walk(origem):
        rel = os.path.relpath(raiz, origem)
        alvo = os.path.normpath(os.path.join(destino, rel))
        os.makedirs(alvo, exist_ok=True)
        for nome in nomes:
            a, b = os.path.join(raiz, nome), os.path.join(alvo, nome)
            sa = os.stat(a)
            if os.path.exists(b):
                sb = os.stat(b)
                if sb.st_size == sa.st_size and int(sb.st_mtime) == int(sa.st_mtime):
                    continue
            shutil.copy2(a, b)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--conteudo", required=True, help="pasta com conteudo.json e arquivos/")
    ap.add_argument("--saida", required=True, help="pasta servida pelo nginx")
    ap.add_argument("--sem-voz", action="store_true", help="não gera os áudios do botão ouvir")
    a = ap.parse_args()
    try:
        r = gerar(a.conteudo, a.saida, motor="" if a.sem_voz else None)
    except ErroConteudo as err:
        print("ERRO: %s" % err, file=sys.stderr)
        return 1
    print("site gerado: %d materiais, %d áudios novos (voz: %s)"
          % (r["itens"], r["audios_novos"], r["motor_voz"]))
    for rel in r["faltando"]:
        print("AVISO: arquivo citado no conteudo.json não existe: %s" % rel, file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
