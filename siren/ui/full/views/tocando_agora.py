# -*- coding: utf-8 -*-
"""Player expandido: capa grande, letra sincronizada e fila na mesma tela.
Abre pela capa ou pelo botão Letras da barra do player e ocupa a janela
inteira, sem a barra lateral.

A letra e a tradução são buscadas fora da interface. Tradução é SEMPRE sob
demanda (botão "Traduzir"), nunca automática - pedido do usuário
(2026-09-06): "na maioria das vezes não vou querer saber da letra"."""
import threading

from PySide6.QtCore import QObject, QSize, Qt, QThread, QTimer, Signal
from PySide6.QtGui import QKeySequence, QPixmap, QShortcut
from PySide6.QtWidgets import QHBoxLayout, QLabel, QListWidget, QListWidgetItem, QPushButton, QVBoxLayout, QWidget

from siren.core import config as config_mod
from siren.integrations import lyrics as lyrics_mod
from siren.integrations import traducao as traducao_mod
from siren.ui.full import arte, styles
from siren.ui.full import faixas as faixas_ui
from siren.ui.full import tabela_faixas as tabela_mod
from siren.ui.full.paineis import botao_icone

INTERVALO_SINCRONIA_MS = 400
MAXIMO_NA_FILA = 50
LADO_CAPA_MAXIMO = 460
LADO_CAPA_MINIMO = 200
SEM_LETRA = "Letra não encontrada."
SEM_SINCRONIA = "Letra sem sincronia."


class _TraduzirWorker(QThread):
    concluido = Signal(object)

    def __init__(self, linhas, parent=None):
        super().__init__(parent)
        self._linhas = [dict(linha) for linha in linhas]

    def run(self):
        self.concluido.emit(traducao_mod.traduzir_linhas(self._linhas))


class _SinalLetra(QObject):
    chegou = Signal(int, object)


class _LinhaFila(QWidget):
    """Capa, título e artista; o clique é da lista."""

    LADO = 40

    def __init__(self, faixa):
        super().__init__()
        self.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        self._capa = QLabel()
        self._capa.setFixedSize(self.LADO, self.LADO)
        self._capa.setPixmap(arte.capa_arredondada("generico", self.LADO, 6, f"{faixa['artista']}::{faixa['titulo']}"))
        textos = QVBoxLayout()
        textos.setSpacing(1)
        textos.addWidget(faixas_ui.RotuloElidido(faixa["titulo"], f"font-size: 13px; color: {styles.COR_TEXTO};"))
        textos.addWidget(faixas_ui.RotuloElidido(faixa["artista"], f"font-size: 12px; color: {styles.COR_TEXTO_FRACO};"))
        layout = QHBoxLayout(self)
        layout.setContentsMargins(6, 4, 6, 4)
        layout.setSpacing(10)
        layout.addWidget(self._capa)
        layout.addLayout(textos, stretch=1)
        tabela_mod.carregar_capa(self, faixa, self._definir_capa)

    def _definir_capa(self, dados):
        imagem = QPixmap()
        if dados and imagem.loadFromData(dados):
            self._capa.setPixmap(arte.recortar_quadrado_arredondado(imagem, self.LADO, 6))


