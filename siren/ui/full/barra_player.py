# -*- coding: utf-8 -*-
"""Barra do player do Modo Completo: capa, título e artista, curtir e não
curtir, controles, linha do tempo, Letras, Fila e volume. Só chama o
controlador e reage aos sinais dele. Saiu da `main_window.py` em 2026-12-08."""
from PySide6.QtCore import QPointF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QPainter
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QPushButton, QSizePolicy, QSlider, QStyle, QVBoxLayout, QWidget

from siren.core import config as config_mod
from siren.playback.controlador import formatar_tempo
from siren.ui.full import arte, icones, neon, styles
from siren.ui.full import faixas as faixas_ui
from siren.ui.full.paineis import PainelVidro, botao_icone, botao_texto_icone
from siren.ui.full.som import PainelSom

LADO_CAPA_PLAYER = 64
LARGURA_MAX_CENTRO = 720  # controles + linha do tempo, igual ao limite do Spotify
LARGURA_MIN_CENTRO = 320
LARGURA_TEXTO = 210
LARGURA_TEXTO_COMPACTO = 120
LARGURA_MIN_CENTRO_COMPACTO = 235
DICA_REPETIR = {
    "desligado": "Repetir: desligado",
    "fila": "Repetir: fila\nCada música que termina volta para o fim da fila.",
    "faixa": "Repetir: esta música",
}


DICA_CAOS = {
    True: "Caos: ligado\nSó músicas em que você ainda não votou.",
    False: "Caos: desligado\nLigado, troca a fila por músicas em que você ainda não votou.",
}


class _BotaoModo(QPushButton):
    """Botão de modo do player (Aleatório/Repetir): azul quando ligado, com
    um pontinho embaixo, como no Spotify."""

    def __init__(self):
        super().__init__()
        self.setObjectName("botaoModo")
        self.setFixedSize(32, 32)
        self.setIconSize(QSize(17, 17))
        self.setCursor(Qt.PointingHandCursor)
        self._ativo = False

    def definir(self, nome_icone, ativo, dica):
        self._ativo = ativo
        self.setIcon(icones.icone(nome_icone, styles.COR_ACCENT_CLARO if ativo else styles.COR_TEXTO_FRACO, 17))
        self.setToolTip(dica)
        self.update()

    def paintEvent(self, evento):
        super().paintEvent(evento)
        if not self._ativo:
            return
        pintor = QPainter(self)
        pintor.setRenderHint(QPainter.Antialiasing)
        pintor.setPen(Qt.NoPen)
        pintor.setBrush(QColor(styles.COR_ACCENT_CLARO))
        pintor.drawEllipse(QPointF(self.width() / 2, self.height() - 3), 2, 2)


class _Capa(QLabel):
    clicada = Signal()

    def mouseReleaseEvent(self, evento):
        if evento.button() == Qt.LeftButton and self.rect().contains(evento.position().toPoint()):
            self.clicada.emit()
        super().mouseReleaseEvent(evento)


class _SliderSeek(QSlider):
    """QSlider cujo clique pula exatamente para o ponto apontado."""

    seek_solicitado = Signal(int)

    def mouseReleaseEvent(self, event):
        super().mouseReleaseEvent(event)
        if event.button() != Qt.LeftButton:
            return
        valor = QStyle.sliderValueFromPosition(
            self.minimum(), self.maximum(), round(event.position().x()), max(1, self.width()),
        )
        self.setValue(valor)
        self.seek_solicitado.emit(valor)


