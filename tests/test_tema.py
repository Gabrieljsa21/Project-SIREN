# -*- coding: utf-8 -*-
"""Temas: data, cores, ajustes do usuário, imagem de fundo e o painel Aparência."""
from datetime import date

import pytest
from PySide6.QtGui import QColor, QIcon, QPixmap
from PySide6.QtWidgets import QLabel, QTableWidget, QTableWidgetItem, QWidget

from siren.core import config as config_mod
from siren.ui.full import main_window as janela_mod
from siren.ui.full import aparencia, icones, neon, styles, tema, troca_tema
from siren.ui.full.paineis import botao_icone
from tests.test_controlador import _APP


@pytest.mark.parametrize("dia, esperado", [
    ((2026, 10, 23), "normal"), ((2026, 10, 24), "halloween"), ((2026, 10, 31), "halloween"), ((2026, 11, 1), "normal"),
    ((2026, 12, 1), "natal"), ((2026, 12, 26), "natal"), ((2026, 12, 27), "ano_novo"), ((2027, 1, 2), "ano_novo"),
    ((2027, 1, 3), "normal"),
    # Páscoa de 2027: 28 de março; de 2038: 25 de abril, a mais tardia
    ((2027, 2, 4), "normal"), ((2027, 2, 5), "carnaval"), ((2027, 2, 9), "carnaval"), ((2027, 2, 10), "normal"),
    ((2027, 3, 21), "pascoa"), ((2027, 3, 28), "pascoa"), ((2027, 3, 29), "normal"), ((2038, 4, 25), "pascoa"),
    ((2027, 6, 12), "namorados"), ((2027, 6, 13), "junina"), ((2027, 6, 30), "junina"), ((2027, 7, 1), "normal"),
    ((2027, 3, 17), "sao_patricio"), ((2027, 7, 13), "rock"), ((2027, 9, 22), "primavera"), ((2027, 10, 1), "normal"),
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


def test_fim_da_epoca_acompanha_a_data():
    assert [tema.fim_da_epoca(date(*d)) for d in ((2027, 2, 6), (2028, 2, 26), (2026, 12, 30))] == ["9/2", "29/2", "2/1"]


def test_epocas_nao_se_encontram():
    for ano in range(2026, 2050):
        datas = sorted(p for p in (tema.periodo(c, ano) for c in tema.TEMAS) if p)
        assert all(antes[1] < depois[0] for antes, depois in zip(datas, datas[1:]))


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
    vespera = type("Vespera", (date,), {"today": staticmethod(lambda: date(2026, 12, 24))})
    monkeypatch.setattr(aparencia, "date", vespera)
    monkeypatch.setattr(tema, "date", vespera)
    config_mod.definir("tema", "normal")
    for nome in ("ATUAL", "VISUAL"):
        monkeypatch.setattr(tema, nome, getattr(tema, nome))  # volta sozinho no fim
    trocas = []

    def aplicar(config):
        trocas.append(config["tema"])
        tema.definir(config)

    dono = aparencia.QWidget()
    painel = aparencia.PainelAparencia(aplicar, dono)
    painel.trocas = trocas
    painel.carregar()
    yield painel
    dono.deleteLater()
    _APP.processEvents()


def _escolher(combo, dado):
    combo.setCurrentIndex(combo.findData(dado))
    combo.activated.emit(combo.currentIndex())


def test_lista_separa_os_temas_de_epoca(painel):
    combo = painel._tema
    itens = [combo.itemData(i) for i in range(combo.count())]  # separador não tem dado
    normal, ano_todo, epoca = " ".join(i or "|" for i in itens).split(" | ")
    assert normal == "normal"
    assert all(tema.TEMAS[c].inicio is None for c in ano_todo.split()) and all(tema.TEMAS[c].inicio is not None for c in epoca.split())


def test_painel_troca_e_salva_na_hora(painel):
    _escolher(painel._tema, "halloween")
    assert config_mod.obter("tema") == "halloween" and painel.trocas == ["halloween"]


def test_painel_sazonal_manda_no_tema_durante_a_epoca(painel):
    painel._sazonal.setChecked(True)
    assert painel._tema.currentData() == "natal" and not painel._tema.isEnabled() and "26/12" in painel._status.text()
    assert tema.ATUAL == "natal"
    painel._sazonal.setChecked(False)
    assert painel._tema.currentData() == "normal" and painel._tema.isEnabled() and tema.ATUAL == "normal"


def test_painel_guarda_as_cores_por_tema(painel):
    painel._ajustar("destaque", "#ff6a2b")
    _escolher(painel._tema, "natal")
    assert not painel._redefinir["destaque"].isEnabled()
    _escolher(painel._tema, "normal")
    assert config_mod.obter("tema_ajustes") == {"normal": {"destaque": "#ff6a2b"}}
    painel._redefinir["destaque"].click()
    assert config_mod.obter("tema_ajustes") == {}


def test_arrastar_na_paleta_troca_uma_vez_so(painel):
    for codigo in ("#ff0000", "#00ff00", "#ff6a2b"):
        painel._seletor.escolhida.emit(codigo)
    assert painel.trocas == [] and painel._espera.isActive()
    painel._valer()
    assert painel.trocas == ["normal"] and config_mod.obter("tema_ajustes") == {"normal": {"destaque": "#ff6a2b"}}


def test_painel_nao_troca_se_a_tela_nao_muda(painel):
    _escolher(painel._tema, "normal")
    assert painel.trocas == []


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


def test_troca_na_hora_deixa_tudo_como_se_aberto_no_tema():
    """Estilo próprio, ícone, rótulo, brilho e item de tabela guardam a cor de
    quando nasceram: todos têm de acompanhar, na ida e na volta."""
    def montar(pai):
        rotulo = QLabel("x", pai)
        rotulo.setStyleSheet(f"color: {styles.COR_TEXTO_FRACO}; font-size: 12px;")
        botao = botao_icone("fila", "", 30, 16, cor=styles.COR_TEXTO_FRACO, cor_ativa=styles.COR_ACCENT_CLARO)
        botao.setParent(pai)
        neon.aplicar(botao)
        imagem = QLabel(pai)
        icones.no_rotulo(imagem, "volume", styles.COR_ACCENT_CLARO, 20)
        tabela = QTableWidget(1, 1, pai)
        item = QTableWidgetItem("x")
        item.setForeground(QColor(styles.COR_TEXTO_FRACO))
        tabela.setItem(0, 0, item)
        pai.setStyleSheet(styles.QSS)

        def estado():
            icone = botao.icon()
            return (rotulo.styleSheet(), pai.styleSheet(), botao.graphicsEffect().color().name(), item.foreground().color().name(),
                    imagem.pixmap().toImage(), icone.pixmap(16, 16).toImage(), icone.pixmap(16, 16, QIcon.Normal, QIcon.On).toImage())
        return estado

    sazonal = {"tema_sazonal": False}
    aberta = QWidget()
    estado = montar(aberta)
    normal = estado()
    troca_tema.aplicar(aberta, {**sazonal, "tema": "halloween"})
    nascida = QWidget()
    try:
        assert estado() == montar(nascida)() and estado() != normal
        troca_tema.aplicar(aberta, {**sazonal, "tema": "normal", "tema_ajustes": {"normal": {"fundo": "#7a1040"}}})
    finally:
        troca_tema.aplicar(aberta, {**sazonal, "tema": "normal"})
    assert estado() == normal
    for janela in (aberta, nascida):
        janela.deleteLater()
    _APP.processEvents()
