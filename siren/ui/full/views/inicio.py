# -*- coding: utf-8 -*-
"""Home do SIREN: descoberta e biblioteca em uma única superfície.

Visual "noturno azul" (2026-09-25): atalhos com as capas das músicas
(0.24.0), mixes com a foto do artista, cartão de destaque quando o ECHO não traz
sugestões e estados vazios com ícone, em vez das prateleiras de texto puro
(`QListWidget` em grade) da primeira versão."""
import random
import time
from datetime import datetime

from PySide6.QtCore import QRectF, QSize, Qt, QThread, Signal
from PySide6.QtGui import QColor, QLinearGradient, QPainter, QPainterPath, QPen, QPixmap
from PySide6.QtWidgets import (
    QFrame, QGridLayout, QHBoxLayout, QLabel, QPushButton, QScrollArea,
    QSizePolicy, QStyle, QStyleOption, QVBoxLayout, QWidget,
)

from siren.core import historico_local as historico_mod
from siren.core import mixes as mixes_mod
from siren.core import playlists as playlists_mod
from siren.core import retrospectiva as retro_mod
from siren.integrations import capas, echo_client
from siren.ui.full import arte, icones, neon, styles, tema
from siren.ui.full import tabela_faixas as tabela_mod
from siren.ui.full.carrossel import Carrossel
from siren.ui.full.faixas import RotuloElidido
from siren.ui.full.paineis import botao_icone

LIMITE_ATALHOS = 6
LARGURA_ATALHO = 300  # abaixo disso o nome da playlist some: menos colunas
LIMITE_CARTOES_FAIXA = 20
LARGURA_CARTAO_MIX = 230


class _CarregarInicioWorker(QThread):
    concluido = Signal(bool, list, list)  # ECHO respondeu, em alta, redescobertas

    def run(self):
        em_alta, redescobertas = echo_client.obter_em_alta(), echo_client.obter_redescobertas()
        # Lista vazia não diz se o ECHO está fora ou só sem novidade.
        respondeu = bool(em_alta or redescobertas) or echo_client.esta_disponivel()
        self.concluido.emit(respondeu, em_alta, redescobertas)


def _rotulo(texto, nome_objeto, parent=None):
    rotulo = QLabel(texto, parent)
    rotulo.setObjectName(nome_objeto)
    rotulo.setAttribute(Qt.WA_TransparentForMouseEvents, True)
    return rotulo


def _rotulo_icone(nome, cor, tamanho, parent=None):
    rotulo = QLabel(parent)
    rotulo.setPixmap(icones.pixmap(nome, cor, tamanho))
    rotulo.setFixedSize(tamanho, tamanho)
    rotulo.setAttribute(Qt.WA_TransparentForMouseEvents, True)
    return rotulo


def _botao_play(tamanho, nome_objeto="botaoPlayCartao"):
    botao = QPushButton()
    botao.setObjectName(nome_objeto)
    botao.setFixedSize(tamanho, tamanho)
    botao.setIcon(icones.icone("play", "#ffffff", 18))
    botao.setIconSize(QSize(int(tamanho * 0.42), int(tamanho * 0.42)))
    botao.setCursor(Qt.PointingHandCursor)
    return botao


def _desenhar_capa_cortada(pintor, pixmap, alvo):
    """Desenha `pixmap` preenchendo `alvo` sem distorcer (corta as sobras,
    igual `object-fit: cover`)."""
    proporcao_alvo = alvo.width() / max(1.0, alvo.height())
    largura = pixmap.width()
    altura = pixmap.height()
    if largura / max(1, altura) > proporcao_alvo:
        nova_largura = altura * proporcao_alvo
        origem = QRectF((largura - nova_largura) / 2, 0, nova_largura, altura)
    else:
        nova_altura = largura / proporcao_alvo
        origem = QRectF(0, (altura - nova_altura) / 2, largura, nova_altura)
    pintor.drawPixmap(alvo, pixmap, origem)


class _RotuloElidido(QLabel):
    """QLabel que corta com "…" quando não cabe, em vez de simplesmente
    sumir com o fim do texto (ex.: nome de playlist longo num cartão
    estreito)."""

    def __init__(self, texto, nome_objeto):
        super().__init__(texto)
        self._completo = texto
        self.setObjectName(nome_objeto)
        self.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        self.setMinimumWidth(40)
        self.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)

    def resizeEvent(self, evento):
        super().resizeEvent(evento)
        self.setText(self.fontMetrics().elidedText(self._completo, Qt.ElideRight, self.width()))


