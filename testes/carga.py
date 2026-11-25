#!/usr/bin/env python3
"""M1 do protocolo: carga simulada na Central (vários alunos pedindo ao mesmo tempo).

    python3 testes/carga.py --base http://central.local --clientes 10 --segundos 60 [--arquivo /arquivos/x.mp4]

Cada cliente pede, em laço, a página inicial, /api/status e (se houver) um arquivo.
Grava testes/resultados/carga-<data>-N<clientes>.json com p50, p95, máximo e erros.
Mede o servidor; não substitui o teste com celulares reais no hotspot.
"""
import argparse
import json
import os
import platform
import statistics
import threading
import time
import urllib.error
import urllib.request

AQUI = os.path.dirname(os.path.abspath(__file__))


def pedir(url, timeout):
    t0 = time.perf_counter()
    try:
        with urllib.request.urlopen(url, timeout=timeout) as r:
            n = 0
            while True:
                b = r.read(256 * 1024)
                if not b:
                    break
                n += len(b)
            ok = 200 <= r.status < 400
    except (urllib.error.URLError, OSError):
        ok, n = False, 0
    return ok, time.perf_counter() - t0, n


def percentil(xs, p):
    if not xs:
        return None
    xs = sorted(xs)
    k = max(0, min(len(xs) - 1, int(round(p / 100.0 * len(xs) + 0.5)) - 1))
    return xs[k]


def rodar(base, clientes, segundos, arquivo, timeout):
    urls = [base + "/", base + "/api/status"] + ([base + arquivo] if arquivo else [])
    fim = time.time() + segundos
    trava = threading.Lock()
    tempos = {u: [] for u in urls}
    erros = {u: 0 for u in urls}
    bytes_total = [0]

    def cliente(i):
        j = i
        while time.time() < fim:
            u = urls[j % len(urls)]
            j += 1
            ok, t, n = pedir(u, timeout)
            with trava:
                if ok:
                    tempos[u].append(t)
                    bytes_total[0] += n
                else:
                    erros[u] += 1

    th = [threading.Thread(target=cliente, args=(i,)) for i in range(clientes)]
    t0 = time.time()
    for t in th:
        t.start()
    for t in th:
        t.join()
    dur = time.time() - t0
    todos = [x for v in tempos.values() for x in v]
    n_ok, n_err = len(todos), sum(erros.values())
    por_url = {u.replace(base, "") or "/": {
        "pedidos_ok": len(v), "erros": erros[u],
        "p50_s": round(statistics.median(v), 3) if v else None,
        "p95_s": round(percentil(v, 95), 3) if v else None,
        "max_s": round(max(v), 3) if v else None} for u, v in tempos.items()}
    return {
        "data_hora": time.strftime("%Y-%m-%d %H:%M:%S"),
        "maquina_cliente": "%s %s" % (platform.system(), platform.machine()),
        "base": base, "clientes": clientes, "segundos": round(dur, 1),
        "pedidos_ok": n_ok, "erros": n_err,
        "taxa_erro": round(n_err / float(n_ok + n_err), 4) if n_ok + n_err else None,
        "p50_s": round(statistics.median(todos), 3) if todos else None,
        "p95_s": round(percentil(todos, 95), 3) if todos else None,
        "max_s": round(max(todos), 3) if todos else None,
        "megabytes": round(bytes_total[0] / 1e6, 1),
        "por_url": por_url,
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="http://central.local")
    ap.add_argument("--clientes", type=int, default=10)
    ap.add_argument("--segundos", type=int, default=60)
    ap.add_argument("--arquivo", default="")
    ap.add_argument("--timeout", type=float, default=10)
    a = ap.parse_args()
    r = rodar(a.base.rstrip("/"), a.clientes, a.segundos, a.arquivo, a.timeout)
    r["comando"] = "python3 testes/carga.py --base %s --clientes %d --segundos %d%s" % (
        a.base, a.clientes, a.segundos, (" --arquivo " + a.arquivo) if a.arquivo else "")
    pasta = os.path.join(AQUI, "resultados")
    os.makedirs(pasta, exist_ok=True)
    nome = os.path.join(pasta, "carga-%s-N%d.json" % (time.strftime("%Y%m%d-%H%M%S"), a.clientes))
    with open(nome, "w", encoding="utf-8") as f:
        json.dump(r, f, ensure_ascii=False, indent=2)
    print("N=%d: %d pedidos, p50 %ss, p95 %ss, erros %d -> %s"
          % (a.clientes, r["pedidos_ok"], r["p50_s"], r["p95_s"], r["erros"], nome))


if __name__ == "__main__":
    main()
