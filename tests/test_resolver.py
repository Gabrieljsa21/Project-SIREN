# -*- coding: utf-8 -*-
import time
import urllib.error
from contextlib import nullcontext

import pytest

from siren.playback import resolver


def test_montar_query():
    assert resolver.montar_query("Doomsday", "MF DOOM") == "MF DOOM Doomsday"


def test_extrair_resolved_stream_none_quando_info_none():
    assert resolver.extrair_resolved_stream(None, "Doomsday", "MF DOOM") is None


def test_extrair_resolved_stream_none_quando_sem_url():
    assert resolver.extrair_resolved_stream({"title": "Doomsday"}, "Doomsday", "MF DOOM") is None


def test_extrair_resolved_stream_com_resultado_direto():
    info = {"url": "https://stream.example/x", "duration": 180, "thumbnail": "https://img.example/x.jpg"}
    resultado = resolver.extrair_resolved_stream(info, "Doomsday", "MF DOOM")
    assert resultado.url == "https://stream.example/x"
    assert resultado.title == "Doomsday"
    assert resultado.artist == "MF DOOM"
    assert resultado.duration == 180
    assert resultado.source == "youtube"


def test_extrair_resolved_stream_com_entries_pega_primeiro():
    info = {"entries": [{"url": "https://stream.example/primeiro"}, {"url": "https://stream.example/segundo"}]}
    resultado = resolver.extrair_resolved_stream(info, "Doomsday", "MF DOOM")
    assert resultado.url == "https://stream.example/primeiro"


def test_extrair_resolved_stream_entries_vazia_devolve_none():
    assert resolver.extrair_resolved_stream({"entries": []}, "Doomsday", "MF DOOM") is None


def test_stream_expirado():
    expirado = resolver.ResolvedStream(url="x", title="t", artist="a", duration=None, thumbnail=None, source="youtube", expires_at=time.time() - 1)
    valido = resolver.ResolvedStream(url="x", title="t", artist="a", duration=None, thumbnail=None, source="youtube", expires_at=time.time() + 100)
    assert resolver.stream_expirado(expirado) is True
    assert resolver.stream_expirado(valido) is False


def test_extrair_resultados_busca_ignora_entrada_invalida_e_prioriza_artista():
    info = {"entries": [
        None,
        {"uploader": "Sem título"},
        {"title": "Faixa A", "artist": "Artista A", "uploader": "Canal A", "duration": 123,
         "view_count": 1800, "timestamp": 1600000000, "url": "https://www.youtube.com/watch?v=a"},
        {"title": "Faixa B", "channel": "Canal B", "id": "b"},
    ]}

    assert resolver.extrair_resultados_busca(info) == [
        {"titulo": "Faixa A", "artista": "Artista A", "duracao": 123, "canal": "Canal A",
         "visualizacoes": 1800, "data": 1600000000, "url": "https://www.youtube.com/watch?v=a"},
        {"titulo": "Faixa B", "artista": "Canal B", "duracao": None, "canal": "Canal B",
         "visualizacoes": None, "data": None, "url": "b"},
    ]


def test_extrair_detalhes_video_usa_upload_date_sem_timestamp():
    detalhes = resolver.extrair_detalhes_video({"like_count": 51817, "upload_date": "20241026"})
    assert detalhes["curtidas"] == 51817
    assert time.strftime("%Y-%m-%d", time.localtime(detalhes["data"])) == "2024-10-26"
    assert resolver.extrair_detalhes_video(None) == {"curtidas": None, "data": None}


def test_buscar_faixas_vazia_nao_abre_youtube(monkeypatch):
    monkeypatch.setattr(resolver.yt_dlp, "YoutubeDL", lambda *_args, **_kwargs: (_ for _ in ()).throw(AssertionError))
    assert resolver.buscar_faixas("   ") == []


RUIM = "https://rr1---sn-x.googlevideo.com/ruim"
BOM = "https://rr1---sn-x.googlevideo.com/bom"


@pytest.fixture
def youtube(monkeypatch):
    """YouTube falso: `respostas` são os endereços (ou erros) devolvidos, na
    ordem; `pedidos` guarda o que foi aberto. `ruim` responde 403."""
    class Falso:
        respostas, pedidos = [], []

    class Ydl:
        def __init__(self, _opcoes):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *_erro):
            return False

        def extract_info(self, alvo, download):
            Falso.pedidos.append(alvo)
            resposta = Falso.respostas.pop(0)
            if isinstance(resposta, Exception):
                raise resposta
            video = {"id": "abcdefghijk", "url": resposta}
            return video if "watch?v=" in alvo else {"entries": [video]}

    def abrir(pedido, timeout):
        assert pedido.get_header("Range") == "bytes=0-"
        if pedido.full_url == RUIM:
            raise urllib.error.HTTPError(RUIM, 403, "Forbidden", {}, None)
        return nullcontext()

    Falso.respostas, Falso.pedidos = [], []
    monkeypatch.setattr(resolver.yt_dlp, "YoutubeDL", Ydl)
    monkeypatch.setattr(resolver.urllib.request, "urlopen", abrir)
    monkeypatch.setattr(resolver, "_bloqueado_ate", 0.0)
    return Falso


def test_endereco_bom_nao_gera_pedido_extra(youtube):
    youtube.respostas = [BOM]
    assert resolver.resolver_stream("Musica", "Banda").url == BOM
    assert len(youtube.pedidos) == 1


def test_endereco_recusado_repete_a_busca(youtube):
    youtube.respostas = [RUIM, RUIM, BOM]
    assert resolver.resolver_stream("Musica", "Banda").url == BOM
    assert youtube.pedidos == ["Banda Musica"] * 3


def test_video_barrado_como_robo_ainda_tenta_a_busca(youtube):
    youtube.respostas = [Exception("Sign in to confirm you’re not a bot."), BOM]
    assert resolver.resolver_stream("Musica", "Banda", url="abcdefghijk").url == BOM
    assert youtube.pedidos[1] == "Banda Musica"


def test_tres_enderecos_recusados_desiste_sem_plano_b(youtube):
    youtube.respostas = [RUIM] * 9
    assert resolver.resolver_stream("Musica", "Banda", url="abcdefghijk") is None
    assert len(youtube.pedidos) == 3


def test_falha_de_rede_no_teste_nao_reprova(monkeypatch):
    def sem_rede(*_args, **_kwargs):
        raise TimeoutError

    monkeypatch.setattr(resolver.urllib.request, "urlopen", sem_rede)
    assert resolver.endereco_liberado({"url": BOM}) is True


def test_bloqueio_do_youtube_nao_insiste(youtube, monkeypatch):
    youtube.respostas = [Exception("ERROR: [youtube] abcdefghijk: Sign in to confirm you’re not a bot."), BOM]
    assert resolver.resolver_stream("Musica", "Banda") is None
    assert resolver.resolver_stream("Outra", "Banda") is None
    assert len(youtube.pedidos) == 1
    monkeypatch.setattr(resolver, "_bloqueado_ate", time.monotonic() - 1)
    assert resolver.resolver_stream("Outra", "Banda").url == BOM


def test_restricao_de_idade_nao_conta_como_bloqueio(youtube):
    idade = Exception("ERROR: [youtube] abcdefghijk: Sign in to confirm your age.")
    youtube.respostas = [idade, BOM]
    assert resolver.resolver_stream("Musica", "Banda", url="abcdefghijk").url == BOM
