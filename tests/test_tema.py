# -*- coding: utf-8 -*-
"""Temas: data, cores, ajustes do usuário, imagem de fundo e o painel Aparência."""
from datetime import date
from types import SimpleNamespace

import pytest
from PySide6.QtGui import QColor, QPixmap

from siren.core import config as config_mod
from siren.ui.full import main_window as janela_mod
from siren.ui.full import aparencia, styles, tema
from tests.test_controlador import _APP


@pytest.mark.parametrize("dia, esperado", [
    ((2026, 10, 23), "normal"), ((2026, 10, 24), "halloween"), ((2026, 10, 31), "halloween"), ((2026, 11, 1), "normal"),
    ((2026, 12, 1), "natal"), ((2026, 12, 26), "natal"), ((2026, 12, 27), "ano_novo"), ((2027, 1, 2), "ano_novo"),
    ((2027, 1, 3), "normal"),
])
def test_tema_da_epoca(dia, esperado):
    assert tema.em_uso(config_mod.PADRAO, date(*dia)) == esperado


@pytest.mark.parametrize("config, esperado", [
    ({"tema": "automatico"}, "natal"),  # de antes da 0.28.0
    ({"tema": "halloween"}, "halloween"),  # idem: tema fixo não seguia a data
    ({"tema": "normal"}, "normal"),
    ({"tema": "halloween", "tema_sazonal": True}, "natal"),
    ({"tema": "halloween", "tema_sazonal": False}, "halloween"),
    ({"tema": "tema_apagado"}, "natal"),
])
def test_tema_em_uso(config, esperado):
    assert tema.em_uso(config, date(2026, 12, 24)) == esperado


def _visual(chave, **ajuste):
    return tema.visual({"tema_ajustes": {chave: ajuste}}, chave)


def test_normal_nao_muda_nenhuma_cor():
    assert tema.recolorir(styles.QSS, _visual("normal")) == styles.QSS
    assert tema.cor(6, 11, 24, 40) == QColor(6, 11, 24, 40)


@pytest.mark.parametrize("chave", list(tema.TEMAS))
def test_tema_troca_os_azuis_e_preserva_o_resto(chave):
    visual = _visual(chave)
    assert tema.recolorir("#3b82f6 rgba(130, 160, 255, 0.13)", visual) != "#3b82f6 rgba(130, 160, 255, 0.13)"
    fixas = f"#ffffff {styles.COR_LIKE} {styles.COR_OURO} rgba(0, 0, 0, 0.004)"
    assert tema.recolorir(fixas, visual) == fixas
    assert tema.recolorir("rgba(28, 42, 78, 0.70)", visual).endswith(", 0.70)")


def test_destaque_do_usuario_muda_so_o_destaque():
    visual = _visual("normal", destaque="#ff6a2b")
    escolhida = tema.cor(59, 130, 246, visual=visual)
    assert all(abs(a - b) <= 3 for a, b in zip(escolhida.getRgb(), QColor("#ff6a2b").getRgb()))
    assert tema.cor(10, 18, 38, visual=visual) == QColor(10, 18, 38)


def test_fundo_do_usuario_continua_escuro():
    fundo = tema.cor(10, 18, 38, visual=_visual("normal", fundo="#ff0000"))
    assert fundo.red() > fundo.blue() and fundo.lightness() < 40


@pytest.mark.parametrize("codigo", ["#ffffff", "#000000"])
def test_destaque_extremo_nao_some(codigo):
    assert 90 < tema.cor(59, 130, 246, visual=_visual("normal", destaque=codigo)).lightness() < 175


@pytest.mark.parametrize("ajustes", [None, [], {"normal": 3}, {"normal": {"destaque": "azul", "fundo": 7, "imagem": "sumiu"}}])
def test_ajuste_estragado_vale_o_do_tema(ajustes):
    assert tema.visual({"tema_ajustes": ajustes}, "normal") == tema.Visual(None, None, 1.0, tema.LUAR)


