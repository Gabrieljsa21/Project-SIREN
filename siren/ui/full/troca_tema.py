# -*- coding: utf-8 -*-
"""Troca o tema com a janela aberta: muda a paleta e atualiza de uma vez o que
já está na tela. O que é pintado com `tema.cor` ou `styles.COR_*` na hora só
precisa repintar; folha de estilo, ícone, brilho e cor de item guardam o valor
antigo e são refeitos aqui."""
import re

from PySide6.QtGui import QAction, QColor
from PySide6.QtWidgets import QAbstractButton, QGraphicsDropShadowEffect, QListWidget, QTableWidget, QWidget

from siren.ui.full import icones, styles, tema

_COR_MARCADA = re.compile(r"(?:#[0-9a-fA-F]{6}|rgba?\([^)]*\))/\*(COR_\w+)\*/")


def _rgb(texto):
    return QColor(texto).rgb()


def aplicar(janela, config):
    qss_antigo = styles.QSS
    nomes = [n for n in vars(styles) if n.startswith("COR_") and str(getattr(styles, n)).startswith("#")]
    antigas = {n: _rgb(str(getattr(styles, n))) for n in nomes}
    tema.definir(config)
    styles.atualizar()
    novas = {}
    for nome in nomes:
        novas.setdefault(antigas[nome], QColor(str(getattr(styles, nome))))

    janela.setUpdatesEnabled(False)
    try:
        for widget in [janela, *janela.findChildren(QWidget)]:
            _estilo(widget, qss_antigo)
            _imagem(widget)
            _brilho(widget, novas)
            if isinstance(widget, (QTableWidget, QListWidget)):
                _itens(widget, novas)
        for acao in janela.findChildren(QAction):
            _icone(acao)
    finally:
        janela.setUpdatesEnabled(True)


def _estilo(widget, qss_antigo):
    folha = widget.styleSheet()
    if not folha:
        return
    nova = _COR_MARCADA.sub(lambda m: f"{getattr(styles, m[1])}", folha.replace(qss_antigo, styles.QSS))
    if nova != folha:
        widget.setStyleSheet(nova)


def _icone(dono):
    novo = icones.renovar(dono.icon())
    if novo is not None:
        dono.setIcon(novo)


def _imagem(widget):
    if isinstance(widget, QAbstractButton):
        _icone(widget)
    elif hasattr(widget, "receita_do_icone"):
        desenho, opcoes = widget.receita_do_icone
        icones.no_rotulo(widget, *desenho, **opcoes)


def _brilho(widget, novas):
    efeito = widget.graphicsEffect()
    if isinstance(efeito, QGraphicsDropShadowEffect):
        nova = novas.get(_rgb(efeito.color().name()))
        if nova is not None:
            nova = QColor(nova)
            nova.setAlpha(efeito.color().alpha())
            efeito.setColor(nova)


def _itens(lista, novas):
    if isinstance(lista, QTableWidget):
        itens = (lista.item(i, j) for i in range(lista.rowCount()) for j in range(lista.columnCount()))
    else:
        itens = (lista.item(i) for i in range(lista.count()))
    # Um aviso por item reordenaria a tabela e custaria mais que a troca toda;
    # basta repintar no fim.
    modelo = lista.model()
    modelo.blockSignals(True)
    for item in itens:
        if item is None:
            continue
        pincel = item.foreground()
        nova = novas.get(pincel.color().rgb()) if pincel.style() else None
        if nova is not None:
            item.setForeground(nova)
        if not item.icon().isNull():
            _icone(item)
    modelo.blockSignals(False)
    lista.viewport().update()
