#!/usr/bin/env python3
"""API pequena da Central, atrás do nginx em /api/.

    POST /api/teste-de-uso      grava uma ficha do teste de uso (JSON)
    GET  /api/teste-de-uso.csv  planilha com todas as fichas
    GET  /api/status            clientes no Wi-Fi, temperatura e carga
    POST /api/abriu             conta +1 abertura de um item (painel de uso; sem IP, sem aluno)
    GET  /api/uso  /api/uso.csv contagem de aberturas por dia e por item
    POST /api/aula-local        o professor envia uma aula (PDF, MP4 ou MP3) com o PIN;
                                ela vai para saida/aulas e o Mensageiro leva na volta

Só biblioteca padrão. Escuta em 127.0.0.1; quem fala com os celulares é o nginx.
"""
import argparse
import csv
import hashlib
import hmac
import io
import json
import os
import subprocess
import threading
import time
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

LIMITE = 16 * 1024
LIMITE_AULA = 200 * 1024 * 1024
TIPOS_AULA = {"application/pdf": ("pdf", "pdf"), "video/mp4": ("mp4", "video"),
              "audio/mpeg": ("mp3", "audio")}
_trava = threading.Lock()
_trava_uso = threading.Lock()


# ------------------------------------------------------------ painel de uso

def ler_uso(arquivo):
    """{"AAAA-MM-DD": {"item": n}}. Só contagens: nada de IP, nome ou horário."""
    try:
        with open(arquivo, encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def gravar_json(arquivo, obj):
    os.makedirs(os.path.dirname(os.path.abspath(arquivo)), exist_ok=True)
    tmp = arquivo + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, sort_keys=True)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, arquivo)


def validar_item(d):
    if not isinstance(d, dict):
        return None
    item = d.get("item")
    if not isinstance(item, str):
        return None
    item = " ".join(item.split())
    if not item or len(item) > 200:
        return None
    return item


def contar(arquivo, item, dia=None):
    dia = dia or time.strftime("%Y-%m-%d")
    with _trava_uso:
        uso = ler_uso(arquivo)
        do_dia = uso.setdefault(dia, {})
        if item not in do_dia and len(do_dia) >= 2000:
            return False  # limite contra enchimento do cartão
        do_dia[item] = do_dia.get(item, 0) + 1
        gravar_json(arquivo, uso)
    return True


def uso_csv(uso):
    s = io.StringIO()
    w = csv.writer(s)
    w.writerow(["dia", "item", "aberturas"])
    for dia in sorted(uso):
        for item, n in sorted(uso[dia].items(), key=lambda x: (-x[1], x[0])):
            w.writerow([dia, item, n])
    return "\ufeff" + s.getvalue()


# -------------------------------------------------------- aula da comunidade

def hash_pin(pin):
    return hashlib.sha256(pin.strip().encode("utf-8")).hexdigest()


def pin_confere(arquivo_pin, pin):
    try:
        with open(arquivo_pin, encoding="utf-8") as f:
            certo = f.read().strip()
    except OSError:
        return None  # envio desligado: não há PIN configurado
    return bool(certo) and hmac.compare_digest(certo, hash_pin(pin or ""))


def _cabecalho(headers, nome, maximo):
    v = urllib.parse.unquote(headers.get(nome, "") or "")
    v = " ".join(v.split())
    return v if len(v) <= maximo else None


def validar_ficha(d):
    if not isinstance(d, dict):
        return "corpo precisa ser um objeto JSON"
    p = d.get("participante")
    if not isinstance(p, str) or not p.strip() or len(p) > 20:
        return "participante inválido"
    t = d.get("tarefas")
    if not isinstance(t, list) or len(t) != 3:
        return "são 3 tarefas"
    for x in t:
        if not isinstance(x, dict) or not isinstance(x.get("conseguiu"), bool):
            return "cada tarefa precisa de conseguiu (true/false)"
        s = x.get("segundos")
        if not isinstance(s, int) or isinstance(s, bool) or not 0 <= s <= 3600:
            return "segundos fora do intervalo"
    n = d.get("nota")
    if not isinstance(n, int) or isinstance(n, bool) or not 1 <= n <= 5:
        return "nota de 1 a 5"
    for campo, maximo in (("perfil", 200), ("comentario", 1000)):
        v = d.get(campo, "")
        if not isinstance(v, str) or len(v) > maximo:
            return "%s inválido" % campo
    return None


def ler_fichas(arquivo):
    if not os.path.exists(arquivo):
        return []
    with open(arquivo, encoding="utf-8") as f:
        return [json.loads(linha) for linha in f if linha.strip()]


