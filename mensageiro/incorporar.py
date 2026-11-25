#!/usr/bin/env python3
"""Coloca no pacote do Mensageiro as aulas da comunidade trazidas na volta.

    python3 incorporar.py --retorno mensageiro/retorno --pacote mensageiro/pacote

Cada aula (retorno/*/aulas/<id>.json + arquivo) vira um item do componente
"Aulas da comunidade" em pacote/conteudo/conteudo.json, e o arquivo vai para
pacote/conteudo/arquivos/comunidade/. Na próxima entrega, todas as Centrais recebem.
Rodar de novo não duplica: o id da aula é guardado no item.
"""
import argparse
import glob
import json
import os
import shutil
import sys

COMP_ID = "aulas-da-comunidade"
ETAPA_ID = "comunidade"


def _componente(dados):
    for et in dados.setdefault("etapas", []):
        for c in et.get("componentes", []):
            if c.get("id") == COMP_ID:
                return c
    et = {"id": ETAPA_ID, "nome": "Da nossa comunidade", "componentes": []}
    dados["etapas"].append(et)
    c = {"id": COMP_ID, "nome": "Aulas da comunidade", "itens": []}
    et["componentes"].append(c)
    return c


def incorporar(retorno, pacote):
    pasta_conteudo = os.path.join(pacote, "conteudo")
    arq_json = os.path.join(pasta_conteudo, "conteudo.json")
    if not os.path.isfile(arq_json):
        raise SystemExit("falta %s (monte o pacote antes)" % arq_json)
    with open(arq_json, encoding="utf-8") as f:
        dados = json.load(f)
    comp = _componente(dados)
    ja = {i.get("aula_id") for i in comp.get("itens", [])}
    destino = os.path.join(pasta_conteudo, "arquivos", "comunidade")
    novas = []
    for meta_arq in sorted(glob.glob(os.path.join(retorno, "*", "aulas", "*.json"))):
        with open(meta_arq, encoding="utf-8") as f:
            m = json.load(f)
        if m.get("id") in ja:
            continue
        origem = os.path.join(os.path.dirname(meta_arq), os.path.basename(m["arquivo"]))
        if not os.path.isfile(origem) or m.get("tipo") not in ("pdf", "video", "audio"):
            print("AVISO: aula incompleta, ignorada: %s" % meta_arq, file=sys.stderr)
            continue
        os.makedirs(destino, exist_ok=True)
        shutil.copy2(origem, os.path.join(destino, os.path.basename(m["arquivo"])))
        escola = os.path.basename(os.path.dirname(os.path.dirname(meta_arq))).split("-", 2)[-1]
        item = {"tipo": m["tipo"], "titulo": m["titulo"],
                "arquivo": "arquivos/comunidade/" + os.path.basename(m["arquivo"]),
                "autor": m.get("autor") or escola, "aula_id": m["id"]}
        if m.get("descricao"):
            item["descricao"] = m["descricao"]
        comp.setdefault("itens", []).append(item)
        ja.add(m["id"])
        novas.append(m["titulo"])
    tmp = arq_json + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(dados, f, ensure_ascii=False, indent=2)
    os.replace(tmp, arq_json)
    return novas


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--retorno", required=True)
    ap.add_argument("--pacote", required=True)
    a = ap.parse_args()
    novas = incorporar(a.retorno, a.pacote)
    print("%d aulas novas no pacote%s" % (len(novas), (": " + "; ".join(novas)) if novas else ""))


if __name__ == "__main__":
    main()
