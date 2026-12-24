# -*- coding: utf-8 -*-
"""Painel Aparência, aberto pelo botão de paleta: tema padrão, temas sazonais e
os temas criados pelo usuário (nome, cores e imagem). Tudo muda na própria
janela, sem reabrir."""
from datetime import date

from PySide6.QtCore import QPoint, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QLinearGradient, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import (
    QComboBox, QFileDialog, QFrame, QGridLayout, QHBoxLayout, QLabel, QLineEdit, QPushButton, QSizePolicy, QStyle, QStyledItemDelegate,
    QStyleOptionComboBox, QStylePainter, QVBoxLayout, QWidget,
)

from siren.core import config as config_mod
from siren.ui.full import styles, tema
from siren.ui.full.paineis import PainelFlutuante, botao_icone
from siren.ui.full.som import criar_info
from siren.ui.kit_qt import Switch

INFO_TEMA = "# Tema padrão\nO visual do ano todo. O + cria um tema seu, que começa igual a este."
INFO_NOME = "# Nome\nComo o tema aparece na lista."
INFO_DESTAQUE = "# Destaque\nBotões, barras e item selecionado. Clique na cor para trocar."
INFO_FUNDO = "# Fundo\nTom dos painéis e da janela. Ele fica sempre escuro, para os textos continuarem legíveis."
INFO_IMAGEM = ("# Imagem\nO que aparece atrás da janela. Luar é a lua de sempre do SIREN. A importada é copiada "
               "para o SIREN e escurecida, se for clara, para os textos continuarem legíveis.")
INFO_SAZONAL = ("# Temas sazonais\nDurante a data, usa o tema da época; depois, volta o padrão:\n- Carnaval: da sexta à terça\n- São Patrício: 17 de março\n"
                "- Páscoa: do Domingo de Ramos ao de Páscoa\n- Namorados: 5 a 12 de junho\n"
                "- Festa Junina: 13 a 30 de junho\n- Dia do Rock: 13 de julho\n"
                "- Primavera: 22 a 30 de setembro\n- Halloween: 24 a 31 de outubro\n"
                "- Natal: 1 a 26 de dezembro\n- Ano Novo: 27 de dezembro a 2 de janeiro")
LARGURA = 400
INTERVALO_COR_MS = 120
PREVIA = "previa"  # chave do rascunho, só na memória
FILTRO_IMAGENS = "Imagens (*.png *.jpg *.jpeg *.webp *.bmp)"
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


class _Lista(QComboBox):
    """Nome comprido ganha reticências; o Qt só corta."""

    def paintEvent(self, _evento):
        pintor, opcao = QStylePainter(self), QStyleOptionComboBox()
        self.initStyleOption(opcao)
        pintor.drawComplexControl(QStyle.CC_ComboBox, opcao)
        campo = self.style().subControlRect(QStyle.CC_ComboBox, opcao, QStyle.SC_ComboBoxEditField, self)
        opcao.currentText = self.fontMetrics().elidedText(opcao.currentText, Qt.ElideRight, campo.width() - 4)
        pintor.drawControl(QStyle.CE_ComboBoxLabel, opcao)


