# -*- coding: utf-8 -*-
"""Modo da fila (botão do dado) e "play sempre toca algo", sem thread nem ECHO: os testes
entregam as sugestões à mão."""
from types import SimpleNamespace

import pytest

from siren.core import config as config_mod
from siren.core import historico_local as historico_mod
from siren.core import playlists as playlists_mod
from siren.core import sessao as sessao_mod
from siren.playback import controlador as mod
from tests.test_controlador import _APP, _PlayerFalso, _sem_threads

FAIXAS = [{"titulo": t, "artista": "X"} for t in ("A", "B", "C")]


@pytest.fixture
def ctrl(monkeypatch):
    _sem_threads(monkeypatch)
    pedidos = []
    monkeypatch.setattr(mod.ControladorReproducao, "_iniciar_worker_caos",
                        lambda self, semente, quantidade: pedidos.append(quantidade))
    config_mod.definir("modo_fila", "novas")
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


def _curtir(*titulos):
    for titulo in titulos:
        playlists_mod.registrar_voto(titulo, "Z", positivo=True)


def _origens(ctrl):
    return [f["origem"] for f in ctrl.fila.listar()]


def _escolher(ctrl, modo):
    while ctrl.modo_fila != modo:
        ctrl.alternar_modo_fila()


def test_reabrir_mantem_o_modo_mesmo_parando_numa_musica_do_caos(ctrl, monkeypatch):
    monkeypatch.setattr(mod._ResolverRetomadaWorker, "start", lambda self: None)
    ctrl.iniciar_caos()
    _chega(ctrl, "N1")
    _escolher(ctrl, "curtidas")
    ctrl.salvar_sessao()
    assert sessao_mod.carregar()["origem"] == "caos"
    outro = mod.ControladorReproducao(player=_PlayerFalso(), midia=False)
    try:
        outro.retomar_sessao()
        assert outro.faixa_atual["titulo"] == "N1" and outro.modo_fila == "curtidas"
    finally:
        outro.encerrar()
        outro.deleteLater()
        _APP.processEvents()


def test_encerrar_espera_o_pedido_ao_echo(ctrl):
    esperas = []
    ctrl._worker_caos = SimpleNamespace(requestInterruption=lambda: esperas.append("parar"), isRunning=lambda: True,
                                        wait=lambda ms: esperas.append("esperar"))
    ctrl.encerrar()
    assert esperas == ["parar", "esperar"]


def test_cor_do_modo_nao_muda_com_o_tema():
    from siren.ui.full import faixas, tema
    visual = tema.visual({"tema": "ano_novo", "tema_sazonal": False}, "ano_novo")
    assert tema.recolorir("#3b82f6", visual) != "#3b82f6"  # este tema repinta mesmo
    assert not any(type(cor) is not str for _, cores, _ in faixas.MODO_FILA.values() for cor in cores)


def test_cada_modo_tem_cor_e_icone_proprios():
    from siren.ui.full.faixas import MODO_FILA
    assert list(MODO_FILA) == mod.MODOS_FILA
    assert len({cor for _, cor, _ in MODO_FILA.values()}) == len({nome for nome, _, _ in MODO_FILA.values()}) == 3


def test_modo_invalido_na_configuracao_vira_o_padrao():
    config_mod.definir("modo_fila", "outro")
    c = mod.ControladorReproducao(player=_PlayerFalso(), midia=False)
    try:
        assert c.modo_fila == "misto"
    finally:
        c.encerrar()
        c.deleteLater()
        _APP.processEvents()


def test_fim_da_fila_nao_muda_o_modo_e_so_curtidas_nao_pede_ao_echo(ctrl):
    _curtir(*(f"L{i}" for i in range(20)))
    ctrl.tocar_lista(FAIXAS[:1], "playlist:P")
    _escolher(ctrl, "curtidas")
    ctrl.pedidos.clear()
    for _ in range(12):
        ctrl.proxima()
        assert ctrl.faixa_atual["origem"] == "curtidas" and ctrl.voto_atual == "positivo"
    assert ctrl.modo_fila == "curtidas" and ctrl.pedidos == []
    titulos = [f["titulo"] for f in ctrl._historico_sessao]
    assert len(set(titulos)) == len(titulos)


def test_misto_alterna_curtidas_e_novas(ctrl):
    _curtir(*(f"L{i}" for i in range(20)))
    _escolher(ctrl, "misto")
    ctrl.alternar_play_pause()
    assert ctrl.faixa_atual["origem"] == "curtidas" and ctrl.pedidos == [5]
    for i in range(5):
        _chega(ctrl, f"N{i}")
    assert _origens(ctrl) == ["caos", "curtidas"] * 5


