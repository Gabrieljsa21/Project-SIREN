# -*- coding: utf-8 -*-
"""Nenhuma tela corta conteúdo na lateral nem pede rolagem para o lado, na menor
largura de cada janela, com listas cheias e nomes compridos. O que é corte quem
diz é o componente `largura_qt`."""
import os
import socket
from datetime import date, datetime, timedelta
from types import SimpleNamespace

import pytest
from PySide6.QtCore import Qt
from PySide6.QtGui import QFontDatabase
from PySide6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QWidget

from siren.core import historico_local as historico_mod
from siren.core import mixes as mixes_mod
from siren.core import playlists as playlists_mod
from siren.core import seguidos as seguidos_mod
from siren.playback.controlador import ControladorReproducao
from siren.ui import main_window as janela_leve
from siren.ui.full import main_window as janela_completa
from siren.ui.full.views import albuns as view_albuns
from siren.ui.full.views import artista as view_artista
from siren.ui.full.views import artistas as view_artistas
from siren.ui.full.views import busca as view_busca
from siren.ui.full.views import descoberta as view_descoberta
from siren.ui.full.views import inicio as view_inicio
from siren.ui.full.views import retrospectiva as view_retrospectiva
from tests import largura_qt
from tests.test_controlador import _APP, _PlayerFalso, _sem_threads

TITULO = "Uma música com título bem comprido (Remastered 2011) [Ao vivo em algum lugar distante] {}"
ARTISTA = "Orquestra Sinfônica com Participação de Muitos Convidados Ilustres {}"
SEM_ESPACO = "Llanfairpwllgwyngyllgogerychwyrndrobwllllantysiliogogogoch"
PLAYLIST = "Playlist com um nome bastante comprido para estudar de madrugada {}"
ANO = date.today().year


def _faixas(quantas=12):
    faixas = [{"titulo": TITULO.format(n), "artista": ARTISTA.format(n % 6), "minutos": 1234, "faixas": 56}
              for n in range(quantas - 1)]
    return faixas + [{"titulo": SEM_ESPACO, "artista": SEM_ESPACO, "minutos": 12345, "faixas": 999}]


def _album(n):
    return {"id": n, "titulo": TITULO.format(n), "artista": ARTISTA.format(n), "tipo": ("album", "single", "ep")[n % 3],
            "ano": 2020, "capa": None, "faixa_capa": _faixas()[0], "faixas": _faixas(3)}


@pytest.fixture(scope="module", autouse=True)
def fonte():
    if not largura_qt.carregar_fonte():
        pytest.skip("sem a Segoe UI a medida não vale")
    variavel = os.path.join(os.environ.get("WINDIR", "C:/Windows"), "Fonts", "SegUIVar.ttf")
    if os.path.exists(variavel):
        QFontDatabase.addApplicationFont(variavel)


