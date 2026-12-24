# -*- coding: utf-8 -*-
"""Widget mostrado antes de ter pai vira uma janela própria do Windows, que
pisca na tela do usuário. Aqui, nenhuma pode aparecer."""
import pytest
from PySide6.QtCore import QBuffer, QEvent, QObject
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import QWidget

from siren.ui.full.views import albuns, retrospectiva
from siren.ui.full.views.artista import CartaoLancamento, GradeCartoes
from tests.test_controlador import _APP


@pytest.fixture
def soltas():
    """Nomes dos widgets que apareceram como janela durante o teste."""
    class _Vigia(QObject):
        nomes = []

        def eventFilter(self, objeto, evento):
            if evento.type() == QEvent.Show and isinstance(objeto, QWidget) and objeto.isWindow():
                self.nomes.append(type(objeto).__name__)
            return False

    vigia = _Vigia()
    vigia.nomes = []
    _APP.installEventFilter(vigia)
    yield vigia.nomes
    _APP.removeEventFilter(vigia)


def test_grade_de_cartoes(soltas):
    grade = GradeCartoes()
    cartoes = [CartaoLancamento({"id": n, "titulo": "T", "tipo": "album", "ano": 2020}, print) for n in range(9)]
    grade.resize(400, 300)
    grade.definir(cartoes)
    a_mostra = grade.colunas()
    assert [c.isHidden() for c in cartoes] == [n >= a_mostra for n in range(9)]
    grade.alternar()
    assert not any(c.isHidden() for c in cartoes) and soltas == []
    grade.deleteLater()
    _APP.processEvents()


def test_tela_albuns(soltas, monkeypatch):
    monkeypatch.setattr(albuns.ViewAlbuns, "_carregar_capas", lambda *_: None)
    view = albuns.ViewAlbuns(print)
    view._mostrar([{"titulo": f"Álbum {n}", "artista": "A", "ano": 2020, "faixas": []} for n in range(5)])
    assert len(view._cartoes) == 5 and soltas == []
    view.deleteLater()
    _APP.processEvents()


def test_albuns_da_retrospectiva(soltas):
    capa = QPixmap(8, 8)
    capa.fill("red")
    dados = QBuffer()
    capa.save(dados, "PNG")
    view = retrospectiva.ViewRetrospectiva(print, print)
    faixa = {"titulo": "T", "artista": "A"}
    tela = view._tela_albuns([{"album": "X", "artista": "A", "minutos": 10, "faixa": faixa}], {("T", "A"): bytes(dados.data())})
    imagem = tela.findChild(retrospectiva._Imagem)
    assert not imagem.isHidden() and soltas == []
    for widget in (tela, view):
        widget.deleteLater()
    _APP.processEvents()