class BarraPlayer(PainelVidro):
    """`ctrl`: o `ControladorReproducao` da janela. `ao_mudar_view(chave)`:
    capa, Letras e Fila. `ao_abrir_artista(nome)`: clique no artista."""

    def __init__(self, ctrl, *, ao_mudar_view, ao_abrir_artista, parent=None):
        super().__init__(parent)
        self._ctrl = ctrl
        self._compacto = False
        self._titulo = "Nenhuma faixa"
        self.setObjectName("playerBar")
        self.setFixedHeight(100)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(18, 10, 22, 10)
        layout.setSpacing(14)

        self._capa = _Capa()
        self._capa.setCursor(Qt.PointingHandCursor)
        self._capa.setToolTip("Expandir")
        self._capa.clicada.connect(lambda: ao_mudar_view("now"))
        self._capa.setObjectName("capaPlayer")
        self._capa.setAlignment(Qt.AlignCenter)
        self._capa.setFixedSize(LADO_CAPA_PLAYER, LADO_CAPA_PLAYER)
        self._capa.setPixmap(icones.pixmap("nota", styles.COR_TEXTO_FRACO, 26))

        self._label_faixa = QLabel("Nenhuma faixa")
        self._label_faixa.setObjectName("tituloFaixaPlayer")
        self._label_artista = faixas_ui.RotuloLink("")
        self._label_artista.setToolTip("Abrir o artista")
        self._label_artista.clicado.connect(
            lambda: ao_abrir_artista(ctrl.faixa_atual["artista"] if ctrl.faixa_atual else "")
        )
        bloco_texto = QVBoxLayout()
        bloco_texto.setSpacing(2)
        bloco_texto.addStretch()
        bloco_texto.addWidget(self._label_faixa)
        bloco_texto.addWidget(self._label_artista)
        bloco_texto.addStretch()
        self._area_texto = QWidget()
        self._area_texto.setLayout(bloco_texto)
        self._area_texto.setFixedWidth(LARGURA_TEXTO)

        self._botao_like = botao_icone(
            "coracao", "botaoLike", 38, 18, cor=styles.COR_TEXTO_FRACO, cor_ativa=styles.COR_LIKE, dica="Curtir",
        )
        self._botao_like.setIcon(faixas_ui.icone_curtir(18))
        self._botao_like.setCheckable(True)
        self._botao_like.clicked.connect(ctrl.curtir)

        self._botao_dislike = botao_icone(
            "dislike", "botaoDislike", 38, 17, cor=styles.COR_TEXTO_FRACO, cor_ativa=styles.COR_DISLIKE,
            dica="Não curtir e pular",
        )
        self._botao_dislike.setCheckable(True)
        self._botao_dislike.setIcon(faixas_ui.icone_nao_curtir(17))
        self._botao_dislike.clicked.connect(ctrl.nao_curtir)

        self._botao_caos = botao_icone(
            "dado", "botaoCaosPlayer", 38, 18, cor=styles.COR_TEXTO_FRACO, cor_ativa=styles.COR_ACCENT_CLARO,
        )
        self._botao_caos.setCheckable(True)
        self._botao_caos.clicked.connect(ctrl.alternar_caos)
        self._ao_mudar_caos(ctrl.caos_ativo)

        botao_anterior = botao_icone("anterior", "botaoIcone", 40, 20, dica="Anterior")
        botao_anterior.clicked.connect(ctrl.anterior)

        self._botao_play_pause = botao_icone("play", "botaoPlayPlayer", 40, 16, cor="#ffffff", dica="Tocar/pausar")
        self._botao_play_pause.clicked.connect(ctrl.alternar_play_pause)
        neon.aplicar(self._botao_play_pause, raio=26, alpha=220)

        botao_proximo = botao_icone("proximo", "botaoIcone", 40, 20, dica="Próxima")
        botao_proximo.clicked.connect(lambda: ctrl.proxima())

        self._slider_progresso = _SliderSeek(Qt.Horizontal)
        self._slider_progresso.setRange(0, 0)
        self._slider_progresso.setEnabled(False)
        self._slider_progresso.setCursor(Qt.PointingHandCursor)
        self._slider_progresso.seek_solicitado.connect(ctrl.buscar_posicao)
        self._label_decorrido = QLabel("0:00")
        self._label_decorrido.setObjectName("tempoPlayer")
        self._label_total = QLabel("0:00")
        self._label_total.setObjectName("tempoPlayer")

        self._slider_volume = QSlider(Qt.Horizontal)
        self._slider_volume.setRange(0, 100)
        self._slider_volume.setValue(config_mod.obter("volume_inicial"))
        self._slider_volume.setFixedWidth(110)
        self._slider_volume.setCursor(Qt.PointingHandCursor)
        self._slider_volume.valueChanged.connect(ctrl.definir_volume)

        # Aleatório e Repetir nas mesmas posições do Spotify (2026-09-26).
        self._botao_aleatorio = _BotaoModo()
        self._botao_aleatorio.clicked.connect(ctrl.alternar_aleatorio)
        self._botao_repetir = _BotaoModo()
        self._botao_repetir.clicked.connect(ctrl.alternar_repetir)
        self._atualizar_botoes_modo()

        controles = QHBoxLayout()
        controles.setSpacing(18)
        self._linha_controles = controles
        controles.addStretch()
        controles.addWidget(self._botao_aleatorio)
        controles.addWidget(botao_anterior)
        controles.addWidget(self._botao_play_pause)
        controles.addWidget(botao_proximo)
        controles.addWidget(self._botao_repetir)
        controles.addStretch()

        progresso = QHBoxLayout()
        progresso.setSpacing(10)
        progresso.addWidget(self._label_decorrido)
        progresso.addWidget(self._slider_progresso, stretch=1)
        progresso.addWidget(self._label_total)

        centro = QVBoxLayout()
        centro.setSpacing(6)
        centro.addLayout(controles)
        centro.addLayout(progresso)
        area_centro = QWidget()
        area_centro.setLayout(centro)

        botao_letras = botao_texto_icone("Letras", "letras", "botaoPlayerTexto", tamanho_icone=17)
        botao_letras.clicked.connect(lambda: ao_mudar_view("now"))
        botao_fila = botao_texto_icone("Fila", "fila", "botaoPlayerTexto", tamanho_icone=17)
        botao_fila.clicked.connect(lambda: ao_mudar_view("queue"))
        self._botoes_texto = {botao_letras: botao_letras.text(), botao_fila: botao_fila.text()}
        # Como no Spotify (pedido do usuário, 2026-09-26): botões sempre do
        # mesmo tamanho, só a linha do tempo cresce com a janela. Antes a
        # área central tinha largura máxima e a sobra esticava Letras/Fila.
        for botao in (botao_letras, botao_fila):
            botao.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
        for botao in (botao_letras, botao_fila, self._botao_like, self._botao_dislike, self._botao_caos):
            neon.aplicar(botao, raio=20, alpha=130)

        separador = QFrame()
        separador.setObjectName("separadorVertical")
        separador.setFixedSize(1, 30)

        self._painel_som = PainelSom(ctrl, self)
        botao_som = botao_icone("equalizador", "botaoIcone", 36, 18, dica="Som")
        botao_som.clicked.connect(lambda: self._painel_som.abrir(botao_som))
        icone_volume = QLabel()
        icone_volume.setPixmap(icones.pixmap("volume", styles.COR_TEXTO, 20))

        # Três blocos, como no Spotify: esquerda (capa, título, votos) e
        # direita (Letras, Fila, volume) encostados nas bordas e com a mesma
        # "fatia" de espaço (stretch 1 cada), e o centro com largura fixa,
        # recalculada em `ajustar_centro` até `LARGURA_MAX_CENTRO` - fica
        # sempre no meio da janela, e a sobra vira espaço vazio nos lados,
        # nunca botão ou barra esticados.
        bloco_esquerdo = QWidget()
        linha_esquerda = QHBoxLayout(bloco_esquerdo)
        linha_esquerda.setContentsMargins(0, 0, 0, 0)
        linha_esquerda.setSpacing(14)
        self._linha_esquerda = linha_esquerda
        for widget in (self._capa, self._area_texto, self._botao_like, self._botao_dislike, self._botao_caos):
            linha_esquerda.addWidget(widget)
        linha_esquerda.addStretch()

        bloco_direito = QWidget()
        linha_direita = QHBoxLayout(bloco_direito)
        linha_direita.setContentsMargins(0, 0, 0, 0)
        linha_direita.setSpacing(14)
        self._linha_direita = linha_direita
        linha_direita.addStretch()
        linha_direita.addWidget(botao_letras)
        linha_direita.addWidget(botao_fila)
        linha_direita.addSpacing(4)
        linha_direita.addWidget(separador)
        linha_direita.addSpacing(4)
        linha_direita.addWidget(botao_som)
        linha_direita.addWidget(icone_volume)
        linha_direita.addWidget(self._slider_volume)

        layout.addWidget(bloco_esquerdo, stretch=1)
        layout.addWidget(area_centro)
        layout.addWidget(bloco_direito, stretch=1)
        self._blocos = (bloco_esquerdo, area_centro, bloco_direito)

        self._definir_controles_habilitados(False)
        ctrl.faixa_mudou.connect(self._ao_mudar_faixa)
        ctrl.progresso.connect(self._ao_progresso)
        ctrl.tocando_mudou.connect(self._ao_mudar_tocando)
        ctrl.voto_mudou.connect(self._ao_mudar_voto)
        ctrl.capa_mudou.connect(self._ao_mudar_capa)
        ctrl.mensagem.connect(self.mostrar_mensagem)
        ctrl.caos_mudou.connect(self._ao_mudar_caos)
        ctrl.modos_mudaram.connect(lambda *_: self._atualizar_botoes_modo())

    # ---------------- layout ----------------

    def definir_compacto(self, compacto):
        """Botões sem texto e blocos mais estreitos (janela estreita)."""
        if compacto == self._compacto:
            return
        self._compacto = compacto
        for botao, texto in self._botoes_texto.items():
            botao.setText("" if compacto else texto)
            botao.setToolTip(texto.strip() if compacto else "")
            botao.setStyleSheet("padding: 9px 10px;" if compacto else "")
        self._area_texto.setFixedWidth(LARGURA_TEXTO_COMPACTO if compacto else LARGURA_TEXTO)
        self._mostrar_titulo()
        self._slider_volume.setFixedWidth(60 if compacto else 110)
        espacamento = 6 if compacto else 14
        self._linha_esquerda.setSpacing(espacamento)
        self._linha_direita.setSpacing(espacamento)
        self._linha_controles.setSpacing(10 if compacto else 18)
        self.ajustar_centro()

    def ajustar_centro(self):
        """Centro = o que sobra depois de reservar a MESMA largura pros dois
        lados (a do maior deles), limitado a `LARGURA_MAX_CENTRO` - assim ele
        fica exatamente no meio da janela."""
        esquerdo, centro, direito = self._blocos
        espacamento = self.layout().spacing() * 2
        margens = self.layout().contentsMargins()
        disponivel = self.width() - margens.left() - margens.right() - espacamento
        largura_esquerda = esquerdo.minimumSizeHint().width()
        largura_direita = direito.minimumSizeHint().width()
        minimo = LARGURA_MIN_CENTRO_COMPACTO if self._compacto else LARGURA_MIN_CENTRO
        simetrico = disponivel - 2 * max(largura_esquerda, largura_direita)
        if simetrico >= minimo:
            largura = min(LARGURA_MAX_CENTRO, simetrico)
        else:
            # Janela estreita: não dá pra centralizar exato sem sobrepor os
            # blocos - usa o espaço real que sobra entre eles.
            largura = max(minimo, disponivel - largura_esquerda - largura_direita)
        centro.setFixedWidth(largura)

    # ---------------- estado ----------------

    def mostrar_mensagem(self, texto):
        self._titulo = texto
        self._mostrar_titulo()

    def _mostrar_titulo(self):
        largura = self._area_texto.width() - 4
        self._label_faixa.setText(self._label_faixa.fontMetrics().elidedText(self._titulo, Qt.ElideRight, largura))
        self._label_faixa.setToolTip(self._titulo)

    def _definir_controles_habilitados(self, habilitado):
        for botao in (self._botao_dislike, self._botao_like):
            botao.setEnabled(habilitado)

    def _mostrar_capa_padrao(self, titulo, artista):
        self._capa.setPixmap(arte.capa_arredondada("generico", LADO_CAPA_PLAYER, 8, f"{artista}::{titulo}"))

    def _atualizar_botoes_modo(self):
        aleatorio, repetir = self._ctrl.aleatorio, self._ctrl.repetir
        self._botao_aleatorio.definir(
            "aleatorio", aleatorio,
            "Aleatório: ligado (sorteia a próxima entre as da fila)" if aleatorio else "Aleatório: desligado",
        )
        self._botao_repetir.definir("repetir_um" if repetir == "faixa" else "repetir", repetir != "desligado", DICA_REPETIR[repetir])

    def _ao_mudar_caos(self, ativo):
        self._botao_caos.setChecked(ativo)
        self._botao_caos.setToolTip(DICA_CAOS[ativo])

    def _ao_mudar_faixa(self, faixa):
        if not faixa:
            return
        titulo, artista = faixa["titulo"], faixa["artista"]
        self.mostrar_mensagem(titulo)
        self._label_artista.setText(artista)
        self._mostrar_capa_padrao(titulo, artista)
        self._definir_controles_habilitados(True)

    def _ao_progresso(self, posicao, duracao):
        if duracao:
            self._slider_progresso.setEnabled(True)
            self._slider_progresso.setRange(0, int(duracao))
            if not self._slider_progresso.isSliderDown():
                self._slider_progresso.setValue(min(int(posicao), int(duracao)))
        self._label_decorrido.setText(formatar_tempo(posicao))
        self._label_total.setText(formatar_tempo(duracao))

    def _ao_mudar_tocando(self, tocando):
        self._botao_play_pause.setIcon(icones.icone("pause" if tocando else "play", "#ffffff", 16))

    def _ao_mudar_voto(self, voto):
        self._botao_like.setChecked(voto == "positivo")
        self._botao_dislike.setChecked(voto == "negativo")

    def _ao_mudar_capa(self, imagem):
        faixa = self._ctrl.faixa_atual
        if imagem is None:
            if faixa:
                self._mostrar_capa_padrao(faixa["titulo"], faixa["artista"])
            return
        self._capa.setPixmap(arte.recortar_quadrado_arredondado(imagem, LADO_CAPA_PLAYER, 8))