class _TituloCartao(_RotuloElidido):
    """Título de cartão em até duas linhas; só o que passa disso vira "…".
    A altura sai da largura: medida pelo texto, ela só valeria no ajuste
    seguinte da tela, e a segunda linha ficava cortada até lá."""

    def __init__(self, texto, nome_objeto):
        super().__init__(texto, nome_objeto)
        politica = self.sizePolicy()
        politica.setHeightForWidth(True)
        self.setSizePolicy(politica)

    def hasHeightForWidth(self):
        return True

    def heightForWidth(self, largura):
        self.ensurePolished()
        return (self._em_duas_linhas(largura).count("\n") + 1) * self.fontMetrics().lineSpacing()

    def resizeEvent(self, evento):
        super().resizeEvent(evento)
        self.setText(self._em_duas_linhas(self.width()))

    def _em_duas_linhas(self, largura):
        medida = self.fontMetrics()
        palavras = self._completo.split()
        primeira = ""
        while palavras and medida.horizontalAdvance(f"{primeira} {palavras[0]}".strip()) <= largura:
            primeira = f"{primeira} {palavras.pop(0)}".strip()
        resto = medida.elidedText(" ".join(palavras), Qt.ElideRight, largura)
        return "\n".join(linha for linha in (primeira, resto) if linha)


class _Clicavel(QFrame):
    """Base dos cartões: cursor de mão, realce no hover e callback no clique."""

    def __init__(self, ao_clicar, parent=None):
        super().__init__(parent)
        self._ao_clicar = ao_clicar
        self._hover = False
        self.setCursor(Qt.PointingHandCursor)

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
            self._ao_clicar()
        super().mouseReleaseEvent(evento)


class CartaoPlaylist(_Clicavel):
    RAIO = 14

    def __init__(self, nome, rotulo, quantidade, ao_abrir, ao_tocar, parent=None, foto=None):
        """`foto`: bytes de uma imagem que substitui a capa desenhada (a
        foto do artista nos mixes)."""
        super().__init__(lambda: ao_abrir(nome), parent)
        self._tema = arte.tema_da_playlist(nome)
        self._nome = nome
        self._foto = QPixmap()
        if foto:
            self._foto.loadFromData(foto)
        self.setFixedHeight(156)
        self.setMinimumWidth(220)

        titulo = _TituloCartao(rotulo, "tituloCartao")
        titulo.setStyleSheet("font-size: 16px; font-weight: 700;")
        self.setToolTip(rotulo)
        contagem = _rotulo(f"{quantidade} músicas", "legendaCartao")
        contagem.setStyleSheet(f"color: {styles.COR_TEXTO_FRACO}; font-size: 12px;")
        textos = QVBoxLayout()
        textos.setSpacing(0)
        textos.addWidget(titulo)
        textos.addWidget(contagem)

        botao = _botao_play(44)
        botao.setToolTip(f"Tocar {rotulo}")
        botao.clicked.connect(lambda: ao_tocar(nome))

        rodape = QHBoxLayout()
        rodape.setSpacing(12)
        rodape.addWidget(_rotulo_icone("nota", "#ffffff", 22))
        rodape.addLayout(textos, stretch=1)
        rodape.addWidget(botao)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 16, 18, 16)
        layout.addStretch()
        layout.addLayout(rodape)
        neon.aplicar(self)

    def paintEvent(self, evento):
        pintor = QPainter(self)
        pintor.setRenderHint(QPainter.Antialiasing)
        pintor.setRenderHint(QPainter.SmoothPixmapTransform)
        retangulo = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        caminho = QPainterPath()
        caminho.addRoundedRect(retangulo, self.RAIO, self.RAIO)
        pintor.setClipPath(caminho)
        capa = self._foto if not self._foto.isNull() else arte.capa(self._tema, 420, 170, self._nome)
        _desenhar_capa_cortada(pintor, capa, retangulo)
        sombra = QLinearGradient(0, retangulo.height() * 0.35, 0, retangulo.height())
        sombra.setColorAt(0, tema.cor(4, 8, 20, 0))
        sombra.setColorAt(1, tema.cor(4, 8, 20, 215))
        pintor.fillRect(retangulo, sombra)
        if self._hover:
            pintor.fillRect(retangulo, QColor(255, 255, 255, 14))
        pintor.setClipping(False)
        pintor.setPen(QPen(QColor(styles.COR_BIOLUM) if self._hover else tema.cor(150, 180, 255, 40), 1))
        pintor.setBrush(Qt.NoBrush)
        pintor.drawPath(caminho)


