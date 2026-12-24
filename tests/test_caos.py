# -*- coding: utf-8 -*-
"""Botão Caos e "play sempre toca algo", sem thread nem ECHO: os testes
entregam as sugestões à mão."""
import pytest

from siren.core import historico_local as historico_mod
from siren.core import playlists as playlists_mod
from siren.playback import controlador as mod
from tests.test_controlador import _APP, _PlayerFalso, _sem_threads

FAIXAS = [{"titulo": t, "artista": "X"} for t in ("A", "B", "C")]


@pytest.fixture
def ctrl(monkeypatch):
    _sem_threads(monkeypatch)
    pedidos = []
    monkeypatch.setattr(mod.ControladorReproducao, "_iniciar_worker_caos",
                        lambda self, semente, quantidade: pedidos.append(quantidade))
    c = mod.ControladorReproducao(player=_PlayerFalso(), midia=False)
    c.pedidos = pedidos
    c.mensagens = []
    c.mensagem.connect(c.mensagens.append)
    yield c
    c.encerrar()
    c.deleteLater()
    _APP.processEvents()


def _chega(ctrl, titulo):
    ctrl._ao_receber_faixa_caos(ctrl._geracao_caos, {"titulo": titulo, "artista": "Y"})


def _titulos(ctrl):
    return [f["titulo"] for f in ctrl.fila.listar()]


def test_ligar_troca_a_fila_so_quando_chega_e_desligar_devolve(ctrl):
    ctrl.tocar_lista(FAIXAS, "playlist:P")
    ctrl.alternar_caos()
    assert ctrl.caos_ativo and _titulos(ctrl) == ["B", "C"]
    _chega(ctrl, "N1")
    _chega(ctrl, "N2")
    assert ctrl.faixa_atual["titulo"] == "A" and _titulos(ctrl) == ["N1", "N2"]
    ctrl.alternar_caos()
    assert not ctrl.caos_ativo and _titulos(ctrl) == ["B", "C"]


def test_ligar_sem_echo_mantem_a_fila_e_desliga(ctrl):
    ctrl.tocar_lista(FAIXAS, "playlist:P")
    ctrl.alternar_caos()
    ctrl._ao_caos_sem_resultado(ctrl._geracao_caos)
    assert not ctrl.caos_ativo and _titulos(ctrl) == ["B", "C"]
    assert "indisponível" in ctrl.mensagens[-1]


def test_tocar_uma_playlist_desliga_o_caos(ctrl):
    ctrl.iniciar_caos()
    assert ctrl.caos_ativo
    ctrl.tocar_lista(FAIXAS, "playlist:P")
    assert not ctrl.caos_ativo


def test_play_sem_nada_pede_o_caos_uma_vez(ctrl):
    ctrl.alternar_play_pause()
    ctrl.alternar_play_pause()
    assert len(ctrl.pedidos) == 1 and ctrl.mensagens
    _chega(ctrl, "N1")
    assert ctrl.faixa_atual["titulo"] == "N1" and ctrl.tocando


def test_play_sem_echo_toca_as_curtidas(ctrl):
    playlists_mod.registrar_voto("Curtida", "Z", positivo=True)
    ctrl.alternar_play_pause()
    ctrl._ao_caos_sem_resultado(ctrl._geracao_caos)
    assert ctrl.faixa_atual["titulo"] == "Curtida" and ctrl.tocando and not ctrl.caos_ativo


def test_play_sem_echo_nem_curtidas_toca_o_historico(ctrl):
    historico_mod.registrar("Ouvida", "Z")
    ctrl.alternar_play_pause()
    ctrl._ao_caos_sem_resultado(ctrl._geracao_caos)
    assert ctrl.faixa_atual["titulo"] == "Ouvida"


def test_play_com_fila_toca_a_primeira_dela(ctrl):
    ctrl.fila.adicionar("Na fila", "X")
    ctrl.alternar_play_pause()
    assert ctrl.faixa_atual["titulo"] == "Na fila" and ctrl.pedidos == []


def test_worker_nunca_entrega_faixa_votada(monkeypatch):
    sugestoes = iter([{"titulo": "Votada (feat. W)", "artista": "Y"}, {"titulo": "Nova", "artista": "Y"}])
    monkeypatch.setattr(mod.echo_client, "sugerir_semente", lambda *a, **k: next(sugestoes, None))
    monkeypatch.setattr(mod.echo_client, "sugerir_proxima", lambda *a, **k: next(sugestoes, None))
    worker = mod._CaosWorker(1, None, [], 1, [], frozenset({mod.chave_repeticao("Votada", "Y")}))
    recebidas = []
    worker.faixa_pronta.connect(lambda _g, f: recebidas.append(f["titulo"]))
    worker.run()
    assert recebidas == ["Nova"]


