# -*- coding: utf-8 -*-
"""Textos gerados da Retrospectiva ("seu ano como livro" e "seu lugar de
escuta", do Wrapped 2026), pedidos à GAIA: o SIREN não fala com a Groq
(mesmo motivo da tradução de letras, ver `traducao.py`).

`POST /siren/retrospectiva_texto` na porta da GAIA. A resposta fica em
`data/capas/textos.json`, guardada pelo resumo: o mesmo ano com o mesmo
top não gasta outra chamada. Sem GAIA, devolve `None` e os slides não
entram. Chamar fora da thread da interface."""
import hashlib
import json
import os
import threading

import requests

from siren.core.arquivos import gravar_json

PASTA = "data/capas"
URL_GAIA = os.environ.get("GAIA_URL", "http://127.0.0.1:8766")
TIMEOUT = 45

_lock = threading.Lock()


def _arquivo():
    return os.path.join(PASTA, "textos.json")


def _ler():
    try:
        with open(_arquivo(), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def textos_do_ano(resumo):
    """{"livro", "lugar"} para o `resumo` do ano, ou `None`."""
    chave = hashlib.sha1(json.dumps(resumo, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()[:16]
    guardado = _ler().get(chave)
    if guardado:
        return guardado
    try:
        resposta = requests.post(f"{URL_GAIA}/siren/retrospectiva_texto", json={"resumo": resumo}, timeout=TIMEOUT)
        textos = resposta.json().get("textos")
    except (requests.RequestException, ValueError):
        return None
    if not textos or not textos.get("livro") or not textos.get("lugar"):
        return None
    with _lock:
        dados = _ler()
        dados[chave] = {"livro": textos["livro"], "lugar": textos["lugar"]}
        os.makedirs(PASTA, exist_ok=True)
        gravar_json(_arquivo(), dados)
    return dados[chave]
