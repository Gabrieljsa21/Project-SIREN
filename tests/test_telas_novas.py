# -*- coding: utf-8 -*-
"""Carrossel, histórico por dia, painel Som, filtros, abas da Busca e
player expandido."""
from datetime import date

import pytest
from PySide6.QtWidgets import QFrame, QPushButton

from siren.core import config as config_mod
from siren.core import historico_local as historico_mod
from siren.core import playlists as playlists_mod
from siren.core import retrospectiva as retro_mod
from siren.integrations import capas as capas_mod
from siren.playback import player as player_mod
from siren.ui.full import som as som_mod
from siren.ui.full import tabela_faixas as tabela_mod
from siren.ui.full.carrossel import Carrossel
from siren.ui.full.views import busca as busca_mod
from siren.ui.full.views import historico as view_historico
from siren.ui.full.views import playlists as view_playlists
from siren.ui.full.views import tocando_agora as expandido_mod
from tests.test_controlador import _APP


def _carrossel(quantos, largura=650, **opcoes):
    c = Carrossel([QFrame() for _ in range(quantos)], 200, espaco=10, esticar=True, **opcoes)
    c.resize(largura, 100)
    c.show()
    return c


def _a_mostra(c):
    return [i for _x, i in sorted((cartao.x(), i) for i, cartao in enumerate(c._cartoes) if cartao.isVisible())]


def test_carrossel_da_a_volta_sem_cortar():
    c = _carrossel(5, inicio=4)
    assert c.gira and _a_mostra(c) == [4, 0, 1]
    assert all(0 <= x.x() and x.x() + x.width() <= c.width() for x in c._cartoes if x.isVisible())
    c._ir_para(c._deslocamento + 3)
    assert _a_mostra(c) == [2, 3, 4]
    c.deleteLater()


def test_carrossel_parado_quando_tudo_cabe():
    c = _carrossel(3, inicio=1)
    assert not c.gira and _a_mostra(c) == [0, 1, 2]
    c.avancar()
    assert c.inicio == 0
    c.deleteLater()


def test_recentes_sem_repetir():
    for titulo in ("A", "B", "a"):
        historico_mod.registrar(titulo, "X")
    assert [f["titulo"] for f in historico_mod.recentes_distintas(5)] == ["a", "B"]


def test_curtidas_esquecidas_ignora_ouvidas_ha_pouco_e_as_novas():
    curtidas = [{"titulo": str(i), "artista": "X"} for i in range(historico_mod.CURTIDAS_NOVAS + 3)]
    historico = [{"titulo": "0", "artista": "x", "tocado_em": "2026-12-01T10:00:00"},
                 {"titulo": "1", "artista": "X", "tocado_em": "2026-08-01T10:00:00"}]
    achadas = historico_mod.curtidas_esquecidas(curtidas, historico, hoje=date(2026, 12, 24))
    assert {f["titulo"] for f in achadas} == {"1", "2"}


def test_nome_do_dia():
    hoje = date(2026, 12, 24)
    nomes = [view_historico.nome_do_dia(iso, hoje) for iso in
             ("2026-12-24T01:00:00", "2026-12-23T23:00:00", "2026-12-20T10:00:00", "2026-03-12T10:00:00",
              "2025-03-12T10:00:00", None)]
    assert nomes == ["Hoje", "Ontem", "Domingo", "12 de março", "12 de março de 2025", "Sem data"]


