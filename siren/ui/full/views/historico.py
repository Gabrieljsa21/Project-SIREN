# -*- coding: utf-8 -*-
"""Histórico separado por dia, com busca. As faixas entram na tabela aos
poucos, conforme você rola: a lista inteira passa de milhares de linhas."""
from datetime import date, datetime, timedelta

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QHBoxLayout, QLabel, QLineEdit, QVBoxLayout, QWidget

from siren.core import formato
from siren.core import historico_local as historico_mod
from siren.core.retrospectiva import MESES
from siren.ui.full import faixas as faixas_ui
from siren.ui.full import icones, styles
from siren.ui.full import tabela_faixas as tabela_mod
from siren.ui.full.views.playlists import faixa_combina
from siren.ui.full.widgets import PainelAcoesFaixa

COLUNAS_HISTORICO = ("album", "visualizacoes", "data", "curtidas", "origem", "tocada_em", "duracao")
PADRAO_HISTORICO = ("origem", "tocada_em", "duracao")
LARGURA_ACOES = 90
POR_VEZ = 100
DIAS_SEMANA = ("Segunda", "Terça", "Quarta", "Quinta", "Sexta", "Sábado", "Domingo")


def nome_do_dia(iso, hoje=None):
    """"Hoje", "Ontem", "Sexta" (na última semana) ou "12 de março de 2026"."""
    hoje = hoje or date.today()
    try:
        dia = datetime.fromisoformat(iso).date()
    except (TypeError, ValueError):
        return "Sem data"
    if dia == hoje:
        return "Hoje"
    if dia == hoje - timedelta(days=1):
        return "Ontem"
    if timedelta(0) < hoje - dia < timedelta(days=7):
        return DIAS_SEMANA[dia.weekday()]
    nome = f"{dia.day} de {MESES[dia.month - 1].lower()}"
    return nome if dia.year == hoje.year else f"{nome} de {dia.year}"


def separar_por_dia(faixas, hoje=None):
    """As faixas com uma linha de separador antes de cada dia."""
    linhas, dia_atual = [], None
    for faixa in faixas:
        dia = nome_do_dia(faixa.get("tocado_em"), hoje)
        if dia != dia_atual:
            linhas.append(tabela_mod.separador(dia))
            dia_atual = dia
        linhas.append(faixa)
    return linhas


class ViewHistorico(QWidget):
    def __init__(self, ao_tocar_lista, fila=None, ao_abrir_artista=None, ao_votar=None):
        """`ao_tocar_lista(faixas, origem)`: toca a 1ª e põe o resto na fila.
        `ao_votar(faixa, positivo)`: mesmo caminho dos votos da Fila;
        `positivo=None` tira o voto."""
        super().__init__()
        self._ao_tocar_lista = ao_tocar_lista
        self._historico = []
        self._achadas = []
        self._mostradas = 0

        titulo = QLabel("Histórico")
        titulo.setObjectName("tituloView")
        self._legenda = QLabel("")
        self._legenda.setObjectName("legendaView")
        self._busca = QLineEdit()
        self._busca.setObjectName("buscaGlobal")
        self._busca.setPlaceholderText("Buscar música ou artista")
        self._busca.setClearButtonEnabled(True)
        self._busca.setFixedSize(260, 42)
        self._busca.addAction(icones.icone("busca", styles.COR_TEXTO, 16), QLineEdit.LeadingPosition)
        self._busca.textChanged.connect(self._filtrar)

        self._tabela = tabela_mod.TabelaFaixas(
            "historico_colunas", COLUNAS_HISTORICO, PADRAO_HISTORICO, ao_tocar=self._tocar_linha,
            ao_abrir_artista=ao_abrir_artista, ordenavel=True, largura_acoes=LARGURA_ACOES,
            acoes=(lambda faixa, _linha: faixas_ui.botoes_voto_local(faixa, ao_votar)) if ao_votar is not None else None,
        )
        self._tabela.verticalScrollBar().valueChanged.connect(self._ao_rolar)
        self._vazio = QLabel("")
        self._vazio.setObjectName("legendaView")
        self._vazio.setAlignment(Qt.AlignCenter)

        cabecalho = QHBoxLayout()
        textos = QVBoxLayout()
        textos.setSpacing(4)
        textos.addWidget(titulo)
        textos.addWidget(self._legenda)
        cabecalho.addLayout(textos, stretch=1)
        cabecalho.addWidget(self._busca, alignment=Qt.AlignBottom)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(30, 30, 30, 30)
        layout.setSpacing(10)
        layout.addLayout(cabecalho)
        layout.addWidget(self._tabela, stretch=1)
        layout.addWidget(self._vazio, stretch=1)
        layout.addWidget(PainelAcoesFaixa(self._tabela, fila=fila))

    def _tocar_linha(self, linha, _faixa):
        """Toca o Histórico como playlist, da linha clicada para baixo na
        ordem da tela, sem repetir música."""
        vistas, faixas = set(), []
        for faixa in self._tabela.faixas()[linha:] + self._achadas[self._mostradas:]:
            chave = tabela_mod.chave_faixa(faixa)
            if "separador" not in faixa and chave not in vistas:
                vistas.add(chave)
                faixas.append(faixa)
        self._ao_tocar_lista(faixas, "historico")

    def atualizar(self):
        self._historico = historico_mod.obter_recentes(limite=None)
        self._filtrar(self._busca.text())

    def atualizar_votos(self):
        """A mesma música aparece várias vezes: o voto dado numa linha (ou no
        player) marca as outras."""
        if self.isVisible():
            self._tabela.recriar_widgets()

    def _filtrar(self, texto):
        texto = texto.strip()
        self._achadas = [f for f in self._historico if faixa_combina(f, texto)] if texto else self._historico
        total = formato.numero(len(self._achadas))
        self._legenda.setText(f"{total} {'música' if len(self._achadas) == 1 else 'músicas'}")
        self._vazio.setText("Nada encontrado." if texto else "Nada tocado ainda.")
        self._tabela.setVisible(bool(self._achadas))
        self._vazio.setVisible(not self._achadas)
        self._mostradas = min(POR_VEZ, len(self._achadas))
        self._tabela.verticalScrollBar().setValue(0)
        self._tabela.mostrar(separar_por_dia(self._achadas[:self._mostradas]))

    def _ao_rolar(self, valor):
        barra = self._tabela.verticalScrollBar()
        if not barra.maximum() or valor < barra.maximum() or self._mostradas >= len(self._achadas):
            return
        self._mostradas = min(self._mostradas + POR_VEZ, len(self._achadas))
        self._tabela.mostrar(separar_por_dia(self._achadas[:self._mostradas]))
        barra.setValue(valor)
