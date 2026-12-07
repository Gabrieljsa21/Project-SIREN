# -*- coding: utf-8 -*-
import pytest
import requests

from siren.integrations import capas as capas_mod


class _Resposta:
    def __init__(self, dados=None, conteudo=b""):
        self._dados = dados
        self.content = conteudo
        self.ok = True

    def json(self):
        return self._dados


@pytest.fixture
def chamadas(tmp_path, monkeypatch):
    monkeypatch.setattr(capas_mod, "PASTA", str(tmp_path / "capas"))
    registro = []

    def falso_get(url, params=None, timeout=None):
        registro.append(url)
        if url.endswith("/search/artist"):
            return _Resposta({"data": [{"name": "Outro", "picture_xl": "http://x/outro.jpg"},
                                       {"name": "Ira!", "picture_xl": "http://x/ira.jpg"}]})
        if url.endswith("/search"):
            return _Resposta({"data": []})
        return _Resposta(conteudo=b"JPG:" + url.encode())

    monkeypatch.setattr(capas_mod.requests, "get", falso_get)
    return registro


def test_foto_do_artista_certo_e_cache(chamadas):
    assert capas_mod.foto_artista("Ira!") == b"JPG:http://x/ira.jpg"
    antes = len(chamadas)
    assert capas_mod.foto_artista("ira") == b"JPG:http://x/ira.jpg"  # mesma chave normalizada
    assert len(chamadas) == antes


def test_nao_achou_fica_guardado(chamadas):
    assert capas_mod.capa_faixa("Nada", "Ninguem") is None
    antes = len(chamadas)
    assert capas_mod.capa_faixa("Nada", "Ninguem") is None
    assert len(chamadas) == antes


def test_sem_rede_tenta_de_novo(tmp_path, monkeypatch):
    monkeypatch.setattr(capas_mod, "PASTA", str(tmp_path / "capas"))
    tentativas = []

    def sem_rede(*_a, **_k):
        tentativas.append(1)
        raise requests.ConnectionError()

    monkeypatch.setattr(capas_mod.requests, "get", sem_rede)
    assert capas_mod.foto_artista("Ira!") is None
    assert capas_mod.foto_artista("Ira!") is None
    assert len(tentativas) == 2


def test_info_faixa_fica_com_o_lancamento_mais_antigo(tmp_path, monkeypatch):
    monkeypatch.setattr(capas_mod, "PASTA", str(tmp_path / "capas"))
    chamadas = []

    def falso_get(url, params=None, timeout=None):
        chamadas.append(url)
        if url.endswith("/search"):
            return _Resposta({"data": [
                {"artist": {"name": "Linkin Park"}, "album": {"id": 2}},
                {"artist": {"name": "JAY Z"}, "album": {"id": 9}},
                {"artist": {"name": "Linkin Park"}, "album": {"id": 1}},
            ]})
        datas = {"/album/1": ("Meteora", "2003-03-25"), "/album/2": ("Greatest Hits", "2015-01-01")}
        titulo, data = next(v for k, v in datas.items() if url.endswith(k))
        return _Resposta({"title": titulo, "release_date": data})

    monkeypatch.setattr(capas_mod.requests, "get", falso_get)
    assert capas_mod.info_faixa("Numb", "Linkin Park") == {"album": "Meteora", "ano": 2003}
    total = len(chamadas)
    assert capas_mod.info_faixa("Numb", "Linkin Park") == {"album": "Meteora", "ano": 2003}
    assert len(chamadas) == total  # do cache
    assert not any(u.endswith("/album/9") for u in chamadas)  # outro artista nem é consultado


def test_info_faixa_sem_rede_nao_grava(tmp_path, monkeypatch):
    monkeypatch.setattr(capas_mod, "PASTA", str(tmp_path / "capas"))

    def sem_rede(*_a, **_k):
        raise requests.ConnectionError

    monkeypatch.setattr(capas_mod.requests, "get", sem_rede)
    assert capas_mod.info_faixa("Numb", "Linkin Park") is None
    assert not (tmp_path / "capas" / "info.json").exists()


def test_gemeo_escolhe_a_playlist_com_mais_artistas_em_comum(tmp_path, monkeypatch):
    monkeypatch.setattr(capas_mod, "PASTA", str(tmp_path / "capas"))

    def faixa(artista, titulo):
        return {"artist": {"name": artista}, "title": titulo}

    playlists = {
        "1": [faixa("A", "a1"), faixa("B", "b1"), faixa("Z", "z1")] * 6,
        "2": [faixa("A", "a1"), faixa("B", "b1"), faixa("C", "c1"), faixa("C", "nova")] * 5,
    }

    def falso_get(url, params=None, timeout=None):
        if url.endswith("/search/playlist"):
            return _Resposta({"data": [{"id": "1", "nb_tracks": 18}, {"id": "2", "nb_tracks": 20}]})
        pid = url.rsplit("/", 1)[1]
        return _Resposta({"title": f"Lista {pid}", "link": f"http://d/{pid}", "creator": {"name": "Fulano"},
                          "tracks": {"data": playlists[pid]}})

    monkeypatch.setattr(capas_mod.requests, "get", falso_get)
    conhecidas = {("a", "a1"), ("b", "b1"), ("c", "c1")}
    gemeo = capas_mod.gemeo_de_audio(["A", "B", "C", "D"], conhecidas)
    assert gemeo["playlist"] == "Lista 2" and gemeo["em_comum"] == ["A", "B", "C"]
    assert gemeo["sugestao"] == {"titulo": "nova", "artista": "C"}
    assert "dono" not in gemeo  # anônimo, como no Spotify


def test_fanart_do_artista_certo(tmp_path, monkeypatch):
    monkeypatch.setattr(capas_mod, "PASTA", str(tmp_path / "capas"))

    def falso_get(url, params=None, timeout=None):
        if url == capas_mod.AUDIODB:
            return _Resposta({"artists": [{"strArtist": "Linkin Park Tribute", "strArtistFanart": "http://x/errada.jpg"},
                                          {"strArtist": "Linkin Park", "strArtistFanart": "http://x/banda.jpg"}]})
        return _Resposta(conteudo=b"JPG:" + url.encode())

    monkeypatch.setattr(capas_mod.requests, "get", falso_get)
    assert capas_mod.fanart_artista("Linkin Park") == b"JPG:http://x/banda.jpg"
    assert capas_mod.fanart_em_cache("linkin park") == b"JPG:http://x/banda.jpg"
