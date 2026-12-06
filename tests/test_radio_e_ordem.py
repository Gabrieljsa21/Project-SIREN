# -*- coding: utf-8 -*-
"""Rádio do mix, dados do YouTube nas playlists e ordem salva (0.14.0)."""
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication

from siren.core import cache_faixas as cache_mod
from siren.core import mixes as mixes_mod
from siren.core import playlists as playlists_mod
from siren.playback import resolver as resolver_mod
from siren.playback.player import Player

_APP = QApplication.instance() or QApplication([])
DADOS_YOUTUBE_ORIGINAL = resolver_mod.dados_youtube  # o conftest troca por um falso


def _faixas(artista, quantidade, prefixo="Faixa"):
    return [{"titulo": f"{prefixo} {i}", "artista": artista} for i in range(quantidade)]


# ---------------- player ----------------

def test_player_encerrado_devolve_none_em_vez_de_erro():
    import mpv

    class _MpvEncerrado:
        def __getattr__(self, nome):
            raise mpv.ShutdownError("libmpv core has been shutdown")

    player = Player.__new__(Player)
    player._mpv = _MpvEncerrado()
    assert player.posicao_segundos is None
    assert player.duracao_segundos is None
    assert player.pausado is False


# ---------------- dados do YouTube ----------------

def test_dados_youtube_junta_busca_e_detalhes(monkeypatch):
    pedidos = []
    monkeypatch.setattr(resolver_mod, "buscar_faixas", lambda texto, limite=5: pedidos.append(texto) or [
        {"titulo": "Numb", "artista": "Linkin Park", "visualizacoes": 2_000_000_000, "data": 100,
         "canal": "Linkin Park", "duracao": 187, "url": "kXYiU_JCYtU"}])
    monkeypatch.setattr(resolver_mod, "detalhes_video", lambda url: {"curtidas": 15_000_000, "data": 200})
    dados = DADOS_YOUTUBE_ORIGINAL("Numb", "Linkin Park")
    assert pedidos == ["Linkin Park Numb"]
    assert dados == {"visualizacoes": 2_000_000_000, "data": 200, "canal": "Linkin Park", "duracao": 187,
                     "url": "kXYiU_JCYtU", "curtidas": 15_000_000}


def test_cache_guarda_youtube_e_pede_de_novo_depois_do_prazo(monkeypatch):
    assert cache_mod.precisa_youtube("Numb", "Linkin Park")
    cache_mod.registrar_youtube("Numb", "Linkin Park", {"visualizacoes": 10, "duracao": 187})
    assert not cache_mod.precisa_youtube("Numb", "Linkin Park")
    assert cache_mod.dados_youtube("Numb", "Linkin Park")["visualizacoes"] == 10
    assert cache_mod.obter("Numb", "Linkin Park")["duracao"] == 187
    monkeypatch.setattr(cache_mod, "DIAS_YOUTUBE", 0)
    assert cache_mod.precisa_youtube("Numb", "Linkin Park")


# ---------------- ordem ----------------

def test_ordem_padrao_e_por_visualizacoes_e_a_arrastada_fica_salva():
    faixas = _faixas("X", 4)
    for i, views in enumerate([5, None, 50, 20]):
        if views is not None:
            cache_mod.registrar_youtube(f"Faixa {i}", "X", {"visualizacoes": views})
    ordem = [f["titulo"] for f in playlists_mod.ordenar("P", faixas)]
    assert ordem == ["Faixa 2", "Faixa 3", "Faixa 0", "Faixa 1"]
    playlists_mod.salvar_ordem("P", [faixas[1], faixas[0]])
    # as arrastadas primeiro, na ordem salva; as novas depois, por visualizações
    assert [f["titulo"] for f in playlists_mod.ordenar("P", faixas)] == ["Faixa 1", "Faixa 0", "Faixa 2", "Faixa 3"]
    playlists_mod.limpar_ordem("P")
    assert not playlists_mod.tem_ordem("P")


def test_renomear_e_excluir_levam_a_ordem_junto():
    playlists_mod.adicionar_faixa("Treino", "A", "X")
    playlists_mod.salvar_ordem("Treino", [{"titulo": "A", "artista": "X"}])
    playlists_mod.renomear("Treino", "Cardio")
    assert playlists_mod.tem_ordem("Cardio") and not playlists_mod.tem_ordem("Treino")
    playlists_mod.excluir("Cardio")
    assert not playlists_mod.tem_ordem("Cardio")


# ---------------- rádio do mix ----------------