class LinhaAtalho(_Clicavel):
    """Atalho do topo do Início, no molde do Spotify: mosaico com as capas
    das últimas faixas da playlist, nome e play. Com `icone` (Retrospectiva),
    ou enquanto não houver capa (playlist de vídeos), mostra o ícone."""

    ALTURA = 72
    RAIO = 8
    # Faixa sem capa no Deezer é comum: pede algumas a mais para achar quatro.
    CAPAS_PEDIDAS = 12

    def __init__(self, titulo, legenda, ao_abrir, ao_tocar=None, faixas=(), icone=None, parent=None):
        super().__init__(ao_abrir, parent)
        self._icone = icone
        self._capas = {}  # posição na playlist: capa, para a ordem não depender de qual chega antes
        self._vistas = set()
        self.setFixedHeight(self.ALTURA)
        self.setMinimumWidth(220)

        rotulo = _RotuloElidido(titulo, "tituloCartao")
        rotulo.setStyleSheet("font-size: 15px; font-weight: 700;")
        apoio = _RotuloElidido(legenda, "legendaCartao")
        apoio.setStyleSheet(f"color: {styles.COR_TEXTO_FRACO}; font-size: 12px;")
        self.setToolTip(f"# {titulo}\n{legenda}")
        textos = QVBoxLayout()
        textos.setSpacing(0)
        textos.addStretch()
        textos.addWidget(rotulo)
        textos.addWidget(apoio)
        textos.addStretch()

        layout = QHBoxLayout(self)
        layout.setContentsMargins(self.ALTURA + 16, 0, 14, 0)
        layout.setSpacing(12)
        layout.addLayout(textos, stretch=1)
        if ao_tocar is not None:
            botao = _botao_play(44)
            botao.setToolTip(f"Tocar {titulo}")
            botao.clicked.connect(lambda: ao_tocar())
            layout.addWidget(botao)
        else:
            layout.addWidget(_rotulo_icone("seta_direita", "#ffffff", 20))

        for posicao, faixa in enumerate(faixas[:-self.CAPAS_PEDIDAS - 1:-1]):
            tabela_mod.carregar_capa(self, faixa, lambda dados, p=posicao: self._guardar_capa(p, dados))

    def _guardar_capa(self, posicao, dados):
        # Duas faixas do mesmo álbum trazem a mesma capa: entra uma vez só.
        imagem = QPixmap()
        if not dados or dados in self._vistas or not imagem.loadFromData(dados):
            return
        self._vistas.add(dados)
        self._capas[posicao] = arte.recortar_quadrado_arredondado(imagem, self.ALTURA, 0)
        self.update()

    def capas(self):
        """As capas à mostra: quatro no mosaico ou, com menos que isso, uma."""
        prontas = [self._capas[p] for p in sorted(self._capas)]
        return prontas[:4] if len(prontas) >= 4 else prontas[:1]

    def paintEvent(self, evento):
        pintor = QPainter(self)
        pintor.setRenderHint(QPainter.Antialiasing)
        pintor.setRenderHint(QPainter.SmoothPixmapTransform)
        caminho = QPainterPath()
        caminho.addRoundedRect(QRectF(self.rect()), self.RAIO, self.RAIO)
        pintor.setClipPath(caminho)
        pintor.fillRect(self.rect(), QColor(255, 255, 255, 30 if self._hover else 16))
        lado = self.ALTURA
        pintor.fillRect(QRectF(0, 0, lado, lado), QColor(255, 255, 255, 18))
        capas_prontas = self.capas()
        if self._icone or not capas_prontas:
            cor = styles.COR_OURO if self._icone else "#ffffff"
            pintor.drawPixmap(QRectF(20, 20, 32, 32), icones.pixmap(self._icone or "nota", cor, 32), QRectF())
            return
        parte = lado / 2 if len(capas_prontas) == 4 else lado
        for i, capa in enumerate(capas_prontas):
            _desenhar_capa_cortada(pintor, capa, QRectF(parte * (i % 2), parte * (i // 2), parte, parte))


class CartaoFaixa(_Clicavel):
    """Capa do álbum (a desenhada até ela chegar), título e artista."""

    LADO = 150

    def __init__(self, faixa, ao_tocar, parent=None):
        super().__init__(lambda: ao_tocar(faixa), parent)
        semente = f"{faixa['artista']}::{faixa['titulo']}"
        self.setFixedWidth(self.LADO + 16)
        self.setToolTip(f"# {faixa['titulo']}\n{faixa['artista']}")

        capa = QLabel()
        capa.setFixedSize(self.LADO, self.LADO)
        capa.setPixmap(arte.capa_arredondada("generico", self.LADO, 10, semente))
        capa.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        self._capa = capa

        titulo = RotuloElidido(faixa["titulo"], "font-weight: 600;")
        artista = RotuloElidido(faixa["artista"], f"color: {styles.COR_TEXTO_FRACO}; font-size: 12px;")
        for rotulo in (titulo, artista):
            rotulo.setFixedWidth(self.LADO)
            rotulo.setAttribute(Qt.WA_TransparentForMouseEvents, True)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 8, 8, 10)
        layout.setSpacing(4)
        layout.addWidget(capa)
        layout.addWidget(titulo)
        layout.addWidget(artista)
        neon.aplicar(self, raio=24, alpha=150)
        tabela_mod.carregar_capa(self, faixa, self._definir_capa)

    def _definir_capa(self, dados):
        imagem = QPixmap()
        if dados and imagem.loadFromData(dados):
            self._capa.setPixmap(arte.recortar_quadrado_arredondado(imagem, self.LADO, 10))

    def paintEvent(self, evento):
        if not self._hover:
            return
        pintor = QPainter(self)
        pintor.setRenderHint(QPainter.Antialiasing)
        pintor.setPen(Qt.NoPen)
        pintor.setBrush(QColor(255, 255, 255, 16))
        pintor.drawRoundedRect(QRectF(self.rect()), 12, 12)


class _MosaicoCapas(QWidget):
    """Leque de capas sobrepostas do cartão de destaque."""

    # (deslocamento x, escala, ângulo, tema) - do fundo pra frente, centro por último
    CARTAS = [
        (-150, 0.62, -8, "generico"), (150, 0.62, 8, "generico"),
        (-82, 0.8, -5, "nao_curtidas"), (82, 0.8, 5, "descobertas"),
        (0, 1.0, 0, "curtidas"),
    ]
    LADO = 124

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedSize(380, 132)
        self.setAttribute(Qt.WA_TransparentForMouseEvents, True)

    def paintEvent(self, evento):
        pintor = QPainter(self)
        pintor.setRenderHint(QPainter.Antialiasing)
        pintor.setRenderHint(QPainter.SmoothPixmapTransform)
        for indice, (deslocamento, escala, angulo, arte_carta) in enumerate(self.CARTAS):
            lado = self.LADO * escala
            pintor.save()
            pintor.translate(self.width() / 2 + deslocamento, self.height() / 2)
            pintor.rotate(angulo)
            alvo = QRectF(-lado / 2, -lado / 2, lado, lado)
            caminho = QPainterPath()
            caminho.addRoundedRect(alvo, 6, 6)
            pintor.setClipPath(caminho)
            base = arte.capa(arte_carta, self.LADO, self.LADO, f"mosaico{indice}")
            pintor.drawPixmap(alvo, base, QRectF(base.rect()))
            if escala < 1:
                pintor.fillRect(alvo, tema.cor(6, 11, 24, int(300 * (1 - escala))))
            pintor.setClipping(False)
            pintor.setPen(QPen(tema.cor(200, 220, 255, 90 if escala == 1 else 45), 1))
            pintor.setBrush(Qt.NoBrush)
            pintor.drawPath(caminho)
            pintor.restore()


class CartaoDestaque(QFrame):
    def __init__(self, sobrelinha, titulo, texto, ao_tocar, parent=None):
        super().__init__(parent)
        self.setObjectName("cartaoDestaque")
        self.setMinimumHeight(150)

        textos = QVBoxLayout()
        textos.setSpacing(4)
        textos.addStretch()
        textos.addWidget(_rotulo(sobrelinha.upper(), "rotuloSobrelinha"))
        textos.addWidget(_rotulo(titulo, "tituloDestaque"))
        corpo = _rotulo(texto, "textoDestaque")
        corpo.setWordWrap(True)
        textos.addWidget(corpo)
        textos.addStretch()

        botao = _botao_play(54, "botaoPlay")
        botao.clicked.connect(ao_tocar)
        neon.aplicar(botao, raio=28, alpha=220)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(16, 8, 24, 8)
        layout.setSpacing(24)
        layout.addWidget(_MosaicoCapas())
        layout.addLayout(textos, stretch=1)
        layout.addWidget(botao)


class CartaoVazio(QFrame):
    def __init__(self, titulo, texto, icone="historico_seta", parent=None):
        super().__init__(parent)
        self.setObjectName("cartaoVazio")
        self.setMinimumHeight(80)

        caixa = QLabel()
        caixa.setObjectName("caixaIconeVazio")
        caixa.setFixedSize(56, 56)
        caixa.setAlignment(Qt.AlignCenter)
        caixa.setPixmap(icones.pixmap(icone, styles.COR_TEXTO_FRACO, 26))

        textos = QVBoxLayout()
        textos.setSpacing(2)
        textos.addStretch()
        textos.addWidget(_rotulo(titulo, "tituloVazio"))
        if texto:
            textos.addWidget(_rotulo(texto, "textoVazio"))
        textos.addStretch()

        layout = QHBoxLayout(self)
        layout.setContentsMargins(20, 12, 20, 12)
        layout.setSpacing(24)
        layout.addWidget(caixa)
        layout.addLayout(textos, stretch=1)


class BotaoCaos(QPushButton):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("botaoCaos")
        self.setFixedHeight(50)
        self.setCursor(Qt.PointingHandCursor)
        texto = _rotulo("Surpreenda-me com o Caos", "textoCaos")
        texto.setStyleSheet("color: white; font-size: 14px; font-weight: 700;")
        layout = QHBoxLayout(self)
        layout.setContentsMargins(24, 0, 22, 0)
        layout.setSpacing(12)
        layout.addWidget(_rotulo_icone("brilho", "#ffffff", 20))
        layout.addWidget(texto)
        layout.addSpacing(8)
        layout.addWidget(_rotulo_icone("seta_direita", "#ffffff", 18))
        self.setFixedWidth(layout.sizeHint().width())
        neon.aplicar(self, raio=34, alpha=230)


class _CorpoHome(QWidget):
    """Pinta a paisagem (colinas + mar) atrás do conteúdo da Home e o
    reflexo da lua na água. Quem anima o reflexo é o relógio único de
    efeitos da janela (`avancar`), que repinta só a coluna do reflexo.
    Tema de época não tem paisagem: o fundo dele é o da janela."""

    COM_PAISAGEM = tema.ATUAL == tema.NORMAL and tema.VISUAL.fundo is None and tema.VISUAL.imagem == tema.LUAR

    def _retangulo_paisagem(self):
        altura = min(self.height() * 0.5, 360)
        return QRectF(0, self.height() - altura, self.width(), altura)

    def _x_lua(self):
        janela = self.window()
        if not hasattr(janela, "posicao_lua"):
            return self.width() * 0.8
        return float(self.mapFrom(janela, janela.posicao_lua().toPoint()).x())

    def avancar(self):
        if not self.isVisible() or not self.COM_PAISAGEM:
            return
        self.update(arte.retangulo_reflexo_lua(self._retangulo_paisagem(), self._x_lua()))

    def paintEvent(self, evento):
        opcao = QStyleOption()
        opcao.initFrom(self)
        pintor = QPainter(self)
        self.style().drawPrimitive(QStyle.PE_Widget, opcao, pintor, self)
        if not self.COM_PAISAGEM:
            return
        retangulo = self._retangulo_paisagem()
        arte.pintar_paisagem(pintor, retangulo)
        luar = getattr(self.window(), "_intensidade_luar", 0.0)
        arte.pintar_reflexo_lua(pintor, retangulo, self._x_lua(), time.monotonic(), 0.55 + 0.45 * luar)


class _Secao(QWidget):
    """Título + subtítulo + um slot de conteúdo trocável. Conteúdo que gira
    (`Carrossel`) ganha as setas à direita do título."""

    def __init__(self, titulo, parent=None):
        super().__init__(parent)
        self._subtitulo = _rotulo("", "subtituloSecao")
        self._conteudo = None
        self._layout = QVBoxLayout(self)
        self._layout.setContentsMargins(0, 0, 0, 0)
        self._layout.setSpacing(2)
        self._setas = [botao_icone(f"chevron_{lado}", "botaoPequeno", 32, 16, dica=dica)
                       for lado, dica in (("esquerda", "Anteriores"), ("direita", "Próximos"))]
        for seta, sentido in zip(self._setas, (-1, 1)):
            seta.clicked.connect(lambda _=False, s=sentido: self._conteudo.avancar(s))
            seta.hide()
        linha = QHBoxLayout()
        linha.setSpacing(8)
        linha.addWidget(_rotulo(titulo, "tituloSecao"))
        linha.addStretch()
        for seta in self._setas:
            linha.addWidget(seta, alignment=Qt.AlignBottom)
        self._layout.addLayout(linha)
        self._layout.addWidget(self._subtitulo)
        self._layout.addSpacing(12)

    def definir(self, subtitulo, widget):
        self._subtitulo.setText(subtitulo)
        if self._conteudo is not None:
            self._conteudo.deleteLater()
        self._conteudo = widget
        self._mostrar_setas(False)
        if isinstance(widget, Carrossel):
            widget.gira_mudou.connect(self._mostrar_setas)
            self._mostrar_setas(widget.gira)
        self._layout.addWidget(widget)

    def _mostrar_setas(self, visiveis):
        for seta in self._setas:
            seta.setVisible(visiveis)

    def conteudo(self):
        return self._conteudo


class ViewInicio(QWidget):
    """Equivalente à Home do Spotify, alimentada pela inteligência do ECHO."""

    def __init__(self, ao_tocar, ao_abrir_playlist, ao_iniciar_caos, ao_tocar_playlist, ao_abrir_retrospectiva=None):
        super().__init__()
        self._ao_tocar = ao_tocar
        self._ao_abrir_retrospectiva = ao_abrir_retrospectiva
        self._ao_abrir_playlist = ao_abrir_playlist
        self._ao_iniciar_caos = ao_iniciar_caos
        self._ao_tocar_playlist = ao_tocar_playlist
        self._worker = None
        self._carregado = False
        self._sem_echo = False
        self._atalhos = []
        self._colunas = 0
        self._recentes = None  # as curtidas à mostra na fileira
        self._redescobertas = []  # do ECHO; completam as curtidas esquecidas
        self._inicio_mixes = random.randrange(100)  # cada abertura começa num mix diferente

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        corpo = _CorpoHome()
        self._corpo = corpo
        corpo.setObjectName("homeBody")
        corpo.setAttribute(Qt.WA_StyledBackground, True)
        layout = QVBoxLayout(corpo)
        layout.setContentsMargins(32, 4, 32, 28)
        layout.setSpacing(18)

        cabecalho = QVBoxLayout()
        cabecalho.setSpacing(0)
        cabecalho.addWidget(_rotulo(self._saudacao(), "tituloHome"))
        cabecalho.addWidget(_rotulo("Que tal continuar ouvindo algo incrível?", "subtituloHome"))
        layout.addLayout(cabecalho)

        self._grade_atalhos = QGridLayout()
        self._grade_atalhos.setHorizontalSpacing(18)
        self._grade_atalhos.setVerticalSpacing(18)
        layout.addLayout(self._grade_atalhos)

        self._secao_recentes = _Secao("Curtidas recentemente")
        layout.addWidget(self._secao_recentes)
        self._secao_mixes = _Secao("Seus mixes")
        layout.addWidget(self._secao_mixes)
        self._secao_feito = _Secao("Feito para você")
        layout.addWidget(self._secao_feito)
        self._secao_voltar = _Secao("Vale ouvir de novo")
        layout.addWidget(self._secao_voltar)

        botao_caos = BotaoCaos()
        botao_caos.clicked.connect(self._ao_iniciar_caos)
        layout.addSpacing(4)
        layout.addWidget(botao_caos)
        layout.addStretch()

        scroll.setWidget(corpo)
        raiz = QVBoxLayout(self)
        raiz.setContentsMargins(0, 0, 0, 0)
        raiz.addWidget(scroll)

    @staticmethod
    def _saudacao():
        hora = datetime.now().hour
        if hora < 12:
            return "Bom dia"
        if hora < 18:
            return "Boa tarde"
        return "Boa noite"

    def _preencher_atalhos(self):
        while self._grade_atalhos.count():
            item = self._grade_atalhos.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        # Não Curtidas fica só na barra lateral: ninguém abre o Início atrás dela.
        curtidas = playlists_mod.NOME_PLAYLIST_CURTIDAS
        automaticas = (curtidas, playlists_mod.NOME_PLAYLIST_NAO_CURTIDAS)
        nomes = [curtidas] + [pl["nome"] for pl in playlists_mod.listar() if pl["nome"] not in automaticas]
        ano = self._ano_da_retrospectiva()
        atalhos = []
        for nome in nomes[:LIMITE_ATALHOS - (ano is not None)]:
            faixas = playlists_mod.obter_faixas(nome)
            atalhos.append(LinhaAtalho(
                nome, f"{len(faixas)} músicas", faixas=faixas,
                ao_abrir=lambda n=nome: self._ao_abrir_playlist(n), ao_tocar=lambda n=nome: self._ao_tocar_playlist(n),
            ))
        if ano is not None:
            atalhos.append(LinhaAtalho(
                f"Retrospectiva {ano}", "Seu ano em música", icone="brilho",
                ao_abrir=lambda: self._ao_abrir_retrospectiva(ano),
            ))
        self._atalhos = atalhos
        self._distribuir_atalhos(self._colunas_de_atalhos())

    def _colunas_de_atalhos(self):
        return max(1, min(3, len(self._atalhos), self.width() // LARGURA_ATALHO))

    def _distribuir_atalhos(self, colunas):
        self._colunas = colunas
        for indice, atalho in enumerate(self._atalhos):
            self._grade_atalhos.addWidget(atalho, indice // colunas, indice % colunas)
        for coluna in range(3):
            self._grade_atalhos.setColumnStretch(coluna, 1 if coluna < colunas else 0)

    def resizeEvent(self, evento):
        super().resizeEvent(evento)
        colunas = self._colunas_de_atalhos()
        if colunas != self._colunas:
            self._distribuir_atalhos(colunas)

    def _ano_da_retrospectiva(self):
        """O ano do atalho: só em dezembro e janeiro, e só se teve música."""
        ano = retro_mod.ano_em_destaque()
        if ano is None or self._ao_abrir_retrospectiva is None or ano not in retro_mod.anos_disponiveis():
            return None
        return ano

    def atualizar_mixes(self):
        """Seus mixes num carrossel que gira sozinho; some enquanto não
        houver nenhum."""
        mixes = mixes_mod.listar()
        self._secao_mixes.setVisible(bool(mixes))
        if not mixes:
            return
        atual = self._secao_mixes.conteudo()
        if atual is not None:
            self._inicio_mixes = atual.inicio  # refeitos com a tela aberta: continua de onde estava
        cartoes = [
            CartaoPlaylist(
                mix["nome"], mix["nome"], mix["quantidade"],
                ao_abrir=self._ao_abrir_playlist, ao_tocar=self._ao_tocar_playlist,
                foto=capas.foto_em_cache(mix["capa"]) if mix.get("capa") else None,
            )
            for mix in mixes
        ]
        self._secao_mixes.definir("Feitos para você.", Carrossel(
            cartoes, LARGURA_CARTAO_MIX, esticar=True, automatico=True, inicio=self._inicio_mixes))

    def _fileira(self, faixas, origem):
        def tocar(faixa):
            self._ao_tocar(faixa["titulo"], faixa["artista"], origem=origem)

        return Carrossel([CartaoFaixa(faixa, tocar) for faixa in faixas[:LIMITE_CARTOES_FAIXA]], CartaoFaixa.LADO + 16, espaco=10)

    def _mostrar_feito(self, faixas):
        # ECHO no ar e sem sugestão nova: a seção some, em vez de dizer que ele caiu.
        self._secao_feito.setVisible(bool(faixas) or self._sem_echo)
        if faixas:
            self._secao_feito.definir("Selecionadas pelo ECHO a partir do que você curte.", self._fileira(faixas, "descoberta"))
            return
        if not self._sem_echo:
            return
        self._secao_feito.definir(
            "O ECHO está offline, mas suas playlists continuam disponíveis.",
            CartaoDestaque(
                "Continue ouvindo", "ECHO offline",
                "Suas playlists continuam disponíveis, mesmo sem ele.",
                ao_tocar=lambda: self._ao_tocar_playlist(playlists_mod.NOME_PLAYLIST_CURTIDAS),
            ),
        )

    def atualizar_curtidas(self):
        """A playlist guarda as curtidas na ordem em que chegaram: as mais
        novas estão no fim. Voto em outra música não refaz a fileira."""
        curtidas = playlists_mod.obter_faixas(playlists_mod.NOME_PLAYLIST_CURTIDAS)
        recentes = curtidas[:-LIMITE_CARTOES_FAIXA - 1:-1]
        if recentes == self._recentes:
            return
        self._recentes = recentes
        self._secao_recentes.setVisible(bool(recentes))
        if recentes:
            self._secao_recentes.definir("As últimas que você curtiu.", self._fileira(
                recentes, f"playlist:{playlists_mod.NOME_PLAYLIST_CURTIDAS}"))

    def _mostrar_historico(self):
        """As esquecidas saem do histórico e das curtidas do próprio SIREN; o
        que o ECHO redescobrir entra na frente."""
        historico = historico_mod.carregar()
        curtidas = playlists_mod.obter_faixas(playlists_mod.NOME_PLAYLIST_CURTIDAS)
        juntas = {tabela_mod.chave_faixa(f): f for f in
                  self._redescobertas + historico_mod.curtidas_esquecidas(curtidas, historico, limite=LIMITE_CARTOES_FAIXA)}
        self._secao_voltar.setVisible(bool(juntas))
        if juntas:
            self._secao_voltar.definir("Curtidas que não tocam há mais de dois meses.",
                                       self._fileira(list(juntas.values()), "redescoberta"))

    def atualizar(self):
        self._preencher_atalhos()
        self.atualizar_curtidas()
        self._mostrar_historico()
        self.atualizar_mixes()
        self._consultar_echo()

    def _consultar_echo(self):
        if self._worker is not None and self._worker.isRunning():
            return
        if self._carregado:
            return
        self._secao_feito.definir("Consultando o ECHO…", CartaoVazio("Buscando novidades no ECHO…", "", icone="descoberta"))
        worker = _CarregarInicioWorker(self)
        worker.concluido.connect(
            lambda respondeu, em_alta, antigas, w=worker: self._concluir(w, respondeu, em_alta, antigas))
        worker.finished.connect(lambda w=worker: self._finalizar(w))
        self._worker = worker
        worker.start()

    def avancar_efeitos(self):
        self._corpo.avancar()

    def carregando(self):
        """Consultando o ECHO agora? A janela usa pra pulsar o sonar."""
        return self._worker is not None and self._worker.isRunning()

    def atualizar_biblioteca(self):
        """Atualiza apenas os atalhos locais, sem refazer chamadas ao ECHO."""
        self._preencher_atalhos()

    def sem_echo(self):
        """A última consulta encontrou o ECHO fora do ar?"""
        return self._sem_echo

    def echo_respondeu(self):
        """O indicador da sidebar achou o ECHO: refaz a consulta que falhou."""
        if self._sem_echo:
            self._consultar_echo()

    def _concluir(self, worker, respondeu, em_alta, redescobertas):
        if worker is not self._worker:
            return
        self._carregado = respondeu
        self._sem_echo = not respondeu
        self._mostrar_feito(em_alta)
        if redescobertas:
            self._redescobertas = redescobertas
            self._mostrar_historico()

    def _finalizar(self, worker):
        if worker is self._worker:
            self._worker = None
        worker.deleteLater()
