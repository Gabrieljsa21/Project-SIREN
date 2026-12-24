# -*- coding: utf-8 -*-
"""Painel Aparência, aberto pelo botão de paleta: tema, cor de destaque, cor e
imagem de fundo e temas sazonais, no molde da Aparência do Wallpaper Engine.
Cada escolha vale na hora, na própria janela."""
from datetime import date

from PySide6.QtCore import QPoint, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QLinearGradient, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QComboBox, QGridLayout, QHBoxLayout, QLabel, QLineEdit, QPushButton, QStyledItemDelegate, QVBoxLayout, QWidget

from siren.core import config as config_mod
from siren.ui.full import styles, tema
from siren.ui.full.paineis import PainelFlutuante
from siren.ui.full.som import criar_info
from siren.ui.kit_qt import Switch

INFO_TEMA = "# Tema\nO visual do ano todo. Cada tema guarda as próprias cores e imagem."
INFO_DESTAQUE = "# Destaque\nBotões, barras e item selecionado. Clique na cor para trocar."
INFO_FUNDO = "# Fundo\nTom dos painéis e da janela. Ele fica sempre escuro, para os textos continuarem legíveis."
INFO_IMAGEM = "# Imagem\nO que aparece atrás da janela. Luar é a lua de sempre do SIREN."
INFO_SAZONAL = ("# Temas sazonais\nUsa sozinho o tema da época:\n- Carnaval: da sexta à terça\n- São Patrício: 17 de março\n"
                "- Páscoa: do Domingo de Ramos ao de Páscoa\n- Namorados: 5 a 12 de junho\n"
                "- Festa Junina: 13 a 30 de junho\n- Dia do Rock: 13 de julho\n"
                "- Primavera: 22 a 30 de setembro\n- Halloween: 24 a 31 de outubro\n"
                "- Natal: 1 a 26 de dezembro\n- Ano Novo: 27 de dezembro a 2 de janeiro")
LARGURA = 380
INTERVALO_COR_MS = 120
CORES_PRONTAS = ("#3b82f6", "#22b8cf", "#2fbf71", "#dcb14c", "#ff6a2b", "#ef4444", "#ec4899", "#8b5cf6")


class _Quadro(QWidget):
    """Saturação na horizontal e brilho na vertical, no matiz escolhido."""

    mudou = Signal()

    def __init__(self):
        super().__init__()
        self.setFixedHeight(130)
        self.setCursor(Qt.CrossCursor)
        self.matiz, self.saturacao, self.brilho = 0.0, 1.0, 1.0

    def paintEvent(self, _evento):
        pintor = QPainter(self)
        pintor.setRenderHint(QPainter.Antialiasing)
        caminho = QPainterPath()
        caminho.addRoundedRect(QRectF(self.rect()), 8, 8)
        pintor.setClipPath(caminho)
        pintor.fillRect(self.rect(), QColor.fromHsvF(self.matiz, 1, 1))
        for fim, tinta in (((self.width(), 0), QColor(255, 255, 255)), ((0, self.height()), QColor(0, 0, 0))):
            sombra = QLinearGradient(0, 0, *fim)
            opaca, vazia = QColor(tinta), QColor(tinta)
            vazia.setAlpha(0)
            sombra.setColorAt(0, opaca if fim[0] else vazia)
            sombra.setColorAt(1, vazia if fim[0] else opaca)
            pintor.fillRect(self.rect(), sombra)
        pintor.setPen(QPen(QColor("white"), 2))
        pintor.setBrush(Qt.NoBrush)
        pintor.drawEllipse(QRectF(self.saturacao * self.width() - 6, (1 - self.brilho) * self.height() - 6, 12, 12))

    def mousePressEvent(self, evento):
        self.mouseMoveEvent(evento)

    def mouseMoveEvent(self, evento):
        ponto = evento.position()
        self.saturacao = min(1.0, max(0.0, ponto.x() / self.width()))
        self.brilho = 1 - min(1.0, max(0.0, ponto.y() / self.height()))
        self.update()
        self.mudou.emit()