def _gravar_mixes(monkeypatch, curtidas, familias=None, anos=None):
    for faixa in curtidas:
        playlists_mod.adicionar_faixa(playlists_mod.NOME_PLAYLIST_CURTIDAS, faixa["titulo"], faixa["artista"])
    mixes_mod._gravar(curtidas, familias or {}, anos or {})


def test_radio_de_artista_usa_as_populares_sem_voto(monkeypatch):
    _gravar_mixes(monkeypatch, _faixas("Linkin Park", 8))
    playlists_mod.adicionar_faixa(playlists_mod.NOME_PLAYLIST_NAO_CURTIDAS, "Odiada", "Linkin Park")
    monkeypatch.setattr(mixes_mod.echo_client, "obter_artista", lambda nome: {"populares": [
        {"titulo": "Faixa 0", "artista": "Linkin Park"},  # já curtida
        {"titulo": "Odiada", "artista": "Linkin Park"},   # não curtida
        {"titulo": "In the End", "artista": "Linkin Park"},
        {"titulo": "Numb", "artista": "Linkin Park"},
    ]})
    monkeypatch.setattr(mixes_mod.capas, "top_do_artista", lambda nome: [
        {"titulo": "In the End", "artista": "Linkin Park"}, {"titulo": "Lost", "artista": "Linkin Park"}])
    monkeypatch.setattr(mixes_mod.echo_client, "sugerir_proxima", lambda *a, **k: None)
    achadas = mixes_mod.sugerir_radio("Mix Linkin Park", ["linkin park::numb"], 5)
    # as populares do ECHO primeiro, depois o top do Deezer, sem repetir
    assert achadas == [{"titulo": "In the End", "artista": "Linkin Park"}, {"titulo": "Lost", "artista": "Linkin Park"}]


def test_radio_de_genero_so_aceita_o_mesmo_genero(monkeypatch):
    curtidas = _faixas("Linkin Park", 16)
    _gravar_mixes(monkeypatch, curtidas, {"linkin park": "Rock"})
    sugestoes = iter([
        {"titulo": "Levels", "artista": "Avicii", "generos": ["house"]},
        {"titulo": "Chop Suey", "artista": "System of a Down", "generos": ["metal"]},
        {"titulo": "Bring Me", "artista": "Evanescence", "generos": ["gothic rock"]},
    ])
    pedidos = []

    def proxima(artista, titulo, excluidos=None, **_):
        pedidos.append(excluidos)
        return next(sugestoes, None)

    monkeypatch.setattr(mixes_mod.echo_client, "sugerir_proxima", proxima)
    achadas = mixes_mod.sugerir_radio("Mix Rock", [], 2)
    assert [f["titulo"] for f in achadas] == ["Chop Suey", "Bring Me"]
    assert "linkin park::faixa 0" in pedidos[0]  # as curtidas nunca voltam pelo rádio


def test_radio_de_decada_confere_o_ano(monkeypatch):
    curtidas = _faixas("Linkin Park", 16)
    _gravar_mixes(monkeypatch, curtidas, {}, {f"linkin park::faixa {i}": 2003 for i in range(16)})
    sugestoes = iter([{"titulo": "Velha", "artista": "A"}, {"titulo": "Certa", "artista": "B"}])
    monkeypatch.setattr(mixes_mod.echo_client, "sugerir_proxima", lambda *a, **k: next(sugestoes, None))
    monkeypatch.setattr(mixes_mod.capas, "info_faixa", lambda t, a: {"ano": 1985 if t == "Velha" else 2007})
    assert [f["titulo"] for f in mixes_mod.sugerir_radio("Mix Anos 2000", [], 3)] == ["Certa"]


def test_mix_desconhecido_nao_sugere_nada():
    assert mixes_mod.sugerir_radio("Mix Nada", [], 3) == []


# ---------------- controlador ----------------

def test_fim_das_curtidas_do_mix_segue_pelo_radio(monkeypatch):
    from tests.test_controlador import _PlayerFalso, _sem_threads
    from siren.playback import controlador as controlador_mod

    _sem_threads(monkeypatch)
    _gravar_mixes(monkeypatch, _faixas("Linkin Park", 8))
    ctrl = controlador_mod.ControladorReproducao(player=_PlayerFalso(), midia=False)
    try:
        radios, caos = [], []
        monkeypatch.setattr(ctrl, "iniciar_radio", radios.append)
        monkeypatch.setattr(ctrl, "iniciar_caos", lambda semente=None: caos.append(semente))
        ctrl.tocar_lista(_faixas("Linkin Park", 1), "playlist:Mix Linkin Park")
        ctrl.proxima()
        assert radios == ["Mix Linkin Park"] and caos == []
        ctrl.tocar_lista(_faixas("X", 1), "playlist:Outra")
        ctrl.proxima()
        assert radios == ["Mix Linkin Park"] and len(caos) == 1
        assert ctrl._mix_da_origem("caos:Mix Rock") == "Mix Rock"
        assert ctrl._mix_da_origem("caos") is None
    finally:
        ctrl.encerrar()
        ctrl.deleteLater()
        _APP.processEvents()