def test_tocar_da_fila_tira_a_faixa_dela(ctrl):
    ctrl.tocar_lista(FAIXAS, "playlist:P")
    ctrl.tocar_da_fila(1)
    assert ctrl.faixa_atual["titulo"] == "C" and _titulos(ctrl) == ["B"]


def test_faixa_pausada_que_falha_nao_faz_outra_tocar(ctrl):
    ctrl.tocar_lista(FAIXAS, "playlist:P")
    ctrl.alternar_play_pause()
    assert not ctrl.tocando
    ctrl._recuperou_faixa = True
    ctrl._ao_erro_do_player()
    assert ctrl.faixa_atual["titulo"] == "A" and not ctrl.tocando and _titulos(ctrl) == ["B", "C"]


HISTORICO = [{"titulo": t, "artista": "X"} for t in ("A", "Curtida", "B", "Ruim", "C")]


@pytest.fixture
def historico(ctrl):
    playlists_mod.registrar_voto("Curtida", "X", positivo=True)
    playlists_mod.registrar_voto("Ruim", "X", positivo=False)
    return ctrl


def test_historico_segue_a_lista_sem_as_nao_curtidas(historico):
    ctrl = historico
    ctrl.tocar_lista(HISTORICO, "historico")
    tocadas = [ctrl.faixa_atual["titulo"]]
    ctrl.nao_curtir()
    tocadas.append(ctrl.faixa_atual["titulo"])
    for _ in range(2):
        ctrl.proxima()
        tocadas.append(ctrl.faixa_atual["titulo"])
    assert tocadas == ["A", "Curtida", "B", "C"]


def test_historico_com_caos_toca_so_as_sem_voto_e_depois_segue_no_echo(historico):
    ctrl = historico
    ctrl.iniciar_caos()
    pedidos = len(ctrl.pedidos)
    ctrl.tocar_lista(HISTORICO, "historico")
    assert ctrl.caos_ativo and len(ctrl.pedidos) == pedidos
    ctrl.proxima()
    assert ctrl.faixa_atual["titulo"] == "B"
    ctrl.proxima()
    assert ctrl.faixa_atual["titulo"] == "C" and ctrl.caos_ativo
    assert len(ctrl.pedidos) == pedidos + 1  # o Histórico acabou: o Caos já prepara a continuação


def test_botao_caos_no_historico_nao_troca_a_fila(historico):
    ctrl = historico
    ctrl.tocar_lista(HISTORICO, "historico")
    ctrl.alternar_caos()
    assert ctrl.caos_ativo and ctrl.pedidos == [] and _titulos(ctrl) == ["Curtida", "B", "Ruim", "C"]
    ctrl.alternar_caos()
    ctrl.proxima()
    assert not ctrl.caos_ativo and ctrl.faixa_atual["titulo"] == "Curtida"


def test_voto_dado_depois_vale_na_fila_do_historico(historico):
    ctrl = historico
    ctrl.tocar_lista(HISTORICO, "historico")
    ctrl.votar_e_pular(HISTORICO[1], False)
    assert ctrl.faixa_atual["titulo"] == "A"  # não curtir outra linha não troca a música
    ctrl.votar_e_pular(HISTORICO[0], False)
    assert ctrl.faixa_atual["titulo"] == "B"


def test_caos_pula_o_que_ganhou_voto_depois_de_entrar_na_fila(ctrl):
    ctrl.iniciar_caos()
    for titulo in ("N1", "Ruim", "Boa", "Curtida na fila", "N2"):
        _chega(ctrl, titulo)
    playlists_mod.registrar_voto("Ruim", "Y", positivo=False)
    playlists_mod.registrar_voto("Boa", "Y", positivo=True)
    playlists_mod.registrar_voto("Curtida na fila", "Y", positivo=True)
    ctrl.fila.definir_voto(2, "positivo")
    tocadas = []
    for _ in range(2):
        ctrl.proxima()
        tocadas.append(ctrl.faixa_atual["titulo"])
    assert tocadas == ["Curtida na fila", "N2"]
