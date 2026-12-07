# -*- coding: utf-8 -*-
import requests

from siren.integrations import spotify_publico as sp


class _Resposta:
    def __init__(self, dados=None, texto=""):
        self._dados, self.text, self.encoding = dados, texto, None

    def json(self):
        return self._dados


def test_ler_ouvintes():
    assert sp.ler_ouvintes("<span>55.8M monthly listeners</span>") == 55_800_000
    assert sp.ler_ouvintes("457.6K monthly listeners") == 457_600
    assert sp.ler_ouvintes("1,234 monthly listeners") == 1234
    assert sp.ler_ouvintes("nada") is None


def test_ler_paradas_normaliza_versoes():
    html = ('<a href="../artist/a1.html">Henrique &amp; Juliano</a> - '
            '<a href="../track/t1.html">Vidinha de Balada - Ao Vivo</a>')
    assert sp.ler_paradas(html) == [("henriquejuliano", "vidinhadebalada")]
    assert sp.normalizar_titulo("Numb (Remastered 2023)") == "numb"


def test_ouvintes_pelo_musicbrainz_com_cache(tmp_path, monkeypatch):
    monkeypatch.setattr(sp, "PASTA", str(tmp_path))
    monkeypatch.setattr(sp.time, "sleep", lambda _s: None)
    chamadas = []

    def falso_get(url, params=None, headers=None, timeout=None):
        chamadas.append(url)
        if url.endswith("/artist/"):
            return _Resposta({"artists": [{"id": "mb1", "name": "Ira!"}]})
        if url.endswith("/artist/mb1"):
            return _Resposta({"relations": [{"url": {"resource": "https://open.spotify.com/artist/SP1"}}]})
        return _Resposta(texto="2.1M monthly listeners")

    monkeypatch.setattr(sp.requests, "get", falso_get)
    assert sp.ouvintes_mensais("Ira!") == 2_100_000
    total = len(chamadas)
    assert sp.ouvintes_mensais("Ira!") == 2_100_000
    assert len(chamadas) == total


def test_sem_rede_nao_grava(tmp_path, monkeypatch):
    monkeypatch.setattr(sp, "PASTA", str(tmp_path))

    def sem_rede(*_a, **_k):
        raise requests.ConnectionError

    monkeypatch.setattr(sp.requests, "get", sem_rede)
    assert sp.ouvintes_mensais("Ira!") is None
    assert sp.hits("br") == set()
    assert not (tmp_path / "spotify.json").exists()


def test_perfil_do_artista_le_foto_e_ouvintes_e_nao_guarda_pagina_vazia(tmp_path, monkeypatch):
    monkeypatch.setattr(sp, "PASTA", str(tmp_path))
    monkeypatch.setattr(sp, "_id_spotify", lambda artista: "abc")
    paginas = ["<html>bloqueado</html>",
               '<meta property="og:image" content="https://i.scdn.co/image/foto"/> Artist · 55.7M monthly listeners.']
    monkeypatch.setattr(sp, "_get", lambda url, **k: _Resposta(texto=paginas.pop(0)))
    assert sp.perfil_artista("Linkin Park") is None
    assert sp.perfil_artista("Linkin Park") == {"ouvintes": 55_700_000, "foto": "https://i.scdn.co/image/foto"}
    assert sp.perfil_artista("Linkin Park")["ouvintes"] == 55_700_000  # do cache, sem pedir de novo
