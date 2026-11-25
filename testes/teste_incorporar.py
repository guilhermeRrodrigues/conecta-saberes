"""Testes da volta do Mensageiro: aulas da comunidade entram no pacote.  python3 -m unittest discover -s testes"""
import json
import os
import shutil
import sys
import tempfile
import unittest

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(RAIZ, "mensageiro"))
sys.path.insert(0, os.path.join(RAIZ, "site"))
import incorporar  # noqa: E402
import gerar  # noqa: E402


class TesteIncorporar(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.pacote = os.path.join(self.tmp, "pacote")
        self.ret = os.path.join(self.tmp, "retorno")
        shutil.copytree(os.path.join(RAIZ, "conteudo"), os.path.join(self.pacote, "conteudo"))
        aulas = os.path.join(self.ret, "20261124-210000-central", "aulas")
        os.makedirs(aulas)
        with open(os.path.join(aulas, "a1.pdf"), "wb") as f:
            f.write(b"%PDF-1.4")
        with open(os.path.join(aulas, "a1.json"), "w", encoding="utf-8") as f:
            json.dump({"id": "a1", "titulo": "Ervas da aldeia", "tipo": "pdf", "arquivo": "a1.pdf",
                       "autor": "", "descricao": "Plantas medicinais"}, f)

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def test_entra_no_pacote_uma_vez_e_o_site_gera(self):
        self.assertEqual(incorporar.incorporar(self.ret, self.pacote), ["Ervas da aldeia"])
        self.assertEqual(incorporar.incorporar(self.ret, self.pacote), [])  # não duplica
        c = os.path.join(self.pacote, "conteudo")
        self.assertTrue(os.path.isfile(os.path.join(c, "arquivos", "comunidade", "a1.pdf")))
        www = os.path.join(self.tmp, "www")
        gerar.gerar(c, www, motor="")
        with open(os.path.join(www, "etapa-comunidade.html"), encoding="utf-8") as f:
            pag = f.read()
        self.assertIn("Ervas da aldeia", pag)
        self.assertIn("Aula da comunidade: central", pag)

    def test_ignora_aula_sem_arquivo(self):
        os.remove(os.path.join(self.ret, "20261124-210000-central", "aulas", "a1.pdf"))
        self.assertEqual(incorporar.incorporar(self.ret, self.pacote), [])


if __name__ == "__main__":
    unittest.main()