class _FaixaMatiz(QWidget):
    mudou = Signal(float)

    def __init__(self):
        super().__init__()
        self.setFixedHeight(16)
        self.setCursor(Qt.PointingHandCursor)
        self.matiz = 0.0

    def paintEvent(self, _evento):
        pintor = QPainter(self)
        pintor.setRenderHint(QPainter.Antialiasing)
        arco = QLinearGradient(0, 0, self.width(), 0)
        for i in range(7):
            arco.setColorAt(i / 6, QColor.fromHsvF(i / 6 % 1, 1, 1))
        pintor.setPen(Qt.NoPen)
        pintor.setBrush(arco)
        pintor.drawRoundedRect(QRectF(0, 3, self.width(), 10), 5, 5)
        pintor.setPen(QPen(QColor("white"), 2))
        pintor.setBrush(QColor.fromHsvF(self.matiz, 1, 1))
        pintor.drawEllipse(QRectF(1 + self.matiz * (self.width() - 16), 1, 14, 14))

    def mousePressEvent(self, evento):
        self.mouseMoveEvent(evento)

    def mouseMoveEvent(self, evento):
        self.matiz = min(0.999, max(0.0, evento.position().x() / self.width()))
        self.update()
        self.mudou.emit(self.matiz)


def _caber_na_tela(widget, canto):
    area = widget.parentWidget().screen().availableGeometry()
    widget.move(max(area.left(), min(canto.x(), area.right() - widget.width())),
                max(area.top(), min(canto.y(), area.bottom() - widget.height())))


class SeletorCor(PainelFlutuante):
    """Paleta: cores prontas, quadro de tons, matiz e código da cor."""

    escolhida = Signal(str)

    def __init__(self, parent):
        super().__init__(260, parent)
        prontas = QHBoxLayout()
        prontas.setSpacing(6)
        for codigo in CORES_PRONTAS:
            botao = QPushButton()
            botao.setFixedSize(22, 22)
            botao.setCursor(Qt.PointingHandCursor)
            botao.setToolTip(codigo)
            botao.setStyleSheet(f"background: {codigo}; border: 1px solid rgba(255, 255, 255, 0.25); border-radius: 11px;")
            botao.clicked.connect(lambda _=False, c=codigo: self._usar(c))
            prontas.addWidget(botao)
        self._quadro, self._faixa, self._codigo = _Quadro(), _FaixaMatiz(), QLineEdit()
        self._codigo.setObjectName("campoCor")
        self._codigo.setMaxLength(7)
        self._quadro.mudou.connect(self._avisar)
        self._faixa.mudou.connect(self._mudar_matiz)
        self._codigo.textEdited.connect(self._digitar)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 14, 14, 14)
        layout.setSpacing(10)
        layout.addLayout(prontas)
        for widget in (self._quadro, self._faixa, self._codigo):
            layout.addWidget(widget)

    def cor(self):
        return QColor.fromHsvF(self._faixa.matiz, self._quadro.saturacao, self._quadro.brilho).name()

    def mostrar_cor(self, codigo, escrever=True):
        matiz, self._quadro.saturacao, self._quadro.brilho, _alfa = QColor(codigo).getHsvF()
        if matiz >= 0:  # cinza não tem matiz: fica o que estava
            self._faixa.matiz = self._quadro.matiz = min(matiz, 0.999)
        if escrever:
            self._codigo.setText(QColor(codigo).name())
        self._quadro.update()
        self._faixa.update()

    def _usar(self, codigo):
        self.mostrar_cor(codigo)
        self.escolhida.emit(codigo)

    def _avisar(self):
        self._codigo.setText(self.cor())
        self.escolhida.emit(self.cor())

    def _mudar_matiz(self, matiz):
        self._quadro.matiz = matiz
        self._quadro.update()
        self._avisar()

    def _digitar(self, texto):
        codigo = tema.codigo_de_cor(texto)
        if codigo:
            self.mostrar_cor(codigo, escrever=False)
            self.escolhida.emit(codigo)


