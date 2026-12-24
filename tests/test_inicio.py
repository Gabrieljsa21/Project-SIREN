# -*- coding: utf-8 -*-
"""Início: aviso do ECHO, título dos cartões e atalhos."""
import pytest
from PySide6.QtGui import QResizeEvent

from siren.ui.full.views import inicio as mod
from tests.test_controlador import _APP


@pytest.fixture
def view(monkeypatch):
    v = mod.ViewInicio(*[lambda *a, **k: None] * 4)
    v.consultas = []
    monkeypatch.setattr(v, "_consultar_echo", lambda: v.consultas.append(1))
    yield v
    v.deleteLater()
    _APP.processEvents()


def test_echo_no_ar_sem_sugestao_nao_diz_offline(view):
    view._concluir(None, True, [], [])
    assert view._secao_feito.isHidden()
    assert view._carregado and not view.sem_echo()
    view.echo_respondeu()
    assert view.consultas == []


def test_echo_que_volta_refaz_a_consulta(view):
    view._concluir(None, False, [], [])
    assert not view._secao_feito.isHidden()
    assert view.sem_echo() and not view._carregado
    view.echo_respondeu()
    assert view.consultas == [1]


@pytest.mark.parametrize("respondeu", [True, False])
def test_worker_separa_lista_vazia_de_echo_fora(monkeypatch, respondeu):
    monkeypatch.setattr(mod.echo_client, "obter_em_alta", lambda: [])
    monkeypatch.setattr(mod.echo_client, "obter_redescobertas", lambda: [])
    monkeypatch.setattr(mod.echo_client, "esta_disponivel", lambda: respondeu)
    recebido = []
    worker = mod._CarregarInicioWorker()
    worker.concluido.connect(lambda *dados: recebido.append(dados))
    worker.run()
    assert recebido == [(respondeu, [], [])]


def test_titulo_do_cartao_quebra_em_duas_linhas():
    titulo = mod._TituloCartao("Descobertas da semana", "tituloCartao")
    medida = titulo.fontMetrics()
    texto = titulo._em_duas_linhas(medida.horizontalAdvance("Descobertas da") + 2)
    assert texto == "Descobertas da\nsemana"
    assert titulo._em_duas_linhas(medida.horizontalAdvance("Descobertas da semana") + 2) == "Descobertas da semana"
    assert titulo._em_duas_linhas(medida.horizontalAdvance("Desco")).endswith("…")


def _atalhos(view):
    grade = view._grade_atalhos
    return [grade.itemAt(i).widget() for i in range(grade.count())]


def _textos(atalho):
    return [r._completo for r in atalho.findChildren(mod._RotuloElidido)]


def test_atalhos_sem_nao_curtidas_e_com_a_retrospectiva(view, monkeypatch):
    pl = mod.playlists_mod
    faixa = {"titulo": "Numb", "artista": "Linkin Park"}
    listas = {pl.NOME_PLAYLIST_CURTIDAS: [faixa], pl.NOME_PLAYLIST_NAO_CURTIDAS: [faixa] * 3, "AMVs": []}
    monkeypatch.setattr(pl, "listar", lambda: [{"nome": n, "quantidade": len(f)} for n, f in listas.items()])
    monkeypatch.setattr(pl, "obter_faixas", lambda nome: listas[nome])
    monkeypatch.setattr(mod.tabela_mod, "carregar_capa", lambda *a: None)
    monkeypatch.setattr(mod.retro_mod, "ano_em_destaque", lambda: 2026)
    monkeypatch.setattr(mod.retro_mod, "anos_disponiveis", lambda: [2026])
    abertos = []
    view._ao_abrir_retrospectiva = abertos.append
    view._preencher_atalhos()
    atalhos = _atalhos(view)
    assert [_textos(a)[0] for a in atalhos] == [pl.NOME_PLAYLIST_CURTIDAS, "AMVs", "Retrospectiva 2026"]
    atalhos[-1]._ao_clicar()
    assert abertos == [2026]

    monkeypatch.setattr(mod.retro_mod, "ano_em_destaque", lambda: None)
    view._preencher_atalhos()
    assert [_textos(a)[0] for a in _atalhos(view)] == [pl.NOME_PLAYLIST_CURTIDAS, "AMVs"]


def _png(cor):
    from PySide6.QtCore import QBuffer
    from PySide6.QtGui import QColor, QPixmap
    imagem = QPixmap(8, 8)
    imagem.fill(QColor(cor))
    buffer = QBuffer()
    buffer.open(QBuffer.WriteOnly)
    imagem.save(buffer, "PNG")
    return bytes(buffer.data())


def test_mosaico_segue_a_playlist_e_nao_repete_capa(monkeypatch):
    pedidos = []
    monkeypatch.setattr(mod.tabela_mod, "carregar_capa", lambda _dono, faixa, chegou: pedidos.append((faixa, chegou)))
    atalho = mod.LinhaAtalho("Rock", "20 músicas", lambda: None, faixas=list(range(20)))
    assert [faixa for faixa, _ in pedidos] == list(range(19, 7, -1))  # da mais nova para a mais antiga
    cores = ["red", "red", "lime", "blue", "white"]
    for posicao in (4, 3, 2, 1, 0):  # chegam fora de ordem
        pedidos[posicao][1](_png(cores[posicao]))
        assert len(atalho.capas()) == (4 if posicao == 0 or len(atalho._capas) >= 4 else 1)
    pedidos[5][1](None)
    assert [c.toImage().pixelColor(9, 9).name() for c in atalho.capas()] == ["#ff0000", "#00ff00", "#0000ff", "#ffffff"]
    atalho.resize(300, 72)
    assert not atalho.grab().isNull()


def test_atalhos_perdem_colunas_na_janela_estreita(view, monkeypatch):
    monkeypatch.setattr(mod.playlists_mod, "listar", lambda: [{"nome": n, "quantidade": 0} for n in ("A", "B")])
    monkeypatch.setattr(mod.playlists_mod, "obter_faixas", lambda nome: [])
    monkeypatch.setattr(mod.retro_mod, "ano_em_destaque", lambda: None)
    view._preencher_atalhos()
    for largura, colunas in ((1050, 3), (780, 2), (1050, 3)):
        view.resize(largura, 600)
        _APP.sendEvent(view, QResizeEvent(view.size(), view.size()))
        grade = view._grade_atalhos
        assert grade.count() == 3
        assert {grade.getItemPosition(i)[1] for i in range(3)} == set(range(colunas))


def test_nome_em_duas_linhas_cabe_ja_na_primeira_montagem():
    """O cartão montado com a tela aberta reservava uma linha só, e o nome em
    duas ficava cortado até a próxima mudança de tamanho."""
    cartao = mod.CartaoPlaylist("Mix Charlie Brown Jr.", "Mix Charlie Brown Jr.", 15, lambda n: None, lambda n: None)
    cartao.setFixedWidth(230)
    cartao.show()
    titulo = cartao.findChild(mod._TituloCartao)
    assert "\n" in titulo.text()
    assert titulo.height() >= 2 * titulo.fontMetrics().lineSpacing()
    cartao.deleteLater()
    _APP.processEvents()
