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
