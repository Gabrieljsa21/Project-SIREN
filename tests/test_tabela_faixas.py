# -*- coding: utf-8 -*-
"""Tabela comum das listas (0.15.0): colunas escolhidas por tela, ordem por
cabeçalho, filtro e textos das colunas."""
import re
import threading
import time

import pytest
from PySide6.QtGui import QPalette
from PySide6.QtWidgets import QApplication, QTableWidget, QWidget

from siren.core import cache_faixas as cache_mod
from siren.core import config as config_mod
from siren.ui.full import styles
from siren.ui.full import tabela_faixas as tabela_mod
from siren.ui.full.views.artistas import ViewArtistas

_APP = QApplication.instance() or QApplication([])


def _faixas():
    return [
        {"titulo": "Numb", "artista": "Linkin Park", "visualizacoes": 2_400_000_000, "duracao": 187},
        {"titulo": "Faint", "artista": "Linkin Park", "visualizacoes": 780_000_000, "duracao": 162},
        {"titulo": "Sem dados", "artista": "Linkin Park"},
    ]


def _tabela(**opcoes):
    padrao = dict(chave_config="teste_colunas", disponiveis=("album", "visualizacoes", "origem", "duracao"),
                  padrao=("visualizacoes", "duracao"), youtube="nunca")
    padrao.update(opcoes)
    return tabela_mod.TabelaFaixas(padrao.pop("chave_config"), padrao.pop("disponiveis"), padrao.pop("padrao"), **padrao)


def _coluna(tabela, chave):
    indice = tabela.colunas().index(chave)
    return [tabela.item(linha, indice).text() for linha in range(tabela.rowCount())]


def test_origem_do_radio_do_mix_aparece_legivel():
    assert tabela_mod.descrever_origem("caos:Mix Linkin Park") == "Rádio · Mix Linkin Park"
    assert tabela_mod.descrever_origem("playlist:Treino") == "Playlist · Treino"
    assert tabela_mod.descrever_origem("caos") == "Caos"
    assert tabela_mod.descrever_origem(None) == "Adicionada por você"


def test_colunas_padrao_e_escolha_salva_valem_para_as_tabelas_da_mesma_tela():
    primeira, segunda = _tabela(), _tabela()
    assert primeira.colunas() == ["numero", "titulo", "visualizacoes", "duracao", "acoes"]

    primeira.alternar_coluna("album", True)
    primeira.alternar_coluna("duracao", False)

    assert config_mod.obter("teste_colunas") == ["album", "visualizacoes"]
    assert segunda.colunas() == ["numero", "titulo", "album", "visualizacoes", "acoes"]
    assert _tabela().colunas() == ["numero", "titulo", "album", "visualizacoes", "acoes"]
    assert _tabela(chave_config="outra_tela").colunas() == ["numero", "titulo", "visualizacoes", "duracao", "acoes"]


def test_acoes_ficam_na_ultima_coluna_so_quando_a_tela_tem():
    assert _tabela(acoes=lambda faixa, linha: [], largura_acoes=80).colunas()[-1] == "acoes"
    # Sem botões de linha, a última coluna fica só com o botão de colunas no cabeçalho.
    tabela = _tabela()
    assert tabela.colunas()[-1] == "acoes"
    assert tabela.columnWidth(len(tabela.colunas()) - 1) == tabela_mod.LARGURA_CANTO
    assert tabela.botao_colunas.parent() is tabela.horizontalHeader()


def test_cabecalho_ordena_e_o_numero_guarda_a_posicao_original():
    tabela = _tabela(ordenavel=True)
    tabela.mostrar(_faixas())
    indice = tabela.colunas().index("visualizacoes")

    tabela._ao_clicar_cabecalho(indice)  # números grandes primeiro
    assert [f["titulo"] for f in tabela.faixas()] == ["Numb", "Faint", "Sem dados"]
    tabela._ao_clicar_cabecalho(indice)  # inverte; sem dado continua no fim
    assert [f["titulo"] for f in tabela.faixas()] == ["Faint", "Numb", "Sem dados"]
    assert _coluna(tabela, "numero") == ["2", "1", "3"]
    assert _coluna(tabela, "visualizacoes") == ["780 mi", "2,4 bi", "-"]

    tabela._ao_clicar_cabecalho(0)  # "#" volta à ordem original
    assert [f["titulo"] for f in tabela.faixas()] == ["Numb", "Faint", "Sem dados"]


def test_tabela_sem_ordenacao_ignora_o_clique_no_cabecalho():
    tabela = _tabela()
    tabela.mostrar(list(reversed(_faixas())))
    tabela._ao_clicar_cabecalho(tabela.colunas().index("visualizacoes"))
    assert tabela.faixa(0)["titulo"] == "Sem dados"


def test_filtro_esconde_linhas_e_conta_as_que_ficam():
    tabela = _tabela()
    tabela.mostrar(_faixas())
    assert tabela.filtrar(lambda faixa: "a" in faixa["titulo"].lower()) == 2
    assert [tabela.isRowHidden(linha) for linha in range(3)] == [True, False, False]


