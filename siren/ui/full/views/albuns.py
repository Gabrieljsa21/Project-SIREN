# -*- coding: utf-8 -*-
"""Tela Álbuns (2026-12-08), na seção de navegação, ao lado de Artistas: os
álbuns das músicas que você ouviu, curtiu ou pôs em playlists
(`core/albuns.py`), em cartões como a Discografia. O cartão abre o álbum na
tela do artista.

Ao abrir, pergunta ao Deezer o álbum de até `BUSCAS_POR_ABERTURA` músicas
que ainda não têm, das mais tocadas para as menos; a grade se refaz quando
termina, e o resto fica para as próximas vezes."""
import unicodedata

from PySide6.QtCore import Qt, QThread, Signal
from PySide6.QtWidgets import QHBoxLayout, QLabel, QLineEdit, QScrollArea, QVBoxLayout, QWidget

from siren.core import albuns as albuns_mod
from siren.core import cache_faixas as cache_faixas_mod
from siren.core import formato
from siren.core import historico_local as historico_mod
from siren.core import playlists as playlists_mod
from siren.integrations import capas as capas_mod
from siren.ui.full import icones, styles
from siren.ui.full.views.artista import CartaoLancamento, GradeCartoes

BUSCAS_POR_ABERTURA = 40


def _normalizar(texto):
    sem_acento = unicodedata.normalize("NFKD", texto or "")
    return "".join(c for c in sem_acento if not unicodedata.combining(c)).strip().lower()


def _fontes():
    """(histórico, curtidas, faixas das outras playlists)."""
    curtidas = playlists_mod.obter_faixas(playlists_mod.NOME_PLAYLIST_CURTIDAS)
    ignorar = {playlists_mod.NOME_PLAYLIST_CURTIDAS, playlists_mod.NOME_PLAYLIST_NAO_CURTIDAS}
    outras = [f for p in playlists_mod.listar() if p["nome"] not in ignorar for f in playlists_mod.obter_faixas(p["nome"])]
    return historico_mod.carregar(), curtidas, outras


def _calcular():
    fontes = _fontes()
    info = albuns_mod.info_local(capas_mod.infos_em_cache(), cache_faixas_mod.obter)
    return albuns_mod.montar(*fontes, info), albuns_mod.sem_album(*fontes, info)[:BUSCAS_POR_ABERTURA]


class _Montar(QThread):
    """Lê histórico e playlists e agrupa, fora da interface."""

    pronto = Signal(object, object)  # álbuns, faixas sem álbum

    def run(self):
        self.pronto.emit(*_calcular())


class _BuscarAlbuns(QThread):
    """Pergunta ao Deezer o álbum das faixas que ainda não têm."""

    andamento = Signal(int, int)

    def __init__(self, faixas, parent=None):
        super().__init__(parent)
        self._faixas = faixas

    def run(self):
        for feitas, faixa in enumerate(self._faixas, start=1):
            if self.isInterruptionRequested():
                return
            capas_mod.info_faixa(faixa["titulo"], faixa["artista"])
            self.andamento.emit(feitas, len(self._faixas))


class _CarregarCapas(QThread):
    capa = Signal(str, bytes)

    def __init__(self, albuns, parent=None):
        super().__init__(parent)
        self._albuns = albuns

    def run(self):
        for chave, album in self._albuns:
            if self.isInterruptionRequested():
                return
            faixa = album["faixa_capa"]
            dados = capas_mod.capa_faixa(faixa["titulo"], faixa["artista"])
            if dados:
                self.capa.emit(chave, dados)


def _chave(album):
    return f"{album['artista'].lower()}::{album['titulo'].lower()}"