@pytest.fixture
def biblioteca(monkeypatch):
    """Tudo cheio, sem rede, sem áudio e sem mexer na barra de tarefas."""
    def sem_rede(*_a, **_k):
        raise OSError("sem rede nos testes")

    monkeypatch.setattr(socket, "getaddrinfo", sem_rede)
    _sem_threads(monkeypatch)
    for modulo in (janela_leve, janela_completa):
        monkeypatch.setattr(modulo, "ControladorReproducao",
                            lambda pai: ControladorReproducao(pai, player=_PlayerFalso(), midia=False))
        monkeypatch.setattr(modulo, "BotoesMiniatura", lambda *_a: SimpleNamespace(encerrar=lambda: None))
    # As telas são preenchidas à mão, com o formato que a consulta devolveria
    for classe in (view_albuns._Montar, view_albuns._BuscarAlbuns, view_albuns._CarregarCapas, view_artista._CarregarCapas,
                   view_artistas._CarregarWorker, view_busca._BuscarWorker, view_descoberta._CarregarDescobertaWorker,
                   view_inicio._CarregarInicioWorker, view_retrospectiva._ExtrasWorker):
        monkeypatch.setattr(classe, "start", lambda self: None)
    monkeypatch.setattr(view_artista.ViewArtista, "_rodar", lambda *_a: None)
    monkeypatch.setattr(janela_completa.FullWindow, "_sincronizar_votos_echo", lambda *_a: None)
    monkeypatch.setattr(janela_completa.EchoStatusWorker, "start", lambda self: None)

    for faixa in _faixas(30):
        playlists_mod.registrar_voto(faixa["titulo"], faixa["artista"], positivo=True)
    for n in range(8):
        playlists_mod.criar(PLAYLIST.format(n))
        for faixa in _faixas():
            playlists_mod.adicionar_faixa(PLAYLIST.format(n), faixa["titulo"], faixa["artista"])
    for n in range(4):
        seguidos_mod.seguir(ARTISTA.format(n))
    seguidos_mod.seguir(SEM_ESPACO)
    inicio = datetime(ANO, 1, 1, 9)
    historico = [{"titulo": f["titulo"], "artista": f["artista"], "origem": "busca", "segundos": 5000,
                  "tocado_em": (inicio.replace(year=ANO - ano) + timedelta(hours=7 * n)).isoformat()}
                 for ano in (2, 1, 0) for n, f in enumerate(_faixas(40))]
    historico_mod._salvar(historico)
    familias = {f["artista"]: "rock" for f in _faixas(30)}
    mixes_mod._gravar(_faixas(40), familias, {}, {"semana": "2026-52", "faixas": _faixas(20)})


def _fechar(janela):
    janela.close()
    janela.deleteLater()
    largura_qt.assentar()


@pytest.fixture
def completa(biblioteca):
    janela = janela_completa.FullWindow()
    janela._mostrar_status_echo(False)
    janela._ctrl.tocar_lista(_faixas(), "playlist:P")
    yield janela
    _fechar(janela)


def _artista(janela):
    view = janela._views["artista"]
    janela._abrir_artista(SEM_ESPACO)
    view._ao_carregar(SEM_ESPACO, {"nome": SEM_ESPACO, "nota": 0.87, "curtidas": 1234, "descurtidas": 1234,
                                   "estado": "em_prova", "populares": _faixas()})
    view._ao_carregar_deezer({"foto": None, "ouvintes": 123456789, "discografia": [_album(n) for n in range(12)], "top": []})


def _album_aberto(janela):
    _artista(janela)
    view = janela._views["artista"]
    view._abrir_album(_album(0))
    view._ao_carregar_album(0, {"capa": None, "faixas": [{**f, "duracao": 4000} for f in _faixas()]})


def _busca(janela, aba=0):
    view = janela._views["search"]
    janela._mudar_view("search")
    view._mostrar_resultados(view._worker, [{**f, "duracao": 4000, "canal": f["artista"], "views": 1234567890} for f in _faixas()])
    if aba:
        view._abas.button(aba).click() if hasattr(view._abas, "button") else view._abrir_aba(aba)


def _descoberta(janela):
    janela._mudar_view("descoberta")
    view = janela._views["descoberta"]
    view._ao_carregar(view._worker, _faixas(), _faixas())


def _inicio(janela):
    view = janela._views["home"]
    janela._mudar_view("home")
    view._concluir(view._worker, True, _faixas(), _faixas())


def _artistas(janela):
    janela._mudar_view("artistas")
    janela._views["artistas"]._ao_carregar(None)


def _albuns(janela):
    janela._mudar_view("albuns")
    janela._views["albuns"]._ao_montar([_album(n) for n in range(12)], [])


