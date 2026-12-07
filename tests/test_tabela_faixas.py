# -*- coding: utf-8 -*-
"""Tabela comum das listas (0.15.0): colunas escolhidas por tela, ordem por
cabeçalho, filtro e textos das colunas."""
import time

from PySide6.QtWidgets import QApplication

from siren.core import cache_faixas as cache_mod
from siren.core import config as config_mod
from siren.ui.full import tabela_faixas as tabela_mod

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
    assert primeira.colunas() == ["numero", "titulo", "visualizacoes", "duracao"]

    primeira.alternar_coluna("album", True)
    primeira.alternar_coluna("duracao", False)

    assert config_mod.obter("teste_colunas") == ["album", "visualizacoes"]
    assert segunda.colunas() == ["numero", "titulo", "album", "visualizacoes"]
    assert _tabela().colunas() == ["numero", "titulo", "album", "visualizacoes"]
    assert _tabela(chave_config="outra_tela").colunas() == ["numero", "titulo", "visualizacoes", "duracao"]


def test_acoes_ficam_na_ultima_coluna_so_quando_a_tela_tem():
    assert _tabela(acoes=lambda faixa, linha: [], largura_acoes=80).colunas()[-1] == "acoes"
    assert "acoes" not in _tabela().colunas()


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
                                                         "data": time.time() - 16 * 365 * 86400})
    faixa = _faixas()[0]
    assert tabela_mod.texto("visualizacoes", faixa) == "2,4 bi"
    assert tabela_mod.texto("curtidas", faixa) == "17 mi"
    assert tabela_mod.texto("data", faixa) == "há 16 anos"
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
