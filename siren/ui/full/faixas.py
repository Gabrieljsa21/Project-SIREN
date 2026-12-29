# -*- coding: utf-8 -*-
"""Peças das listas de faixas (`tabela_faixas.py`): célula de título com capa
e artista clicável, botões de ação por linha e os textos de álbum, duração e
dados do YouTube."""
import time

from PySide6.QtCore import QPoint, QRect, QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QLinearGradient, QPainter, QPen, QPixmap
from PySide6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QSizePolicy, QVBoxLayout, QWidget

from siren.core import cache_faixas as cache_mod
from siren.core import formato
from siren.core import playlists as playlists_mod
from siren.ui import dica, kit_qt
from siren.ui.full import arte, icones, styles

LADO_CAPA = 40
ALTURA_LINHA = 58
LARGURA_MINIMA_TITULO = 180  # abaixo disso a tabela ganha barra de rolagem horizontal


class RotuloElidido(QLabel):
    """Corta com "…" quando não cabe, em vez de vazar pra cima da coluna
    vizinha."""

    def __init__(self, texto, estilo=""):
        super().__init__(texto)
        self._completo = texto
        self.setStyleSheet(estilo)
        self.setMinimumWidth(20)
        self.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        self.setToolTip(texto)

    def resizeEvent(self, evento):
        super().resizeEvent(evento)
        self.setText(self.fontMetrics().elidedText(self._completo, Qt.ElideRight, max(0, self.width())))


class RotuloLink(kit_qt.RotuloElidido):
    """Texto clicável (nome do artista): sublinha no hover e emite
    `clicado`, como no Spotify. Sem espaço, termina em "…"."""

    clicado = Signal()

    def __init__(self, texto, cor=styles.COR_TEXTO_FRACO, tamanho=12):
        super().__init__(texto)
        self._cor, self._tamanho = cor, tamanho
        self._estilizar(cor)
        self.setCursor(Qt.PointingHandCursor)
        self.setSizePolicy(QSizePolicy.Maximum, QSizePolicy.Preferred)
        self._ajustar()

    def _ajustar(self):
        super()._ajustar()
        self.setToolTip(f"Abrir {self.text()}" if self.text() else "")

    def _estilizar(self, cor, extra=""):
        self.setStyleSheet(f"font-size: {self._tamanho}px; color: {cor};{extra}")

    def enterEvent(self, evento):
        apagado = getattr(self._cor, "nome", None) == "COR_TEXTO_FRACO"
        self._estilizar(styles.COR_TEXTO if apagado else self._cor, " text-decoration: underline;")
        super().enterEvent(evento)

    def leaveEvent(self, evento):
        self._estilizar(self._cor)
        super().leaveEvent(evento)

    def mousePressEvent(self, evento):
        if evento.button() == Qt.LeftButton:
            evento.accept()
            return
        super().mousePressEvent(evento)

    def mouseReleaseEvent(self, evento):
        if evento.button() == Qt.LeftButton and self.rect().contains(evento.position().toPoint()):
            self.clicado.emit()
            evento.accept()
            return
        super().mouseReleaseEvent(evento)


class CelulaTitulo(QWidget):
    """Capa + título + artista. Com `ao_abrir_artista`, o nome do artista é
    clicável. Só o nome recebe clique: o resto deixa o mouse passar pra
    tabela (arrastar a linha, duplo clique pra tocar)."""

    def __init__(self, faixa, ao_abrir_artista=None, pulada=False):
        super().__init__()
        self._capa = capa = QLabel()
        capa.setFixedSize(LADO_CAPA, LADO_CAPA)
        capa.setPixmap(arte.capa_arredondada("generico", LADO_CAPA, 6, f"{faixa['artista']}::{faixa['titulo']}"))
        capa.setAttribute(Qt.WA_TransparentForMouseEvents, True)

        cor_titulo = styles.COR_TEXTO_FRACO if pulada else styles.COR_TEXTO
        titulo = RotuloElidido(faixa["titulo"], f"font-size: 14px; color: {cor_titulo};")
        titulo.setAttribute(Qt.WA_TransparentForMouseEvents, True)

        linha_artista = QHBoxLayout()
        linha_artista.setSpacing(0)
        if ao_abrir_artista is not None:
            artista = RotuloLink(faixa["artista"])
            artista.clicado.connect(lambda: ao_abrir_artista(faixa["artista"]))
        else:
            artista = kit_qt.RotuloElidido(faixa["artista"])
            artista.setStyleSheet(f"font-size: 12px; color: {styles.COR_TEXTO_FRACO};")
            artista.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        linha_artista.addWidget(artista)
        if pulada:
            aviso = QLabel("  ·  não curtida, será pulada")
            aviso.setStyleSheet(f"font-size: 12px; color: {styles.COR_TEXTO_FRACO};")
            aviso.setAttribute(Qt.WA_TransparentForMouseEvents, True)
            linha_artista.addWidget(aviso)
        linha_artista.addStretch()

        textos = QVBoxLayout()
        textos.setSpacing(1)
        textos.addStretch()
        textos.addWidget(titulo)
        textos.addLayout(linha_artista)
        textos.addStretch()

        layout = QHBoxLayout(self)
        layout.setContentsMargins(4, 0, 8, 0)
        layout.setSpacing(12)
        layout.addWidget(capa)
        layout.addLayout(textos, stretch=1)

    def definir_capa(self, dados):
        """Troca a capa desenhada pela do álbum (bytes de imagem)."""
        imagem = QPixmap()
        if dados and imagem.loadFromData(dados):
            self._capa.setPixmap(arte.recortar_quadrado_arredondado(imagem, LADO_CAPA, 6))


