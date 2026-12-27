# -*- coding: utf-8 -*-
"""Temas: data, cores, ajustes do usuário, imagem de fundo e o painel Aparência."""
from datetime import date

import pytest
from PySide6.QtCore import QSize
from PySide6.QtGui import QColor, QIcon, QImage, QPainter, QPixmap
from PySide6.QtWidgets import QLabel, QTableWidget, QTableWidgetItem, QWidget

from siren.core import config as config_mod
from siren.ui.full import main_window as janela_mod
from siren.ui.full import aparencia, icones, neon, styles, tema, troca_tema
from siren.ui.full.paineis import PainelVidro, botao_icone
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
    return tema.visual({"meus_temas": {"meu_1": {"nome": "x", "base": chave, **ajuste}}}, "meu_1")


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


@pytest.mark.parametrize("salvos", [None, [], {"meu_1": 3}, {"meu_1": {"base": "natal"}}])
def test_tema_do_usuario_estragado_vale_o_normal(salvos):
    config = {"tema": "meu_1", "tema_sazonal": False, "meus_temas": salvos}
    assert tema.em_uso(config, date(2027, 1, 10)) == "normal"
    assert tema.visual(config, "normal") == tema.Visual(None, None, 1.0, tema.LUAR)


def test_ajuste_invalido_vale_o_da_base():
    assert _visual("normal", destaque="azul", fundo=7, imagem="sumiu") == tema.Visual(None, None, 1.0, tema.LUAR)


def test_sazonal_so_manda_durante_a_data():
    config = {"tema": "meu_1", "tema_sazonal": True, "meus_temas": {"meu_1": {"nome": "Praia", "base": "gaia"}}}
    assert [tema.em_uso(config, date(*d)) for d in ((2026, 12, 24), (2027, 1, 10))] == ["natal", "meu_1"]
    assert tema.proxima_epoca(date(2027, 1, 10)) == ("Carnaval", "5/2")
    assert tema.proxima_epoca(date(2026, 11, 1)) == ("Natal", "1/12")


def test_cores_mudadas_em_tema_pronto_viram_tema_do_usuario():
    config = {"tema": "gaia", "tema_sazonal": True, "tema_ajustes": {"gaia": {"destaque": "#ff6a2b"}, "natal": {"fundo": "#7a1040"}, "x": {}}}
    assert tema.converter_ajustes(config)
    assert config["tema"] == "meu_1" and config["tema_sazonal"] is True and "tema_ajustes" not in config
    assert config["meus_temas"] == {
        "meu_1": {"destaque": "#ff6a2b", "base": "gaia", "nome": "GAIA personalizado"},
        "meu_2": {"fundo": "#7a1040", "base": "natal", "nome": "Natal personalizado"}}
    assert not tema.converter_ajustes(config) and not tema.converter_ajustes({"tema": "gaia", "tema_ajustes": {}})


def test_importar_escurece_foto_clara_e_poupa_arte_escura(tmp_path):
    pasta = tmp_path / "fora"
    pasta.mkdir()
    for nome, cor in (("Praia de dia.jpg", "#d0e0f0"), ("noite.png", "#0a0f18")):
        foto = QImage(2400, 1200, QImage.Format_RGB32)
        foto.fill(QColor(cor))
        assert foto.save(str(pasta / nome))
    (pasta / "nota.png").write_text("não é imagem")
    praia, noite = (tema.importar_imagem(str(pasta / n)) for n in ("Praia de dia.jpg", "noite.png"))
    clara, escura = (QImage(tema.imagem_de_fundo(_visual("normal", imagem=c))) for c in (praia, noite))
    assert clara.width() == 1920 and clara.pixelColor(9, 9).lightness() <= tema.MEDIA_MAXIMA + 1
    assert escura.pixelColor(9, 9).name() == "#0a0f18"
    assert tema.imagens()[praia] == "Praia de dia"
    assert tema.importar_imagem(str(pasta / "nota.png")) is None and tema.importar_imagem(str(pasta / "sumiu.png")) is None
    tema.limpar_importadas({"meus_temas": {"meu_1": {"nome": "x", "base": "normal", "imagem": praia}}})
    assert praia in tema.imagens() and noite not in tema.imagens()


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


def _itens(combo):
    return " ".join(combo.itemData(i) or "|" for i in range(combo.count())).split(" | ")  # separador não tem dado


def _criar(painel, nome, **partes):
    painel._mais.click()
    painel._nome.setText(nome)
    painel._nome.textEdited.emit(nome)
    for parte, valor in partes.items():
        painel._ajustar(parte, valor)
    painel._botao_salvar.click()