class PainelAparencia(PainelFlutuante):
    """De cara, só o tema padrão e os sazonais. O + (ou o lápis, num tema do
    usuário) abre a edição embaixo: a janela mostra o rascunho, que só vale ao
    salvar. Fechar o painel guarda o rascunho para a próxima vez."""

    def __init__(self, aplicar, parent=None):
        """`aplicar(config)`: muda o visual da janela que está aberta."""
        super().__init__(LARGURA, parent)
        self._aplicar = aplicar
        # Arrastar na paleta gera uma cor por movimento, e a troca leva mais
        # que isso: a janela muda quando o mouse para.
        self._espera = QTimer(self)
        self._espera.setSingleShot(True)
        self._espera.setInterval(INTERVALO_COR_MS)
        self._espera.timeout.connect(self._pintar_janela)
        self._config = {}
        self._rascunho, self._editado = None, None  # chave do tema em edição; `None` no novo
        titulo = QLabel("APARÊNCIA")
        titulo.setStyleSheet("font-size: 14px; font-weight: 700;")

        self._tema = _lista()
        self._tema.activated.connect(lambda _i: self._escolher(self._tema.currentData()))
        self._lapis = botao_icone("lapis", "botaoSecundario", 36, 16, dica="Editar tema")
        self._mais = botao_icone("mais", "botaoSecundario", 36, 18, dica="Novo tema")
        self._lapis.setAccessibleName("Editar tema")
        self._mais.setAccessibleName("Novo tema")
        for botao in (self._lapis, self._mais):
            botao.setStyleSheet("padding: 0;")
        self._lapis.clicked.connect(self._editar)
        self._mais.clicked.connect(self._novo)
        self._sazonal = Switch("", "", cor=styles.COR_ACCENT, cor_bolinha_ligado="#ffffff")
        self._sazonal.toggled.connect(self._mudar_sazonal)

        self._status = QLabel()
        self._status.setObjectName("legendaView")
        self._status.setWordWrap(True)
        self._edicao = self._montar_edicao()

        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 16, 18, 16)
        layout.setSpacing(14)
        layout.addWidget(titulo)
        layout.addLayout(_grade((("Tema padrão", _fila(self._tema, self._lapis, self._mais), INFO_TEMA),
                                 ("Temas sazonais", self._sazonal, INFO_SAZONAL))))
        layout.addWidget(self._edicao)
        layout.addWidget(self._status)

    def _montar_edicao(self):
        self._titulo_edicao = QLabel()
        self._titulo_edicao.setStyleSheet("font-size: 12px; font-weight: 700;")
        self._nome = QLineEdit()
        self._nome.setObjectName("campoCor")
        self._nome.setMaxLength(24)
        self._nome.setPlaceholderText(tema.NOME_NOVO)
        self._nome.textEdited.connect(lambda texto: self._rascunho.update(nome=texto))
        self._nome.returnPressed.connect(self._salvar)
        self._cores = {}
        for parte, nome in (("destaque", "Destaque"), ("fundo", "Fundo")):
            amostra = QPushButton()
            amostra.setFixedSize(64, 30)
            amostra.setCursor(Qt.PointingHandCursor)
            amostra.setAccessibleName(f"Cor: {nome}")
            amostra.clicked.connect(lambda _=False, p=parte: self._abrir_paleta(p))
            self._cores[parte] = amostra
        self._imagem = _lista()
        self._imagem.activated.connect(lambda _i: self._ajustar("imagem", self._imagem.currentData()))
        self._importar = _botao("Importar", self._importar_imagem)
        self._excluir, self._cancelar = _botao("Excluir", self._apagar), _botao("Cancelar", self._descartar)
        self._botao_salvar = _botao("Salvar", self._salvar, "botaoAccent")
        self._seletor = SeletorCor(self)
        self._seletor.escolhida.connect(lambda codigo: self._ajustar(self._parte, codigo, esperar=True))
        self._parte = "destaque"

        edicao = QWidget()
        layout = QVBoxLayout(edicao)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(12)
        risco = QFrame()
        risco.setFixedHeight(1)
        risco.setStyleSheet("background: rgba(255, 255, 255, 0.12);")
        layout.addWidget(risco)
        layout.addWidget(self._titulo_edicao)
        layout.addLayout(_grade((
            ("Nome", self._nome, INFO_NOME), ("Destaque", _fila(self._cores["destaque"], None), INFO_DESTAQUE),
            ("Fundo", _fila(self._cores["fundo"], None), INFO_FUNDO), ("Imagem", _fila(self._imagem, self._importar), INFO_IMAGEM),
        )))
        layout.addLayout(_fila(self._excluir, None, self._cancelar, self._botao_salvar))
        return edicao

    def abrir(self, botao):
        """Abaixo do botão, com a borda direita alinhada à dele."""
        self.carregar()
        self.adjustSize()
        canto = botao.mapToGlobal(QPoint(botao.width(), botao.height()))
        self._reabrir(QPoint(canto.x() - self.width(), canto.y() + 8))

    def _reabrir(self, canto):
        _caber_na_tela(self, canto)
        self.show()
        if self._rascunho:
            self._pintar_janela()

    def hideEvent(self, evento):
        super().hideEvent(evento)
        if self._rascunho:  # a janela volta ao que está salvo; o rascunho espera
            self._espera.stop()
            self._trocar(self._config)

    def carregar(self):
        salva = config_mod.carregar()
        self._config = {"tema": tema.fixo(salva), "tema_sazonal": tema.sazonal_ligado(salva), "meus_temas": tema.meus(salva)}
        self._mostrar()

    # Tela principal

    def _escolher(self, chave):
        """Trocar de tema no meio de uma edição desiste dela."""
        self._terminar(chave, self._config["meus_temas"])

    def _mudar_sazonal(self, ligado):
        self._valer(tema_sazonal=ligado)

    def _valer(self, **valores):
        """Salva e muda a janela aberta."""
        self._config.update(valores)
        config = config_mod.carregar()
        config.update(self._config)
        config_mod.salvar(config)
        self._pintar_janela()

    def _pintar_janela(self):
        self._espera.stop()
        self._trocar(self._previa() if self._rascunho else self._config)
        self._mostrar()

    def _trocar(self, config):
        chave = tema.em_uso(config, date.today())
        if tema.visual(config, chave) != tema.VISUAL or chave != tema.ATUAL:
            self._aplicar(config)

    # Edição

    def _previa(self):
        """A configuração como se o rascunho estivesse salvo e na tela."""
        return {"tema": PREVIA, "tema_sazonal": False, "meus_temas": {**self._config["meus_temas"], PREVIA: self._rascunho}}

    def _novo(self):
        self._abrir_edicao(None, tema.novo_tema(self._config))

    def _editar(self):
        chave = self._config["tema"]
        self._abrir_edicao(chave, dict(self._config["meus_temas"][chave]))

    def _abrir_edicao(self, chave, rascunho):
        self._editado, self._rascunho = chave, rascunho
        self._pintar_janela()
        self._nome.setFocus()
        self._nome.selectAll()

    def _ajustar(self, parte, valor, esperar=False):
        self._rascunho[parte] = valor
        if esperar:
            self._mostrar()
            self._espera.start()
        else:
            self._pintar_janela()

    def _importar_imagem(self):
        canto = self.pos()
        self.hide()  # o painel é um popup: some sozinho quando outra janela abre
        caminho, _filtro = QFileDialog.getOpenFileName(self.parentWidget(), "Importar imagem", "", FILTRO_IMAGENS)
        chave = tema.importar_imagem(caminho) if caminho else None
        if chave:
            self._rascunho["imagem"] = chave
        self._reabrir(canto)
        if caminho and not chave:
            self._avisar("Esse arquivo não abriu como imagem.")

    def _salvar(self):
        chave = self._editado or tema.chave_nova(self._config)
        meu = {**self._rascunho, "nome": tema.nome_livre(self._config, self._rascunho["nome"], chave)}
        self._terminar(chave, {**self._config["meus_temas"], chave: meu})

    def _apagar(self):
        base = self._config["meus_temas"][self._editado]["base"]
        self._terminar(base, {c: m for c, m in self._config["meus_temas"].items() if c != self._editado})

    def _descartar(self):
        self._terminar(self._config["tema"], self._config["meus_temas"])

    def _terminar(self, chave, meus):
        self._rascunho = None
        self._valer(tema=chave, meus_temas=meus)
        tema.limpar_importadas(self._config)

    # Desenho

    def _mostrar(self):
        editando = self._rascunho is not None
        meus = self._config["meus_temas"]
        _encher(self._tema, [{tema.NORMAL: "Normal"}, {c: m["nome"] for c, m in meus.items()},
                             {c: t.nome for c, t in tema.TEMAS.items() if t.inicio is None},
                             {c: t.nome for c, t in tema.TEMAS.items() if t.inicio is not None}], self._config["tema"])
        self._lapis.setVisible(not editando and self._config["tema"] in meus)
        self._mais.setVisible(not editando)
        self._sazonal.blockSignals(True)
        self._sazonal.setChecked(self._config["tema_sazonal"])
        self._sazonal.blockSignals(False)
        self._sazonal.cor = QColor(styles.valor(styles.COR_ACCENT))
        self._sazonal.update()
        self._edicao.setVisible(editando)
        if editando:
            self._mostrar_edicao()
        self._avisar(self._situacao(editando))

    def _mostrar_edicao(self):
        self._titulo_edicao.setText("EDITAR TEMA" if self._editado else "NOVO TEMA")
        self._excluir.setVisible(self._editado is not None)
        if self._nome.text() != self._rascunho["nome"]:
            self._nome.setText(self._rascunho["nome"])
        _encher(self._imagem, [tema.imagens()], tema.visual(self._previa(), PREVIA).imagem)
        for parte, amostra in self._cores.items():
            amostra.setStyleSheet(f"background: {self.cor_atual(parte)}; border: 1px solid {styles.COR_BORDA_FORTE}; border-radius: 8px;")

    def _situacao(self, editando):
        if not self._config["tema_sazonal"]:
            return ""
        hoje = date.today()
        epoca = tema.da_epoca(hoje)
        if epoca == tema.NORMAL:
            return "" if editando else "Próximo: {}, {}.".format(*tema.proxima_epoca(hoje))
        nome, fim = tema.TEMAS[epoca].nome, tema.fim_da_epoca(hoje)
        return f"Só na prévia: {nome} continua até {fim}." if editando else f"{nome} na tela até {fim}."

    def _avisar(self, texto):
        self._status.setText(texto)
        self._status.setVisible(bool(texto))
        self.adjustSize()

    def cor_atual(self, parte):
        """A cor do rascunho como fica na tela, já com o limite de brilho."""
        visual = tema.visual(self._previa(), PREVIA)
        return tema.cor(*((59, 130, 246) if parte == "destaque" else (28, 42, 78)), visual=visual).name()

    def _abrir_paleta(self, parte):
        self._parte = parte
        self._seletor.mostrar_cor(tema.codigo_de_cor(self._rascunho.get(parte)) or self.cor_atual(parte))
        self._seletor.adjustSize()
        amostra = self._cores[parte]
        _caber_na_tela(self._seletor, amostra.mapToGlobal(QPoint(0, amostra.height() + 6)))
        self._seletor.show()


