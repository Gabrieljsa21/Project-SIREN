# -*- coding: utf-8 -*-
"""Foto de artista e capa de faixa pela API pública do Deezer (sem chave),
para a Retrospectiva.

O histórico antigo não guarda a miniatura de cada faixa, e procurar no
YouTube pelo yt-dlp levaria segundos por faixa e travaria a interface. A
imagem baixada fica em `data/capas/` e o índice lembra também o que não foi
achado (tenta de novo depois de `DIAS_PARA_TENTAR_DE_NOVO`). Só aceita
resultado cujo artista bate com o pedido, para nunca mostrar foto errada.

Tudo aqui é rede e disco: chamar fora da thread da interface."""
import hashlib
import json
import os
import re
import threading
import unicodedata
from datetime import date

import requests

from siren.core.arquivos import gravar_json

PASTA = "data/capas"
API = "https://api.deezer.com"
TIMEOUT = 8
DIAS_PARA_TENTAR_DE_NOVO = 30

_lock = threading.Lock()


def _arquivo_indice():
    return os.path.join(PASTA, "indice.json")


def _normalizar(texto):
    texto = unicodedata.normalize("NFKD", texto or "").encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "", texto)


def _ler_indice():
    try:
        with open(_arquivo_indice(), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def _do_cache(chave):
    """(achou_no_indice, bytes ou None)."""
    registro = _ler_indice().get(chave)
    if not registro:
        return False, None
    if registro.get("arquivo"):
        try:
            with open(os.path.join(PASTA, registro["arquivo"]), "rb") as f:
                return True, f.read()
        except OSError:
            return False, None
    try:
        dias = (date.today() - date.fromisoformat(registro.get("em", ""))).days
    except ValueError:
        return False, None
    return dias < DIAS_PARA_TENTAR_DE_NOVO, None


def _guardar(chave, dados):
    with _lock:
        indice = _ler_indice()
        registro = {"em": date.today().isoformat(), "arquivo": None}
        if dados:
            nome = hashlib.sha1(chave.encode("utf-8")).hexdigest()[:16] + ".jpg"
            os.makedirs(PASTA, exist_ok=True)
            with open(os.path.join(PASTA, nome), "wb") as f:
                f.write(dados)
            registro["arquivo"] = nome
        indice[chave] = registro
        gravar_json(_arquivo_indice(), indice)


def _buscar(caminho, params):
    try:
        resposta = requests.get(API + caminho, params=params, timeout=TIMEOUT)
        return resposta.json().get("data") or []
    except (requests.RequestException, ValueError):
        return None  # sem rede: não grava "não achou"


def _baixar(url):
    try:
        resposta = requests.get(url, timeout=TIMEOUT)
        return resposta.content if resposta.ok and resposta.content else None
    except requests.RequestException:
        return None


def _com_cache(chave, achar_url):
    achou, dados = _do_cache(chave)
    if achou:
        return dados
    url = achar_url()
    if url is False:
        return None  # falha de rede: tenta de novo na próxima vez
    dados = _baixar(url) if url else None
    if url and dados is None:
        return None
    _guardar(chave, dados)
    return dados


def foto_artista(nome):
    """Bytes da foto do artista, ou `None`."""
    def achar():
        resultados = _buscar("/search/artist", {"q": nome, "limit": 5})
        if resultados is None:
            return False
        alvo = _normalizar(nome)
        return next((r.get("picture_xl") for r in resultados if _normalizar(r.get("name")) == alvo), None)
    return _com_cache(f"artista::{_normalizar(nome)}", achar)


def capa_faixa(titulo, artista):
    """Bytes da capa do álbum da faixa, ou `None`."""
    def achar():
        resultados = _buscar("/search", {"q": f'artist:"{artista}" track:"{titulo}"', "limit": 5})
        if resultados is None:
            return False
        alvo = _normalizar(artista)
        for r in resultados:
            nome = _normalizar((r.get("artist") or {}).get("name"))
            if nome and (nome == alvo or alvo in nome or nome in alvo):
                return (r.get("album") or {}).get("cover_xl")
        return None
    return _com_cache(f"faixa::{_normalizar(artista)}::{_normalizar(titulo)}", achar)