def test_lista_separa_os_temas_de_epoca(painel):
    normal, ano_todo, epoca = _itens(painel._tema)
    assert normal == "normal"
    assert all(tema.TEMAS[c].inicio is None for c in ano_todo.split()) and all(tema.TEMAS[c].inicio is not None for c in epoca.split())
    _criar(painel, "Praia")
    assert _itens(painel._tema)[1] == "meu_1"


def test_painel_troca_e_salva_na_hora(painel):
    _escolher(painel._tema, "halloween")
    assert config_mod.obter("tema") == "halloween" and painel.trocas == ["halloween"]


def test_painel_abre_so_com_o_essencial(painel):
    assert painel._edicao.isHidden() and painel._lapis.isHidden() and not painel._mais.isHidden()


def test_sazonal_nao_trava_nem_troca_o_tema_padrao(painel):
    painel._sazonal.setChecked(True)
    assert tema.ATUAL == "natal" and painel._tema.currentData() == "normal" and painel._tema.isEnabled()
    assert painel._status.text() == "Natal na tela até 26/12."
    _escolher(painel._tema, "gaia")
    assert config_mod.obter("tema") == "gaia" and tema.ATUAL == "natal"
    painel._sazonal.setChecked(False)
    assert tema.ATUAL == "gaia" and painel._status.isHidden()


def test_criar_tema_mostra_a_previa_e_so_vale_ao_salvar(painel):
    painel._sazonal.setChecked(True)
    painel._mais.click()
    painel._ajustar("destaque", "#ff6a2b")
    assert tema.ATUAL == aparencia.PREVIA and config_mod.obter("meus_temas") == {} and painel._mais.isHidden()
    painel._botao_salvar.click()
    assert config_mod.obter("meus_temas") == {"meu_1": {"base": "normal", "nome": "Meu tema", "destaque": "#ff6a2b"}}
    assert config_mod.obter("tema") == "meu_1" and tema.ATUAL == "natal" and painel._edicao.isHidden() and not painel._lapis.isHidden()


def test_cancelar_e_trocar_de_tema_descartam(painel):
    painel._mais.click()
    painel._ajustar("fundo", "#7a1040")
    painel._cancelar.click()
    assert tema.ATUAL == "normal" and config_mod.obter("meus_temas") == {}
    painel._mais.click()
    _escolher(painel._tema, "gaia")
    assert tema.ATUAL == "gaia" and painel._edicao.isHidden() and config_mod.obter("meus_temas") == {}


def test_fechar_o_painel_guarda_o_rascunho(painel):
    painel.show()
    painel._mais.click()
    painel._ajustar("destaque", "#ff6a2b")
    painel.hide()
    assert tema.ATUAL == "normal"
    painel.carregar()
    painel._reabrir(painel.pos())
    assert tema.ATUAL == aparencia.PREVIA and painel._rascunho["destaque"] == "#ff6a2b"


def test_editar_excluir_e_nome_repetido(painel):
    _criar(painel, "Praia", destaque="#22b8cf")
    _criar(painel, "praia")
    assert [m["nome"] for m in config_mod.obter("meus_temas").values()] == ["Praia", "praia 2"]
    _escolher(painel._tema, "meu_1")
    painel._lapis.click()
    assert painel._nome.text() == "Praia" and not painel._excluir.isHidden()
    painel._ajustar("destaque", "#ff6a2b")
    painel._botao_salvar.click()
    assert config_mod.obter("meus_temas")["meu_1"] == {"nome": "Praia", "base": "normal", "destaque": "#ff6a2b"}
    painel._lapis.click()
    painel._excluir.click()
    assert list(config_mod.obter("meus_temas")) == ["meu_2"] and config_mod.obter("tema") == "normal"


def test_importar_pelo_painel(painel, monkeypatch, tmp_path):
    foto = QImage(80, 50, QImage.Format_RGB32)
    foto.fill(QColor("#101820"))
    foto.save(str(tmp_path / "ferias.png"))
    (tmp_path / "nota.txt").write_text("x")
    escolhido = {}
    monkeypatch.setattr(aparencia.QFileDialog, "getOpenFileName", lambda *_a: (escolhido["arquivo"], ""))
    painel._mais.click()
    for arquivo, status in ((tmp_path / "ferias.png", ""), (tmp_path / "nota.txt", "Esse arquivo não abriu como imagem."), ("", "")):
        escolhido["arquivo"] = str(arquivo)
        painel._importar.click()
        assert painel._imagem.currentText() == "ferias" and painel._status.text() == status
    painel._cancelar.click()
    assert "ferias" not in tema.imagens().values()