def test_misto_sem_echo_segue_com_as_curtidas(ctrl):
    _curtir(*(f"L{i}" for i in range(20)))
    _escolher(ctrl, "misto")
    ctrl.alternar_play_pause()
    ctrl._ao_caos_sem_resultado(ctrl._geracao_caos)
    assert _origens(ctrl) == ["curtidas"] * 10


def test_poucas_curtidas_recomecam_sem_repetir_a_atual(ctrl):
    _curtir("L1", "L2")
    _escolher(ctrl, "curtidas")
    ctrl.alternar_play_pause()
    tocadas = [ctrl.faixa_atual["titulo"]]
    for _ in range(3):
        ctrl.proxima()
        tocadas.append(ctrl.faixa_atual["titulo"])
    assert all(a != b for a, b in zip(tocadas, tocadas[1:]))


def test_sem_curtidas_o_modo_pede_ao_echo(ctrl):
    _escolher(ctrl, "curtidas")
    ctrl.alternar_play_pause()
    assert len(ctrl.pedidos) == 1
    _chega(ctrl, "N1")
    assert ctrl.faixa_atual["titulo"] == "N1" and ctrl.modo_fila == "curtidas"


def test_clique_troca_so_as_automaticas_da_fila(ctrl):
    _curtir(*(f"L{i}" for i in range(20)))
    ctrl.iniciar_caos()
    for titulo in ("N1", "N2", "N3"):
        _chega(ctrl, titulo)
    antigo = ctrl._geracao_caos
    ctrl.alternar_modo_fila()
    assert ctrl.faixa_atual["titulo"] == "N1" and _origens(ctrl) == ["curtidas"] * 10
    ctrl._ao_receber_faixa_caos(antigo, {"titulo": "Atrasada", "artista": "Y"})
    assert "Atrasada" not in _titulos(ctrl)
    ctrl.fila.adicionar("Escolhida", "X")
    ctrl.alternar_modo_fila()
    assert _titulos(ctrl) == ["Escolhida"]


def test_playlist_toca_ate_o_fim_em_qualquer_modo(ctrl):
    ctrl.tocar_lista(FAIXAS, "playlist:P")
    for _ in mod.MODOS_FILA:
        ctrl.alternar_modo_fila()
        assert _titulos(ctrl) == ["B", "C"]
    assert ctrl.pedidos == [] and ctrl.modo_fila == "novas"
    ctrl.proxima()
    ctrl.proxima()
    assert ctrl.faixa_atual["titulo"] == "C" and ctrl.pedidos == []
    ctrl.proxima()
    assert len(ctrl.pedidos) == 1


def test_curtida_sorteada_que_perde_o_voto_nao_toca(ctrl):
    _curtir("L1", "L2", "L3")
    _escolher(ctrl, "curtidas")
    ctrl.alternar_play_pause()
    primeira = ctrl.fila.listar()[0]
    playlists_mod.registrar_voto(primeira["titulo"], "Z", positivo=False)
    ctrl.proxima()
    assert ctrl.faixa_atual["titulo"] != primeira["titulo"]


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
    assert ctrl.faixa_atual["titulo"] == "Curtida" and ctrl.tocando and ctrl.modo_fila == "novas"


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
    _escolher(ctrl, "misto")
    ctrl.tocar_lista(HISTORICO, "historico")
    tocadas = [ctrl.faixa_atual["titulo"]]
    ctrl.nao_curtir()
    tocadas.append(ctrl.faixa_atual["titulo"])
    for _ in range(2):
        ctrl.proxima()
        tocadas.append(ctrl.faixa_atual["titulo"])
    assert tocadas == ["A", "Curtida", "B", "C"]


def test_historico_no_modo_novas_toca_so_as_sem_voto_e_depois_segue_no_echo(historico):
    ctrl = historico
    ctrl.tocar_lista(HISTORICO, "historico")
    assert ctrl.pedidos == []
    ctrl.proxima()
    assert ctrl.faixa_atual["titulo"] == "B"
    ctrl.proxima()
    assert ctrl.faixa_atual["titulo"] == "C"
    assert len(ctrl.pedidos) == 1  # o Histórico acabou: já prepara a continuação


def test_botao_do_dado_no_historico_nao_troca_a_fila(historico):
    ctrl = historico
    ctrl.tocar_lista(HISTORICO, "historico")
    ctrl.alternar_modo_fila()
    assert ctrl.pedidos == [] and _titulos(ctrl) == ["Curtida", "B", "Ruim", "C"]
    ctrl.proxima()
    assert ctrl.modo_fila == "curtidas" and ctrl.faixa_atual["titulo"] == "Curtida"


def test_voto_dado_depois_vale_na_fila_do_historico(historico):
    ctrl = historico
    _escolher(ctrl, "misto")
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
