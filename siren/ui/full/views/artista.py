# -*- coding: utf-8 -*-
"""Tela do artista, no molde da página de artista do Spotify (2026-09-26:
"o nome do artista tem que ser clicável, pra ir pra tela dele, igual no
Spotify"; 2026-12-06: "podia ter como listar tudo dele", "se inspire no
spotify").

- Cabeçalho: faixa larga com a foto da banda (TheAudioDB), o nome
  por cima, ouvintes mensais e a nota no ECHO (regra das 5 chances, ver
  `Project-ECHO/echo/core/artistas.py`). Ao rolar, uma barra fixa no topo
  guarda o play e o nome.
- Tocar, Aleatório e Seguir: o aleatório embaralha as populares com as 50
  mais tocadas no Deezer; Seguir põe o artista em Sua Biblioteca e avisa o
  ECHO (`core/seguidos.py`).
- "Populares": as mais ouvidas no Last.fm, via ECHO (`/artista`); sem ECHO,
  as mais tocadas no Deezer. Mostra 5 e "Mostrar mais" abre as 10.
- "Discografia": cartões dos lançamentos (Deezer), em Álbuns ou Singles e
  EPs, uma fileira e "Mostrar tudo" para o resto. O cartão abre o álbum
  com as faixas na ordem do disco.
- "Suas curtidas": faixas desse artista em Músicas Curtidas (local).

Cada linha tem curtir, não curtir e adicionar à fila; duplo clique toca."""
import random

from PySide6.QtCore import QRectF, QSize, Qt, QThread, Signal
from PySide6.QtGui import QColor, QLinearGradient, QPainter, QPixmap
from PySide6.QtWidgets import (
    QButtonGroup, QFrame, QGridLayout, QHBoxLayout, QLabel, QPushButton, QScrollArea, QStackedWidget,
    QVBoxLayout, QWidget,
)

import threading

from siren.core import albuns as albuns_mod
from siren.core import formato
from siren.core import playlists as playlists_mod
from siren.core import seguidos as seguidos_mod
from siren.integrations import capas as capas_mod
from siren.integrations import echo_client
from siren.integrations import spotify_publico
from siren.ui.full import arte, icones, styles, tema
from siren.ui.full import faixas as faixas_ui
from siren.ui.full import tabela_faixas as tabela_mod
from siren.ui.kit_qt import RotuloElidido, RotuloQuebravel

LADO_CAPA_ARTISTA = 168
ALTURA_BANNER = 300
ALTURA_BARRA_FIXA = 64
TOP_PARA_ALEATORIO = 50
LADO_CARTAO = 152
LARGURA_CARTAO = LADO_CARTAO + 16
ESPACO_CARTOES = 16
POPULARES_RECOLHIDAS = 5
LARGURA_ACOES = 110
COLUNAS_ARTISTA = ("album", "visualizacoes", "data", "curtidas", "duracao")
PADRAO_ARTISTA = ("album", "duracao")
COLUNAS_ALBUM = ("visualizacoes", "data", "curtidas", "duracao")
PADRAO_ALBUM = ("duracao",)
FILTROS = (("albuns", "Álbuns", ("album", "compile")), ("singles", "Singles e EPs", ("single", "ep")))
DESCRICAO_ESTADO = {
    "em_prova": "Em prova: o ECHO está testando as músicas mais populares dele antes de decidir se continua recomendando.",
    "rejeitado": "Rejeitado: o ECHO não recomenda mais este artista. Curtir uma música dele o traz de volta.",
}


class _Tarefa(QThread):
    """Roda `funcao()` fora da interface e entrega o resultado em `pronto`."""

    pronto = Signal(object)

    def __init__(self, funcao, parent=None):
        super().__init__(parent)
        self._funcao = funcao

    def run(self):
        self.pronto.emit(self._funcao())


class _CarregarCapas(QThread):
    capa = Signal(int, bytes)

    def __init__(self, lancamentos, parent=None):
        super().__init__(parent)
        self._lancamentos = lancamentos

    def run(self):
        for lancamento in self._lancamentos:
            if self.isInterruptionRequested():
                return
            dados = capas_mod.capa_lancamento(lancamento["id"], lancamento["capa"])
            if dados:
                self.capa.emit(lancamento["id"], dados)


def _id(faixa):
    return f"{faixa['artista'].strip().lower()}::{faixa['titulo'].strip().lower()}"


def _pixmap(dados, lado, raio):
    imagem = QPixmap()
    if not dados or not imagem.loadFromData(dados):
        return None
    return arte.recortar_quadrado_arredondado(imagem, lado, raio)


def texto_ouvintes(ouvintes):
    """55712345 -> "55,7 mi ouvintes mensais", como o Spotify."""
    if not ouvintes:
        return ""
    for limite, sufixo in ((1_000_000_000, "bi"), (1_000_000, "mi"), (1_000, "mil")):
        if ouvintes >= limite:
            numero = formato.numero(ouvintes / limite, 1, zeros=False)
            return f"{numero} {sufixo} ouvintes mensais"
    return f"{ouvintes} ouvintes mensais"