def test_arrastar_na_paleta_troca_uma_vez_so(painel):
    painel._mais.click()
    painel.trocas.clear()
    for codigo in ("#ff0000", "#00ff00", "#ff6a2b"):
        painel._seletor.escolhida.emit(codigo)
    assert painel.trocas == [] and painel._espera.isActive()
    painel._pintar_janela()
    assert painel.trocas == [aparencia.PREVIA] and painel._rascunho["destaque"] == "#ff6a2b"


def test_painel_nao_troca_se_a_tela_nao_muda(painel):
    _escolher(painel._tema, "normal")
    assert painel.trocas == []


def test_paleta_aceita_codigo_com_e_sem_cerquilha(painel):
    painel._mais.click()
    seletor, cores = painel._seletor, []
    seletor.escolhida.connect(cores.append)
    for texto in ("FF6A2B", "#22b8cf", "#12", "azul"):
        seletor._digitar(texto)
    assert cores == ["#ff6a2b", "#22b8cf"] and painel._rascunho["destaque"] == "#22b8cf"


def test_painel_e_paleta_desenham_sem_cortar(painel):
    _criar(painel, "W" * 24)
    painel._lapis.click()
    painel.show()
    painel._abrir_paleta("fundo")
    for janela in (painel, painel._seletor):
        imagem = janela.grab().toImage()  # o painel Som já abriu sem fundo
        assert imagem.pixelColor(6, imagem.height() // 2).alpha() == 255
    for botao in (painel._excluir, painel._cancelar, painel._botao_salvar, painel._importar):
        assert botao.mapTo(painel, botao.rect().topRight()).x() < painel.width() - 17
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


@pytest.mark.parametrize("largura, altura", [(300, 100), (100, 300), (160, 90)])
def test_imagem_importada_aparece_inteira(largura, altura):
    """Os quatro cantos da imagem, de cores diferentes, continuam na janela."""
    cores = ("#c00000", "#00c000", "#0000c0", "#c0c000")
    imagem = QPixmap(largura, altura)
    pintor = janela_mod.QPainter(imagem)
    for i, cor in enumerate(cores):
        pintor.fillRect(i % 2 * largura // 2, i // 2 * altura // 2, largura // 2, altura // 2, QColor(cor))
    pintor.end()
    janela = QSize(1600, 900)
    fundo = tema.fundo_da_janela(imagem, janela, inteira=True)
    assert fundo.size() == janela
    escala = min(1600 / largura, 900 / altura)
    dx, dy = largura * escala * 0.44, altura * escala * 0.44  # perto dos cantos da imagem, já fora da borda suave
    pontos = [(800 + sx * dx, 450 + sy * dy) for sy in (-1, 1) for sx in (-1, 1)]
    assert [fundo.toImage().pixelColor(int(x), int(y)).name() for x, y in pontos] == list(cores)
    assert fundo.toImage().pixelColor(0, 0).alpha() == 255


def test_so_a_importada_aparece_inteira():
    assert tema.imagem_inteira(tema.Visual(None, None, 1.0, f"{tema.IMPORTADAS}/praia-1"))
    assert not tema.imagem_inteira(_visual("gaia"))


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
        troca_tema.aplicar(aberta, {**sazonal, "tema": "meu_1", "meus_temas": {"meu_1": {"nome": "x", "base": "normal", "fundo": "#7a1040"}}})
    finally:
        troca_tema.aplicar(aberta, {**sazonal, "tema": "normal"})
    assert estado() == normal
    for janela in (aberta, nascida):
        janela.deleteLater()
    _APP.processEvents()


@pytest.mark.parametrize("chave", ["normal", *tema.TEMAS])
def test_desenho_do_fundo_quase_some_atras_dos_paineis(chave, monkeypatch):
    """Metade branca e metade preta atrás de um painel: a diferença que passa
    não pode disputar com o texto (até a 0.32.3, passava metade)."""
    monkeypatch.setattr(tema, "VISUAL", _visual(chave))
    styles.atualizar()
    try:
        raiz = QWidget()
        raiz.resize(200, 100)
        fundo = QLabel(raiz)
        listras = QPixmap(200, 100)
        listras.fill(QColor("black"))
        pintor = QPainter(listras)
        pintor.fillRect(0, 0, 100, 100, QColor("white"))
        pintor.end()
        fundo.setPixmap(listras)
        painel = PainelVidro(raiz)
        painel.setObjectName("painelConteudo")
        painel.setGeometry(0, 0, 200, 100)
        painel.setStyleSheet(styles.QSS)
        foto = raiz.grab().toImage()
        claro, escuro = foto.pixelColor(50, 50).lightness(), foto.pixelColor(150, 50).lightness()
        assert claro - escuro < 45 and claro < 70
    finally:
        monkeypatch.undo()
        styles.atualizar()