def test_imagem_de_fundo_e_opcional(monkeypatch, tmp_path):
    monkeypatch.setattr(tema, "PASTA_FUNDOS", str(tmp_path))
    assert tema.imagem_de_fundo(_visual("natal")) is None
    (tmp_path / "natal.png").write_bytes(b"x")
    assert tema.imagem_de_fundo(_visual("natal")).endswith("natal.png")
    assert tema.imagem_de_fundo(_visual("natal", imagem=tema.LUAR)) is None
    assert tema.imagem_de_fundo(_visual("normal", imagem="natal")).endswith("natal.png")


@pytest.fixture
def painel(monkeypatch):
    """Painel aberto em 24 de dezembro, com o SIREN no visual normal."""
    monkeypatch.setattr(aparencia, "date", SimpleNamespace(today=lambda: date(2026, 12, 24)))
    config_mod.definir("tema", "normal")
    reaberturas = []
    dono = aparencia.QWidget()
    painel = aparencia.PainelAparencia(lambda: reaberturas.append(1), dono)
    painel.reaberturas = reaberturas
    painel.carregar()
    yield painel
    dono.deleteLater()
    _APP.processEvents()


def _escolher(combo, dado):
    combo.setCurrentIndex(combo.findData(dado))
    combo.activated.emit(combo.currentIndex())


def test_painel_so_salva_e_reabre_no_aplicar(painel):
    assert not painel._aplicar.isEnabled()
    _escolher(painel._tema, "halloween")
    assert painel._aplicar.isEnabled() and config_mod.obter("tema") == "normal" and painel.reaberturas == []
    painel._aplicar.click()
    assert config_mod.obter("tema") == "halloween" and painel.reaberturas == [1]


def test_painel_sazonal_manda_no_tema_durante_a_epoca(painel):
    painel._sazonal.setChecked(True)
    assert painel._tema.currentData() == "natal" and not painel._tema.isEnabled() and "26/12" in painel._status.text()
    painel._sazonal.setChecked(False)
    assert painel._tema.currentData() == "normal" and painel._tema.isEnabled() and not painel._aplicar.isEnabled()


def test_painel_guarda_as_cores_por_tema(painel):
    painel._ajustar("destaque", "#ff6a2b")
    _escolher(painel._tema, "natal")
    assert not painel._redefinir["destaque"].isEnabled()
    _escolher(painel._tema, "normal")
    painel._aplicar.click()
    assert config_mod.obter("tema_ajustes") == {"normal": {"destaque": "#ff6a2b"}} and painel.reaberturas == [1]
    painel.carregar()
    painel._redefinir["destaque"].click()
    painel._aplicar.click()
    assert config_mod.obter("tema_ajustes") == {}


def test_painel_nao_reabre_se_a_tela_nao_muda(painel):
    config_mod.definir("tema_ajustes", {"natal": {"destaque": "#ff6a2b"}})
    painel.carregar()
    _escolher(painel._tema, "natal")
    painel._redefinir["destaque"].click()
    _escolher(painel._tema, "normal")
    painel._aplicar.click()
    assert painel.reaberturas == [] and config_mod.obter("tema_ajustes") == {}


def test_paleta_aceita_codigo_com_e_sem_cerquilha(painel):
    seletor, cores = painel._seletor, []
    seletor.escolhida.connect(cores.append)
    for texto in ("FF6A2B", "#22b8cf", "#12", "azul"):
        seletor._digitar(texto)
    assert cores == ["#ff6a2b", "#22b8cf"]
    assert painel._config["tema_ajustes"] == {"normal": {"destaque": "#22b8cf"}}


def test_painel_e_paleta_desenham(painel):
    painel.adjustSize()
    painel._abrir_paleta("fundo")
    for janela in (painel, painel._seletor):
        imagem = janela.grab().toImage()  # o painel Som já abriu sem fundo
        assert imagem.pixelColor(6, imagem.height() // 2).alpha() == 255
    painel._seletor.close()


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
