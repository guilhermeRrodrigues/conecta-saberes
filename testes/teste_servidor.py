"""Testes da API da Central.  python3 -m unittest discover -s testes"""
import json
import os
import shutil
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.parse
import urllib.request

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(RAIZ, "central"))
import servidor  # noqa: E402

FICHA = {
    "participante": "P1", "perfil": "13 anos",
    "tarefas": [{"tarefa": 1, "conseguiu": True, "segundos": 42},
                {"tarefa": 2, "conseguiu": False, "segundos": 90},
                {"tarefa": 3, "conseguiu": True, "segundos": 30}],
    "nota": 4, "comentario": "letra boa, ação difícil",
}


class TesteApi(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.arq = os.path.join(self.tmp, "dados", "teste-de-uso.jsonl")
        self.srv = servidor.criar(0, self.arq)
        self.url = "http://127.0.0.1:%d" % self.srv.server_address[1]
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()

    def tearDown(self):
        self.srv.shutdown()
        self.srv.server_close()
        shutil.rmtree(self.tmp)

    def post(self, corpo):
        dados = corpo if isinstance(corpo, bytes) else json.dumps(corpo).encode()
        req = urllib.request.Request(self.url + "/api/teste-de-uso", data=dados,
                                     headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req) as r:
                return r.status, json.load(r)
        except urllib.error.HTTPError as e:
            return e.code, json.load(e)

    def test_grava_e_exporta_csv(self):
        self.assertEqual(self.post(FICHA)[0], 201)
        self.assertEqual(self.post(dict(FICHA, participante="P2"))[0], 201)
        with urllib.request.urlopen(self.url + "/api/teste-de-uso.csv") as r:
            csv = r.read().decode("utf-8")
        linhas = csv.lstrip("﻿").strip().splitlines()
        self.assertEqual(len(linhas), 3)
        self.assertTrue(linhas[0].startswith("data_hora,participante"))
        self.assertIn("P1,13 anos,sim,42,não,90,sim,30,4,", linhas[1])

    def test_recusa_fichas_invalidas(self):
        ruins = [
            dict(FICHA, nota=6),
            dict(FICHA, nota=True),
            dict(FICHA, participante=""),
            dict(FICHA, tarefas=FICHA["tarefas"][:2]),
            dict(FICHA, tarefas=[{"conseguiu": "sim", "segundos": 1}] * 3),
            dict(FICHA, tarefas=[{"conseguiu": True, "segundos": -1}] * 3),
            dict(FICHA, comentario="x" * 1001),
            [1, 2, 3],
        ]
        for f in ruins:
            codigo, corpo = self.post(f)
            self.assertEqual(codigo, 400, f)
            self.assertIn("erro", corpo)
        self.assertEqual(self.post(b"{ quebrado")[0], 400)
        self.assertFalse(os.path.exists(self.arq))

    def test_status(self):
        with urllib.request.urlopen(self.url + "/api/status") as r:
            s = json.load(r)
        self.assertIn("clientes_wifi", s)
        self.assertIsInstance(s["clientes_wifi"], int)

    def test_rota_desconhecida(self):
        with self.assertRaises(urllib.error.HTTPError) as c:
            urllib.request.urlopen(self.url + "/api/nada")
        self.assertEqual(c.exception.code, 404)


    # ------------------------------------------------ painel de uso
    def req(self, caminho, dados, headers):
        r = urllib.request.Request(self.url + caminho, data=dados, headers=headers)
        try:
            with urllib.request.urlopen(r) as resp:
                return resp.status, json.load(resp)
        except urllib.error.HTTPError as e:
            return e.code, json.load(e)

    def abriu(self, item):
        return self.req("/api/abriu", json.dumps({"item": item}).encode(),
                        {"Content-Type": "application/json"})[0]

    def test_conta_aberturas_sem_ip(self):
        for _ in range(3):
            self.assertEqual(self.abriu("ef/lp/Aula 1"), 201)
        self.assertEqual(self.abriu("pagina:/"), 201)
        with urllib.request.urlopen(self.url + "/api/uso") as r:
            u = json.load(r)
        self.assertEqual(u["total"], 4)
        (dia, itens), = u["dias"].items()
        self.assertEqual(itens["ef/lp/Aula 1"], 3)
        with open(os.path.join(self.tmp, "dados", "uso.json"), encoding="utf-8") as f:
            bruto = f.read()
        self.assertNotIn("127.0.0.1", bruto)  # nada que identifique quem abriu
        with urllib.request.urlopen(self.url + "/api/uso.csv") as r:
            linhas = r.read().decode("utf-8").lstrip("\ufeff").strip().splitlines()
        self.assertEqual(linhas[0], "dia,item,aberturas")
        self.assertIn("%s,ef/lp/Aula 1,3" % dia, linhas)

    def test_recusa_item_invalido(self):
        self.assertEqual(self.abriu(""), 400)
        self.assertEqual(self.abriu("x" * 201), 400)
        self.assertEqual(self.req("/api/abriu", b"[1]", {"Content-Type": "application/json"})[0], 400)

    # ------------------------------------------- aula da comunidade
    def aula(self, pin, corpo=b"%PDF-1.4 aula", tipo="application/pdf", titulo="Ervas da aldeia"):
        h = {"Content-Type": tipo, "X-Titulo": urllib.parse.quote(titulo), "X-Autor": "Escola X"}
        if pin is not None:
            h["X-PIN"] = pin
        return self.req("/api/aula-local", corpo, h)

    def com_pin(self, pin="4321"):
        with open(os.path.join(self.tmp, "dados", "pin-professor.sha256"), "w") as f:
            f.write(servidor.hash_pin(pin))

    def test_aula_sem_pin_configurado_fica_desligada(self):
        os.makedirs(os.path.join(self.tmp, "dados"), exist_ok=True)
        self.assertEqual(self.aula("4321")[0], 403)

    def test_aula_com_pin(self):
        os.makedirs(os.path.join(self.tmp, "dados"), exist_ok=True)
        self.com_pin()
        self.assertEqual(self.aula("0000")[0], 403)
        self.assertEqual(self.aula("4321", tipo="text/html")[0], 415)
        self.assertEqual(self.aula("4321", titulo="")[0], 400)
        codigo, corpo = self.aula("4321")
        self.assertEqual(codigo, 201)
        pasta = os.path.join(self.tmp, "saida", "aulas")
        with open(os.path.join(pasta, corpo["id"] + ".json"), encoding="utf-8") as f:
            meta = json.load(f)
        self.assertEqual(meta["titulo"], "Ervas da aldeia")
        self.assertEqual(meta["tipo"], "pdf")
        with open(os.path.join(pasta, meta["arquivo"]), "rb") as f:
            self.assertEqual(f.read(), b"%PDF-1.4 aula")


if __name__ == "__main__":
    unittest.main()
