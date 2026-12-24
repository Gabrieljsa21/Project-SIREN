# -*- coding: utf-8 -*-
"""Fileira de cartões que gira em círculo, sem barra de rolagem: mostra
quantos cabem na largura, anda pelas setas da seção e, com `automatico`,
sozinha de tempos em tempos (pedido do usuário, 2026-12-24: os mixes da
frente eram sempre os mesmos)."""
from PySide6.QtCore import QEasingCurve, QTimer, QVariantAnimation, Signal
from PySide6.QtWidgets import QWidget

INTERVALO_MS = 9000
DURACAO_MS = 550


class Carrossel(QWidget):
    """`largura_minima`: do cartão, para calcular quantos cabem. `esticar`: os
    cartões crescem para preencher a largura; sem ele, a sobra vira espaço
    entre eles. `inicio`: índice do primeiro cartão à mostra."""

    gira_mudou = Signal(bool)  # há cartões escondidos? (a seção mostra as setas)

    def __init__(self, cartoes, largura_minima, espaco=18, esticar=False, automatico=False, inicio=0, parent=None):
        super().__init__(parent)
        self._cartoes = cartoes
        self._largura_minima = largura_minima
        self._espaco = espaco
        self._esticar = esticar
        self._deslocamento = float(inicio % len(cartoes)) if cartoes else 0.0
        self._visiveis = 1
        self.gira = False
        for cartao in cartoes:
            cartao.setParent(self)
        self.setFixedHeight(max((min(max(c.sizeHint().height(), c.minimumHeight()), c.maximumHeight()) for c in cartoes), default=0))
        self._animacao = QVariantAnimation(self)
        self._animacao.setDuration(DURACAO_MS)
        self._animacao.setEasingCurve(QEasingCurve.InOutCubic)
        self._animacao.valueChanged.connect(self._ir_para)
        self._animacao.finished.connect(lambda: self._ir_para(round(self._deslocamento) % max(1, len(self._cartoes))))
        self._timer = QTimer(self)
        self._timer.setInterval(INTERVALO_MS)
        self._timer.timeout.connect(self._passar)
        if automatico:
            self._timer.start()

    @property
    def inicio(self):
        return round(self._deslocamento) % max(1, len(self._cartoes))

    def avancar(self, sentido=1):
        """Troca a página inteira; depois do último cartão volta ao primeiro."""
        if not self.gira:
            return
        self._animacao.stop()  # `stop` não chega ao `finished`: acerta a posição aqui
        origem = float(round(self._deslocamento))
        self._animacao.setStartValue(origem)
        self._animacao.setEndValue(origem + sentido * self._visiveis)
        self._animacao.start()
        if self._timer.isActive():
            self._timer.start()  # conta o tempo de novo a partir do clique

    def _passar(self):
        if self.isVisible() and not self.window().isMinimized() and not self.underMouse():
            self.avancar()

    def _ir_para(self, deslocamento):
        self._deslocamento = float(deslocamento)
        self._posicionar()

    def _posicionar(self):
        total = len(self._cartoes)
        if not total:
            return
        passo = (self.width() + self._espaco) / self._visiveis
        for indice, cartao in enumerate(self._cartoes):
            posicao = (indice - self._deslocamento) % total if self.gira else indice
            if posicao > total - 1 and self.gira:
                posicao -= total  # saindo pela esquerda
            x = round(posicao * passo)
            if self._esticar:
                cartao.setFixedWidth(int(passo - self._espaco))
            cartao.move(x, 0)
            cartao.setVisible(x < self.width() and x + cartao.width() > 0)

    def resizeEvent(self, evento):
        super().resizeEvent(evento)
        self._visiveis = max(1, (self.width() + self._espaco) // (self._largura_minima + self._espaco))
        gira = len(self._cartoes) > self._visiveis
        if not gira:
            self._animacao.stop()
            self._deslocamento = 0.0
        if gira != self.gira:
            self.gira = gira
            self.gira_mudou.emit(gira)
        self._posicionar()
