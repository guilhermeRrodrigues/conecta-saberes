"""Testes do gerador do site.  python3 -m unittest discover -s testes"""
import json
import os
import shutil
import sys
import tempfile
import unittest

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(RAIZ, "site"))
import gerar  # noqa: E402


def conteudo(pasta, dados, arquivos=()):
    os.makedirs(os.path.join(pasta, "arquivos"), exist_ok=True)
    with open(os.path.join(pasta, "conteudo.json"), "w", encoding="utf-8") as f:
        json.dump(dados, f, ensure_ascii=False)
    for rel in arquivos:
        caminho = os.path.join(pasta, rel)
        os.makedirs(os.path.dirname(caminho), exist_ok=True)
        with open(caminho, "wb") as f:
            f.write(b"%PDF-1.4 teste")


def base(itens):
    return {"titulo": "Central", "apresentacao": "Olá",
            "etapas": [{"id": "ef", "nome": "Fundamental",
                        "componentes": [{"id": "lp", "nome": "Português", "itens": itens}]}]}


class TesteGerar(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.c = os.path.join(self.tmp, "conteudo")
        self.s = os.path.join(self.tmp, "www")

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def ler(self, nome):
        with open(os.path.join(self.s, nome), encoding="utf-8") as f:
            return f.read()

    def test_exemplo_do_repositorio_gera(self):
        r = gerar.gerar(os.path.join(RAIZ, "conteudo"), self.s, motor="")
        self.assertEqual(r["itens"], 2)
        self.assertEqual(r["faltando"], [])
        for nome in ("index.html", "etapa-ef-anos-finais.html", "teste-de-uso.html",
                     "estilo.css", "app.js", "teste.js"):
            self.assertTrue(os.path.exists(os.path.join(self.s, nome)), nome)
        self.assertIn('href="/etapa-ef-anos-finais.html"', self.ler("index.html"))
        self.assertIn('lang="pt-BR"', self.ler("index.html"))

    def test_escapa_html(self):
        conteudo(self.c, base([{"tipo": "texto", "titulo": "<script>x</script>", "descricao": "a & b"}]))
        gerar.gerar(self.c, self.s, motor="")
        pag = self.ler("etapa-ef.html")
        self.assertNotIn("<script>x", pag)
        self.assertIn("&lt;script&gt;x", pag)
        self.assertIn("a &amp; b", pag)

    def test_pdf_copiado_e_link_absoluto(self):
        conteudo(self.c, base([{"tipo": "pdf", "titulo": "Livro", "arquivo": "arquivos/livro um.pdf"}]),
                 ["arquivos/livro um.pdf"])
        r = gerar.gerar(self.c, self.s, motor="")
        self.assertEqual(r["faltando"], [])
        self.assertTrue(os.path.exists(os.path.join(self.s, "arquivos", "livro um.pdf")))
        self.assertIn('href="/arquivos/livro%20um.pdf"', self.ler("etapa-ef.html"))

    def test_avisa_arquivo_faltando(self):
        conteudo(self.c, base([{"tipo": "pdf", "titulo": "Livro", "arquivo": "arquivos/nao.pdf",
                                "libras": "arquivos/libras/nao.mp4"}]))
        r = gerar.gerar(self.c, self.s, motor="")
        self.assertEqual(sorted(r["faltando"]), ["arquivos/libras/nao.mp4", "arquivos/nao.pdf"])

    def test_recusa_arquivo_fora_de_arquivos(self):
        for rel in ("../segredo.pdf", "/etc/passwd", "outro/x.pdf", "arquivos/../../x.pdf"):
            conteudo(self.c, base([{"tipo": "pdf", "titulo": "X", "arquivo": rel}]))
            with self.assertRaises(gerar.ErroConteudo, msg=rel):
                gerar.gerar(self.c, self.s, motor="")

    def test_recusa_tipo_invalido_e_campos_faltando(self):
        casos = [
            [{"tipo": "jogo", "titulo": "X"}],
            [{"tipo": "pdf", "titulo": "X"}],
            [{"tipo": "kolibri", "titulo": "X"}],
            [{"tipo": "texto"}],
        ]
        for itens in casos:
            conteudo(self.c, base(itens))
            with self.assertRaises(gerar.ErroConteudo, msg=str(itens)):
                gerar.gerar(self.c, self.s, motor="")

    def test_recusa_json_invalido(self):
        os.makedirs(self.c)
        with open(os.path.join(self.c, "conteudo.json"), "w") as f:
            f.write("{ quebrado")
        with self.assertRaises(gerar.ErroConteudo):
            gerar.gerar(self.c, self.s, motor="")

    def test_sem_voz_nao_tem_botao_ouvir(self):
        conteudo(self.c, base([{"tipo": "texto", "titulo": "T"}]))
        gerar.gerar(self.c, self.s, motor="")
        self.assertNotIn('class="ouvir"', self.ler("index.html"))

    def test_voz_gera_audio_com_cache(self):
        conteudo(self.c, base([{"tipo": "texto", "titulo": "T", "descricao": "D"}]))
        sintetizados = []

        class VozFalsa(gerar.Voz):
            def _sintetizar(self, texto, destino, ext):
                sintetizados.append(texto)
                with open(destino, "wb") as f:
                    f.write(b"audio")

        original = gerar.Voz
        gerar.Voz = lambda pasta, motor=None: VozFalsa(pasta, "espeak-ng")
        try:
            r1 = gerar.gerar(self.c, self.s)
            r2 = gerar.gerar(self.c, self.s)
        finally:
            gerar.Voz = original
        self.assertEqual(r1["audios_novos"], 2)  # apresentação + item
        self.assertEqual(r2["audios_novos"], 0)  # cache
        self.assertIn("T. D", sintetizados)
        self.assertIn('data-audio="/audio/', self.ler("etapa-ef.html"))

    def test_kolibri_usa_porta_8080(self):
        conteudo(self.c, base([{"tipo": "kolibri", "titulo": "K", "url": "/pt-br/learn/"}]))
        gerar.gerar(self.c, self.s, motor="")
        pag = self.ler("etapa-ef.html")
        self.assertIn('data-kolibri="/pt-br/learn/"', pag)
        self.assertIn('href="http://10.42.0.1:8080/pt-br/learn/"', pag)


    def test_paginas_do_painel_e_do_professor(self):
        conteudo(self.c, base([{"tipo": "texto", "titulo": "Aula 1"}]))
        gerar.gerar(self.c, self.s, motor="")
        self.assertIn("Painel de uso", self.ler("painel.html"))
        self.assertIn("aula-local", self.ler("professor.js"))
        self.assertIn('data-item="ef/lp/Aula 1"', self.ler("etapa-ef.html"))
        self.assertIn('href="/painel.html"', self.ler("index.html"))

    def test_aula_da_comunidade_mostra_autor(self):
        conteudo(self.c, base([{"tipo": "pdf", "titulo": "Ervas", "arquivo": "arquivos/comunidade/a.pdf",
                                "autor": "Escola X", "aula_id": "1"}]), ["arquivos/comunidade/a.pdf"])
        gerar.gerar(self.c, self.s, motor="")
        self.assertIn("Aula da comunidade: Escola X", self.ler("etapa-ef.html"))


if __name__ == "__main__":
    unittest.main()
