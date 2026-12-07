# -*- coding: utf-8 -*-
"""Números públicos do Spotify para a Retrospectiva, sem conta nem chave.

A API do Spotify exige app de desenvolvedor com Premium desde 2026-02 e não
entrega o que outros usuários ouvem. O que é público basta para comparar o
seu ano com o resto do Spotify:

- ouvintes mensais do artista: a página `open.spotify.com/artist/<id>`
  mostra o número sem login; o id vem do MusicBrainz (relação de URL);
- hits do Brasil e do mundo: as tabelas de totais das paradas semanais do
  Spotify publicadas pelo kworb.net (milhares de faixas que já entraram no
  top 200).

Tudo aqui é rede e disco: chamar fora da thread da interface. Cache em
`data/capas/spotify.json`; falha de rede nunca grava "não achou"."""
import json
import os
import re
import threading
import time
import unicodedata
from datetime import date

import requests

from siren.core.arquivos import gravar_json

PASTA = "data/capas"
TIMEOUT = 10
AGENTE = "SIREN/1.0 (player pessoal)"
MUSICBRAINZ = "https://musicbrainz.org/ws/2"
SPOTIFY_ARTISTA = "https://open.spotify.com/artist/{}"
KWORB = "https://kworb.net/spotify/country/{}_weekly_totals.html"
DIAS_OUVINTES = 30
DIAS_PARADAS = 7

RE_OUVINTES = re.compile(r"([\d.,]+)\s*([KMB]?)\s+monthly listeners")
RE_LINHA_KWORB = re.compile(r'<a href="\.\./artist/[^"]+">([^<]+)</a> - <a href="\.\./track/[^"]+">([^<]+)</a>')
RE_FOTO = re.compile(r'<meta property="og:image" content="([^"]+)"')
DIAS_ID = 365
RE_SPOTIFY_ID = re.compile(r"open\.spotify\.com/artist/([A-Za-z0-9]+)")
RE_PARENTESES = re.compile(r"\s*[\(\[].*?[\)\]]|\s+-\s+.*$")
MULTIPLICADOR = {"": 1, "K": 1_000, "M": 1_000_000, "B": 1_000_000_000}

_lock = threading.Lock()
_ultimo_musicbrainz = [0.0]


def normalizar(texto):
    texto = unicodedata.normalize("NFKD", texto or "").encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "", texto)


def normalizar_titulo(titulo):
    """Sem "(Ao Vivo)", "- Remastered" e afins: a mesma música em versões
    diferentes conta como uma."""
    return normalizar(RE_PARENTESES.sub("", titulo or ""))


def _arquivo():
    return os.path.join(PASTA, "spotify.json")


