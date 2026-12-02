# -*- coding: utf-8 -*-
"""Recupera do log as faixas que o histórico local perdeu.

Até a 0.5.0 o `data/historico_local.json` guardava só as últimas 500 faixas;
os logs diários (`logs/AAAA-MM-DD.log`) têm cada `TOCANDO` e, desde a 0.5.0,
o `ESCUTA` com quanto foi ouvido. Este script junta as duas fontes sem
duplicar (mesma faixa até 15 s de diferença conta como a mesma) e grava uma
cópia do histórico anterior em `data/backups/`.

Uso, da raiz do repositório: `python scripts/importar_historico_logs.py`
(`--simular` só mostra quantas entradas entrariam)."""
import argparse
import os
import re
import shutil
import sys
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from siren.core import cache_faixas as cache_faixas_mod  # noqa: E402
from siren.core import historico_local as historico_mod  # noqa: E402

PASTA_LOGS = "logs"
TOLERANCIA = 15  # segundos
RE_TOCANDO = re.compile(r"^\[(\d\d:\d\d:\d\d)\] TOCANDO (.+?) - (.+?) \| origem: (.+?) \|")
RE_ESCUTA = re.compile(r"^\[\d\d:\d\d:\d\d\] ESCUTA (.+?) - (.+?): (até o fim|pulada em (\d+)s)")
RE_ARQUIVO = re.compile(r"^(\d{4}-\d\d-\d\d)\.log$")


def ler_logs(pasta=PASTA_LOGS):
    entradas = []
    for nome in sorted(os.listdir(pasta)):
        casou = RE_ARQUIVO.match(nome)
        if not casou:
            continue
        dia = casou.group(1)
        with open(os.path.join(pasta, nome), encoding="utf-8", errors="replace") as arquivo:
            for linha in arquivo:
                tocando = RE_TOCANDO.match(linha)
                if tocando:
                    hora, artista, titulo, origem = tocando.groups()
                    entradas.append({
                        "titulo": titulo.strip(), "artista": artista.strip(), "origem": origem.strip(),
                        "tocado_em": f"{dia}T{hora}",
                    })
                    continue
                escuta = RE_ESCUTA.match(linha)
                if escuta and entradas:
                    artista, titulo, _texto, pulada = escuta.groups()
                    ultima = entradas[-1]
                    if (ultima["artista"], ultima["titulo"]) != (artista.strip(), titulo.strip()):
                        continue
                    if pulada is not None:
                        ultima["segundos"] = int(pulada)
                    else:
                        duracao = (cache_faixas_mod.obter(titulo, artista) or {}).get("duracao")
                        if duracao:
                            ultima["segundos"] = int(duracao)
    return entradas


def _chave(entrada):
    return entrada["artista"].strip().lower(), entrada["titulo"].strip().lower()


def juntar(historico, do_log):
    """Histórico atual + o que só está no log, em ordem de tempo."""
    existentes = {}
    for entrada in historico:
        existentes.setdefault(_chave(entrada), []).append(datetime.fromisoformat(entrada["tocado_em"]))
    novas = []
    for entrada in do_log:
        quando = datetime.fromisoformat(entrada["tocado_em"])
        if any(abs((quando - outro).total_seconds()) <= TOLERANCIA for outro in existentes.get(_chave(entrada), [])):
            continue
        novas.append(entrada)
    return sorted(historico + novas, key=lambda e: e["tocado_em"]), len(novas)


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--simular", action="store_true")
    args = parser.parse_args()

    historico = historico_mod.carregar()
    juntado, novas = juntar(historico, ler_logs())
    print(f"Histórico: {len(historico)} entradas. Do log: {novas} novas. Total: {len(juntado)}.")
    if args.simular or not novas:
        return
    os.makedirs("data/backups", exist_ok=True)
    copia = f"data/backups/historico_local.antes-importar-logs-{datetime.now():%Y-%m-%d-%H%M%S}.json"
    shutil.copy2(historico_mod.ARQUIVO_HISTORICO, copia)
    historico_mod._salvar(juntado)
    print(f"Gravado. Cópia do anterior: {copia}")


if __name__ == "__main__":
    main()
