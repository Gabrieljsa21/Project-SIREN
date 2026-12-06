# -*- coding: utf-8 -*-
from concurrent.futures import ThreadPoolExecutor, as_completed

from PySide6.QtCore import Qt, QThread, Signal
from PySide6.QtWidgets import QHBoxLayout, QLabel, QLineEdit, QPushButton, QVBoxLayout, QWidget

from siren.playback import resolver
from siren.ui.full import tabela_faixas as tabela_mod

COLUNAS_BUSCA = ("album", "visualizacoes", "data", "curtidas", "duracao")
PADRAO_BUSCA = ("visualizacoes", "data", "curtidas", "duracao")


class _BuscarWorker(QThread):
    concluido = Signal(list)

    def __init__(self, texto, parent=None):
        super().__init__(parent)
        self._texto = texto

    def run(self):
        self.concluido.emit(resolver.buscar_faixas(self._texto, limite=5))


class _DetalhesWorker(QThread):
    """Curtidas e data exata não vêm na busca: abre os vídeos em paralelo e
    entrega cada um assim que chega, sem segurar a lista."""

    detalhe = Signal(int, dict)

    def __init__(self, urls, parent=None):
        super().__init__(parent)
        self._urls = urls

    def run(self):
        with ThreadPoolExecutor(max_workers=len(self._urls)) as executor:
            futuros = {executor.submit(resolver.detalhes_video, url): i for i, url in enumerate(self._urls)}
            for futuro in as_completed(futuros):
                self.detalhe.emit(futuros[futuro], futuro.result())


class ViewBusca(QWidget):
    """Busca direta no YouTube; o ECHO não participa deste fluxo."""

    def __init__(self, ao_tocar):
        super().__init__()
        self._ao_tocar = ao_tocar
        self._worker = None
        self._worker_detalhes = None
        self._resultados = []

        layout = QVBoxLayout(self)
        layout.setContentsMargins(30, 30, 30, 30)
        layout.setSpacing(10)

        titulo = QLabel("Busca")
        titulo.setObjectName("tituloView")
        legenda = QLabel("Pesquise diretamente no YouTube, mesmo quando o ECHO estiver offline.")
        legenda.setObjectName("legendaView")

        self._campo = QLineEdit()
        self._campo.setPlaceholderText("Música, artista ou os dois")
        self._campo.returnPressed.connect(self._buscar)
        self._botao = QPushButton("Buscar")
        self._botao.setObjectName("botaoAccent")
        self._botao.clicked.connect(self._buscar)

        self._tabela = tabela_mod.TabelaFaixas(
            "busca_colunas", COLUNAS_BUSCA, PADRAO_BUSCA, ao_tocar=self._tocar_linha, youtube="nunca", ordenavel=True,
        )
        self._status = QLabel("")
        self._status.setObjectName("legendaView")
        self._status.setAlignment(Qt.AlignCenter)

        linha = QHBoxLayout()
        linha.addWidget(self._campo, stretch=1)
        linha.addWidget(self._botao)
        linha.addWidget(tabela_mod.botao_colunas(self._tabela))

        layout.addWidget(titulo)
        layout.addWidget(legenda)
        layout.addLayout(linha)
        layout.addWidget(self._status)
        layout.addWidget(self._tabela, stretch=1)
        self._mostrar_status("")

    def atualizar(self):
        self._campo.setFocus()

    def _buscar(self):
        self.buscar()

    def _mostrar_status(self, texto):
        self._status.setText(texto)
        self._status.setVisible(bool(texto))
        self._tabela.setVisible(not texto and bool(self._resultados))

    def buscar(self, texto=None):
        """Executa a busca também a partir do campo global da janela."""
        if texto is not None:
            self._campo.setText(texto)
        texto = self._campo.text().strip()
        if not texto or (self._worker is not None and self._worker.isRunning()):
            return
        self._limpar()
        self._mostrar_status("Buscando...")
        self._botao.setEnabled(False)
        worker = _BuscarWorker(texto, self)
        worker.concluido.connect(lambda resultados, w=worker: self._mostrar_resultados(w, resultados))
        worker.finished.connect(lambda w=worker: self._finalizar_worker(w))
        self._worker = worker
        worker.start()

    def _limpar(self):
        self._resultados = []
        self._tabela.mostrar([])
        self._worker_detalhes = None  # respostas de uma busca anterior são descartadas

    def _mostrar_resultados(self, worker, resultados):
        if worker is not self._worker:
            return
        self._limpar()
        if not resultados:
            self._mostrar_status("Nenhum resultado encontrado.")
            return
        self._resultados = [dict(faixa) for faixa in resultados]
        self._mostrar_status("")
        self._tabela.mostrar(self._resultados)
        urls = [faixa.get("url") for faixa in self._resultados]
        if all(urls):
            detalhes = _DetalhesWorker(urls, self)
            detalhes.detalhe.connect(lambda i, dados, w=detalhes: self._aplicar_detalhes(w, i, dados))
            detalhes.finished.connect(detalhes.deleteLater)
            self._worker_detalhes = detalhes
            detalhes.start()

    def _aplicar_detalhes(self, worker, indice, detalhes):
        if worker is not self._worker_detalhes or indice >= len(self._resultados):
            return
        faixa = self._resultados[indice]
        for chave in ("curtidas", "data"):
            if detalhes.get(chave) is not None:
                faixa[chave] = detalhes[chave]
        self._tabela.atualizar_textos(tabela_mod.chave_faixa(faixa))

    def _finalizar_worker(self, worker):
        if worker is self._worker:
            self._worker = None
            self._botao.setEnabled(True)
        worker.deleteLater()

    def _tocar_linha(self, _linha, faixa):
        # Com o endereço do resultado, toca exatamente o vídeo clicado.
        self._ao_tocar(faixa["titulo"], faixa["artista"], origem="busca", url=faixa.get("url"))
