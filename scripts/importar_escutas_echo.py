# -*- coding: utf-8 -*-
"""Traz para o histórico local as escutas que o ECHO guardou antes de o
SIREN ter histórico completo.

O histórico do SIREN começa em 2026-10-06 (o que veio dos logs). O
`eventos_escuta.json` do ECHO tem escutas desde 2026-08-26, com o dia e
quanto foi ouvido, mas sem horário e sem dizer se veio do SIREN ou do bot
de música do Discord (ERIS). Só entram os eventos de antes da primeira
faixa do histórico, com a origem "echo" e `sem_hora: true`: contam nos
minutos e nos meses da Retrospectiva, ficam fora do horário de pico e, como
não dizem se foram escolhidas, só entram nos rankings se estiverem em
Músicas Curtidas (0.12.1).

Uso, da raiz do repositório e com o SIREN fechado:
`python scripts/importar_escutas_echo.py` (`--simular` só conta;
`--arquivo` aponta outro `eventos_escuta.json`)."""
import argparse
import json
import os
import shutil
import sys
from datetime import datetime

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RAIZ)

from siren.core import cache_faixas as cache_faixas_mod  # noqa: E402
from siren.core import historico_local as historico_mod  # noqa: E402

ARQUIVO_ECHO = os.path.join(os.path.dirname(RAIZ), "Project-ECHO", "data", "eventos_escuta.json")
DURACAO_TIPICA = 210


def _segundos(evento, duracao):
    if evento.get("pulado") and evento.get("momento_do_skip_segundos") is not None:
        return int(evento["momento_do_skip_segundos"])
    total = duracao(evento["titulo"], evento["artista"]) or DURACAO_TIPICA
    fracao = evento.get("fracao_tocada")
    return int(total * (fracao if fracao is not None else 1.0))


def _duracao_cache(titulo, artista):
    return (cache_faixas_mod.obter(titulo, artista) or {}).get("duracao")


def converter(eventos, antes_de, duracao=_duracao_cache):
    """Eventos do ECHO de antes do dia `antes_de` (AAAA-MM-DD), no formato
    do histórico."""
    entradas = []
    for evento in eventos:
        dia = str(evento.get("registrado_em", ""))[:10]
        if not dia or dia >= antes_de or not evento.get("titulo") or not evento.get("artista"):
            continue
        entradas.append({
            "titulo": evento["titulo"], "artista": evento["artista"], "origem": "echo",
            "tocado_em": f"{dia}T12:00:00", "sem_hora": True, "segundos": _segundos(evento, duracao),
        })
    return entradas


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--simular", action="store_true")
    parser.add_argument("--arquivo", default=ARQUIVO_ECHO)
    args = parser.parse_args()

    historico = historico_mod.carregar()
    if any(e.get("origem") == "echo" for e in historico):
        print("O histórico já tem escutas do ECHO; nada a fazer.")
        return
    with open(args.arquivo, encoding="utf-8") as f:
        eventos = json.load(f)
    primeiro_dia = min((e["tocado_em"][:10] for e in historico), default="9999-12-31")
    novas = converter(eventos, primeiro_dia)
    print(f"Histórico: {len(historico)} entradas, desde {primeiro_dia}. Do ECHO: {len(novas)} anteriores.")
    if args.simular or not novas:
        return
    os.makedirs("data/backups", exist_ok=True)
    copia = f"data/backups/historico_local.antes-importar-echo-{datetime.now():%Y-%m-%d-%H%M%S}.jsonl"
    shutil.copy2(historico_mod.ARQUIVO_HISTORICO, copia)
    historico_mod._salvar(sorted(novas + historico, key=lambda e: e["tocado_em"]))
    print(f"Gravado. Cópia do anterior: {copia}")


if __name__ == "__main__":
    main()
