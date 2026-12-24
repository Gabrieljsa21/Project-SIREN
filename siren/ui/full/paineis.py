# -*- coding: utf-8 -*-
"""Peças da moldura do Modo Completo usadas pela janela, pela sidebar e pela
barra do player: o painel de vidro e os botões de ícone."""
from PySide6.QtCore import QPointF, QRectF, QSize, Qt
from PySide6.QtGui import QConicalGradient, QPainter, QPen, QRegion
from PySide6.QtWidgets import QFrame, QPushButton, QStyle, QStyleOption

from siren.ui.full import icones, styles, tema


class PainelVidro(QFrame):
    """Painel translúcido (sidebar/conteúdo/player) cuja borda ondula como
    luz filtrada pela superfície da água (cáusticas): manchas de luz que
    percorrem a aresta devagar. A janela chama `avancar` a ~10 fps e só a
    faixa da borda é repintada."""

    RAIO_CANTO = 16
    ESPESSURA_FAIXA = 3

    def __init__(self, parent=None):
        super().__init__(parent)
        self._angulo = 0.0

    def avancar(self, angulo):
        self._angulo = angulo
        faixa = QRegion(self.rect()).subtracted(QRegion(self.rect().adjusted(
            self.ESPESSURA_FAIXA, self.ESPESSURA_FAIXA, -self.ESPESSURA_FAIXA, -self.ESPESSURA_FAIXA,
        )))
        self.update(faixa)

    def paintEvent(self, evento):
        super().paintEvent(evento)
        gradiente = QConicalGradient(QPointF(self.rect().center()), self._angulo)
        for posicao, alpha in ((0, 150), (0.1, 18), (0.27, 95), (0.4, 14), (0.58, 125), (0.74, 20), (0.88, 80), (1, 150)):
            gradiente.setColorAt(posicao, tema.cor(150, 225, 255, alpha))
        pintor = QPainter(self)
        pintor.setRenderHint(QPainter.Antialiasing)
        pintor.setPen(QPen(gradiente, 1.3))
        pintor.setBrush(Qt.NoBrush)
        pintor.drawRoundedRect(QRectF(self.rect()).adjusted(0.7, 0.7, -0.7, -0.7), self.RAIO_CANTO, self.RAIO_CANTO)


def botao_icone(nome_icone, nome_objeto, tamanho, tamanho_icone, cor=styles.COR_TEXTO, cor_ativa=None, dica=""):
    botao = QPushButton()
    botao.setObjectName(nome_objeto)
    botao.setIcon(icones.icone(nome_icone, cor, tamanho_icone, cor_ativa=cor_ativa))
    botao.setIconSize(QSize(tamanho_icone, tamanho_icone))
    botao.setFixedSize(tamanho, tamanho)
    botao.setCursor(Qt.PointingHandCursor)
    if dica:
        botao.setToolTip(dica)
    return botao


def botao_texto_icone(texto, nome_icone, nome_objeto, cor_icone=styles.COR_TEXTO, tamanho_icone=18):
    botao = QPushButton(f"  {texto}")
    botao.setObjectName(nome_objeto)
    botao.setIcon(icones.icone(nome_icone, cor_icone, tamanho_icone))
    botao.setIconSize(QSize(tamanho_icone, tamanho_icone))
    botao.setCursor(Qt.PointingHandCursor)
    return botao


class PainelFlutuante(QFrame):
    """Janelinha que abre por um botão e fecha ao clicar fora (Som,
    Aparência)."""

    def __init__(self, largura, parent=None):
        super().__init__(parent, Qt.Popup | Qt.FramelessWindowHint | Qt.NoDropShadowWindowHint)
        self.setObjectName("painelFlutuante")
        self.setStyleSheet(styles.QSS)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setFixedWidth(largura)

    def paintEvent(self, _evento):
        # Janela translúcida não pinta sozinha o fundo do QSS.
        opcao = QStyleOption()
        opcao.initFrom(self)
        self.style().drawPrimitive(QStyle.PE_Widget, opcao, QPainter(self), self)