def botao_acao(nome_icone, dica, cor=styles.COR_TEXTO_FRACO, icone_ativo=None):
    botao = QPushButton()
    botao.setObjectName("botaoAcaoLinha")
    botao.setFixedSize(30, 30)
    botao.setIconSize(QSize(16, 16))
    botao.setCursor(Qt.PointingHandCursor)
    botao.setToolTip(dica)
    if icone_ativo is not None:
        botao.setIcon(icones.icone_de(icones.pixmap(nome_icone, cor, 16), icone_ativo))
        botao.setCheckable(True)
    else:
        botao.setIcon(icones.icone(nome_icone, cor, 16))
    return botao


# Botão do dado: ícone, cores e dica de cada modo da fila. Com duas cores, uma
# passa para a outra. Ficam fora da paleta de `styles`, que muda com o tema:
# cada modo tem de ser reconhecido sempre pela mesma cor.
DOURADO, ROSA = "#f0b93a", "#f43f7a"
MODO_FILA = {
    "novas": ("dado", (DOURADO,), "Caos: só novas\nToca músicas em que você ainda não votou."),
    "curtidas": ("dado_curtidas", (ROSA,), "Caos: só curtidas\nSorteia entre as suas Músicas Curtidas."),
    "misto": ("dado_misto", (DOURADO, ROSA),
              "Caos: curtidas e novas\nAlterna as suas curtidas com músicas em que você ainda não votou."),
}


def _pincel_qss(cores, opacidade):
    """Cor lisa, ou o degradê em diagonal das duas."""
    r = [f"rgba({c.red()}, {c.green()}, {c.blue()}, {opacidade})" for c in map(QColor, cores)]
    if len(r) == 1:
        return r[0]
    return f"qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0.2 {r[0]}, stop:0.8 {r[1]})"


class _Anel(QWidget):
    """Contorno redondo por cima do botão. Na borda do QSS, o Qt recomeça o
    degradê a cada trecho e as cores aparecem em pedaços."""

    def __init__(self, botao):
        super().__init__(botao)
        self.cores = ()
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.setFixedSize(botao.size())

    def paintEvent(self, _evento):
        degrade = QLinearGradient(0, 0, self.width(), self.height())
        degrade.setColorAt(0.2, QColor(self.cores[0]))
        degrade.setColorAt(0.8, QColor(self.cores[-1]))
        pintor = QPainter(self)
        pintor.setRenderHint(QPainter.Antialiasing)
        pintor.setPen(QPen(degrade, 1.2))
        pintor.drawEllipse(QRectF(self.rect()).adjusted(0.7, 0.7, -0.7, -0.7))


def ligar_modo_fila(botao, ctrl, tamanho, circulo=False):
    """Botão do dado nas duas janelas: o clique passa ao próximo modo e mostra
    o nome dele. `circulo`: pinta também o fundo e o contorno (Completo)."""
    anel = _Anel(botao) if circulo else None

    def mostrar(modo):
        nome, cores, texto = MODO_FILA[modo]
        botao.setIcon(icones.icone(nome, icones.DEGRADE.join(cores), tamanho))
        botao.setToolTip(texto)
        if anel is not None:
            anel.cores = cores
            anel.update()
            botao.setStyleSheet(
                f"QPushButton {{ background: {_pincel_qss(cores, 0.18)}; border: none; }}"
                f"QPushButton:hover {{ background: {_pincel_qss(cores, 0.30)}; }}")

    def ao_clicar():
        ctrl.alternar_modo_fila()
        dica.mostrar(botao.toolTip(), QRect(botao.mapToGlobal(QPoint(0, 0)), botao.size()))

    mostrar(ctrl.modo_fila)
    ctrl.modo_fila_mudou.connect(mostrar)
    botao.clicked.connect(ao_clicar)


