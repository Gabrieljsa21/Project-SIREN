# -*- coding: utf-8 -*-
"""Redireciona os arquivos de persistência do SIREN pra um diretório
temporário em TODO teste - mesmo padrão do Project-ECHO (tests/conftest.py) -
sem isso, os testes leriam/escreveriam em cima de `data/` de verdade."""
import os
import sys
import threading
import types

# Antes de qualquer import do Qt: a plataforma é escolhida quando o primeiro
# arquivo de teste cria o QApplication, e nenhuma janela pode aparecer na tela.
os.environ["QT_QPA_PLATFORM"] = "offscreen"

import pytest

try:
    import mpv  # noqa: F401
except OSError:
    # Sem a `libmpv-2.dll` (CI do GitHub, worktree nova): nenhum teste toca
    # áudio de verdade, só precisam que `siren.playback.player` importe.
    _mpv_falso = types.ModuleType("mpv")
    _mpv_falso.ShutdownError = type("ShutdownError", (Exception,), {})
    sys.modules["mpv"] = _mpv_falso

from siren.core import favoritos as favoritos_mod
from siren.core import mixes as mixes_mod
from siren.core import historico_local as historico_mod
from siren.core import playlists as playlists_mod
from siren.core import config as config_mod
from siren.core import downloads as downloads_mod
from siren.core import cache_faixas as cache_faixas_mod
from siren.core import sessao as sessao_mod
from siren.core import seguidos as seguidos_mod
from siren.core import votos_pendentes as votos_pendentes_mod
from siren.integrations import capas as capas_mod
from siren.integrations import echo_client
from siren.playback import resolver as resolver_mod
from siren.ui.full import tema as tema_mod

# As cores são decididas ao importar `styles`: sem isto, os testes rodariam
# com o tema da época do dia.
tema_mod.ATUAL = tema_mod.NORMAL
tema_mod.VISUAL = tema_mod.visual(config_mod.PADRAO, tema_mod.NORMAL)


@pytest.fixture(autouse=True)
def isolar_persistencia(tmp_path, monkeypatch):
    # Resolver na própria thread: os testes trocam `orquestrador.resolver_faixa`
    # por funções locais, que o processo auxiliar não enxerga.
    from siren.playback import controlador as controlador_mod
    monkeypatch.setattr(controlador_mod, "USAR_PROCESSO", False)
    monkeypatch.setattr(favoritos_mod, "ARQUIVO_FAVORITOS", str(tmp_path / "favoritos.json"))
    monkeypatch.setattr(historico_mod, "ARQUIVO_HISTORICO", str(tmp_path / "historico_local.jsonl"))
    monkeypatch.setattr(historico_mod, "ARQUIVO_LEGADO", str(tmp_path / "historico_local.json"))
    monkeypatch.setattr(historico_mod, "_contagem", None)
    monkeypatch.setattr(playlists_mod, "ARQUIVO_PLAYLISTS", str(tmp_path / "playlists.json"))
    monkeypatch.setattr(mixes_mod, "ARQUIVO_MIXES", str(tmp_path / "mixes.json"))
    monkeypatch.setattr(playlists_mod, "ARQUIVO_ORDEM", str(tmp_path / "ordem_playlists.json"))
    # Nenhum teste pesquisa no YouTube de verdade (a tela de playlist busca
    # os dados das faixas sozinha ao abrir).
    monkeypatch.setattr(resolver_mod, "dados_youtube", lambda titulo, artista: None)
    # Nem pede álbum e duração ao ECHO de verdade: uma thread das tabelas que
    # terminasse depois do teste gravaria o cache no diretório do seguinte.
    monkeypatch.setattr(echo_client, "obter_info_faixa", lambda artista, titulo: None)
    # Nem pede as Descobertas da semana (os mixes perguntam ao atualizar).
    monkeypatch.setattr(echo_client, "obter_descobertas", lambda: None)
    # Nem baixa capa de álbum do Deezer para as linhas das tabelas.
    monkeypatch.setattr(capas_mod, "capa_faixa", lambda titulo, artista: None)
    monkeypatch.setattr(capas_mod, "capa_lancamento", lambda album_id, url: None)
    monkeypatch.setattr(config_mod, "ARQUIVO_CONFIG", str(tmp_path / "config.json"))
    monkeypatch.setattr(tema_mod, "PASTA_FUNDOS", str(tmp_path / "temas"))  # o painel apaga importadas sem uso
    monkeypatch.setattr(downloads_mod, "ARQUIVO_MANIFESTO", str(tmp_path / "downloads.json"))
    monkeypatch.setattr(cache_faixas_mod, "ARQUIVO_CACHE", str(tmp_path / "cache_faixas.json"))
    monkeypatch.setattr(cache_faixas_mod, "_memoria", None)
    monkeypatch.setattr(cache_faixas_mod, "INTERVALO_GRAVACAO", 0)
    monkeypatch.setattr(votos_pendentes_mod, "ARQUIVO_PENDENTES", str(tmp_path / "votos_pendentes.json"))
    monkeypatch.setattr(playlists_mod, "_cache_votos", None)
    monkeypatch.setattr(sessao_mod, "ARQUIVO_SESSAO", str(tmp_path / "sessao.json"))
    monkeypatch.setattr(seguidos_mod, "ARQUIVO_SEGUIDOS", str(tmp_path / "seguidos.json"))
    monkeypatch.setattr(sessao_mod, "ARQUIVO_JANELA", str(tmp_path / "janela.json"))
    monkeypatch.setattr(sessao_mod, "ARQUIVO_JANELA_MINI", str(tmp_path / "janela_mini.json"))
    monkeypatch.setattr(sessao_mod, "ARQUIVO_TROCA", str(tmp_path / "troca.json"))
    yield
    from siren.ui.full import tabela_faixas
    for tabela in list(tabela_faixas._tabelas):
        tabela.parar()
    # Uma thread que já passou do `parar` ainda grava no cache: sem esperar,
    # ela grava no diretório do teste seguinte (ex.: "Numb" já consultada).
    for thread in threading.enumerate():
        if thread.name in ("youtube-tabela", "echo-tabela"):
            thread.join(timeout=5)