def fichas_csv(fichas):
    s = io.StringIO()
    w = csv.writer(s)
    w.writerow(["data_hora", "participante", "perfil",
                "t1_conseguiu", "t1_s", "t2_conseguiu", "t2_s", "t3_conseguiu", "t3_s",
                "nota", "comentario"])
    for f in fichas:
        linha = [f.get("data_hora", ""), f["participante"], f.get("perfil", "")]
        for t in sorted(f["tarefas"], key=lambda x: x.get("tarefa", 0)):
            linha += ["sim" if t["conseguiu"] else "não", t["segundos"]]
        linha += [f["nota"], f.get("comentario", "")]
        w.writerow(linha)
    return "﻿" + s.getvalue()  # BOM para o Excel abrir com acento


def status():
    def cmd(*args):
        try:
            return subprocess.run(args, capture_output=True, text=True, timeout=3).stdout
        except (OSError, subprocess.SubprocessError):
            return ""
    clientes = cmd("iw", "dev", "wlan0", "station", "dump").count("Station ")
    temp = None
    try:
        with open("/sys/class/thermal/thermal_zone0/temp") as f:
            temp = int(f.read().strip()) / 1000.0
    except OSError:
        pass
    try:
        carga = os.getloadavg()[0]
    except OSError:
        carga = None
    return {"clientes_wifi": clientes, "temperatura_c": temp, "carga_1min": carga,
            "hora": time.strftime("%Y-%m-%d %H:%M:%S")}


