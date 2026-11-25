#!/usr/bin/env python3
"""API pequena da Central, atrás do nginx em /api/.

    POST /api/teste-de-uso      grava uma ficha do teste de uso (JSON)
    GET  /api/teste-de-uso.csv  planilha com todas as fichas
    GET  /api/status            clientes no Wi-Fi, temperatura e carga

Só biblioteca padrão. Escuta em 127.0.0.1; quem fala com os celulares é o nginx.
"""
import argparse
import csv
import io
import json
import os
import subprocess
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

LIMITE = 16 * 1024
_trava = threading.Lock()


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
        elif self.path == "/api/teste-de-uso.csv":
            with _trava:
                fichas = ler_fichas(self.arquivo)
            self._responder(200, fichas_csv(fichas), "text/csv; charset=utf-8",
                            {"Content-Disposition": 'attachment; filename="teste-de-uso.csv"'})
        else:
            self._json(404, {"erro": "não encontrado"})

    def do_POST(self):
        if self.path != "/api/teste-de-uso":
            self._json(404, {"erro": "não encontrado"})
            return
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


def criar(porta, arquivo, host="127.0.0.1"):
    classe = type("ApiConfigurada", (Api,), {"arquivo": arquivo})
    return ThreadingHTTPServer((host, porta), classe)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--porta", type=int, default=8090)
    ap.add_argument("--dados", default="/srv/conecta/dados")
    a = ap.parse_args()
    srv = criar(a.porta, os.path.join(a.dados, "teste-de-uso.jsonl"))
    print("API em 127.0.0.1:%d" % a.porta, flush=True)
    srv.serve_forever()


if __name__ == "__main__":
    main()
