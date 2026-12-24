# -*- coding: utf-8 -*-
from PySide6.QtGui import QGuiApplication

from tests.test_controlador import _APP  # noqa: F401


def test_nenhum_teste_abre_janela_na_tela():
    assert QGuiApplication.platformName() == "offscreen"