def test_historico_tem_dias_busca_e_carrega_ao_rolar(monkeypatch):
    monkeypatch.setattr(view_historico, "POR_VEZ", 3)
    for titulo in ("Coração", "B", "C", "D", "E"):
        historico_mod.registrar(titulo, "X")
    view = view_historico.ViewHistorico(ao_tocar_lista=lambda *a, **k: None)
    view.resize(900, 600)
    view.atualizar()
    tabela = view._tabela
    assert tabela.rowCount() == 4 and tabela.item(0, 0).text() == "Hoje" and tabela.faixa(0) is None
    assert tabela.faixa(1)["titulo"] == "E"
    monkeypatch.setattr(tabela.verticalScrollBar(), "maximum", lambda: 1, raising=False)
    view._busca.setText("coracao")
    assert [f["titulo"] for f in tabela.faixas() if "separador" not in f] == ["Coração"]
    view._busca.setText("nada disso")
    assert view._vazio.text() == "Nada encontrado."
    view.deleteLater()
    _APP.processEvents()


def test_historico_toca_da_linha_para_baixo_sem_repetir(monkeypatch):
    monkeypatch.setattr(view_historico, "POR_VEZ", 3)
    for titulo in ("D", "C", "A", "B", "A", "E"):  # na tela: E, A, B, A, C, D
        historico_mod.registrar(titulo, "X")
    tocadas = []
    view = view_historico.ViewHistorico(ao_tocar_lista=lambda faixas, origem: tocadas.append((origem, [f["titulo"] for f in faixas])))
    view.atualizar()
    view._tocar_linha(2, view._tabela.faixa(2))
    assert tocadas == [("historico", ["A", "B", "C", "D"])]
    view.deleteLater()
    _APP.processEvents()


def test_historico_vota_e_marca_as_repetidas():
    for titulo in ("A", "B", "A"):
        historico_mod.registrar(titulo, "X")
    votos = []

    def votar(faixa, positivo):
        votos.append((faixa["titulo"], positivo))
        if positivo is None:
            playlists_mod.remover_voto(faixa["titulo"], faixa["artista"])
        else:
            playlists_mod.registrar_voto(faixa["titulo"], faixa["artista"], positivo=positivo)
        view.atualizar_votos()

    view = view_historico.ViewHistorico(ao_tocar_lista=lambda *a, **k: None, ao_votar=votar)
    view.resize(900, 600)
    view.show()
    view.atualizar()
    _APP.processEvents()

    def nao_curtir(linha):
        tabela = view._tabela
        return tabela.cellWidget(linha, tabela.columnCount() - 1).findChildren(QPushButton)[1]

    nao_curtir(1).click()
    _APP.processEvents()
    assert [nao_curtir(linha).isChecked() for linha in (1, 2, 3)] == [True, False, True]
    nao_curtir(3).click()
    _APP.processEvents()
    assert not nao_curtir(1).isChecked()
    assert votos == [("A", False), ("A", None)]
    view.close()
    view.deleteLater()
    _APP.processEvents()


def test_filtro_do_equalizador():
    assert player_mod.filtro_equalizador([0] * 6) == ""
    assert player_mod.filtro_equalizador([6, 0, 0, 0, 0, -3]) == (
        "lavfi=[volume=-6dB,equalizer=f=60:t=o:w=1:g=6,equalizer=f=15000:t=o:w=1:g=-3]")
    assert "volume=0dB" in player_mod.filtro_equalizador([-3, 0, 0, 0, 0, 0])


def test_saida_ausente_cai_na_padrao():
    class Mpv:
        audio_device = None
        audio_device_list = [{"name": "auto", "description": "x"}, {"name": "wasapi/a", "description": "Fone"}]

    player = player_mod.Player.__new__(player_mod.Player)
    player._mpv = Mpv()
    player.definir_saida("wasapi/a")
    assert player._mpv.audio_device == "wasapi/a"
    player.definir_saida("wasapi/sumiu")
    assert player._mpv.audio_device == "auto"