class ViewTocandoAgora(QWidget):
    def __init__(self, player, fila=None, ao_tocar_da_fila=None, ao_buscar_posicao=None, ao_fechar=None):
        """`ao_tocar_da_fila(indice)`, `ao_buscar_posicao(segundos)`: clique
        na fila e numa linha da letra. `ao_fechar()`: volta à tela anterior."""
        super().__init__()
        self._player = player
        self._fila = fila
        self._ao_tocar_da_fila = ao_tocar_da_fila
        self._ao_buscar_posicao = ao_buscar_posicao
        self._linhas_letra = []
        self._indice_linha_atual = None
        self._worker_traducao = None
        self._faixa = None
        self._imagem = None  # QPixmap da capa, no tamanho original
        self._pedido_letra = 0
        self._sinal_letra = _SinalLetra(self)
        self._sinal_letra.chegou.connect(self._mostrar_letra)

        fechar = botao_icone("chevron_baixo", "botaoCircular", 34, 18, dica="Fechar")
        fechar.clicked.connect(lambda: ao_fechar and ao_fechar())
        QShortcut(QKeySequence(Qt.Key_Escape), self, fechar.click)
        topo = QHBoxLayout()
        topo.addWidget(fechar)
        topo.addStretch()

        self._capa = QLabel()
        self._label_faixa = QLabel("Nenhuma faixa tocando")
        self._label_faixa.setObjectName("tituloExpandido")
        self._label_faixa.setWordWrap(True)
        self._label_artista = QLabel("")
        self._label_artista.setWordWrap(True)
        self._label_artista.setStyleSheet(f"font-size: 16px; color: {styles.COR_TEXTO_FRACO};")
        self._coluna_capa = QWidget()
        coluna_capa = QVBoxLayout(self._coluna_capa)
        coluna_capa.setContentsMargins(0, 0, 0, 0)
        coluna_capa.setSpacing(6)
        coluna_capa.addStretch()
        coluna_capa.addWidget(self._capa)
        coluna_capa.addSpacing(12)
        coluna_capa.addWidget(self._label_faixa)
        coluna_capa.addWidget(self._label_artista)
        coluna_capa.addStretch()

        self._botao_traduzir = QPushButton("Traduzir")
        self._botao_traduzir.setObjectName("botaoSecundario")
        self._botao_traduzir.setCursor(Qt.PointingHandCursor)
        self._botao_traduzir.setVisible(traducao_mod.traducao_disponivel())
        self._botao_traduzir.clicked.connect(self._traduzir)
        self._lista_letras = QListWidget()
        self._lista_letras.setObjectName("listaLetras")
        self._lista_letras.setWordWrap(True)
        self._lista_letras.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self._lista_letras.setVerticalScrollMode(QListWidget.ScrollPerPixel)
        self._lista_letras.setResizeMode(QListWidget.Adjust)  # refaz a quebra das linhas com a largura
        self._lista_letras.setTextElideMode(Qt.ElideNone)
        self._lista_letras.setSpacing(3)
        self._lista_letras.itemClicked.connect(self._pular_para_linha)
        coluna_letra = QVBoxLayout()
        coluna_letra.setSpacing(8)
        linha_letra = QHBoxLayout()
        linha_letra.addWidget(self._rotulo_coluna("LETRA"))
        linha_letra.addStretch()
        linha_letra.addWidget(self._botao_traduzir)
        coluna_letra.addLayout(linha_letra)
        coluna_letra.addWidget(self._lista_letras, stretch=1)

        self._lista_fila = QListWidget()
        self._lista_fila.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self._lista_fila.setResizeMode(QListWidget.Adjust)   # sem isto a linha guarda a largura antiga e sai cortada
        self._lista_fila.setVerticalScrollMode(QListWidget.ScrollPerPixel)
        self._lista_fila.setCursor(Qt.PointingHandCursor)
        self._lista_fila.setObjectName("listaFilaExpandida")
        self._lista_fila.itemClicked.connect(self._tocar_item)
        self._fila_vazia = QLabel("Fila vazia.")
        self._fila_vazia.setObjectName("legendaView")
        self._coluna_fila = QWidget()
        coluna_fila = QVBoxLayout(self._coluna_fila)
        coluna_fila.setContentsMargins(0, 0, 0, 0)
        coluna_fila.setSpacing(8)
        coluna_fila.addWidget(self._rotulo_coluna("A SEGUIR"))
        coluna_fila.addWidget(self._fila_vazia)
        coluna_fila.addWidget(self._lista_fila, stretch=1)
        coluna_fila.addStretch()

        colunas = QHBoxLayout()
        colunas.setSpacing(36)
        self._colunas = colunas
        colunas.addWidget(self._coluna_capa)
        colunas.addLayout(coluna_letra, stretch=1)
        colunas.addWidget(self._coluna_fila)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(26, 18, 26, 22)
        layout.setSpacing(8)
        layout.addLayout(topo)
        layout.addLayout(colunas, stretch=1)

        self._timer_sincronia = QTimer(self)
        self._timer_sincronia.setInterval(INTERVALO_SINCRONIA_MS)
        self._timer_sincronia.timeout.connect(self._sincronizar_linha_atual)
        self._timer_sincronia.start()

    @staticmethod
    def _rotulo_coluna(texto):
        rotulo = QLabel(texto)
        rotulo.setObjectName("rotuloGrupo")
        return rotulo

    def atualizar(self):
        self.atualizar_fila()

    # ---------------- capa ----------------

    def definir_faixa_atual(self, titulo, artista, duracao_segundos=None):
        self._label_faixa.setText(titulo)
        self._label_artista.setText(artista)
        self._faixa = {"titulo": titulo, "artista": artista}
        self._imagem = None
        self._desenhar_capa()
        faixa = self._faixa
        tabela_mod.carregar_capa(self, faixa, lambda dados: self._definir_capa_album(faixa, dados))
        self._carregar_letra(titulo, artista, duracao_segundos)
        self.atualizar_fila()

    def _definir_capa_album(self, faixa, dados):
        imagem = QPixmap()
        if faixa is self._faixa and dados and imagem.loadFromData(dados):
            self._imagem = imagem
            self._desenhar_capa()

    def definir_capa_video(self, imagem):
        """Miniatura do YouTube: vale até a capa do álbum chegar."""
        if imagem is not None and self._imagem is None:
            self._imagem = imagem
            self._desenhar_capa()

    def _desenhar_capa(self):
        lado = max(1, self._capa.width())
        if self._imagem is not None:
            self._capa.setPixmap(arte.recortar_quadrado_arredondado(self._imagem, lado, 14))
        else:
            semente = f"{self._faixa['artista']}::{self._faixa['titulo']}" if self._faixa else "siren"
            self._capa.setPixmap(arte.capa_arredondada("generico", lado, 14, semente))

    def resizeEvent(self, evento):
        super().resizeEvent(evento)
        # A letra fica com a maior parte; capa e fila encolhem com a janela.
        largura = self.width()
        lado = int(min(LADO_CAPA_MAXIMO, max(LADO_CAPA_MINIMO, largura * 0.3), max(LADO_CAPA_MINIMO, self.height() * 0.62)))
        self._colunas.setSpacing(20 if largura < 1050 else 36)
        self._coluna_fila.setFixedWidth(int(min(320, max(210, largura * 0.23))))
        if lado != self._capa.width():
            self._capa.setFixedSize(lado, lado)
            self._coluna_capa.setFixedWidth(lado)
            self._desenhar_capa()

    # ---------------- fila ----------------

    def atualizar_fila(self):
        if self._fila is None or not self.isVisible():
            return
        faixas = self._fila.listar()
        self._lista_fila.clear()
        for faixa in faixas[:MAXIMO_NA_FILA]:
            item = QListWidgetItem()
            item.setSizeHint(QSize(100, 52))
            item.setToolTip(f"{faixa['artista']} - {faixa['titulo']}")
            self._lista_fila.addItem(item)
            self._lista_fila.setItemWidget(item, _LinhaFila(faixa))
        self._lista_fila.setVisible(bool(faixas))
        self._fila_vazia.setVisible(not faixas)

    def showEvent(self, evento):
        super().showEvent(evento)
        self.atualizar_fila()

    def _tocar_item(self, item):
        if self._ao_tocar_da_fila is not None:
            self._ao_tocar_da_fila(self._lista_fila.row(item))

    # ---------------- letra ----------------

    def _carregar_letra(self, titulo, artista, duracao_segundos):
        # Uma tradução antiga pode terminar depois que outra faixa começa;
        # ao tirar sua identidade daqui, o resultado atrasado é descartado.
        self._worker_traducao = None
        self._linhas_letra = []
        self._indice_linha_atual = None
        self._lista_letras.clear()
        self._botao_traduzir.setText("Traduzir")
        self._botao_traduzir.setEnabled(False)
        self._pedido_letra += 1
        if not config_mod.obter("lyrics_ativado"):
            return
        self._avisar("Buscando a letra…")
        pedido, sinal = self._pedido_letra, self._sinal_letra

        def buscar():
            resultado = lyrics_mod.buscar_letra(titulo, artista, duracao_segundos)
            try:
                sinal.chegou.emit(pedido, resultado)
            except RuntimeError:
                pass  # a janela já fechou

        # Thread daemon: uma QThread ainda na rede ao fechar derruba o processo.
        threading.Thread(target=buscar, name="letra", daemon=True).start()

    def _avisar(self, texto):
        item = QListWidgetItem(texto)
        item.setFlags(Qt.NoItemFlags)
        self._lista_letras.addItem(item)

    def _mostrar_letra(self, pedido, resultado):
        if pedido != self._pedido_letra:
            return  # letra da faixa anterior
        self._lista_letras.clear()
        if resultado is None or not (resultado["sincronizada"] or resultado["texto_simples"]):
            self._avisar(SEM_LETRA)
            return
        if not resultado["sincronizada"]:
            self._avisar(SEM_SINCRONIA)
            for texto in resultado["texto_simples"].splitlines():
                self._avisar(texto)
            return
        self._linhas_letra = resultado["linhas"]
        for linha in self._linhas_letra:
            self._lista_letras.addItem(QListWidgetItem(linha["texto"]))
        self._botao_traduzir.setEnabled(traducao_mod.traducao_disponivel())

    def _pular_para_linha(self, item):
        indice = self._lista_letras.row(item)
        if self._ao_buscar_posicao is not None and 0 <= indice < len(self._linhas_letra):
            self._ao_buscar_posicao(self._linhas_letra[indice]["tempo_segundos"])

    def _traduzir(self):
        if not self._linhas_letra or (
            self._worker_traducao is not None and self._worker_traducao.isRunning()
        ):
            return
        self._botao_traduzir.setEnabled(False)
        self._botao_traduzir.setText("Traduzindo...")
        worker = _TraduzirWorker(self._linhas_letra, self)
        worker.concluido.connect(lambda resultado, w=worker: self._aplicar_traducao(w, resultado))
        worker.finished.connect(lambda w=worker: self._finalizar_traducao(w))
        self._worker_traducao = worker
        worker.start()

    def _aplicar_traducao(self, worker, resultado):
        if worker is not self._worker_traducao or resultado is None:
            return
        self._linhas_letra = resultado
        for i, linha in enumerate(self._linhas_letra):
            texto = linha["texto"]
            if linha.get("traducao"):
                texto += "\n" + linha["traducao"]
            self._lista_letras.item(i).setText(texto)

    def _finalizar_traducao(self, worker):
        if worker is self._worker_traducao:
            self._worker_traducao = None
            self._botao_traduzir.setText("Traduzir")
            self._botao_traduzir.setEnabled(traducao_mod.traducao_disponivel())
        worker.deleteLater()

    def _sincronizar_linha_atual(self):
        if not self._linhas_letra or not self.isVisible():
            return
        posicao = self._player.posicao_segundos
        if posicao is None:
            return
        novo_indice = None
        for i, linha in enumerate(self._linhas_letra):
            if linha["tempo_segundos"] <= posicao:
                novo_indice = i
            else:
                break
        if novo_indice is not None and novo_indice != self._indice_linha_atual:
            self._indice_linha_atual = novo_indice
            self._lista_letras.setCurrentRow(novo_indice)
            self._lista_letras.scrollToItem(self._lista_letras.item(novo_indice), QListWidget.PositionAtCenter)