def test_textos_usam_a_faixa_por_cima_do_cache():
    cache_mod.registrar_youtube("Numb", "Linkin Park", {"visualizacoes": 1, "curtidas": 17_000_000,
                                                         "data": time.mktime((2010, 6, 15, 12, 0, 0, 0, 0, -1))})
    faixa = _faixas()[0]
    assert tabela_mod.texto("visualizacoes", faixa) == "2,4 bi"
    assert tabela_mod.texto("curtidas", faixa) == "17 mi"
    assert tabela_mod.texto("data", faixa) == "2010"
    assert tabela_mod.texto("duracao", faixa) == "3:07"
    assert tabela_mod.texto("curtidas", _faixas()[2], aguardando=True) == "…"
    assert tabela_mod.texto("tocada_em", {"tocado_em": "2026-01-02T03:04:05"}) == "02/01 03:04"


def test_fila_mostra_a_origem_do_radio(monkeypatch):
    from siren.core.fila import Fila
    from siren.ui.full.views import fila as fila_mod

    config_mod.definir("fila_colunas", ["origem"])
    fila = Fila()
    fila.adicionar("Figure.09", "Linkin Park", origem="caos:Mix Linkin Park")
    view = fila_mod.ViewFila(fila, ao_tocar=lambda *a, **k: None)
    view.atualizar()
    assert _coluna(view._tabela, "origem") == ["Rádio · Mix Linkin Park"]


def test_painel_de_acoes_le_a_faixa_selecionada_da_tabela():
    from siren.ui.full.widgets import PainelAcoesFaixa

    tabela = _tabela()
    tabela.mostrar(_faixas())
    painel = PainelAcoesFaixa(tabela)
    assert painel._faixa_selecionada() is None
    tabela.selectRow(1)
    assert painel._faixa_selecionada()["titulo"] == "Faint"


def test_menu_de_colunas_marca_e_continua_aberto():
    mudancas = []
    menu = tabela_mod._MenuColunas()
    menu.adicionar("Álbum", False, mudancas.append)
    menu.adicionar("Duração", True, mudancas.append)
    album, duracao = menu.actions()
    assert not album.data() and duracao.data()
    album.trigger()
    duracao.trigger()
    assert mudancas == [True, False]
    assert album.data() and not duracao.data()


def test_linha_ganha_a_capa_do_album(monkeypatch):
    from PySide6.QtCore import QBuffer, QIODevice
    from PySide6.QtGui import QColor, QPixmap

    from siren.integrations import capas as capas_mod

    imagem = QPixmap(8, 8)
    imagem.fill(QColor("red"))
    buffer = QBuffer()
    buffer.open(QIODevice.WriteOnly)
    imagem.save(buffer, "PNG")
    png = bytes(buffer.data())
    # Segura o download até as duas listas pedirem. Prazos folgados: com a
    # máquina carregada, 5 s não bastavam e a capa voltava vazia.
    liberar = threading.Event()
    monkeypatch.setattr(capas_mod, "capa_faixa", lambda titulo, artista: liberar.wait(30) and png)
    monkeypatch.setattr(tabela_mod, "_capas_memoria", {})
    monkeypatch.setattr(tabela_mod, "_capas_pedidas", {})
    # A mesma faixa em duas listas abertas ao mesmo tempo: as duas ganham a capa.
    tabelas = [_tabela(), _tabela()]
    celulas = []
    for tabela in tabelas:
        tabela.resize(800, 400)
        tabela.show()
        tabela.mostrar(_faixas()[:1])
        fim = time.time() + 10
        while tabela.cellWidget(0, 1) is None and time.time() < fim:
            _APP.processEvents()
            time.sleep(0.02)
        celulas.append(tabela.cellWidget(0, 1))
    antes = [c._capa.pixmap().cacheKey() for c in celulas]
    liberar.set()
    fim = time.time() + 20
    while any(c._capa.pixmap().cacheKey() == a for c, a in zip(celulas, antes)) and time.time() < fim:
        _APP.processEvents()
        time.sleep(0.02)
    assert all(c._capa.pixmap().cacheKey() != a for c, a in zip(celulas, antes))
    for tabela in tabelas:
        tabela.hide()


def test_numero_da_linha_ganha_espaco_a_partir_de_mil():
    tabela = _tabela()
    tabela.mostrar([{"titulo": f"M{i}", "artista": "X"} for i in range(1001)])
    assert tabela.item(1000, 0).text() == "1.001"
    assert tabela.columnWidth(0) == tabela_mod.LARGURA_NUMERO_MIL
    tabela.mostrar([{"titulo": "M", "artista": "X"}])
    assert tabela.columnWidth(0) == tabela_mod.LARGURA_NUMERO


@pytest.mark.parametrize("criar", [lambda: ViewArtistas(None), _tabela])
def test_linha_marcada_sem_as_barras_do_windows_11(criar):
    """O estilo do Windows 11 põe em cada célula marcada uma barra na cor de
    destaque da paleta; na plataforma dos testes ele não a desenha."""
    raiz = QWidget()
    raiz.setStyleSheet(styles.QSS)
    widget = criar()
    widget.setParent(raiz)
    tabela = widget if isinstance(widget, QTableWidget) else widget.findChild(QTableWidget)
    tabela.ensurePolished()
    assert tabela.palette().color(QPalette.Accent).alpha() == 0


def test_linha_marcada_e_neutra_em_todo_tema():
    regra = re.search(r"#tabelaFaixas::item:selected \{ background: rgba\((\d+), (\d+), (\d+)", styles.QSS)
    assert len(set(regra.groups())) == 1
