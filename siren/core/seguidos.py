# -*- coding: utf-8 -*-
"""Artistas que você segue (2026-12-07, botão Seguir da tela do artista, no
molde do Spotify). Aparecem em Sua Biblioteca, o último seguido primeiro.

Seguir também avisa o ECHO (`echo_client.seguir_artista`), que passa a
tratar o artista como favorito nas recomendações. O ECHO não tem como
desfazer isso: deixar de seguir só tira o artista da biblioteca."""
import json

from siren.core.arquivos import gravar_json

ARQUIVO_SEGUIDOS = "data/seguidos.json"


def _chave(nome):
    return nome.strip().lower()


def listar():
    """Nomes dos artistas seguidos, do último seguido ao primeiro."""
    try:
        with open(ARQUIVO_SEGUIDOS, encoding="utf-8") as f:
            nomes = json.load(f)
    except (OSError, ValueError):
        return []
    return [n for n in nomes if isinstance(n, str) and n.strip()]


def segue(nome):
    return _chave(nome) in {_chave(n) for n in listar()}


def seguir(nome):
    nomes = [n for n in listar() if _chave(n) != _chave(nome)]
    gravar_json(ARQUIVO_SEGUIDOS, [nome.strip()] + nomes)


def deixar_de_seguir(nome):
    gravar_json(ARQUIVO_SEGUIDOS, [n for n in listar() if _chave(n) != _chave(nome)])