def test_painel_som_mostra_e_aplica_o_ajuste():
    class Ctrl:
        aplicados = []

        def definir_equalizador(self, ganhos):
            self.aplicados.append(ganhos)

    painel = som_mod.PainelSom(Ctrl())
    painel._mostrar_ganhos(config_mod.obter("equalizador_ganhos"))
    assert painel._ajuste.currentText() == som_mod.DESLIGADO
    painel._escolher_ajuste(painel._ajuste.findText("Rock"))
    assert Ctrl.aplicados == [list(som_mod.AJUSTES["Rock"])]
    painel._bandas[0].setValue(9)
    assert painel._ajuste.currentText() == som_mod.PERSONALIZADO and Ctrl.aplicados[-1][0] == 9
    painel.deleteLater()


def test_filtros_de_genero_e_decada(monkeypatch):
    faixas = [{"titulo": "R1", "artista": "Roqueiro"}, {"titulo": "P1", "artista": "Popeiro"},
              {"titulo": "R2", "artista": "Roqueiro"}]
    monkeypatch.setattr(view_playlists.mixes_mod, "faixas_de", lambda _nome: list(faixas))
    monkeypatch.setattr(view_playlists.mixes_mod, "carregar",
                        lambda: {"mixes": [], "familias": {"roqueiro": "Rock", "popeiro": "Pop"}})
    monkeypatch.setattr(capas_mod, "anos_conhecidos", lambda _f: ({"roqueiro::r1": 1994, "roqueiro::r2": 2003}, []))
    tocadas = []
    view = view_playlists.ViewPlaylists(ao_tocar=None, ao_tocar_lista=lambda f, _o: tocadas.append(f))
    view.abrir("P")
    assert [view._genero.itemText(i) for i in range(view._genero.count())] == ["Gênero", "Rock", "Pop"]
    assert [view._decada.itemText(i) for i in range(view._decada.count())] == ["Década", "Anos 90", "Anos 2000"]
    view._genero.setCurrentIndex(1)
    assert view._rotulo_resultado.text().startswith("2 de 3")
    view._tocar_da_linha(0, faixas[0])
    assert [f["titulo"] for f in tocadas[0]] == ["R1", "R2"]
    view._decada.setCurrentIndex(2)
    assert view._rotulo_resultado.text().startswith("1 de 3")
    view.parar_buscas()
    view.deleteLater()
    _APP.processEvents()


def test_abas_da_busca_so_pedem_ao_abrir(monkeypatch):
    pedidos = []
    monkeypatch.setattr(busca_mod._AbaCartoes, "_baixar", lambda self, texto: pedidos.append(texto))
    view = busca_mod.ViewBusca(lambda *a, **k: None, lambda _n: None, lambda _a, _t: None)
    monkeypatch.setattr(busca_mod._BuscarWorker, "start", lambda self: None)
    view.buscar("muse")
    assert pedidos == []
    view._abrir_aba(1)
    view._abrir_aba(0)
    view._abrir_aba(1)
    aba = view._abas.widget(1)
    aba._mostrar("muse", [{"id": 1, "nome": "Muse", "foto": None}])
    assert pedidos == ["muse"] and list(aba._cartoes) == [1]
    aba._mostrar("outra", [])
    assert list(aba._cartoes) == [1]  # resposta atrasada de outra busca
    view.deleteLater()
    _APP.processEvents()


def test_busca_nova_toma_o_lugar_da_que_ainda_corre(monkeypatch):
    monkeypatch.setattr(busca_mod._BuscarWorker, "start", lambda self: None)
    monkeypatch.setattr(busca_mod._BuscarWorker, "isRunning", lambda self: True)
    view = busca_mod.ViewBusca(lambda *a, **k: None, lambda _n: None, lambda _a, _t: None)
    view.buscar("muse")
    antiga = view._worker
    view.buscar(" queen ")
    view._mostrar_resultados(antiga, [{"titulo": "Uprising", "artista": "Muse"}])
    assert view._texto_buscado == "queen" and view._resultados == []
    view._mostrar_resultados(view._worker, [{"titulo": "Bohemian Rhapsody", "artista": "Queen"}])
    assert [f["artista"] for f in view._resultados] == ["Queen"]
    view.deleteLater()
    _APP.processEvents()