def test_faixa_do_radio_entra_com_a_origem_do_mix(monkeypatch):
    from tests.test_controlador import _PlayerFalso, _sem_threads
    from siren.playback import controlador as controlador_mod

    _sem_threads(monkeypatch)
    monkeypatch.setattr(controlador_mod.ControladorReproducao, "_iniciar_worker_radio", lambda self, nome, q: None)
    ctrl = controlador_mod.ControladorReproducao(player=_PlayerFalso(), midia=False)
    try:
        ctrl.iniciar_radio("Mix Rock")
        assert ctrl.aguardando_caos
        geracao = ctrl._geracao_caos
        ctrl._ao_receber_faixa_caos(geracao, {"titulo": "Bring Me", "artista": "Evanescence", "origem": "caos:Mix Rock"})
        ctrl._ao_receber_faixa_caos(geracao, {"titulo": "Chop Suey", "artista": "SOAD", "origem": "caos:Mix Rock"})
        assert ctrl.faixa_atual["origem"] == "caos:Mix Rock"
        assert [f["origem"] for f in ctrl.fila.listar()] == ["caos:Mix Rock"]
    finally:
        ctrl.encerrar()
        ctrl.deleteLater()
        _APP.processEvents()


# ---------------- tela ----------------

def test_tela_mostra_dados_do_youtube_e_salva_a_ordem_arrastada(monkeypatch):
    from siren.ui.full.views import playlists as view_mod

    for faixa in _faixas("X", 3):
        playlists_mod.adicionar_faixa("Treino", faixa["titulo"], faixa["artista"])
    cache_mod.registrar_youtube("Faixa 2", "X", {"visualizacoes": 7_492_948, "curtidas": 1800, "duracao": 200})
    radios = []
    view = view_mod.ViewPlaylists(ao_tocar=lambda *a, **k: None, ao_votar=lambda f, p: None,
                                  ao_tocar_lista=lambda f, o: None, ao_tocar_radio=radios.append)
    view.resize(800, 600)
    view.show()
    view.abrir("Treino")
    _APP.processEvents()
    assert view._botao_sem_curtidas.isHidden()  # playlist comum não tem rádio
    primeira = view._lista_faixas.item(0)
    assert primeira.data(0x0100)["titulo"] == "Faixa 2"  # mais vista primeiro
    view._criar_linhas_visiveis()
    linha = view._lista_faixas.itemWidget(primeira)
    assert linha._info.text() == "7,4 mi visualizações · 1,8 mil curtidas"
    assert linha._duracao.text() == "3:20"

    view._lista_faixas.model().moveRow(view._lista_faixas.rootIndex(), 2, view._lista_faixas.rootIndex(), 0)
    ordem = [f["titulo"] for f in playlists_mod.ordenar("Treino", playlists_mod.obter_faixas("Treino"))]
    assert ordem[0] == [view._lista_faixas.item(i).data(0x0100)["titulo"] for i in range(3)][0]
    assert playlists_mod.tem_ordem("Treino") and not view._botao_mais_vistas.isHidden()
    view._voltar_ordem_padrao()
    assert not playlists_mod.tem_ordem("Treino")
    view.parar_buscas()
    view.deleteLater()
    _APP.processEvents()


def test_mix_mostra_o_botao_sem_curtidas(monkeypatch):
    from siren.ui.full.views import playlists as view_mod

    _gravar_mixes(monkeypatch, _faixas("Linkin Park", 8))
    radios = []
    view = view_mod.ViewPlaylists(ao_tocar=lambda *a, **k: None, ao_votar=lambda f, p: None,
                                  ao_tocar_lista=lambda f, o: None, ao_tocar_radio=radios.append)
    view.abrir("Mix Linkin Park")
    assert not view._botao_sem_curtidas.isHidden()
    view._botao_sem_curtidas.click()
    assert radios == ["Mix Linkin Park"]
    view.parar_buscas()
    view.deleteLater()
    _APP.processEvents()