def lista_aleatoria(populares, top, embaralhar=random.shuffle):
    """Populares e as mais tocadas, sem repetir, embaralhadas."""
    vistas, faixas = set(), []
    for faixa in list(populares) + list(top):
        if _id(faixa) not in vistas:
            vistas.add(_id(faixa))
            faixas.append(faixa)
    embaralhar(faixas)
    return faixas


class _Banner(QWidget):
    """Faixa larga do topo: a foto cortada para preencher, escurecendo para
    baixo, com o nome do artista por cima (o cabeçalho do Spotify)."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedHeight(ALTURA_BANNER)
        self._foto = QPixmap()
        self._semente = ""
        self.nome = RotuloElidido()
        self.nome.setObjectName("tituloBanner")
        self.linha = RotuloElidido()
        self.linha.setObjectName("linhaBanner")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(32, 24, 32, 22)
        layout.setSpacing(2)
        layout.addStretch()
        layout.addWidget(self.nome)
        layout.addWidget(self.linha)

    def definir_foto(self, dados, semente):
        self._semente = semente
        self._foto = QPixmap()
        if dados:
            self._foto.loadFromData(dados)
        self.update()

    def paintEvent(self, evento):
        pintor = QPainter(self)
        pintor.setRenderHint(QPainter.SmoothPixmapTransform)
        alvo = QRectF(self.rect())
        if self._foto.isNull():
            pintor.drawPixmap(self.rect(), arte.capa("generico", self.width(), self.height(), self._semente))
        else:
            escala = max(alvo.width() / self._foto.width(), alvo.height() / self._foto.height())
            largura, altura = self._foto.width() * escala, self._foto.height() * escala
            # Rostos ficam no terço de cima da foto: o corte sobe para não decapitar.
            origem = QRectF((alvo.width() - largura) / 2, (alvo.height() - altura) * 0.3, largura, altura)
            pintor.drawPixmap(origem, self._foto, QRectF(self._foto.rect()))
        sombra = QLinearGradient(0, 0, 0, alvo.height())
        sombra.setColorAt(0, tema.cor(6, 11, 24, 40))
        sombra.setColorAt(0.55, tema.cor(6, 11, 24, 90))
        sombra.setColorAt(1, tema.cor(6, 11, 24, 235))
        pintor.fillRect(alvo, sombra)
        pintor.end()


class _PaginaComBarra(QWidget):
    """Rolagem com uma barra fixa no topo (play e nome) que aparece quando o
    cabeçalho sai da tela, como no Spotify."""

    def __init__(self, rolagem, ao_tocar, limiar, parent=None):
        super().__init__(parent)
        self.rolagem = rolagem
        self._limiar = limiar
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(rolagem)
        self._barra = QFrame(self)
        self._barra.setObjectName("barraFixa")
        self._barra.setFixedHeight(ALTURA_BARRA_FIXA)
        play = QPushButton()
        play.setObjectName("botaoPlayFixo")
        play.setFixedSize(40, 40)
        play.setIcon(icones.icone("play", "#ffffff", 16))
        play.setIconSize(QSize(16, 16))
        play.setCursor(Qt.PointingHandCursor)
        play.setFocusPolicy(Qt.NoFocus)
        play.clicked.connect(lambda _=False: ao_tocar())
        self.titulo = RotuloElidido()
        self.titulo.setObjectName("tituloBarraFixa")
        linha = QHBoxLayout(self._barra)
        linha.setContentsMargins(24, 0, 24, 0)
        linha.setSpacing(14)
        linha.addWidget(play)
        linha.addWidget(self.titulo, stretch=1)
        self._barra.hide()
        rolagem.verticalScrollBar().valueChanged.connect(lambda _v: self.atualizar_barra())

    def barra_visivel(self):
        return not self._barra.isHidden()

    def atualizar_barra(self):
        self._barra.setVisible(self.rolagem.verticalScrollBar().value() > self._limiar())
        self._barra.raise_()

    def resizeEvent(self, evento):
        super().resizeEvent(evento)
        barra_vertical = self.rolagem.verticalScrollBar()
        largura = self.width() - (barra_vertical.width() if barra_vertical.isVisible() else 0)
        self._barra.setGeometry(0, 0, largura, ALTURA_BARRA_FIXA)


def legenda_lancamento(lancamento):
    tipo = capas_mod.TIPOS_LANCAMENTO.get(lancamento["tipo"], "Álbum")
    return f"{lancamento['ano']} · {tipo}" if lancamento.get("ano") else tipo


def lancamento_por_titulo(discografia, titulo):
    """O lançamento da discografia com esse título, sem diferença de
    maiúsculas, acentos ou complementos ("(Deluxe Edition)", "[Remastered]").
    Entre iguais, o álbum ganha do single."""
    alvo = albuns_mod.titulo_base(titulo)
    iguais = [a for a in discografia if albuns_mod.titulo_base(a["titulo"]) == alvo]
    return min(iguais, key=lambda a: a["tipo"] not in ("album", "compile"), default=None)


def duracao_total(faixas):
    segundos = sum(f.get("duracao") or 0 for f in faixas)
    horas, minutos = divmod(round(segundos / 60), 60)
    return f"{formato.numero(horas)} h {minutos} min" if horas else f"{minutos} min"


class CartaoLancamento(QFrame):
    """Capa, título e "ano · tipo" (ou `legenda`); clicar abre o álbum.
    Também é o cartão da tela Álbuns."""

    def __init__(self, lancamento, ao_abrir, legenda=None, redondo=False, parent=None):
        super().__init__(parent)
        self._raio = LADO_CARTAO // 2 if redondo else 8  # artista tem foto redonda
        self._ao_abrir = lambda: ao_abrir(lancamento)
        self._hover = False
        self.setCursor(Qt.PointingHandCursor)
        self.setFixedWidth(LARGURA_CARTAO)
        self.setToolTip(lancamento["titulo"])
        self._capa = QLabel()
        self._capa.setFixedSize(LADO_CARTAO, LADO_CARTAO)
        self._capa.setPixmap(arte.capa_arredondada("generico", LADO_CARTAO, self._raio, f"album::{lancamento['id']}"))
        titulo = faixas_ui.RotuloElidido(
            lancamento["titulo"], f"font-size: 14px; font-weight: 600; color: {styles.COR_TEXTO};")
        legenda = RotuloElidido(legenda or legenda_lancamento(lancamento))
        legenda.setStyleSheet(f"font-size: 12px; color: {styles.COR_TEXTO_FRACO};")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 8, 8, 10)
        layout.setSpacing(4)
        layout.addWidget(self._capa)
        layout.addSpacing(4)
        layout.addWidget(titulo)
        layout.addWidget(legenda)

    def definir_capa(self, dados):
        imagem = _pixmap(dados, LADO_CARTAO, self._raio)
        if imagem is not None:
            self._capa.setPixmap(imagem)

    def enterEvent(self, evento):
        self._hover = True
        self.update()
        super().enterEvent(evento)

    def leaveEvent(self, evento):
        self._hover = False
        self.update()
        super().leaveEvent(evento)

    def mouseReleaseEvent(self, evento):
        if evento.button() == Qt.LeftButton and self.rect().contains(evento.position().toPoint()):
            self._ao_abrir()
        super().mouseReleaseEvent(evento)

    def paintEvent(self, evento):
        if self._hover:
            pintor = QPainter(self)
            pintor.setRenderHint(QPainter.Antialiasing)
            pintor.setPen(Qt.NoPen)
            pintor.setBrush(QColor(255, 255, 255, 14))
            pintor.drawRoundedRect(self.rect(), 10, 10)
            pintor.end()
        super().paintEvent(evento)


class GradeCartoes(QWidget):
    """Cartões em grade. Recolhida, mostra só a primeira fileira, como a
    Discografia do Spotify."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._cartoes = []
        self._colunas = 0
        self.recolhida = True
        self._grade = QGridLayout(self)
        self._grade.setContentsMargins(0, 0, 0, 0)
        self._grade.setHorizontalSpacing(ESPACO_CARTOES)
        self._grade.setVerticalSpacing(ESPACO_CARTOES)
        self._grade.setAlignment(Qt.AlignLeft | Qt.AlignTop)

    def definir(self, cartoes):
        for cartao in self._cartoes:
            self._grade.removeWidget(cartao)
            cartao.deleteLater()
        self._cartoes = cartoes
        for cartao in cartoes:
            cartao.setParent(self)  # mostrar sem pai abriria uma janela por cartão
        self.recolhida = True
        self._colunas = 0
        self._arrumar()

    def colunas(self):
        return max(1, (self.width() + ESPACO_CARTOES) // (LARGURA_CARTAO + ESPACO_CARTOES))

    def cabem_todos(self):
        return len(self._cartoes) <= self.colunas()

    def alternar(self):
        self.recolhida = not self.recolhida
        self._colunas = 0
        self._arrumar()

    def _arrumar(self):
        colunas = self.colunas()
        if colunas == self._colunas:
            return
        self._colunas = colunas
        for cartao in self._cartoes:
            self._grade.removeWidget(cartao)
        quantos = colunas if self.recolhida else len(self._cartoes)
        for indice, cartao in enumerate(self._cartoes):
            cartao.setVisible(indice < quantos)
            if indice < quantos:
                self._grade.addWidget(cartao, indice // colunas, indice % colunas)

    def resizeEvent(self, evento):
        super().resizeEvent(evento)
        self._arrumar()


class ViewArtista(QWidget):
    seguidos_mudaram = Signal()

    def __init__(self, ao_tocar, ao_tocar_lista, ao_votar, ao_enfileirar):
        """`ao_tocar(titulo, artista, origem)`, `ao_tocar_lista(faixas,
        origem)`, `ao_votar(faixa, positivo)`, `ao_enfileirar(faixa, origem)`
        - todos da janela principal."""
        super().__init__()
        self._ao_tocar = ao_tocar
        self._ao_tocar_lista = ao_tocar_lista
        self._ao_votar = ao_votar
        self._ao_enfileirar = ao_enfileirar
        self._nome = ""
        self._populares = []
        self._top_deezer = []
        self._echo_falhou = False
        self._populares_abertas = False
        self._discografia = []
        self._album = None
        self._album_pendente = None  # título vindo da tela Álbuns: abre quando a discografia chegar
        self._faixas_album = []
        self._tarefas = set()
        self._capas = None
        self._votos = {}

        self._pilha = QStackedWidget()
        self._pilha.addWidget(self._montar_artista())
        self._pilha.addWidget(self._montar_album())
        raiz = QVBoxLayout(self)
        raiz.setContentsMargins(0, 0, 0, 0)
        raiz.addWidget(self._pilha)

    # ---------------- montagem ----------------

    @staticmethod
    def _rolagem(corpo):
        rolagem = QScrollArea()
        rolagem.setWidgetResizable(True)
        rolagem.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        rolagem.setWidget(corpo)
        return rolagem

    @staticmethod
    def _rotulo(texto, nome_objeto):
        rotulo = QLabel(texto)
        rotulo.setObjectName(nome_objeto)
        return rotulo

    @staticmethod
    def _botao_play(dica, ao_clicar):
        botao = QPushButton()
        botao.setObjectName("botaoPlay")
        botao.setFixedSize(52, 52)
        botao.setIcon(icones.icone("play", "#ffffff", 20))
        botao.setIconSize(QSize(20, 20))
        botao.setCursor(Qt.PointingHandCursor)
        botao.setToolTip(dica)
        botao.clicked.connect(lambda _=False: ao_clicar())
        return botao

    @staticmethod
    def _botao_texto(texto, ao_clicar):
        botao = QPushButton(texto)
        botao.setObjectName("botaoSecundario")
        botao.setCursor(Qt.PointingHandCursor)
        botao.setFocusPolicy(Qt.NoFocus)
        botao.clicked.connect(lambda _=False: ao_clicar())
        return botao

    def _montar_artista(self):
        self._banner = _Banner()
        self._rotulo_estado = self._rotulo("", "avisoEstadoArtista")
        self._rotulo_estado.setWordWrap(True)
        self._rotulo_estado.hide()

        self._aviso_populares = self._rotulo("", "subtituloSecao")
        self._tabela_populares = self._nova_tabela("artista_colunas", COLUNAS_ARTISTA, PADRAO_ARTISTA,
                                                   self._tocar_popular, ordenavel=True)
        self._botao_ver_mais = self._botao_texto("Mostrar mais", self._alternar_populares)
        aleatorio = QPushButton()
        aleatorio.setObjectName("botaoIcone")
        aleatorio.setFixedSize(44, 44)
        aleatorio.setIcon(icones.icone("aleatorio", styles.COR_TEXTO_FRACO, 24))
        aleatorio.setIconSize(QSize(24, 24))
        aleatorio.setCursor(Qt.PointingHandCursor)
        aleatorio.setFocusPolicy(Qt.NoFocus)
        aleatorio.setToolTip("Aleatório")
        aleatorio.clicked.connect(lambda _=False: self._tocar_aleatorio())
        acoes = QHBoxLayout()
        acoes.setSpacing(16)
        acoes.addWidget(self._botao_play("Tocar as populares", self._tocar_populares))
        acoes.addWidget(aleatorio)
        self._botao_seguir = self._botao_texto("Seguir", self._alternar_seguir)
        self._botao_seguir.setCheckable(True)
        acoes.addWidget(self._botao_seguir, alignment=Qt.AlignVCenter)
        acoes.addStretch()

        self._grade = GradeCartoes()
        self._aviso_discografia = self._rotulo("", "subtituloSecao")
        self._botao_mostrar_tudo = self._botao_texto("Mostrar tudo", self._alternar_discografia)
        titulo_discografia = QHBoxLayout()
        titulo_discografia.addWidget(self._rotulo("Discografia", "tituloSecao"))
        titulo_discografia.addStretch()
        titulo_discografia.addWidget(self._botao_mostrar_tudo, alignment=Qt.AlignBottom)
        self._filtros = QButtonGroup(self)
        self._filtros.setExclusive(True)
        linha_filtros = QHBoxLayout()
        linha_filtros.setSpacing(8)
        for indice, (chave, rotulo, _tipos) in enumerate(FILTROS):
            botao = self._botao_texto(rotulo, lambda c=chave: self._mostrar_discografia(c))
            botao.setCheckable(True)
            botao.setChecked(indice == 0)
            self._filtros.addButton(botao, indice)
            linha_filtros.addWidget(botao)
        linha_filtros.addStretch()

        self._aviso_curtidas = self._rotulo("", "subtituloSecao")
        self._tabela_curtidas = self._nova_tabela("artista_colunas", COLUNAS_ARTISTA, PADRAO_ARTISTA,
                                                  self._tocar_curtida, ordenavel=True)

        conteudo = QWidget()
        layout = QVBoxLayout(conteudo)
        layout.setContentsMargins(32, 20, 32, 28)
        layout.setSpacing(10)
        layout.addWidget(self._rotulo_estado)
        layout.addLayout(acoes)
        layout.addSpacing(6)
        layout.addWidget(self._rotulo("Populares", "tituloSecao"))
        layout.addWidget(self._aviso_populares)
        layout.addWidget(self._tabela_populares)
        layout.addWidget(self._botao_ver_mais, alignment=Qt.AlignLeft)
        layout.addSpacing(18)
        layout.addLayout(titulo_discografia)
        layout.addLayout(linha_filtros)
        layout.addWidget(self._aviso_discografia)
        layout.addWidget(self._grade)
        layout.addSpacing(18)
        layout.addWidget(self._rotulo("Suas curtidas", "tituloSecao"))
        layout.addWidget(self._aviso_curtidas)
        layout.addWidget(self._tabela_curtidas)
        layout.addStretch()
        corpo = QWidget()
        coluna = QVBoxLayout(corpo)
        coluna.setContentsMargins(0, 0, 0, 0)
        coluna.setSpacing(0)
        coluna.addWidget(self._banner)
        coluna.addWidget(conteudo)
        self._pagina_artista = _PaginaComBarra(
            self._rolagem(corpo), self._tocar_populares, lambda: ALTURA_BANNER - ALTURA_BARRA_FIXA)
        return self._pagina_artista

    def _montar_album(self):
        voltar = QPushButton()
        voltar.setObjectName("botaoIcone")
        voltar.setFixedSize(36, 36)
        voltar.setIcon(icones.icone("seta_esquerda", styles.COR_TEXTO, 18))
        voltar.setCursor(Qt.PointingHandCursor)
        voltar.setFocusPolicy(Qt.NoFocus)
        voltar.setToolTip("Voltar ao artista")
        voltar.clicked.connect(lambda _=False: self._pilha.setCurrentIndex(0))

        self._capa_album = QLabel()
        self._capa_album.setFixedSize(LADO_CAPA_ARTISTA, LADO_CAPA_ARTISTA)
        self._tipo_album = self._rotulo("", "rotuloSobrelinha")
        self._titulo_album = RotuloQuebravel()
        self._titulo_album.setObjectName("tituloArtista")
        self._info_album = RotuloQuebravel()
        self._info_album.setObjectName("subtituloSecao")
        textos = QVBoxLayout()
        textos.setSpacing(4)
        textos.addStretch()
        textos.addWidget(self._tipo_album)
        textos.addWidget(self._titulo_album)
        textos.addWidget(self._info_album)
        textos.addStretch()
        cabecalho = QHBoxLayout()
        cabecalho.setSpacing(24)
        cabecalho.addWidget(self._capa_album)
        cabecalho.addLayout(textos, stretch=1)

        self._aviso_album = self._rotulo("", "subtituloSecao")
        self._tabela_album = self._nova_tabela("album_colunas", COLUNAS_ALBUM, PADRAO_ALBUM, self._tocar_do_album)
        acoes = QHBoxLayout()
        acoes.setSpacing(16)
        acoes.addWidget(self._botao_play("Tocar o álbum", lambda: self._tocar_do_album(None)))
        acoes.addStretch()

        corpo = QWidget()
        layout = QVBoxLayout(corpo)
        layout.setContentsMargins(32, 16, 32, 28)
        layout.setSpacing(10)
        layout.addWidget(voltar, alignment=Qt.AlignLeft)
        layout.addLayout(cabecalho)
        layout.addSpacing(10)
        layout.addLayout(acoes)
        layout.addWidget(self._aviso_album)
        layout.addWidget(self._tabela_album)
        layout.addStretch()
        self._pagina_album = _PaginaComBarra(
            self._rolagem(corpo), lambda: self._tocar_do_album(None),
            lambda: self._capa_album.mapTo(corpo, self._capa_album.rect().bottomLeft()).y() - ALTURA_BARRA_FIXA)
        return self._pagina_album

    def _nova_tabela(self, chave, disponiveis, padrao, ao_tocar, ordenavel=False):
        # Populares e Suas curtidas usam a mesma chave: mudar as colunas de uma muda a outra.
        return tabela_mod.TabelaFaixas(
            chave, disponiveis, padrao, acoes=self._botoes_linha, largura_acoes=LARGURA_ACOES,
            ao_tocar=lambda _linha, faixa: ao_tocar(faixa), ordenavel=ordenavel, altura_pelo_conteudo=True,
            marcar_puladas=lambda faixa: self._votos.get(_id(faixa)) == "negativo",
        )

    def _botoes_linha(self, faixa, _linha):
        botoes = list(faixas_ui.botoes_voto(self._votos.get(_id(faixa)), lambda voto: self._votar(faixa, voto)))
        enfileirar = faixas_ui.botao_acao("mais", "Adicionar à fila")
        enfileirar.clicked.connect(lambda _=False: self._enfileirar(faixa))
        return botoes + [enfileirar]

    def _votar(self, faixa, voto):
        if self._votos.get(_id(faixa)) == voto:
            self._votos.pop(_id(faixa), None)  # reclicar no botão já marcado tira o voto (2026-10-12)
            self._ao_votar(faixa, None)
        else:
            self._votos[_id(faixa)] = voto
            self._ao_votar(faixa, voto == "positivo")
        for tabela in (self._tabela_populares, self._tabela_curtidas, self._tabela_album):
            tabela.recriar_widgets()

    def _rodar(self, funcao, ao_terminar):
        """Tarefa em segundo plano cujo resultado só vale para o artista que
        estava aberto quando ela começou."""
        nome = self._nome
        tarefa = _Tarefa(funcao, self)
        tarefa.pronto.connect(lambda resultado: ao_terminar(resultado) if nome == self._nome else None)
        tarefa.finished.connect(lambda: self._tarefas.discard(tarefa))
        tarefa.finished.connect(tarefa.deleteLater)
        self._tarefas.add(tarefa)
        tarefa.start()

    # ---------------- abrir ----------------

    def abrir(self, nome, album=None):
        """`album`: título de um álbum do artista (tela Álbuns). Abre a página
        do artista e, quando a discografia do Deezer chega, o álbum; sem
        correspondência, fica na página do artista."""
        self._album_pendente = album
        self._nome = nome
        self._populares = []
        self._top_deezer = []
        self._echo_falhou = False
        self._populares_abertas = False
        self._discografia = []
        self._pilha.setCurrentIndex(0)
        self._ouvintes = ""
        self._nota = "Consultando o ECHO…"
        self._banner.definir_foto(capas_mod.fanart_em_cache(nome) or capas_mod.foto_em_cache(nome),
                                 f"artista::{nome.lower()}")
        self._definir_nome(nome)
        self._mostrar_linha_banner()
        self._mostrar_seguir()
        self._pagina_artista.rolagem.verticalScrollBar().setValue(0)
        self._rotulo_estado.hide()
        self._aviso_populares.setText("Buscando as músicas mais ouvidas…")
        self._aviso_populares.show()
        self._botao_ver_mais.hide()
        self._votos = self._votos_locais()
        self._tabela_populares.mostrar([])
        self._tabela_populares.hide()
        self._aviso_discografia.setText("Buscando a discografia…")
        self._aviso_discografia.show()
        self._grade.definir([])
        self._botao_mostrar_tudo.hide()
        for botao in self._filtros.buttons():
            botao.hide()
        self._mostrar_curtidas()
        self._rodar(lambda: echo_client.obter_artista(nome), lambda dados: self._ao_carregar(nome, dados))
        self._rodar(lambda: self._carregar_deezer(nome), self._ao_carregar_deezer)

    @staticmethod
    def _carregar_deezer(nome):
        """Foto larga da banda (TheAudioDB; na falta, a do Spotify e depois
        a do Deezer, que de muitos artistas é só o logo), ouvintes mensais,
        discografia e as mais tocadas."""
        perfil = spotify_publico.perfil_artista(nome) or {}
        foto = capas_mod.fanart_artista(nome)
        if not foto and perfil.get("foto"):
            foto = capas_mod.imagem(f"spotify::{spotify_publico.normalizar(nome)}", perfil["foto"])
        return {"foto": foto or capas_mod.foto_artista(nome), "ouvintes": perfil.get("ouvintes"),
                "discografia": capas_mod.discografia(nome), "top": capas_mod.top_do_artista(nome, TOP_PARA_ALEATORIO)}

    def _definir_nome(self, nome):
        self._banner.nome.setText(nome)
        self._pagina_artista.titulo.setText(nome)

    def _mostrar_linha_banner(self):
        self._banner.linha.setText("  ·  ".join(t for t in (self._ouvintes, self._nota) if t))

    def atualizar(self):
        """Chamado ao voltar pra tela (`_mudar_view`) - só refaz o que é
        local, sem reconsultar o ECHO."""
        if self._nome:
            self._mostrar_curtidas()

    def _votos_locais(self):
        votos = {}
        for faixa in playlists_mod.obter_faixas(playlists_mod.NOME_PLAYLIST_CURTIDAS):
            votos[_id(faixa)] = "positivo"
        for faixa in playlists_mod.obter_faixas(playlists_mod.NOME_PLAYLIST_NAO_CURTIDAS):
            votos[_id(faixa)] = "negativo"
        return votos

    def _mostrar_curtidas(self):
        nome = self._nome.strip().lower()
        curtidas = [
            f for f in playlists_mod.obter_faixas(playlists_mod.NOME_PLAYLIST_CURTIDAS)
            if f["artista"].strip().lower() == nome
        ]
        self._votos = self._votos_locais()
        self._tabela_curtidas.mostrar(curtidas)
        self._tabela_curtidas.setVisible(bool(curtidas))
        self._aviso_curtidas.setText(
            f"{formato.numero(len(curtidas))} música{'s' if len(curtidas) != 1 else ''} dele em Músicas Curtidas." if curtidas
            else "Você ainda não curtiu nenhuma música deste artista."
        )

    # ---------------- populares ----------------

    def _ao_carregar(self, nome, dados):
        if not dados:
            self._nota = "ECHO offline"
            self._mostrar_linha_banner()
            self._echo_falhou = True
            self._usar_top_deezer()
            return
        self._definir_nome(dados.get("nome") or nome)
        nota = dados.get("nota") or 0.0
        curtidas = dados.get("curtidas", 0)
        descurtidas = dados.get("descurtidas", 0)
        self._nota = (
            f"Sua nota no ECHO: {nota:+.2f}".replace(".", ",")
            + f"  ·  {curtidas} curtida{'s' if curtidas != 1 else ''}"
            + f"  ·  {descurtidas} não curtida{'s' if descurtidas != 1 else ''}"
        )
        self._mostrar_linha_banner()
        estado = DESCRICAO_ESTADO.get(dados.get("estado"))
        self._rotulo_estado.setText(estado or "")
        self._rotulo_estado.setVisible(bool(estado))
        populares = dados.get("populares") or []
        if not populares:
            self._echo_falhou = True
            self._usar_top_deezer()
            return
        self._mostrar_populares(populares)

    def _usar_top_deezer(self):
        """Sem as populares do ECHO, as mais tocadas no Deezer."""
        if self._top_deezer:
            self._mostrar_populares(self._top_deezer[:10])
        elif self._echo_falhou:
            self._aviso_populares.setText("Sem músicas populares deste artista agora.")

    def _mostrar_populares(self, faixas):
        self._populares = faixas
        self._aviso_populares.hide()
        self._votos = self._votos_locais()
        self._exibir_populares()
        self._tabela_populares.show()

    def _exibir_populares(self):
        limite = None if self._populares_abertas else POPULARES_RECOLHIDAS
        self._tabela_populares.mostrar(self._populares[:limite])
        self._botao_ver_mais.setText("Mostrar menos" if self._populares_abertas else "Mostrar mais")
        self._botao_ver_mais.setVisible(len(self._populares) > POPULARES_RECOLHIDAS)

    def _alternar_populares(self):
        self._populares_abertas = not self._populares_abertas
        self._exibir_populares()

    # ---------------- discografia ----------------

    def _ao_carregar_deezer(self, dados):
        if dados["foto"]:
            self._banner.definir_foto(dados["foto"], f"artista::{self._nome.lower()}")
        self._ouvintes = texto_ouvintes(dados.get("ouvintes"))
        self._mostrar_linha_banner()
        self._top_deezer = dados["top"] or []
        if self._echo_falhou and not self._populares:
            self._usar_top_deezer()
        pendente, self._album_pendente = self._album_pendente, None
        if pendente and dados["discografia"]:
            lancamento = lancamento_por_titulo(dados["discografia"], pendente)
            if lancamento is not None:
                self._discografia = dados["discografia"]
                self._abrir_album(lancamento)
        if dados["discografia"] is None:
            self._aviso_discografia.setText("Sem conexão com o Deezer: discografia indisponível.")
            return
        self._discografia = dados["discografia"]
        if not self._discografia:
            self._aviso_discografia.setText("O Deezer não tem a discografia deste artista.")
            return
        self._aviso_discografia.hide()
        primeiro = None
        for indice, (_chave, _rotulo, tipos) in enumerate(FILTROS):
            tem = any(a["tipo"] in tipos for a in self._discografia)
            self._filtros.button(indice).setVisible(tem)
            if tem and primeiro is None:
                primeiro = indice
        if primeiro is None:  # só tipos desconhecidos: mostra tudo em Álbuns
            primeiro = 0
            self._filtros.button(0).show()
        self._filtros.button(primeiro).setChecked(True)
        self._mostrar_discografia(FILTROS[primeiro][0])

    def lancamentos_do_filtro(self, chave):
        tipos = next(t for c, _r, t in FILTROS if c == chave)
        conhecidos = {tipo for _c, _r, ts in FILTROS for tipo in ts}
        return [a for a in self._discografia
                if a["tipo"] in tipos or (chave == FILTROS[0][0] and a["tipo"] not in conhecidos)]

    def _mostrar_discografia(self, chave):
        lancamentos = self.lancamentos_do_filtro(chave)
        cartoes = {a["id"]: CartaoLancamento(a, self._abrir_album) for a in lancamentos}
        self._grade.definir(list(cartoes.values()))
        self._botao_mostrar_tudo.setText("Mostrar tudo")
        self._botao_mostrar_tudo.setVisible(not self._grade.cabem_todos())
        if self._capas is not None:
            self._capas.requestInterruption()
        capas = _CarregarCapas(lancamentos, self)
        capas.capa.connect(lambda album_id, dados: cartoes[album_id].definir_capa(dados)
                           if capas is self._capas else None)
        capas.finished.connect(capas.deleteLater)
        self._capas = capas
        capas.start()

    def _alternar_discografia(self):
        self._grade.alternar()
        self._botao_mostrar_tudo.setText("Mostrar tudo" if self._grade.recolhida else "Mostrar menos")

    # ---------------- álbum ----------------

    def _abrir_album(self, lancamento):
        self._album = lancamento
        self._faixas_album = []
        self._pilha.setCurrentIndex(1)
        self._pagina_album.rolagem.verticalScrollBar().setValue(0)
        self._pagina_album.titulo.setText(lancamento["titulo"])
        self._capa_album.setPixmap(arte.capa_arredondada("generico", LADO_CAPA_ARTISTA, 12, f"album::{lancamento['id']}"))
        self._tipo_album.setText(capas_mod.TIPOS_LANCAMENTO.get(lancamento["tipo"], "Álbum").upper())
        self._titulo_album.setText(lancamento["titulo"])
        self._info_album.setText(self._nome + (f"  ·  {lancamento['ano']}" if lancamento.get("ano") else ""))
        self._aviso_album.setText("Buscando as faixas…")
        self._aviso_album.show()
        self._tabela_album.mostrar([])
        self._tabela_album.hide()
        album_id, nome = lancamento["id"], self._nome
        self._rodar(lambda: {"capa": capas_mod.capa_lancamento(album_id, lancamento["capa"]),
                             "faixas": capas_mod.faixas_do_album(album_id, nome, lancamento["titulo"],
                                                                 lancamento["capa"])},
                    lambda dados: self._ao_carregar_album(album_id, dados))

    def _ao_carregar_album(self, album_id, dados):
        if self._album is None or self._album["id"] != album_id:
            return
        imagem = _pixmap(dados["capa"], LADO_CAPA_ARTISTA, 12)
        if imagem is not None:
            self._capa_album.setPixmap(imagem)
        faixas = dados["faixas"]
        if faixas is None:
            self._aviso_album.setText("Sem conexão com o Deezer: faixas indisponíveis.")
            return
        self._faixas_album = faixas
        quantidade = f"{len(faixas)} música{'s' if len(faixas) != 1 else ''}"
        ano = f"  ·  {self._album['ano']}" if self._album.get("ano") else ""
        self._info_album.setText(f"{self._nome}{ano}  ·  {quantidade}, {duracao_total(faixas)}")
        self._aviso_album.hide()
        self._votos = self._votos_locais()
        self._tabela_album.mostrar(faixas)
        self._tabela_album.show()

    # ---------------- ações ----------------

    def _origem(self):
        return f"artista:{self._nome}"

    def _tocar_popular(self, faixa):
        indice = self._populares.index(faixa) if faixa in self._populares else 0
        self._ao_tocar_lista(self._populares[indice:], self._origem())

    def _tocar_curtida(self, faixa):
        self._ao_tocar(faixa["titulo"], faixa["artista"], origem=self._origem())

    def _tocar_populares(self):
        if self._populares:
            self._ao_tocar_lista(self._populares, self._origem())

    def _mostrar_seguir(self):
        seguindo = seguidos_mod.segue(self._nome)
        self._botao_seguir.setChecked(seguindo)
        self._botao_seguir.setText("Seguindo" if seguindo else "Seguir")

    def _alternar_seguir(self):
        nome = self._nome
        if seguidos_mod.segue(nome):
            seguidos_mod.deixar_de_seguir(nome)
        else:
            seguidos_mod.seguir(nome)
            # O ECHO e a foto da biblioteca vêm da rede: fora da interface.
            threading.Thread(target=self._avisar_seguir, args=(nome,), daemon=True, name="siren-seguir").start()
        self._mostrar_seguir()
        self.seguidos_mudaram.emit()

    def _avisar_seguir(self, nome):
        echo_client.seguir_artista(nome)
        if capas_mod.foto_artista(nome):
            try:
                self.seguidos_mudaram.emit()
            except RuntimeError:
                pass  # a janela já fechou

    def _tocar_aleatorio(self):
        faixas = lista_aleatoria(self._populares, self._top_deezer)
        if faixas:
            self._ao_tocar_lista(faixas, self._origem())

    def _tocar_do_album(self, faixa):
        """Toca o álbum na ordem do disco, a partir da faixa clicada."""
        if not self._faixas_album:
            return
        indice = self._faixas_album.index(faixa) if faixa in self._faixas_album else 0
        self._ao_tocar_lista(self._faixas_album[indice:], f"album:{self._album['titulo']}")

    def _enfileirar(self, faixa):
        self._ao_enfileirar(faixa, self._origem())