TELAS = {
    "inicio": _inicio, "artista": _artista, "album": _album_aberto, "busca": _busca, "descoberta": _descoberta,
    "artistas": _artistas, "albuns": _albuns,
    "tocando": lambda j: j._mudar_view("now"),
    "fila": lambda j: j._mudar_view("queue"),
    "historico": lambda j: j._mudar_view("historico"),
    "playlists": lambda j: j._mudar_view("playlists"),
    "playlist": lambda j: j._abrir_playlist(PLAYLIST.format(0)),
    "curtidas": lambda j: j._abrir_playlist(playlists_mod.NOME_PLAYLIST_CURTIDAS),
}


@pytest.mark.parametrize("largura", (1, 1280))
@pytest.mark.parametrize("tela", TELAS)
def test_modo_completo(completa, tela, largura):
    completa.show()
    TELAS[tela](completa)
    assert largura_qt.medir(completa, largura) == {}


@pytest.mark.parametrize("mes", (None, 1))
def test_retrospectiva(completa, mes):
    completa.show()
    completa._abrir_retrospectiva(ANO)
    view = completa._views["retrospectiva"]
    if mes:
        view._escolher_mes(mes)
    else:
        capas = {(f["titulo"], f["artista"]): None for f in _faixas(40)}
        artistas = [a["nome"] for a in view._dados["top_artistas"]]
        view._aplicar_extras(view._worker, ANO, {"fotos": {}, "capas": {}, "generos": [
            {"nome": "Post-hardcore progressivo experimental", "fatia": 0.5}, {"nome": SEM_ESPACO, "fatia": 0.3}]})
        view._aplicar_metadados(view._worker, ANO, {
            "albuns": [{"album": TITULO.format(n), "artista": ARTISTA.format(n), "minutos": 12345, "faixa": _faixas()[0]} for n in range(5)],
            "capas": capas, "era": {"decada": 2010, "fatia": 0.6, "ano_mediano": 2012,
                                    "por_decada": [(d, 1000) for d in range(1960, 2030, 10)]}})
        view._aplicar_publicos(view._worker, ANO, {
            "ouvintes": {nome: 123456789 for nome in artistas}, "paradas": {"total": 40, "br": _faixas(), "global": _faixas()},
            "gemeo": {"playlist": PLAYLIST.format(1), "link": "", "em_comum": artistas, "sugestao": _faixas()[0]}})
        view._aplicar_textos(view._worker, ANO, {"livro": TITULO.format(1), "lugar": TITULO.format(2)})
    ruins = {}
    for indice, tela in enumerate(view._telas):
        view._indice = indice
        view._mostrar(animar=False)
        for cortes in largura_qt.medir(completa).values():
            ruins[tela.chave] = cortes
    assert len(view._telas) > (4 if mes else 14) and ruins == {}


@pytest.mark.parametrize("nome", ("_painel_som", "_painel_aparencia"))
def test_paineis(completa, nome):
    painel = getattr(completa if nome == "_painel_aparencia" else completa._barra_player, nome)
    if hasattr(painel, "carregar"):
        painel.carregar()
    assert largura_qt.medir(painel) == {}
    painel.hide()


@pytest.mark.parametrize("fila", (False, True))
def test_modo_leve(biblioteca, fila):
    janela = janela_leve.MainWindow()
    janela.setAttribute(Qt.WA_DontShowOnScreen)
    janela.show()
    janela._ctrl.tocar_lista(_faixas(), "playlist:P")
    janela._alternar_fila(fila)
    ruins = largura_qt.medir(janela)
    _fechar(janela)
    assert ruins == {}


def test_o_medidor_acusa_corte():
    """Sem isto, um medidor quebrado aprovaria tudo."""
    tela = QWidget()
    lay = QHBoxLayout(tela)
    for w in (QLabel("um texto comprido demais para a janela"), QPushButton("Botão comprido demais")):
        w.setMinimumWidth(1)
        lay.addWidget(w)
    tela.setMinimumWidth(120)
    achados = " ".join(largura_qt.medir(tela)[""])
    tela.deleteLater()
    _APP.processEvents()
    assert "texto cortado" in achados and "botão cortado" in achados
