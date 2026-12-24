# -*- coding: utf-8 -*-
"""Botões da prévia da barra de tarefas: estado, comandos e mensagens do
Windows, com o Explorer trocado por uma lista falsa."""
import ctypes
import os
import sys
from ctypes import wintypes

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtWidgets import QWidget

from siren.playback import controlador as controlador_mod
from siren.ui import botoes_miniatura as mod
from tests.test_controlador import _APP, _PlayerFalso, _sem_threads

FAIXAS = [{"titulo": t, "artista": "X"} for t in "ABC"]


class _ListaFalsa:
    criadas = []

    def __init__(self):
        self.chamadas = []
        _ListaFalsa.criadas.append(self)

    def adicionar(self, hwnd, botoes):
        self.chamadas.append(("adicionar", botoes))

    def atualizar(self, hwnd, botoes):
        self.chamadas.append(("atualizar", botoes))

    def liberar(self):
        pass


def _estado(faixa=True, tocando=False, voto=None):
    return mod.estado_dos_botoes({"titulo": "A"} if faixa else None, tocando, voto)


def test_ordem_e_dicas():
    assert [dica for _, _, dica, _ in _estado()] == ["Curtir", "Anterior", "Tocar", "Próxima"]


def test_tocando_vira_pausar_e_curtida_fica_preenchida():
    botoes = {b[0]: b for b in _estado(tocando=True, voto="positivo")}
    assert botoes[mod.TOCAR][1:3] == ("pause", "Pausar")
    assert botoes[mod.CURTIR][1] == "coracao_cheio"
    assert {b[0]: b for b in _estado(voto="negativo")}[mod.CURTIR][1] == "coracao"


def test_sem_musica_so_tocar_funciona():
    botoes = _estado(faixa=False, tocando=True, voto="positivo")
    assert [b[0] for b in botoes if b[3]] == [mod.TOCAR]


@pytest.fixture
def miniatura(monkeypatch):
    if sys.platform != "win32":
        pytest.skip("só no Windows")
    _sem_threads(monkeypatch)
    _ListaFalsa.criadas = []
    monkeypatch.setattr(mod, "_ListaTarefas", _ListaFalsa)
    monkeypatch.setattr(mod, "_barra_clara", lambda: False)
    ctrl = controlador_mod.ControladorReproducao(player=_PlayerFalso(), midia=False)
    janela = QWidget()
    botoes = mod.BotoesMiniatura(janela, ctrl)
    yield botoes, ctrl, janela
    botoes.encerrar()
    ctrl.encerrar()
    ctrl.deleteLater()
    janela.deleteLater()
    _APP.processEvents()


def _mandar(botoes, janela, mensagem, wparam=0):
    msg = wintypes.MSG(hWnd=int(janela.winId()), message=mensagem, wParam=wparam)
    return botoes.nativeEventFilter(b"windows_generic_MSG", ctypes.addressof(msg))


def _criar_botao_na_barra(botoes, janela):
    for _ in range(2):  # o Qt entrega a mensagem postada duas vezes
        _mandar(botoes, janela, botoes._msg_botao_criado)
    _APP.processEvents()


def _clicar(botoes, janela, identificador):
    resposta = _mandar(botoes, janela, mod._WM_COMMAND, (mod._THBN_CLICKED << 16) | identificador)
    _APP.processEvents()
    return resposta


def _dicas(botoes):
    return [b.szTip for b in _ListaFalsa.criadas[-1].chamadas[-1][1]]


def test_cliques_chamam_as_acoes_do_player(miniatura):
    botoes, ctrl, janela = miniatura
    ctrl.tocar_lista(FAIXAS, "playlist:P")
    assert _clicar(botoes, janela, mod.PROXIMA) == (True, 0)
    assert ctrl.faixa_atual["titulo"] == "B"
    _clicar(botoes, janela, mod.ANTERIOR)
    assert ctrl.faixa_atual["titulo"] == "A"
    _clicar(botoes, janela, mod.TOCAR)
    assert ctrl.tocando is False
    _clicar(botoes, janela, mod.CURTIR)
    assert ctrl.voto_atual == "positivo"
    _clicar(botoes, janela, mod.CURTIR)
    assert ctrl.voto_atual is None


def test_tocar_sem_musica_inicia_o_caos(miniatura, monkeypatch):
    botoes, ctrl, janela = miniatura
    pedidos = []
    monkeypatch.setattr(ctrl, "iniciar_caos", lambda semente=None: pedidos.append(semente))
    _clicar(botoes, janela, mod.PROXIMA)
    assert pedidos == []
    _clicar(botoes, janela, mod.TOCAR)
    assert pedidos == [None]


def test_estado_acompanha_o_player_e_so_envia_quando_muda(miniatura):
    botoes, ctrl, janela = miniatura
    _criar_botao_na_barra(botoes, janela)
    chamadas = _ListaFalsa.criadas[0].chamadas
    assert [nome for nome, _ in chamadas] == ["adicionar"]
    assert [b.dwFlags == mod._THBF_ENABLED for b in chamadas[0][1]] == [False, False, True, False]
    ctrl.tocar_lista(FAIXAS, "playlist:P")
    assert _dicas(botoes)[2] == "Pausar"
    assert all(b.dwFlags == mod._THBF_ENABLED and b.hIcon for b in chamadas[-1][1])
    ctrl.alternar_play_pause()
    assert _dicas(botoes)[2] == "Tocar"
    enviadas = len(chamadas)
    botoes.atualizar()
    assert len(chamadas) == enviadas


def test_voto_dado_no_player_muda_o_coracao_e_a_faixa_seguinte_volta(miniatura):
    botoes, ctrl, _janela = miniatura
    ctrl.tocar_lista(FAIXAS, "playlist:P")
    ctrl.curtir()
    assert botoes._estado()[1][0][1] == "coracao_cheio"
    ctrl.proxima()
    assert botoes._estado()[1][0][1] == "coracao"


def test_botao_recriado_pelo_explorer_recebe_os_botoes_de_novo(miniatura):
    botoes, ctrl, janela = miniatura
    ctrl.tocar_lista(FAIXAS, "playlist:P")
    for _ in range(2):  # abertura, depois Explorer reiniciado ou janela reaberta
        _criar_botao_na_barra(botoes, janela)
    assert [lista.chamadas[0][0] for lista in _ListaFalsa.criadas] == ["adicionar", "adicionar"]
    assert _dicas(botoes)[2] == "Pausar"


def test_barra_clara_troca_a_cor_dos_icones(miniatura, monkeypatch):
    botoes, _ctrl, _janela = miniatura
    assert botoes._estado()[0] == mod.COR_BARRA_ESCURA
    monkeypatch.setattr(mod, "_barra_clara", lambda: True)
    assert botoes._estado()[0] == mod.COR_BARRA_CLARA