class Api(BaseHTTPRequestHandler):
    arquivo = "teste-de-uso.jsonl"
    arquivo_uso = "uso.json"
    arquivo_pin = "pin-professor.sha256"
    pasta_saida = "saida"
    server_version = "ConectaSaberes/1"

    def _responder(self, codigo, corpo, tipo="application/json; charset=utf-8", extra=None):
        dados = corpo.encode("utf-8") if isinstance(corpo, str) else corpo
        self.send_response(codigo)
        self.send_header("Content-Type", tipo)
        self.send_header("Content-Length", str(len(dados)))
        self.send_header("Cache-Control", "no-store")
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(dados)

    def _json(self, codigo, obj):
        self._responder(codigo, json.dumps(obj, ensure_ascii=False))

    def do_GET(self):
        if self.path == "/api/status":
            self._json(200, status())
        elif self.path == "/api/uso":
            uso = ler_uso(self.arquivo_uso)
            total = sum(sum(d.values()) for d in uso.values())
            self._json(200, {"dias": uso, "total": total})
        elif self.path == "/api/uso.csv":
            self._responder(200, uso_csv(ler_uso(self.arquivo_uso)), "text/csv; charset=utf-8",
                            {"Content-Disposition": 'attachment; filename="uso.csv"'})
        elif self.path == "/api/teste-de-uso.csv":
            with _trava:
                fichas = ler_fichas(self.arquivo)
            self._responder(200, fichas_csv(fichas), "text/csv; charset=utf-8",
                            {"Content-Disposition": 'attachment; filename="teste-de-uso.csv"'})
        else:
            self._json(404, {"erro": "não encontrado"})

    def _tamanho(self):
        try:
            return int(self.headers.get("Content-Length", "0"))
        except ValueError:
            return -1

    def do_POST(self):
        if self.path == "/api/abriu":
            self._abriu()
        elif self.path == "/api/aula-local":
            self._aula_local()
        elif self.path == "/api/teste-de-uso":
            self._ficha()
        else:
            self._json(404, {"erro": "não encontrado"})

    def _abriu(self):
        tamanho = self._tamanho()
        if not 0 < tamanho <= 1024:
            self._json(413, {"erro": "corpo vazio ou grande demais"})
            return
        try:
            d = json.loads(self.rfile.read(tamanho).decode("utf-8"))
        except (ValueError, UnicodeDecodeError):
            self._json(400, {"erro": "JSON inválido"})
            return
        item = validar_item(d)
        if not item:
            self._json(400, {"erro": "item inválido"})
            return
        if not contar(self.arquivo_uso, item):
            self._json(429, {"erro": "limite de itens do dia"})
            return
        self._json(201, {"ok": True})

    def _aula_local(self):
        ok = pin_confere(self.arquivo_pin, urllib.parse.unquote(self.headers.get("X-PIN", "")))
        if ok is None:
            self._json(403, {"erro": "envio de aulas desligado nesta Central (sem PIN)"})
            return
        if not ok:
            time.sleep(1)  # atrasa tentativas de adivinhar o PIN
            self._json(403, {"erro": "PIN errado"})
            return
        tipo = (self.headers.get("Content-Type") or "").split(";")[0].strip().lower()
        if tipo not in TIPOS_AULA:
            self._json(415, {"erro": "só PDF, MP4 ou MP3"})
            return
        tamanho = self._tamanho()
        if not 0 < tamanho <= LIMITE_AULA:
            self._json(413, {"erro": "arquivo vazio ou maior que 200 MB"})
            return
        titulo = _cabecalho(self.headers, "X-Titulo", 120)
        descricao = _cabecalho(self.headers, "X-Descricao", 500)
        autor = _cabecalho(self.headers, "X-Autor", 120)
        if not titulo or descricao is None or autor is None:
            self._json(400, {"erro": "título obrigatório (até 120 letras)"})
            return
        ext, tipo_item = TIPOS_AULA[tipo]
        ident = time.strftime("%Y%m%d-%H%M%S-") + hashlib.sha1(os.urandom(8)).hexdigest()[:6]
        pasta = os.path.join(self.pasta_saida, "aulas")
        os.makedirs(pasta, exist_ok=True)
        destino = os.path.join(pasta, "%s.%s" % (ident, ext))
        tmp = destino + ".parcial"
        faltam = tamanho
        try:
            with open(tmp, "wb") as f:
                while faltam > 0:
                    bloco = self.rfile.read(min(faltam, 1024 * 1024))
                    if not bloco:
                        raise OSError("conexão interrompida")
                    f.write(bloco)
                    faltam -= len(bloco)
                f.flush()
                os.fsync(f.fileno())
        except OSError:
            if os.path.exists(tmp):
                os.remove(tmp)
            self._json(400, {"erro": "envio interrompido"})
            return
        os.replace(tmp, destino)
        meta = {"id": ident, "titulo": titulo, "descricao": descricao, "autor": autor,
                "tipo": tipo_item, "arquivo": os.path.basename(destino),
                "data": time.strftime("%Y-%m-%d"), "bytes": tamanho}
        gravar_json(os.path.join(pasta, ident + ".json"), meta)
        self._json(201, {"ok": True, "id": ident})

    def _ficha(self):
        try:
            tamanho = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            tamanho = -1
        if not 0 < tamanho <= LIMITE:
            self._json(413, {"erro": "corpo vazio ou grande demais"})
            return
        try:
            d = json.loads(self.rfile.read(tamanho).decode("utf-8"))
        except (ValueError, UnicodeDecodeError):
            self._json(400, {"erro": "JSON inválido"})
            return
        erro = validar_ficha(d)
        if erro:
            self._json(400, {"erro": erro})
            return
        ficha = {
            "data_hora": time.strftime("%Y-%m-%d %H:%M:%S"),
            "participante": d["participante"].strip(),
            "perfil": d.get("perfil", "").strip(),
            "tarefas": [{"tarefa": i + 1, "conseguiu": t["conseguiu"], "segundos": t["segundos"]}
                        for i, t in enumerate(d["tarefas"])],
            "nota": d["nota"],
            "comentario": d.get("comentario", "").strip(),
        }
        with _trava:
            os.makedirs(os.path.dirname(os.path.abspath(self.arquivo)), exist_ok=True)
            with open(self.arquivo, "a", encoding="utf-8") as f:
                f.write(json.dumps(ficha, ensure_ascii=False) + "\n")
                f.flush()
                os.fsync(f.fileno())
        self._json(201, {"ok": True})

    def log_message(self, fmt, *args):
        pass  # o nginx já registra os acessos


def criar(porta, arquivo, host="127.0.0.1", saida=None):
    dados = os.path.dirname(os.path.abspath(arquivo))
    classe = type("ApiConfigurada", (Api,), {
        "arquivo": arquivo,
        "arquivo_uso": os.path.join(dados, "uso.json"),
        "arquivo_pin": os.path.join(dados, "pin-professor.sha256"),
        "pasta_saida": saida or os.path.join(os.path.dirname(dados), "saida"),
    })
    return ThreadingHTTPServer((host, porta), classe)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--porta", type=int, default=8090)
    ap.add_argument("--dados", default="/srv/conecta/dados")
    ap.add_argument("--saida", default="/srv/conecta/saida")
    a = ap.parse_args()
    srv = criar(a.porta, os.path.join(a.dados, "teste-de-uso.jsonl"), saida=a.saida)
    print("API em 127.0.0.1:%d" % a.porta, flush=True)
    srv.serve_forever()


if __name__ == "__main__":
    main()
