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


# ---------------- álbum e ano de lançamento ----------------

VERSOES_POR_FAIXA = 3  # versões do mesmo artista conferidas (álbum original x coletânea)


def _arquivo_info():
    return os.path.join(PASTA, "info.json")


def _ler_info():
    try:
        with open(_arquivo_info(), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def _guardar_info(novos):
    with _lock:
        info = _ler_info()
        info.update(novos)
        gravar_json(_arquivo_info(), info)


def _album(album_id, info, novos):
    """{"titulo", "ano"} do álbum, do cache ou da API; `False` sem rede."""
    chave = f"album::{album_id}"
    if chave in info:
        return info[chave]
    try:
        dados = requests.get(f"{API}/album/{album_id}", timeout=TIMEOUT).json()
    except (requests.RequestException, ValueError):
        return False
    ano = (dados.get("release_date") or "")[:4]
    registro = {"titulo": dados.get("title") or "", "ano": int(ano) if ano.isdigit() and ano != "0000" else None}
    novos[chave] = registro
    return registro


def info_faixa(titulo, artista):
    """{"album", "ano"} da faixa, ou `None`. Entre as versões do mesmo
    artista, fica a de lançamento mais antigo: o álbum original ganha da
    coletânea e da remasterização. Cache em `data/capas/info.json`, com o
    "não achou" valendo `DIAS_PARA_TENTAR_DE_NOVO` dias."""
    chave = f"faixa::{_normalizar(artista)}::{_normalizar(titulo)}"
    info = _ler_info()
    registro = info.get(chave)
    if registro:
        if registro.get("album"):
            return {"album": registro["album"], "ano": registro.get("ano")}
        try:
            if (date.today() - date.fromisoformat(registro.get("em", ""))).days < DIAS_PARA_TENTAR_DE_NOVO:
                return None
        except ValueError:
            pass
    resultados = _buscar("/search", {"q": f'artist:"{artista}" track:"{titulo}"', "limit": 8})
    if resultados is None:
        return None
    alvo = _normalizar(artista)
    novos, versoes, vistos = {}, [], set()
    for r in resultados:
        nome = _normalizar((r.get("artist") or {}).get("name"))
        album_id = (r.get("album") or {}).get("id")
        if not nome or not (nome == alvo or alvo in nome or nome in alvo) or not album_id or album_id in vistos:
            continue
        vistos.add(album_id)
        album = _album(album_id, info, novos)
        if album is False:
            return None  # sem rede: tenta de novo na próxima vez
        versoes.append(album)
        if len(versoes) >= VERSOES_POR_FAIXA:
            break
    com_ano = [v for v in versoes if v.get("ano")]
    escolhida = min(com_ano, key=lambda v: v["ano"]) if com_ano else (versoes[0] if versoes else None)
    novos[chave] = {"em": date.today().isoformat(),
                    "album": escolhida["titulo"] if escolhida else None,
                    "ano": escolhida["ano"] if escolhida else None}
    _guardar_info(novos)
    return {"album": escolhida["titulo"], "ano": escolhida["ano"]} if escolhida else None
