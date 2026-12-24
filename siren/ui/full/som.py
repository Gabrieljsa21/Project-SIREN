# -*- coding: utf-8 -*-
"""Painel Som, aberto pelo botão ao lado do volume: aparelho de saída e
equalizador, com as seis faixas e os ajustes prontos do Spotify."""
from PySide6.QtCore import QPoint, Qt
from PySide6.QtWidgets import QComboBox, QFrame, QGridLayout, QHBoxLayout, QLabel, QSlider, QVBoxLayout

from siren.core import config as config_mod
from siren.playback.player import BANDAS_EQUALIZADOR
from siren.ui.full import styles

INFO_SAIDA = "Onde o SIREN toca. Se o aparelho escolhido não estiver ligado, vale o padrão do Windows."
INFO_EQUALIZADOR = "Arraste para reforçar ou baixar cada faixa. Reforçar uma delas abaixa um pouco o volume geral, para o som não distorcer."
GANHO_MAXIMO = 12  # dB
DESLIGADO, PERSONALIZADO = "Desligado", "Personalizado"
AJUSTES = {
    DESLIGADO: (0, 0, 0, 0, 0, 0),
    "Graves": (6, 4, 1, 0, 0, 0),
    "Agudos": (0, 0, 0, 1, 4, 6),
    "Voz": (-3, -1, 2, 4, 3, 0),
    "Rock": (4, 2, -1, 0, 2, 4),
    "Eletrônica": (5, 3, 0, -1, 2, 4),
    "Acústico": (3, 2, 1, 1, 2, 2),
}
LARGURA = 360


def nome_do_ajuste(ganhos):
    return next((nome for nome, valores in AJUSTES.items() if tuple(ganhos) == valores), PERSONALIZADO)


def _rotulo_banda(hz):
    return f"{hz / 1000:g}k".replace(".", ",") if hz >= 1000 else str(hz)


def criar_info(texto):
    info = QLabel("ⓘ")
    info.setToolTip(texto)
    info.setStyleSheet(f"color: {styles.COR_TEXTO_FRACO}; font-size: 15px;")
    return info


class PainelSom(QFrame):
    def __init__(self, ctrl, parent=None):
        super().__init__(parent, Qt.Popup | Qt.FramelessWindowHint | Qt.NoDropShadowWindowHint)
        self._ctrl = ctrl
        self.setObjectName("painelSom")
        self.setStyleSheet(styles.QSS)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_StyledBackground)
        self.setFixedWidth(LARGURA)

        titulo = QLabel("SOM")
        titulo.setStyleSheet("font-size: 14px; font-weight: 700;")
        self._saida = QComboBox()
        self._saida.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        self._saida.activated.connect(lambda _i: ctrl.definir_saida(self._saida.currentData()))
        self._ajuste = QComboBox()
        self._ajuste.activated.connect(self._escolher_ajuste)

        opcoes = QGridLayout()
        opcoes.setHorizontalSpacing(12)
        opcoes.setVerticalSpacing(10)
        opcoes.setColumnStretch(1, 1)
        for linha, (texto, controle, info) in enumerate((
            ("Saída", self._saida, INFO_SAIDA), ("Equalizador", self._ajuste, INFO_EQUALIZADOR),
        )):
            opcoes.addWidget(QLabel(texto), linha, 0)
            opcoes.addWidget(controle, linha, 1)
            opcoes.addWidget(criar_info(info), linha, 2)

        self._bandas, self._valores = [], []
        bandas = QHBoxLayout()
        bandas.setSpacing(4)
        for hz in BANDAS_EQUALIZADOR:
            banda = QSlider(Qt.Vertical)
            banda.setRange(-GANHO_MAXIMO, GANHO_MAXIMO)
            banda.setFixedHeight(120)
            banda.setCursor(Qt.PointingHandCursor)
            banda.valueChanged.connect(self._mostrar_valores)
            banda.valueChanged.connect(lambda _v, b=banda: b.isSliderDown() or self._aplicar())
            banda.sliderReleased.connect(self._aplicar)  # trocar o filtro a cada passo picotaria o som
            valor, nome = QLabel("0"), QLabel(_rotulo_banda(hz))
            coluna = QVBoxLayout()
            coluna.setSpacing(4)
            for widget in (valor, banda, nome):
                coluna.addWidget(widget, alignment=Qt.AlignHCenter)
            for rotulo in (valor, nome):
                rotulo.setStyleSheet(f"color: {styles.COR_TEXTO_FRACO}; font-size: 11px;")
            bandas.addLayout(coluna, stretch=1)
            self._bandas.append(banda)
            self._valores.append(valor)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 16, 18, 16)
        layout.setSpacing(14)
        layout.addWidget(titulo)
        layout.addLayout(opcoes)
        layout.addLayout(bandas)

    def abrir(self, botao):
        """Acima do botão, com a borda direita alinhada à dele."""
        self._preencher_saidas()
        self._mostrar_ganhos(config_mod.obter("equalizador_ganhos"))
        self.adjustSize()
        canto = botao.mapToGlobal(QPoint(botao.width(), 0))
        self.move(canto.x() - self.width(), canto.y() - self.height() - 8)
        self.show()

    def _preencher_saidas(self):
        escolhida = config_mod.obter("audio_saida")
        saidas = self._ctrl.player.listar_saidas()
        if escolhida not in {nome for nome, _descricao in saidas}:
            saidas.append((escolhida, "Aparelho desligado"))
        self._saida.clear()
        for nome, descricao in saidas:
            self._saida.addItem(descricao, nome)
            self._saida.setItemData(self._saida.count() - 1, descricao, Qt.ToolTipRole)
        self._saida.setCurrentIndex(self._saida.findData(escolhida))

    def ganhos(self):
        return [banda.value() for banda in self._bandas]

    def _mostrar_ganhos(self, ganhos):
        for banda, ganho in zip(self._bandas, ganhos):
            banda.blockSignals(True)
            banda.setValue(ganho)
            banda.blockSignals(False)
        self._mostrar_valores()

    def _mostrar_valores(self, *_):
        ganhos = self.ganhos()
        for rotulo, ganho in zip(self._valores, ganhos):
            rotulo.setText(f"{ganho:+d}" if ganho else "0")
        atual = nome_do_ajuste(ganhos)
        nomes = list(AJUSTES) + ([PERSONALIZADO] if atual == PERSONALIZADO else [])
        self._ajuste.clear()
        self._ajuste.addItems(nomes)
        self._ajuste.setCurrentText(atual)

    def _escolher_ajuste(self, indice):
        nome = self._ajuste.itemText(indice)
        if nome in AJUSTES:
            self._mostrar_ganhos(AJUSTES[nome])
            self._aplicar()

    def _aplicar(self):
        self._ctrl.definir_equalizador(self.ganhos())