class _Itens(QStyledItemDelegate):
    """Linhas da lista aberta; o separador, que não tem dado, é um risco fraco."""

    def sizeHint(self, opcao, indice):
        tamanho = super().sizeHint(opcao, indice)
        tamanho.setHeight(26 if indice.data(Qt.UserRole) else 9)
        return tamanho

    def paint(self, pintor, opcao, indice):
        if indice.data(Qt.UserRole):
            return super().paint(pintor, opcao, indice)
        area = opcao.rect
        pintor.fillRect(area.left() + 8, area.center().y(), area.width() - 16, 1, QColor(255, 255, 255, 40))


class PainelAparencia(PainelFlutuante):
    def __init__(self, aplicar, parent=None):
        """`aplicar(config)`: muda o visual da janela que está aberta."""
        super().__init__(LARGURA, parent)
        self._aplicar = aplicar
        # Arrastar na paleta gera uma cor por movimento, e a troca leva mais
        # que isso: a janela muda quando o mouse para.
        self._espera = QTimer(self)
        self._espera.setSingleShot(True)
        self._espera.setInterval(INTERVALO_COR_MS)
        self._espera.timeout.connect(self._valer)
        self._config = {}
        titulo = QLabel("APARÊNCIA")
        titulo.setStyleSheet("font-size: 14px; font-weight: 700;")

        self._tema = QComboBox()
        anterior = None
        for chave, nome in tema.nomes().items():
            grupo = "normal" if chave == tema.NORMAL else "ano todo" if tema.TEMAS[chave].inicio is None else "época"
            if anterior not in (None, grupo):
                self._tema.insertSeparator(self._tema.count())
            self._tema.addItem(nome, chave)
            anterior = grupo
        self._tema.setMaxVisibleItems(16)
        self._tema.setItemDelegate(_Itens(self._tema))
        self._tema.view().setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        self._tema.activated.connect(lambda _i: self._mudar(tema=self._tema.currentData()))
        self._imagem = QComboBox()
        self._imagem.setMaxVisibleItems(16)
        self._imagem.setItemDelegate(_Itens(self._imagem))
        self._imagem.view().setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        self._imagem.activated.connect(lambda _i: self._ajustar("imagem", self._imagem.currentData()))
        self._sazonal = Switch("", "", cor=styles.COR_ACCENT, cor_bolinha_ligado="#ffffff")
        self._sazonal.toggled.connect(lambda ligado: self._mudar(tema_sazonal=ligado))
        self._cores, self._redefinir, linhas_cor = {}, {}, {}
        for parte, nome in (("destaque", "Destaque"), ("fundo", "Fundo")):
            amostra, redefinir = QPushButton(), QPushButton("Redefinir")
            amostra.setFixedSize(64, 30)
            amostra.setCursor(Qt.PointingHandCursor)
            amostra.setAccessibleName(f"Cor: {nome}")
            amostra.clicked.connect(lambda _=False, p=parte: self._abrir_paleta(p))
            redefinir.setObjectName("botaoSecundario")
            redefinir.setCursor(Qt.PointingHandCursor)
            redefinir.clicked.connect(lambda _=False, p=parte: self._ajustar(p, None))
            linhas_cor[parte] = QHBoxLayout()
            linhas_cor[parte].setSpacing(10)
            linhas_cor[parte].addWidget(amostra)
            linhas_cor[parte].addWidget(redefinir)
            linhas_cor[parte].addStretch()
            self._cores[parte], self._redefinir[parte] = amostra, redefinir
        self._seletor = SeletorCor(self)
        self._seletor.escolhida.connect(lambda codigo: self._ajustar(self._parte, codigo, esperar=True))
        self._parte = "destaque"

        opcoes = QGridLayout()
        opcoes.setHorizontalSpacing(12)
        opcoes.setVerticalSpacing(10)
        opcoes.setColumnStretch(1, 1)
        for linha, (texto, controle, info) in enumerate((
            ("Tema", self._tema, INFO_TEMA), ("Destaque", linhas_cor["destaque"], INFO_DESTAQUE),
            ("Fundo", linhas_cor["fundo"], INFO_FUNDO), ("Imagem", self._imagem, INFO_IMAGEM),
            ("Temas sazonais", self._sazonal, INFO_SAZONAL),
        )):
            opcoes.addWidget(QLabel(texto), linha, 0)
            (opcoes.addWidget if isinstance(controle, QWidget) else opcoes.addLayout)(controle, linha, 1)
            opcoes.addWidget(criar_info(info), linha, 2)

        self._status = QLabel()
        self._status.setObjectName("legendaView")
        self._status.setWordWrap(True)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 16, 18, 16)
        layout.setSpacing(14)
        layout.addWidget(titulo)
        layout.addLayout(opcoes)
        layout.addWidget(self._status)

    def abrir(self, botao):
        """Abaixo do botão, com a borda direita alinhada à dele."""
        self.carregar()
        self.adjustSize()
        canto = botao.mapToGlobal(QPoint(botao.width(), botao.height()))
        _caber_na_tela(self, QPoint(canto.x() - self.width(), canto.y() + 8))
        self.show()

    def carregar(self):
        salva = config_mod.carregar()
        self._config = {"tema": tema.fixo(salva), "tema_sazonal": tema.sazonal_ligado(salva),
                        "tema_ajustes": tema.ajustes(salva)}
        self._mostrar()

    def _chave(self):
        return tema.em_uso(self._config, date.today())

    def _mudar(self, **valores):
        self._config.update(valores)
        self._valer()

    def _ajustar(self, parte, valor, esperar=False):
        """Guarda o ajuste no tema em uso; igual ao do tema, some."""
        chave = self._chave()
        ajustes = self._config["tema_ajustes"]
        do_tema = ajustes.setdefault(chave, {})
        if valor is None or (parte == "imagem" and valor == tema.imagem_do_tema(chave)):
            do_tema.pop(parte, None)
        else:
            do_tema[parte] = valor
        if not do_tema:
            del ajustes[chave]
        if not esperar:
            self._valer()
        else:
            self._mostrar()
            self._espera.start()

    def _valer(self):
        """Salva e muda a janela aberta."""
        self._espera.stop()
        config = config_mod.carregar()
        config.update(self._config)
        config_mod.salvar(config)
        if tema.visual(config, self._chave()) != tema.VISUAL or self._chave() != tema.ATUAL:
            self._aplicar(config)
        self._mostrar()

    def _mostrar(self):
        chave = self._chave()
        visual = tema.visual(self._config, chave)
        ajustes = self._config["tema_ajustes"].get(chave, {})
        self._tema.setCurrentIndex(self._tema.findData(chave))
        self._sazonal.blockSignals(True)
        self._sazonal.setChecked(self._config["tema_sazonal"])
        self._sazonal.blockSignals(False)
        # Na época, o tema da data manda: escolher outro aqui não mudaria nada.
        da_epoca = self._config["tema_sazonal"] and tema.da_epoca(date.today()) != tema.NORMAL
        self._tema.setEnabled(not da_epoca)
        self._status.setText(f"{tema.nomes()[chave]} até {tema.fim_da_epoca(date.today())}. Para outro tema, desligue os sazonais."
                             if da_epoca else "")
        self._status.setVisible(da_epoca)
        self._sazonal.cor = QColor(styles.valor(styles.COR_ACCENT))
        self._sazonal.update()
        self._imagem.clear()
        for imagem, nome in tema.imagens().items():
            self._imagem.addItem(nome, imagem)
        self._imagem.setCurrentIndex(max(0, self._imagem.findData(visual.imagem)))
        for parte, amostra in self._cores.items():
            amostra.setStyleSheet(f"background: {self.cor_atual(parte)}; border: 1px solid {styles.COR_BORDA_FORTE}; border-radius: 8px;")
            self._redefinir[parte].setEnabled(parte in ajustes)
        self.adjustSize()

    def cor_atual(self, parte):
        """A cor como fica na tela, já com o limite de brilho."""
        visual = tema.visual(self._config, self._chave())
        return tema.cor(*((59, 130, 246) if parte == "destaque" else (28, 42, 78)), visual=visual).name()

    def _abrir_paleta(self, parte):
        self._parte = parte
        escolhida = self._config["tema_ajustes"].get(self._chave(), {}).get(parte)
        self._seletor.mostrar_cor(escolhida or self.cor_atual(parte))
        self._seletor.adjustSize()
        amostra = self._cores[parte]
        _caber_na_tela(self._seletor, amostra.mapToGlobal(QPoint(0, amostra.height() + 6)))
        self._seletor.show()