def _lista():
    lista = _Lista()
    lista.setMaxVisibleItems(16)
    lista.setItemDelegate(_Itens(lista))
    lista.view().setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
    # Nome comprido não alarga o painel.
    lista.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
    lista.setMinimumContentsLength(4)
    lista.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
    return lista


def _encher(lista, grupos, atual):
    """Um grupo por bloco, com um risco entre eles."""
    lista.clear()
    for grupo in filter(None, grupos):
        if lista.count():
            lista.insertSeparator(lista.count())
        for chave, nome in grupo.items():
            lista.addItem(nome, chave)
            lista.setItemData(lista.count() - 1, nome, Qt.ToolTipRole)
    lista.setCurrentIndex(max(0, lista.findData(atual)))
    lista.setToolTip(lista.currentText())


def _botao(texto, acao, estilo="botaoSecundario"):
    botao = QPushButton(texto)
    botao.setObjectName(estilo)
    botao.setCursor(Qt.PointingHandCursor)
    botao.clicked.connect(lambda: acao())
    return botao


def _fila(*widgets):
    """Lado a lado; `None` é o espaço que empurra."""
    fila = QHBoxLayout()
    fila.setSpacing(8)
    for widget in widgets:
        fila.addStretch() if widget is None else fila.addWidget(widget)
    return fila


def _grade(linhas):
    grade = QGridLayout()
    grade.setHorizontalSpacing(12)
    grade.setVerticalSpacing(10)
    grade.setColumnStretch(1, 1)
    grade.setColumnMinimumWidth(0, 96)  # as duas grades do painel alinhadas
    for linha, (texto, controle, info) in enumerate(linhas):
        grade.addWidget(QLabel(texto), linha, 0)
        (grade.addWidget if isinstance(controle, QWidget) else grade.addLayout)(controle, linha, 1)
        grade.addWidget(criar_info(info), linha, 2)
    return grade
