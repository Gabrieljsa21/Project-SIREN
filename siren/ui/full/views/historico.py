# -*- coding: utf-8 -*-
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QHBoxLayout, QLabel, QVBoxLayout, QWidget

from siren.core import historico_local as historico_mod
from siren.ui.full import tabela_faixas as tabela_mod
from siren.ui.full.widgets import PainelAcoesFaixa

COLUNAS_HISTORICO = ("album", "visualizacoes", "data", "curtidas", "origem", "tocada_em", "duracao")
PADRAO_HISTORICO = ("origem", "tocada_em", "duracao")


class ViewHistorico(QWidget):
    def __init__(self, ao_tocar, fila=None, ao_abrir_artista=None):
        super().__init__()
        self._ao_tocar = ao_tocar

        layout = QVBoxLayout(self)
        layout.setContentsMargins(30, 30, 30, 30)
        layout.setSpacing(10)

        titulo = QLabel("Histórico")
        titulo.setObjectName("tituloView")
        legenda = QLabel("Guardado localmente pelo SIREN, independe do ECHO estar disponível.")
        legenda.setObjectName("legendaView")

        self._tabela = tabela_mod.TabelaFaixas(
            "historico_colunas", COLUNAS_HISTORICO, PADRAO_HISTORICO, ao_tocar=self._tocar_linha,
            ao_abrir_artista=ao_abrir_artista, ordenavel=True,
        )
        self._vazio = QLabel("Nada tocado ainda.")
        self._vazio.setObjectName("legendaView")
        self._vazio.setAlignment(Qt.AlignCenter)

        cabecalho = QHBoxLayout()
        textos = QVBoxLayout()
        textos.setSpacing(4)
        textos.addWidget(titulo)
        textos.addWidget(legenda)
        cabecalho.addLayout(textos, stretch=1)
        cabecalho.addWidget(tabela_mod.botao_colunas(self._tabela), alignment=Qt.AlignBottom)

        layout.addLayout(cabecalho)
        layout.addWidget(self._tabela, stretch=1)
        layout.addWidget(self._vazio, stretch=1)
        layout.addWidget(PainelAcoesFaixa(self._tabela, fila=fila, origem_padrao="historico"))

    def _tocar_linha(self, _linha, faixa):
        self._ao_tocar(faixa["titulo"], faixa["artista"], origem="historico")

    def atualizar(self):
        recentes = historico_mod.obter_recentes(limite=50)
        self._tabela.setVisible(bool(recentes))
        self._vazio.setVisible(not recentes)
        self._tabela.mostrar(recentes)