def icone_curtir(tamanho=16, cor_contorno=styles.COR_TEXTO_FRACO):
    """O MESMO coração em todo botão de curtir do SIREN (player do Completo,
    Fila, tela do artista, miniplayer - 2026-09-26, pedido do usuário):
    contorno quando não curtido, cheio e rosa (`COR_LIKE`) quando curtido
    (estado `checked` do botão). Todos chamam o mesmo voto no controlador
    (`curtir`/`votar_faixa`)."""
    return icones.icone_de(icones.pixmap("coracao", cor_contorno, tamanho),
                           icones.pixmap("coracao_cheio", styles.COR_LIKE, tamanho))


def icone_nao_curtir(tamanho=16, cor_contorno=styles.COR_TEXTO_FRACO):
    """O MESMO polegar pra baixo em todo botão de não curtir (mesma ideia de
    `icone_curtir`): cor normal quando não votado, `COR_DISLIKE` quando
    marcado."""
    return icones.icone_de(icones.pixmap("dislike", cor_contorno, tamanho), icones.pixmap("dislike", styles.COR_DISLIKE, tamanho))


def botoes_voto(voto, ao_votar):
    """Par curtir/não curtir, já marcado conforme `voto`."""
    curtir = botao_acao("coracao", "Curtir")
    curtir.setCheckable(True)
    curtir.setIcon(icone_curtir(16))
    curtir.setChecked(voto == "positivo")
    curtir.clicked.connect(lambda _=False: ao_votar("positivo"))
    nao_curtir = botao_acao("dislike", "Não curtir")
    nao_curtir.setCheckable(True)
    nao_curtir.setIcon(icone_nao_curtir(16))
    nao_curtir.setChecked(voto == "negativo")
    nao_curtir.clicked.connect(lambda _=False: ao_votar("negativo"))
    return curtir, nao_curtir


def botoes_voto_local(faixa, ao_votar):
    """Curtir e não curtir pelo voto guardado, para listas em que a faixa não
    traz o voto. `ao_votar(faixa, positivo)`; `None` tira o voto."""
    def atual():
        return playlists_mod.voto_local(faixa["titulo"], faixa["artista"])

    def votar(clicado):
        novo = None if atual() == clicado else clicado  # reclicar no marcado tira o voto (mesma regra da Fila)
        curtir.setChecked(novo == "positivo")
        nao_curtir.setChecked(novo == "negativo")
        ao_votar(faixa, None if novo is None else novo == "positivo")

    curtir, nao_curtir = botoes_voto(atual(), votar)
    return [curtir, nao_curtir]


def texto_album(faixa):
    info = cache_mod.obter(faixa["titulo"], faixa["artista"]) or {}
    return info.get("album") or ("…" if cache_mod.precisa_consultar(faixa["titulo"], faixa["artista"]) else "-")


def texto_duracao(faixa):
    info = cache_mod.obter(faixa["titulo"], faixa["artista"]) or {}
    if info.get("duracao"):
        return cache_mod.formatar_duracao(info["duracao"])
    return "…" if cache_mod.precisa_consultar(faixa["titulo"], faixa["artista"]) else "-"


_UNIDADES_TEMPO = (
    (365 * 86400, "ano", "anos"),
    (30 * 86400, "mês", "meses"),
    (7 * 86400, "semana", "semanas"),
    (86400, "dia", "dias"),
    (3600, "hora", "horas"),
    (60, "minuto", "minutos"),
)


def formatar_contagem(numero):
    """Contagem curta como o YouTube em português: 950, 1,8 mil, 7,4 mi."""
    if numero is None:
        return None
    for base, sufixo in ((1_000_000_000, "bi"), (1_000_000, "mi"), (1_000, "mil")):
        if numero >= base:
            valor = numero / base
            # trunca como o YouTube: 7.492.948 vira "7,4 mi", nunca "7,5 mi"
            valor = int(valor * 10) / 10 if valor < 10 else int(valor)
            return f"{formato.numero(valor, 1, zeros=False)} {sufixo}"
    return str(int(numero))


def formatar_data_relativa(timestamp, agora=None):
    """"há 4 anos", "há 1 mês" - mesma escala do YouTube."""
    if not timestamp:
        return None
    segundos = max(0, (agora or time.time()) - timestamp)
    for tamanho, singular, plural in _UNIDADES_TEMPO:
        if segundos >= tamanho:
            quantidade = int(segundos // tamanho)
            return f"há {quantidade} {singular if quantidade == 1 else plural}"
    return "agora há pouco"


def texto_info_youtube(dados):
    """ "7,4 mi visualizações · há 4 anos · 51 mil curtidas", com o que houver."""
    partes = []
    visualizacoes = formatar_contagem(dados.get("visualizacoes"))
    if visualizacoes:
        partes.append(f"{visualizacoes} visualizações")
    data = formatar_data_relativa(dados.get("data"))
    if data:
        partes.append(data)
    curtidas = formatar_contagem(dados.get("curtidas"))
    if curtidas:
        partes.append(f"{curtidas} curtidas")
    return " · ".join(partes)