class ViewAlbuns(QWidget):
    def __init__(self, ao_abrir_album):
        """`ao_abrir_album(artista, titulo)`: abre o álbum na tela do artista."""
        super().__init__()
        self._ao_abrir_album = ao_abrir_album
        self._albuns = []
        self._cartoes = {}
        self._montar = None
        self._buscar = None
        self._capas = None
        self._buscou = False  # uma busca no Deezer por abertura da tela

        titulo = QLabel("Álbuns")
        titulo.setObjectName("tituloView")
        self._legenda = QLabel("")
        self._legenda.setObjectName("legendaView")

        self._busca = QLineEdit()
        self._busca.setObjectName("buscaGlobal")
        self._busca.setPlaceholderText("Buscar álbum ou artista")
        self._busca.setClearButtonEnabled(True)
        self._busca.setFixedWidth(260)
        self._busca.setFixedHeight(42)
        self._busca.addAction(icones.icone("busca", styles.COR_TEXTO, 16), QLineEdit.LeadingPosition)
        self._busca.textChanged.connect(self._filtrar)

        cabecalho = QHBoxLayout()
        textos = QVBoxLayout()
        textos.setSpacing(4)
        textos.addWidget(titulo)
        textos.addWidget(self._legenda)
        cabecalho.addLayout(textos, stretch=1)
        cabecalho.addWidget(self._busca, alignment=Qt.AlignBottom)

        self._grade = GradeCartoes()
        corpo = QWidget()
        layout_corpo = QVBoxLayout(corpo)
        layout_corpo.setContentsMargins(0, 0, 0, 0)
        layout_corpo.addWidget(self._grade)
        layout_corpo.addStretch()
        rolagem = QScrollArea()  # mesmo jeito da tela do artista (o QSS cuida do fundo)
        rolagem.setWidgetResizable(True)
        rolagem.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        rolagem.setWidget(corpo)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(30, 30, 30, 20)
        layout.setSpacing(14)
        layout.addLayout(cabecalho)
        layout.addWidget(rolagem, stretch=1)

    # ---------------- dados ----------------

    def atualizar(self):
        """Ao abrir a tela: agrupa de novo (votos e histórico mudam)."""
        self._buscou = False
        self._recalcular()

    def _recalcular(self):
        if self._montar is not None:
            return
        if not self._albuns:
            self._legenda.setText("Juntando suas músicas por álbum…")
        montar = _Montar(self)
        montar.pronto.connect(self._ao_montar)
        montar.finished.connect(lambda m=montar: self._fim(m, "_montar"))
        self._montar = montar
        montar.start()

    def _fim(self, worker, atributo):
        if getattr(self, atributo) is worker:
            setattr(self, atributo, None)
        worker.deleteLater()

    def _ao_montar(self, albuns, sem_album):
        self._mostrar(albuns)
        if sem_album and not self._buscou and self._buscar is None:
            self._buscou = True
            buscar = _BuscarAlbuns(sem_album, self)
            buscar.andamento.connect(self._ao_andar)
            buscar.finished.connect(self._recalcular)
            buscar.finished.connect(lambda b=buscar: self._fim(b, "_buscar"))
            self._buscar = buscar
            buscar.start()

    def _ao_andar(self, feitas, total):
        self._legenda.setText(f"{self._texto_total()}  ·  procurando álbuns {formato.numero(feitas)}/{formato.numero(total)}")

    def _texto_total(self):
        total = len(self._albuns)
        return f"{formato.numero(total)} álbu{'ns' if total != 1 else 'm'}" if total else "Nenhum álbum ainda"

    # ---------------- grade ----------------

    def _mostrar(self, albuns):
        self._albuns = albuns
        self._legenda.setText(self._texto_total())
        self._filtrar(self._busca.text())

    def _filtrar(self, texto):
        alvo = _normalizar(texto)
        visiveis = [a for a in self._albuns
                    if not alvo or alvo in _normalizar(a["titulo"]) or alvo in _normalizar(a["artista"])]
        self._cartoes = {}
        for album in visiveis:
            lancamento = {"id": _chave(album), "titulo": album["titulo"], "tipo": "album", "ano": album.get("ano")}
            legenda = album["artista"] + (f" · {album['ano']}" if album.get("ano") else "")
            self._cartoes[_chave(album)] = CartaoLancamento(
                lancamento, lambda _l, a=album: self._ao_abrir_album(a["artista"], a["titulo"]), legenda=legenda)
        self._grade.definir(list(self._cartoes.values()))
        if self._grade.recolhida:
            self._grade.alternar()  # aqui a grade mostra tudo, sem "Mostrar tudo"
        self._carregar_capas([(_chave(a), a) for a in visiveis])

    def _carregar_capas(self, albuns):
        if self._capas is not None:
            self._capas.requestInterruption()
        capas = _CarregarCapas(albuns, self)
        capas.capa.connect(lambda chave, dados: self._definir_capa(capas, chave, dados))
        capas.finished.connect(lambda c=capas: self._fim(c, "_capas"))
        self._capas = capas
        capas.start()

    def _definir_capa(self, capas, chave, dados):
        if (capas is self._capas or self._capas is None) and chave in self._cartoes:
            self._cartoes[chave].definir_capa(dados)

    def parar(self):
        """Ao fechar a janela: thread rodando quando a tela morre derruba o processo."""
        for worker in (self._montar, self._buscar, self._capas):
            if worker is not None and worker.isRunning():
                worker.requestInterruption()
                worker.wait(2000)
