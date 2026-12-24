# -*- coding: utf-8 -*-
"""Foto de artista, capa, álbum e ano de faixa, discografia e o gêmeo de
áudio pela API pública do Deezer (sem chave): Retrospectiva, mixes e a tela
do artista.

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


def top_do_artista(nome, limite=50):
    """As faixas mais tocadas do artista no Deezer (`{"titulo", "artista"}`),
    para o rádio de um mix de artista quando as populares do ECHO (10) já
    estão todas votadas. Lista vazia sem rede ou sem o artista exato."""
    artista = _artista_deezer(nome)
    if not artista:
        return []
    alvo = _normalizar(nome)
    faixas = _buscar(f"/artist/{artista['id']}/top", {"limit": limite}) or []
    return [{"titulo": f.get("title_short") or f["title"], "artista": nome}
            for f in faixas if f.get("title") and _normalizar((f.get("artist") or {}).get("name")) == alvo]


def _artista_deezer(nome):
    """O artista do Deezer com o nome exato, `None` se não achou e `False`
    sem rede."""
    resultados = _buscar("/search/artist", {"q": nome, "limit": 5})
    if resultados is None:
        return False
    alvo = _normalizar(nome)
    return next((r for r in resultados if _normalizar(r.get("name")) == alvo), None)


def buscar_artistas(texto, limite=18):
    """Busca de artistas: `{"id", "nome", "foto"}` (`foto` é a URL). `None`
    sem rede."""
    resultados = _buscar("/search/artist", {"q": texto, "limit": limite})
    if resultados is None:
        return None
    return [{"id": r["id"], "nome": r["name"], "foto": r.get("picture_big") or r.get("picture_medium")}
            for r in resultados if r.get("name")]


def buscar_albuns(texto, limite=24):
    """Busca de álbuns: `{"id", "titulo", "artista", "tipo", "ano", "capa"}`.
    `None` sem rede. O Deezer não manda o ano na busca."""
    resultados = _buscar("/search/album", {"q": texto, "limit": limite})
    if resultados is None:
        return None
    return [{"id": r["id"], "titulo": r["title"], "artista": (r.get("artist") or {}).get("name") or "",
             "tipo": r.get("record_type") or "album", "ano": None, "capa": r.get("cover_big") or r.get("cover_medium")}
            for r in resultados if r.get("title")]


TIPOS_LANCAMENTO = {"album": "Álbum", "ep": "EP", "single": "Single", "compile": "Coletânea"}


def discografia(nome):
    """Lançamentos do artista no Deezer, do mais novo ao mais antigo:
    `{"id", "titulo", "tipo", "ano", "capa"}` (`tipo` é a chave de
    `TIPOS_LANCAMENTO`; `capa` é a URL). `None` sem rede, `[]` sem o artista."""
    artista = _artista_deezer(nome)
    if not artista:
        return None if artista is False else []
    albuns = _buscar(f"/artist/{artista['id']}/albums", {"limit": 300})
    if albuns is None:
        return None
    lancamentos = []
    for album in albuns:
        data = album.get("release_date") or ""
        lancamentos.append({
            "id": album["id"], "titulo": album.get("title") or "", "tipo": album.get("record_type") or "album",
            "data": data, "ano": int(data[:4]) if data[:4].isdigit() and data[:4] != "0000" else None,
            "capa": album.get("cover_big") or album.get("cover_medium"),
        })
    lancamentos.sort(key=lambda a: a["data"], reverse=True)
    return lancamentos


def faixas_do_album(album_id, artista, titulo_album="", capa=None):
    """Faixas do álbum na ordem do disco, no formato das listas do SIREN
    (`titulo`, `artista`, `album`, `duracao`). `None` sem rede."""
    faixas = _buscar(f"/album/{album_id}/tracks", {"limit": 200})
    if faixas is None:
        return None
    return [{"titulo": f.get("title_short") or f["title"], "artista": artista, "album": titulo_album,
             "duracao": f.get("duration") or None, "id_album": album_id, "url_capa": capa}
            for f in faixas if f.get("title")]


def capa_lancamento(album_id, url):
    """Bytes da capa do lançamento, com cache em disco."""
    return imagem(f"album::{album_id}", url)


def imagem(chave, url):
    """Bytes da imagem em `url`, guardada em `data/capas/` sob `chave`."""
    return _com_cache(chave, lambda: url or None)


AUDIODB = "https://www.theaudiodb.com/api/v1/json/123/search.php"  # chave pública gratuita


def fanart_artista(nome):
    """Bytes da foto larga da banda (fanart 1280x720 do TheAudioDB, sem
    conta), para o cabeçalho da tela do artista, ou `None`."""
    def achar():
        try:
            artistas = requests.get(AUDIODB, params={"s": nome}, timeout=TIMEOUT).json().get("artists") or []
        except (requests.RequestException, ValueError):
            return False
        alvo = _normalizar(nome)
        artista = next((a for a in artistas if _normalizar(a.get("strArtist")) == alvo), None)
        return (artista or {}).get("strArtistFanart") or (artista or {}).get("strArtistWideThumb")
    return _com_cache(f"fanart::{_normalizar(nome)}", achar)


def fanart_em_cache(nome):
    """A foto larga só se já estiver baixada (sem rede)."""
    return _do_cache(f"fanart::{_normalizar(nome)}")[1]


def foto_em_cache(nome):
    """Bytes da foto do artista só se já estiver baixada (sem rede), para
    a interface desenhar sem esperar."""
    return _do_cache(f"artista::{_normalizar(nome)}")[1]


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


def infos_em_cache():
    """`{(artista, titulo) normalizados: {"album", "ano"}}` do que
    `info_faixa` já achou, sem rede (tela Álbuns)."""
    resultado = {}
    for chave, registro in _ler_info().items():
        if chave.startswith("faixa::") and registro.get("album"):
            _prefixo, artista, titulo = chave.split("::", 2)
            resultado[(artista, titulo)] = {"album": registro["album"], "ano": registro.get("ano")}
    return resultado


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


def anos_conhecidos(faixas):
    """Só o cache, sem rede: `({"artista::título" em minúsculas: ano},
    faixas que ainda pedem busca)`. "Não achou" recente não volta a pedir."""
    info = _ler_info()
    anos, faltando = {}, []
    for faixa in faixas:
        registro = info.get(f"faixa::{_normalizar(faixa['artista'])}::{_normalizar(faixa['titulo'])}")
        if registro and registro.get("ano"):
            anos[f"{faixa['artista'].strip().lower()}::{faixa['titulo'].strip().lower()}"] = registro["ano"]
            continue
        if registro:
            try:
                if (date.today() - date.fromisoformat(registro.get("em", ""))).days < DIAS_PARA_TENTAR_DE_NOVO:
                    continue
            except ValueError:
                pass
        faltando.append(faixa)
    return anos, faltando


# ---------------- gêmeo de áudio ----------------

PLAYLISTS_POR_ARTISTA = 5
ARTISTAS_PARA_GEMEO = 6  # dos seus mais ouvidos, quantos viram busca de playlist
MINIMO_EM_COMUM = 3
FAIXAS_NA_PLAYLIST = (15, 800)
DIAS_GEMEO = 7


def gemeo_de_audio(artistas, conhecidas):
    """A playlist pública do Deezer com mais artistas em comum com os seus:
    o "Audio Twin" do Wrapped 2026, com gente de verdade e sem conta.
    `artistas`: seus artistas mais ouvidos, em ordem. `conhecidas`:
    (artista, título) normalizados que você já ouviu, para a sugestão ser
    novidade. Devolve {"playlist", "link", "em_comum", "sugestao"} ou
    `None` (sem rede ou nenhuma com `MINIMO_EM_COMUM` artistas). O dono da
    playlist fica de fora, como no Spotify, que mantém o gêmeo anônimo.
    Cache de `DIAS_GEMEO` dias para a mesma lista de artistas."""
    chave = "gemeo::" + "|".join(_normalizar(a) for a in artistas[:ARTISTAS_PARA_GEMEO])
    registro = _ler_info().get(chave)
    if registro:
        try:
            if (date.today() - date.fromisoformat(registro["em"])).days < DIAS_GEMEO:
                return registro["valor"]
        except (KeyError, ValueError):
            pass
    resultado = _procurar_gemeo(artistas, conhecidas)
    if resultado is not False:
        _guardar_info({chave: {"em": date.today().isoformat(), "valor": resultado}})
    return resultado or None


def _procurar_gemeo(artistas, conhecidas):
    """O gêmeo, `None` se não houver, `False` sem rede."""
    seus = {_normalizar(a): a for a in artistas}
    vistas, melhor = set(), None
    for artista in artistas[:ARTISTAS_PARA_GEMEO]:
        resultados = _buscar("/search/playlist", {"q": artista, "limit": PLAYLISTS_POR_ARTISTA})
        if resultados is None:
            return False
        for playlist in resultados:
            minimo, maximo = FAIXAS_NA_PLAYLIST
            if playlist.get("id") in vistas or not minimo <= (playlist.get("nb_tracks") or 0) <= maximo:
                continue
            vistas.add(playlist["id"])
            try:
                dados = requests.get(f"{API}/playlist/{playlist['id']}", timeout=TIMEOUT).json()
            except (requests.RequestException, ValueError):
                return False
            faixas = (dados.get("tracks") or {}).get("data") or []
            comum = {_normalizar((f.get("artist") or {}).get("name")) for f in faixas} & set(seus)
            if len(comum) >= MINIMO_EM_COMUM and (melhor is None or len(comum) > len(melhor[1])):
                melhor = (dados, comum, faixas)
    if melhor is None:
        return None
    dados, comum, faixas = melhor
    novas = [f for f in faixas if (_normalizar((f.get("artist") or {}).get("name")), _normalizar(f.get("title")))
             not in conhecidas]
    preferidas = [f for f in novas if _normalizar((f.get("artist") or {}).get("name")) in comum] or novas
    sugestao = preferidas[0] if preferidas else None
    return {
        "playlist": dados.get("title") or "",
        "link": dados.get("link") or "",
        "em_comum": [seus[n] for n in artistas_em_ordem(artistas, comum)],
        "sugestao": {"titulo": sugestao["title"], "artista": sugestao["artist"]["name"]} if sugestao else None,
    }


def artistas_em_ordem(artistas, normalizados):
    return [_normalizar(a) for a in artistas if _normalizar(a) in normalizados]