def _ler():
    try:
        with open(_arquivo(), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def _guardar(chave, valor):
    with _lock:
        dados = _ler()
        dados[chave] = {"em": date.today().isoformat(), "valor": valor}
        os.makedirs(PASTA, exist_ok=True)
        gravar_json(_arquivo(), dados)


def _do_cache(chave, dias):
    registro = _ler().get(chave)
    if not registro:
        return False, None
    try:
        idade = (date.today() - date.fromisoformat(registro["em"])).days
    except (KeyError, ValueError):
        return False, None
    return idade < dias, registro.get("valor")


def _get(url, **kwargs):
    return requests.get(url, headers={"User-Agent": AGENTE}, timeout=TIMEOUT, **kwargs)


def _musicbrainz(caminho, params):
    """O MusicBrainz aceita 1 pedido por segundo."""
    with _lock:
        espera = 1.1 - (time.monotonic() - _ultimo_musicbrainz[0])
        if espera > 0:
            time.sleep(espera)
        _ultimo_musicbrainz[0] = time.monotonic()
    return _get(MUSICBRAINZ + caminho, params={**params, "fmt": "json"}).json()


def _id_spotify(artista):
    """Id do artista no Spotify pelo MusicBrainz; `None` se não achou,
    `False` sem rede."""
    try:
        busca = _musicbrainz("/artist/", {"query": f'artist:"{artista}"', "limit": 5})
        alvo = normalizar(artista)
        candidatos = [a["id"] for a in busca.get("artists", []) if normalizar(a.get("name")) == alvo][:2]
        for mbid in candidatos:
            detalhe = _musicbrainz(f"/artist/{mbid}", {"inc": "url-rels"})
            for relacao in detalhe.get("relations", []):
                achado = RE_SPOTIFY_ID.search((relacao.get("url") or {}).get("resource", ""))
                if achado:
                    return achado.group(1)
    except (requests.RequestException, ValueError):
        return False
    return None


def ler_ouvintes(html):
    """"457.6K monthly listeners" -> 457600."""
    achado = RE_OUVINTES.search(html or "")
    if not achado:
        return None
    return int(float(achado.group(1).replace(",", "")) * MULTIPLICADOR[achado.group(2)])


def ler_foto(html):
    """A foto do artista (640 px) que a página pública põe no `og:image`."""
    achado = RE_FOTO.search(html or "")
    return achado.group(1) if achado else None


def _id_com_cache(artista):
    chave = f"id::{normalizar(artista)}"
    valido, valor = _do_cache(chave, DIAS_ID)
    if valido:
        return valor
    id_spotify = _id_spotify(artista)
    if id_spotify is False:
        return False
    _guardar(chave, id_spotify)
    return id_spotify


def perfil_artista(artista):
    """`{"ouvintes", "foto"}` da página pública do artista no Spotify (a
    foto é URL), para o cabeçalho da tela do artista. `None` sem rede e sem
    cache."""
    chave = f"perfil::{normalizar(artista)}"
    valido, valor = _do_cache(chave, DIAS_OUVINTES)
    if valido:
        return valor
    id_spotify = _id_com_cache(artista)
    if id_spotify is False:
        return valor
    perfil = {"ouvintes": None, "foto": None}
    if id_spotify:
        try:
            html = _get(SPOTIFY_ARTISTA.format(id_spotify)).text
        except requests.RequestException:
            return valor
        perfil = {"ouvintes": ler_ouvintes(html), "foto": ler_foto(html)}
        if not any(perfil.values()):
            return valor  # página sem os dados (bloqueio, mudança no HTML): tenta de novo depois
        _guardar(f"ouvintes::{normalizar(artista)}", perfil["ouvintes"])
    _guardar(chave, perfil)
    return perfil


def ouvintes_mensais(artista):
    """Ouvintes mensais do artista no Spotify, ou `None`."""
    chave = f"ouvintes::{normalizar(artista)}"
    valido, valor = _do_cache(chave, DIAS_OUVINTES)
    if valido:
        return valor
    id_spotify = _id_spotify(artista)
    if id_spotify is False:
        return valor  # sem rede: o número antigo, se houver
    ouvintes = None
    if id_spotify:
        try:
            ouvintes = ler_ouvintes(_get(SPOTIFY_ARTISTA.format(id_spotify)).text)
        except requests.RequestException:
            return valor
    _guardar(chave, ouvintes)
    return ouvintes


def ler_paradas(html):
    """(artista, título normalizado) de cada linha da tabela do kworb."""
    import html as html_mod
    return [(normalizar(html_mod.unescape(a)), normalizar_titulo(html_mod.unescape(t)))
            for a, t in RE_LINHA_KWORB.findall(html or "")]


def hits(pais):
    """Conjunto de (artista, título) normalizados que já entraram no top 200
    semanal do Spotify (`pais`: "br" ou "global"). Vazio sem rede e sem cache."""
    chave = f"paradas::{pais}"
    valido, valor = _do_cache(chave, DIAS_PARADAS)
    if not valido:
        try:
            resposta = _get(KWORB.format(pais))
            resposta.encoding = "utf-8"
            linhas = ler_paradas(resposta.text)
            if linhas:
                _guardar(chave, linhas)
                valor = linhas
        except requests.RequestException:
            pass
    return {tuple(par) for par in (valor or [])}
