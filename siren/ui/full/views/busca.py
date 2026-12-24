# -*- coding: utf-8 -*-
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed

from PySide6.QtCore import QObject, Qt, QThread, Signal
from PySide6.QtWidgets import (
    QHBoxLayout, QLabel, QLineEdit, QPushButton, QScrollArea, QStackedWidget, QVBoxLayout, QWidget,
)

from siren.integrations import capas as capas_mod
from siren.playback import resolver
from siren.ui.full import tabela_faixas as tabela_mod
from siren.ui.full.views.artista import CartaoLancamento, GradeCartoes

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


class _SinaisDeezer(QObject):
    chegou = Signal(object, object)  # texto buscado, resultados (`None` sem rede)
    imagem = Signal(object, int, object)


class _AbaCartoes(QWidget):
    """Artistas ou Álbuns do Deezer, em cartões. Busca só quando a aba é
    aberta. `buscar(texto)`: um dos `capas.buscar_*`; `criar(item)`: o cartão."""

    def __init__(self, buscar, criar, chave_imagem, campo_imagem):
        super().__init__()
        self._buscar, self._criar = buscar, criar
        self._chave_imagem, self._campo_imagem = chave_imagem, campo_imagem
        self._texto = None
        self._cartoes = {}
        self._sinais = _SinaisDeezer(self)
        self._sinais.chegou.connect(self._mostrar)
        self._sinais.imagem.connect(self._definir_imagem)
        self._status = QLabel("")
        self._status.setObjectName("legendaView")
        self._status.setAlignment(Qt.AlignCenter)
        self._grade = GradeCartoes()
        corpo = QWidget()
        layout_corpo = QVBoxLayout(corpo)
        layout_corpo.setContentsMargins(0, 0, 0, 0)
        layout_corpo.addWidget(self._status)
        layout_corpo.addWidget(self._grade)
        layout_corpo.addStretch()
        rolagem = QScrollArea()
        rolagem.setWidgetResizable(True)
        rolagem.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        rolagem.setWidget(corpo)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(rolagem)

    def buscar(self, texto):
        if not texto or texto == self._texto:
            return
        self._texto = texto
        self._definir([])
        self._avisar("Buscando...")
        # Thread daemon: na rede ao fechar a janela, não segura nem derruba o processo.
        threading.Thread(target=self._baixar, args=(texto,), name="busca-deezer", daemon=True).start()

    def _baixar(self, texto):
        try:
            itens = self._buscar(texto)
            self._sinais.chegou.emit(texto, itens)
            for item in itens or []:
                if texto != self._texto:
                    return
                dados = capas_mod.imagem(f"{self._chave_imagem}::{item['id']}", item[self._campo_imagem])
                if dados:
                    self._sinais.imagem.emit(texto, item["id"], dados)
        except RuntimeError:
            pass  # a janela já fechou

    def _avisar(self, texto):
        self._status.setText(texto)
        self._status.setVisible(bool(texto))

    def _definir(self, itens):
        self._cartoes = {item["id"]: self._criar(item) for item in itens}
        self._grade.definir(list(self._cartoes.values()))
        if self._grade.recolhida:
            self._grade.alternar()

    def _mostrar(self, texto, itens):
        if texto != self._texto:
            return
        if itens is None:
            self._texto = None  # a próxima visita à aba tenta de novo
            self._avisar("Sem resposta do Deezer.")
            return
        self._avisar("" if itens else "Nenhum resultado encontrado.")
        self._definir(itens)

    def _definir_imagem(self, texto, identificador, dados):
        if texto == self._texto and identificador in self._cartoes:
            self._cartoes[identificador].definir_capa(dados)


class ViewBusca(QWidget):
    """Músicas direto do YouTube; artistas e álbuns do Deezer. O ECHO não
    participa deste fluxo."""

    def __init__(self, ao_tocar, ao_abrir_artista=None, ao_abrir_album=None):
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

        musicas = QWidget()
        layout_musicas = QVBoxLayout(musicas)
        layout_musicas.setContentsMargins(0, 0, 0, 0)
        layout_musicas.addWidget(self._status)
        layout_musicas.addWidget(self._tabela, stretch=1)
        artistas = _AbaCartoes(
            capas_mod.buscar_artistas,
            lambda a: CartaoLancamento({"id": a["id"], "titulo": a["nome"]}, lambda _i: ao_abrir_artista(a["nome"]),
                                       legenda="Artista", redondo=True),
            "artista-id", "foto",
        )
        albuns = _AbaCartoes(
            capas_mod.buscar_albuns,
            lambda a: CartaoLancamento(a, lambda _i: ao_abrir_album(a["artista"], a["titulo"]), legenda=a["artista"]),
            "album", "capa",
        )
        self._abas = QStackedWidget()
        self._botoes_aba = []
        linha_abas = QHBoxLayout()
        linha_abas.setSpacing(8)
        for indice, (texto, aba) in enumerate((("Músicas", musicas), ("Artistas", artistas), ("Álbuns", albuns))):
            self._abas.addWidget(aba)
            botao = QPushButton(texto)
            botao.setObjectName("botaoSecundario")
            botao.setCheckable(True)
            botao.setCursor(Qt.PointingHandCursor)
            botao.clicked.connect(lambda _=False, i=indice: self._abrir_aba(i))
            linha_abas.addWidget(botao)
            self._botoes_aba.append(botao)
        linha_abas.addStretch()
        self._texto_buscado = ""

        layout.addWidget(titulo)
        layout.addLayout(linha)
        layout.addLayout(linha_abas)
        layout.addWidget(self._abas, stretch=1)
        self._abrir_aba(0)
        self._mostrar_status("")

    def atualizar(self):
        self._campo.setFocus()

    def _buscar(self):
        self.buscar()

    def _abrir_aba(self, indice):
        self._abas.setCurrentIndex(indice)
        for i, botao in enumerate(self._botoes_aba):
            botao.setChecked(i == indice)
        if indice:
            self._abas.widget(indice).buscar(self._texto_buscado)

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
        self._texto_buscado = texto
        self._abrir_aba(self._abas.currentIndex())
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
