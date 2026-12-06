# -*- coding: utf-8 -*-
"""Tela Fila, na tabela comum das listas (`ui/full/tabela_faixas.py`).

Colunas fixas: número, título (capa, nome e artista clicável) e ações
(curtir, não curtir, remover). As outras ligam e desligam pelo menu
"Colunas", e a escolha fica em `config.json::fila_colunas`. Arrastar uma
linha muda a posição dela na fila."""
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QHBoxLayout, QLabel, QVBoxLayout, QWidget

from siren.ui.full import faixas as faixas_ui
from siren.ui.full import tabela_faixas as tabela_mod

COLUNAS_FILA = ("album", "visualizacoes", "data", "curtidas", "origem", "adicionada_em", "duracao")
LARGURA_ACOES = 110


class ViewFila(QWidget):
    """Mostra o conteúdo de uma `core.fila.Fila` compartilhada com a janela
    principal - este widget nunca é dono da fila, só a lê/reordena."""

    def __init__(self, fila, ao_tocar, ao_votar=None, ao_abrir_artista=None):
        """`ao_votar(faixa, positivo)`: a janela principal manda o voto pro
        ECHO e pras playlists locais (mesmo caminho dos botões do player).
        `ao_abrir_artista(nome)`: clique no nome do artista."""
        super().__init__()
        self._fila = fila
        self._ao_tocar = ao_tocar
        self._ao_votar = ao_votar

        titulo = QLabel("Fila")
        titulo.setObjectName("tituloView")
        legenda = QLabel("Arraste uma música para mudar a ordem. O ECHO só sugere quem entra; a ordem é sempre sua.")
        legenda.setObjectName("legendaView")

        self._tabela = tabela_mod.TabelaFaixas(
            "fila_colunas", COLUNAS_FILA, (), acoes=self._botoes_linha, largura_acoes=LARGURA_ACOES,
            ao_tocar=self._tocar_linha, ao_abrir_artista=ao_abrir_artista, arrastavel=True, marcar_puladas=True,
        )
        self._tabela.linha_movida.connect(self._mover_para)

        cabecalho = QHBoxLayout()
        textos = QVBoxLayout()
        textos.setSpacing(4)
        textos.addWidget(titulo)
        textos.addWidget(legenda)
        cabecalho.addLayout(textos, stretch=1)
        cabecalho.addWidget(tabela_mod.botao_colunas(self._tabela), alignment=Qt.AlignBottom)

        self._vazia = QLabel("Fila vazia - toque algo de uma playlist ou peça Caos.")
        self._vazia.setObjectName("legendaView")
        self._vazia.setAlignment(Qt.AlignCenter)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(30, 30, 30, 20)
        layout.setSpacing(14)
        layout.addLayout(cabecalho)
        layout.addWidget(self._tabela, stretch=1)
        layout.addWidget(self._vazia, stretch=1)

    def _botoes_linha(self, _faixa, indice):
        botoes = []
        faixa = self._fila.listar()[indice]
        if self._ao_votar is not None:
            botoes += faixas_ui.botoes_voto(faixa.get("voto"), lambda voto, i=indice: self._votar(i, voto))
        remover = faixas_ui.botao_acao("fechar", "Remover da fila")
        remover.clicked.connect(lambda _=False, i=indice: self._remover(i))
        botoes.append(remover)
        return botoes

    def _votar(self, indice, voto):
        faixas = self._fila.listar()
        if not (0 <= indice < len(faixas)):
            self.atualizar()
            return
        if faixas[indice].get("voto") == voto:
            voto = None  # reclicar no botão já marcado tira o voto (2026-10-12)
        self._fila.definir_voto(indice, voto)
        self._ao_votar(faixas[indice], None if voto is None else voto == "positivo")
        self.atualizar()

    def _mover_para(self, origem, destino):
        self._fila.mover_para(origem, destino)
        self.atualizar()

    def _remover(self, indice):
        self._fila.remover(indice)
        self.atualizar()

    def _tocar_linha(self, _linha, faixa):
        self._ao_tocar(faixa["titulo"], faixa["artista"], origem=faixa.get("origem", "fila"))

    def atualizar(self):
        faixas = self._fila.listar()
        self._tabela.setVisible(bool(faixas))
        self._vazia.setVisible(not faixas)
        self._tabela.mostrar(faixas)