def test_retrospectiva_de_um_mes():
    def entrada(titulo, quando):
        return {"titulo": titulo, "artista": "X", "origem": "busca", "tocado_em": quando, "segundos": 100}

    historico = [entrada("A", "2026-03-01T10:00:00"), entrada("B", "2026-05-01T10:00:00")]
    assert retro_mod.meses_disponiveis(2026, historico) == [3, 5]
    r = retro_mod.calcular(2026, historico, lambda t, a: None, set(), set(), mes=5)
    assert r["total_faixas"] == 1 and r["top_faixas"][0]["titulo"] == "B"
    assert [f["titulo"] for f in retro_mod.faixas_mais_tocadas(2026, 5, historico, lambda t, a: None, set(), mes=3)] == ["A"]


@pytest.fixture
def expandido():
    class Player:
        posicao_segundos = 0

    posicoes = []
    view = expandido_mod.ViewTocandoAgora(Player(), ao_buscar_posicao=posicoes.append)
    view.posicoes = posicoes
    yield view
    view.deleteLater()
    _APP.processEvents()


def test_clique_na_letra_pula_para_o_trecho(expandido):
    linhas = [{"tempo_segundos": 3.5, "texto": "um"}, {"tempo_segundos": 9.0, "texto": "dois"}]
    expandido._mostrar_letra(expandido._pedido_letra, {"sincronizada": True, "linhas": linhas, "texto_simples": None})
    expandido._pular_para_linha(expandido._lista_letras.item(1))
    assert expandido.posicoes == [9.0]


def test_letra_de_faixa_anterior_e_descartada(expandido):
    expandido._pedido_letra = 5
    expandido._mostrar_letra(4, {"sincronizada": False, "linhas": [], "texto_simples": "velha"})
    assert expandido._lista_letras.count() == 0


def test_capa_chega_sempre_na_thread_da_interface(monkeypatch):
    import threading
    import time

    monkeypatch.setattr(capas_mod, "capa_faixa", lambda titulo, artista: b"img")
    chegou = []
    dono = QFrame()
    tabela_mod.carregar_capa(dono, {"titulo": "Só daqui", "artista": "X"},
                             lambda dados: chegou.append((dados, threading.current_thread())))
    prazo = time.monotonic() + 5
    while not chegou and time.monotonic() < prazo:
        _APP.processEvents()
        time.sleep(0.01)
    assert chegou == [(b"img", threading.main_thread())]
    dono.deleteLater()


def test_capa_de_widget_destruido_e_esquecida():
    import shiboken6

    entrega, chegou, dono = tabela_mod._EntregaCapas(), [], QFrame()
    numero = entrega.registrar(dono, chegou.append)
    shiboken6.delete(dono)
    entrega.enviar(numero, b"img")
    _APP.processEvents()
    assert chegou == [] and not entrega._pedidos


def test_curtidas_recentes_no_inicio_da_mais_nova_para_a_mais_antiga():
    from siren.core import playlists as playlists_mod
    from siren.ui.full.views.inicio import LIMITE_CARTOES_FAIXA, ViewInicio

    nada = lambda *a, **k: None  # noqa: E731
    view = ViewInicio(nada, nada, nada, nada)
    view.atualizar_curtidas()
    assert view._secao_recentes.isHidden()
    for i in range(LIMITE_CARTOES_FAIXA + 3):
        playlists_mod.adicionar_faixa(playlists_mod.NOME_PLAYLIST_CURTIDAS, f"M{i}", "X")
    view.atualizar_curtidas()
    assert not view._secao_recentes.isHidden()
    assert [f["titulo"] for f in view._recentes] == [f"M{i}" for i in range(LIMITE_CARTOES_FAIXA + 2, 2, -1)]
    fileira = view._secao_recentes.conteudo()
    view.atualizar_curtidas()
    assert view._secao_recentes.conteudo() is fileira
    view.deleteLater()
