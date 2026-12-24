# -*- coding: utf-8 -*-
"""Temas de época: data, cores, imagem de fundo e a troca pelo botão."""
from datetime import date

import pytest
from PySide6.QtGui import QColor, QPixmap

from siren.core import config as config_mod
from siren.ui.full import main_window as janela_mod
from siren.ui.full import styles, tema
from tests.test_controlador import _APP


@pytest.mark.parametrize("dia, esperado", [
    ((2026, 10, 14), "normal"), ((2026, 10, 15), "halloween"), ((2026, 10, 31), "halloween"), ((2026, 11, 1), "normal"),
    ((2026, 12, 1), "natal"), ((2026, 12, 26), "natal"), ((2026, 12, 27), "ano_novo"), ((2027, 1, 6), "ano_novo"),
    ((2027, 1, 7), "normal"),
])
def test_tema_da_epoca(dia, esperado):
    assert tema.escolhido(tema.AUTOMATICO, date(*dia)) == esperado


def test_opcao_fixa_vale_em_qualquer_data_e_desconhecida_segue_a_data():
    natal = date(2026, 12, 24)
    assert tema.escolhido("halloween", natal) == "halloween"
    assert tema.escolhido(tema.NORMAL, natal) == tema.NORMAL
    assert tema.escolhido("tema_apagado", natal) == "natal"


def test_normal_nao_muda_nenhuma_cor():
    assert tema.recolorir(styles.QSS, tema.NORMAL) == styles.QSS
    assert tema.cor(6, 11, 24, 40) == QColor(6, 11, 24, 40)


@pytest.mark.parametrize("chave", list(tema.TEMAS))
def test_tema_troca_os_azuis_e_preserva_o_resto(chave):
    assert tema.recolorir("#3b82f6 rgba(130, 160, 255, 0.13)", chave) != "#3b82f6 rgba(130, 160, 255, 0.13)"
    fixas = f"#ffffff {styles.COR_LIKE} {styles.COR_OURO} rgba(0, 0, 0, 0.004)"
    assert tema.recolorir(fixas, chave) == fixas
    assert tema.recolorir("rgba(28, 42, 78, 0.70)", chave).endswith(", 0.70)")


def test_imagem_de_fundo_e_opcional(monkeypatch, tmp_path):
    monkeypatch.setattr(tema, "PASTA_FUNDOS", str(tmp_path))
    monkeypatch.setattr(tema, "ATUAL", "natal")
    assert tema.imagem_de_fundo() is None
    (tmp_path / "natal.png").write_bytes(b"x")
    assert tema.imagem_de_fundo().endswith("natal.png")


def test_escolher_tema_so_reabre_quando_muda(monkeypatch):
    trocas = []
    monkeypatch.setattr(janela_mod.mode_switch, "trocar_modo", lambda app, janela, modo: trocas.append(modo))
    janela_mod.FullWindow._escolher_tema(None, tema.NORMAL)
    assert trocas == [] and config_mod.obter("tema") == tema.NORMAL
    janela_mod.FullWindow._escolher_tema(None, "halloween")
    assert trocas == ["full"] and config_mod.obter("tema") == "halloween"


def test_fundo_cobre_a_janela_sem_distorcer():
    class _Janela(janela_mod.QWidget):
        _pintar_fundo_do_tema = janela_mod.FullWindow._pintar_fundo_do_tema

    janela = _Janela()
    janela.resize(300, 200)
    janela._fundo_tema, janela._fundo_pronto = QPixmap(100, 100), None
    janela._fundo_tema.fill(QColor("#112233"))
    alvo = QPixmap(300, 200)
    alvo.fill(QColor("red"))
    pintor = janela_mod.QPainter(alvo)
    janela._pintar_fundo_do_tema(pintor)
    pintor.end()
    imagem = alvo.toImage()
    assert {imagem.pixelColor(*p).name() for p in ((0, 0), (299, 0), (0, 199), (299, 199))} == {"#112233"}
    janela.deleteLater()
    _APP.processEvents()


def test_leque_de_capas_desenha():
    """A variável de um laço já escondeu o módulo `tema` neste widget, e o
    Qt só mostra o erro ao pintar."""
    from siren.ui.full.views import inicio
    inicio._MosaicoCapas().paintEvent(None)
