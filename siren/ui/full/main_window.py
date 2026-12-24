# -*- coding: utf-8 -*-
"""Janela do Modo Completo do SIREN - vidro fosco (Acrylic) tipo Argus,
biblioteca/playlists/fila/favoritos por cima do MESMO motor de reprodução
do Modo Leve (MPV + Playback Resolver + orquestrador compartilhado, ver
`playback/orquestrador.py`).

Visual "noturno azul" (2026-09-25): fundo azul marinho com brilho difuso
pintado aqui mesmo (`paintEvent`), sidebar/conteúdo/player como painéis
flutuantes arredondados, ícones vetoriais (`icones.py`) no lugar de emojis e
capa real da faixa tocando (thumbnail do YouTube, baixada em background).

A sidebar (`sidebar.py`) e a barra do player (`barra_player.py`) moram em
arquivos próprios desde 2026-12-08; aqui ficam a moldura, a navegação entre
telas, os efeitos de água e o redimensionamento."""
import time
from datetime import date

from PySide6.QtCore import QEvent, QPoint, QPointF, QRectF, Qt, QTimer
from PySide6.QtGui import QCursor, QLinearGradient, QPainter, QPixmap, QRadialGradient
from PySide6.QtWidgets import QApplication, QHBoxLayout, QInputDialog, QLineEdit, QMenu, QStackedWidget, QVBoxLayout, QWidget

from siren.core import config as config_mod
from siren.core import favoritos as favoritos_mod
from siren.core import mixes as mixes_mod
from siren.core import playlists as playlists_mod
from siren.core import sessao as sessao_mod
from siren.core import votos_pendentes as votos_pendentes_mod
from siren.core.log_player import registrar
from siren.playback.controlador import ControladorReproducao
from siren.ui import chrome
from siren.ui import dica
from siren.ui import mode_switch
from siren.ui.botoes_miniatura import BotoesMiniatura
from siren.ui.full import icones, styles, tema
from siren.ui.full.barra_player import BarraPlayer
from siren.ui.full.import_worker import AtualizadorMixes, EchoStatusWorker, ImportEchoVotesWorker
from siren.ui.full.ondas import CamadaOndas
from siren.ui.full.paineis import PainelVidro, botao_icone
from siren.ui.full.sidebar import Sidebar
from siren.ui.full.views.albuns import ViewAlbuns
from siren.ui.full.views.artista import ViewArtista
from siren.ui.full.views.artistas import ViewArtistas
from siren.ui.full.views.busca import ViewBusca
from siren.ui.full.views.descoberta import ViewDescoberta
from siren.ui.full.views.fila import ViewFila
from siren.ui.full.views.historico import ViewHistorico
from siren.ui.full.views.retrospectiva import ViewRetrospectiva
from siren.ui.full.views.inicio import ViewInicio
from siren.ui.full.views.playlists import ViewPlaylists
from siren.ui.full.views.tocando_agora import ViewTocandoAgora

MARGEM_PAINEIS = 10

# Efeitos de água/luar (ver FullWindow._animar_efeitos). Achado medindo
# (2026-09-25): a janela é translúcida (vidro fosco), e no Windows CADA
# atualização de tela reenvia a janela inteira ao compositor - ~8 ms fixos,
# por menor que seja o efeito. Por isso: um relógio só pra tudo (uma
# atualização por quadro, nunca várias) e taxa adaptativa - rápido só
# durante ondas curtas, lento pro que é contínuo, e o contínuo pausa sem
# foco ou sem música.
INTERVALO_RAPIDO_MS = 33  # ondas (gota, sonar) e transição do luar
INTERVALO_LENTO_MS = 90  # ambiente: reflexo da lua, cáusticas
CAUSTICAS_A_CADA = 3  # quadros lentos (~4 fps): é o efeito mais caro (~7 ms extras)
# Janela redimensionável (2026-09-26): sem a borda nativa do Windows (a
# janela é frameless), o redimensionamento pelas bordas precisa ser feito à
# mão - `startSystemResize` num clique perto da borda. Tamanho mínimo e
# modos compactos seguem o Spotify: janela estreita vira sidebar só com
# ícones e botões do player sem texto.
MARGEM_REDIMENSIONAR = 6
TAMANHO_MINIMO = (900, 620)
# Votos do ECHO na abertura: até 10 tentativas, 15 s entre elas (~2 min e meio).
TENTATIVAS_SYNC_VOTOS = 10
INTERVALO_SYNC_VOTOS_MS = 15000
# Depois da abertura, os votos do ECHO voltam a ser lidos a cada 3 min e ao
# trazer a janela para a frente (no máximo a cada 20 s), para a curtida feita
# pela Gala ou pelo ERIS aparecer sem reabrir o SIREN (2026-12-04).
INTERVALO_SYNC_PERIODICO_MS = 3 * 60 * 1000
INTERVALO_MINIMO_SYNC_FOCO_S = 20
LIMITE_SIDEBAR_COMPACTA = 1120  # largura da janela abaixo da qual a sidebar vira só ícones
LIMITE_PLAYER_COMPACTO = 1060
OPCOES_TEMA = {tema.AUTOMATICO: "Automático", tema.NORMAL: "Normal", **{c: t.nome for c, t in tema.TEMAS.items()}}
INFO_TEMA = "# Tema\nNo Automático, o SIREN muda sozinho no Halloween, no Natal e no Ano Novo. Trocar reabre a janela sem parar a música."
INTERVALO_SONAR = 0.8  # s entre pulsos enquanto o ECHO está sendo consultado
# Raios reduzidos em 2026-09-26 (eram 70 e 48 - "estão muito grandes"): o
# sonar agora fica em volta do pontinho do indicador do ECHO.
RAIO_GOTA = 26
RAIO_SONAR = 16
ATRASO_MIXES_MS = 10_000
RAIO_LUAR = 0.27  # fração da largura da janela


class FullWindow(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("SIREN")
        self.resize(1280, 820)
        self.setMinimumSize(*TAMANHO_MINIMO)
        self._maximizar_ao_mostrar = False
        self._cursor_borda = None
        caminho_fundo = tema.imagem_de_fundo()
        fundo = QPixmap(caminho_fundo) if caminho_fundo else QPixmap()
        self._fundo_tema = None if fundo.isNull() else fundo
        self._fundo_pronto = None  # (tamanho, imagem já no tamanho da janela)
        self._encerrado = False
        geometria = sessao_mod.carregar_janela()
        telas = [t.availableGeometry().getRect() for t in QApplication.screens()]
        if sessao_mod.geometria_visivel(geometria, telas):
            self.setGeometry(geometria["x"], geometria["y"], max(geometria["largura"], TAMANHO_MINIMO[0]),
                             max(geometria["altura"], TAMANHO_MINIMO[1]))
            self._maximizar_ao_mostrar = geometria.get("maximizada", False)

        # Toda a lógica de reprodução (fila, Caos, aleatório/repetir, votos,
        # sessão) mora no controlador, compartilhado com o miniplayer do Modo
        # Leve (2026-09-26); esta janela só mostra e reage aos sinais dele.
        self._ctrl = ControladorReproducao(self)
        self._player = self._ctrl.player
        self._fila = self._ctrl.fila
        self._tocando = False
        self._migrar_favoritos_legados()
        playlists_mod.remover_descobertas_legada()

        cor_fundo = styles.COR_FUNDO
        estado = chrome.configurar_janela_vidro_fosco(
            self, cor_fundo, alpha=130, acrylic_ativado=config_mod.obter("acrylic_ativado"),
            translucida=bool(config_mod.obter("janela_translucida")),
        )
        self._translucida = bool(config_mod.obter("janela_translucida"))
        folha_estilo = styles.QSS
        if not estado["acrylic_ok"]:
            # Sem suporte a Acrylic (Windows mais antigo, ou não-Windows) -
            # reforça um fundo sólido pra não sobrar texto sem nada atrás.
            folha_estilo += f"\nFullWindow {{ background: {cor_fundo}; }}"
        self.setStyleSheet(folha_estilo)

        self._barra_titulo = chrome.BarraTitulo(self, "SIREN")
        self._sidebar = Sidebar(
            ao_navegar=self._mudar_view, ao_abrir_playlist=self._abrir_playlist,
            ao_abrir_artista=self._abrir_artista, ao_criar_playlist=self._criar_playlist,
            ao_trocar_pro_leve=self._trocar_pro_leve,
        )
        self._stack = QStackedWidget()
        self._views = self._construir_views()
        for view in self._views.values():
            self._stack.addWidget(view)
        self._antes_de_expandir = self._views["home"]
        self._stack.currentChanged.connect(self._ao_trocar_tela)

        corpo = PainelVidro()
        corpo.setObjectName("painelConteudo")
        self._painel_conteudo = corpo
        layout_corpo = QVBoxLayout(corpo)
        layout_corpo.setContentsMargins(1, 1, 1, 1)
        layout_corpo.setSpacing(0)
        self._topbar = self._construir_topbar()
        layout_corpo.addWidget(self._topbar)
        layout_corpo.addWidget(self._stack, stretch=1)

        conteudo = QWidget()
        layout_conteudo = QHBoxLayout(conteudo)
        layout_conteudo.setContentsMargins(MARGEM_PAINEIS, 0, MARGEM_PAINEIS, 0)
        layout_conteudo.setSpacing(MARGEM_PAINEIS)
        layout_conteudo.addWidget(self._sidebar)
        layout_conteudo.addWidget(corpo, stretch=1)
        # Rastreamento de mouse nas áreas que encostam na borda da janela
        # (fundo, barra de título, moldura do conteúdo): sem ele o Qt não
        # manda MouseMove sem botão apertado, e o cursor de redimensionar
        # nunca aparecia (achado do usuário, 2026-09-26).
        for widget in (self, self._barra_titulo, conteudo):
            widget.setMouseTracking(True)

        self._barra_player = BarraPlayer(self._ctrl, ao_mudar_view=self._mudar_view, ao_abrir_artista=self._abrir_artista)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, MARGEM_PAINEIS)
        layout.setSpacing(MARGEM_PAINEIS)
        layout.addWidget(self._barra_titulo)
        layout.addWidget(conteudo, stretch=1)
        player_com_margem = QHBoxLayout()
        player_com_margem.setContentsMargins(MARGEM_PAINEIS, 0, MARGEM_PAINEIS, 0)
        player_com_margem.addWidget(self._barra_player)
        layout.addLayout(player_com_margem)

        self._atualizar_sidebar_playlists()
        self._mudar_view("home")
        self._sync_votos_ativa = False
        self._echo_conectado = False  # o que o indicador da sidebar mostra
        self._ultima_sync_votos = 0.0
        self._sincronizar_votos_echo()
        self._timer_sync_votos = QTimer(self)
        self._timer_sync_votos.timeout.connect(lambda: self._sincronizar_votos_echo(TENTATIVAS_SYNC_VOTOS))
        self._timer_sync_votos.start(INTERVALO_SYNC_PERIODICO_MS)
        # Seus mixes: refeitos pouco depois de abrir e quando as curtidas
        # mudam (com folga, para uma rajada de votos virar uma volta só).
        self._mixes = AtualizadorMixes(self)
        self._mixes.atualizado.connect(self._ao_atualizar_mixes)
        self._timer_mixes = QTimer(self)
        self._timer_mixes.setSingleShot(True)
        self._timer_mixes.timeout.connect(self._mixes.iniciar)
        self._timer_mixes.start(ATRASO_MIXES_MS)
        self._conectar_controlador()
        self._miniatura = BotoesMiniatura(self, self._ctrl)
        self._ctrl.retomar_sessao()

        self._intensidade_luar = 0.0
        self._efeitos_mouse = bool(config_mod.obter("efeitos_mouse_ativados"))
        self._ultimo_sonar = 0.0
        self._ultimo_clique = None
        self._tick_efeitos = 0
        self._camada_ondas = CamadaOndas(self)
        self._camada_ondas.setGeometry(self.rect())
        self._camada_ondas.raise_()
        self._efeitos_ambiente = bool(config_mod.obter("efeitos_ambiente_ativados"))
        self._ultimo_ambiente = 0.0
        self._quadros_ambiente = 0
        self._timer_efeitos = QTimer(self)
        self._timer_efeitos.setInterval(INTERVALO_LENTO_MS)
        self._timer_efeitos.timeout.connect(self._animar_efeitos)
        self._timer_efeitos.start()
        # Cliques vão pros widgets-filhos, nunca pra janela - só um filtro no
        # nível da aplicação enxerga todos (gota d'água e redimensionar pela borda).
        QApplication.instance().installEventFilter(self)
        self._aplicar_layout_responsivo()

    def paintEvent(self, evento):
        """Fundo da janela inteira: azul marinho e uma lua cheia difusa no canto superior
        direito, atrás do vidro - a lua da logo do SIREN. O luar fica mais
        forte enquanto a música toca e esmaece no pause. Tema de época com
        imagem (`tema.py`) mostra a imagem no lugar."""
        pintor = QPainter(self)
        if self._fundo_tema is not None:
            self._pintar_fundo_do_tema(pintor)
            return
        pintor.setRenderHint(QPainter.Antialiasing)
        altura = self.height()
        # Janela opaca (padrão): fundo 100% opaco. Translúcida: deixa o
        # Acrylic "respirar" um pouco por trás.
        opaco = not self._translucida
        base = QLinearGradient(0, 0, 0, altura)
        base.setColorAt(0, tema.cor(10, 20, 48, 255 if opaco else 246))
        base.setColorAt(0.5, tema.cor(6, 12, 30, 255 if opaco else 248))
        base.setColorAt(1, tema.cor(4, 8, 20, 255 if opaco else 250))
        pintor.fillRect(self.rect(), base)

        intensidade = 0.55 + 0.45 * self._intensidade_luar
        centro = self.posicao_lua()
        raio = self.width() * RAIO_LUAR
        luar = QRadialGradient(centro, raio)
        luar.setColorAt(0, tema.cor(190, 212, 255, int(95 * intensidade)))
        luar.setColorAt(0.25, tema.cor(96, 140, 230, int(50 * intensidade)))
        luar.setColorAt(1, tema.cor(59, 100, 200, 0))
        pintor.setPen(Qt.NoPen)
        pintor.setBrush(luar)
        pintor.drawEllipse(centro, raio, raio)
        disco = QRadialGradient(centro, 36)
        disco.setColorAt(0, tema.cor(240, 244, 255, int(150 * intensidade)))
        disco.setColorAt(0.8, tema.cor(225, 234, 255, int(120 * intensidade)))
        disco.setColorAt(1, tema.cor(225, 234, 255, 0))
        pintor.setBrush(disco)
        pintor.drawEllipse(centro, 36, 36)

    def _pintar_fundo_do_tema(self, pintor):
        """A imagem cobre a janela sem distorcer, presa no topo. A versão no
        tamanho da janela fica guardada: os efeitos repintam o tempo todo."""
        escala = self.devicePixelRatioF()
        tamanho = self.size() * escala
        if self._fundo_pronto is None or self._fundo_pronto[0] != tamanho:
            imagem = self._fundo_tema.scaled(tamanho, Qt.KeepAspectRatioByExpanding, Qt.SmoothTransformation)
            imagem = imagem.copy((imagem.width() - tamanho.width()) // 2, 0, tamanho.width(), tamanho.height())
            imagem.setDevicePixelRatio(escala)
            self._fundo_pronto = (tamanho, imagem)
        pintor.drawPixmap(0, 0, self._fundo_pronto[1])

    def posicao_lua(self):
        """Onde a lua fica, em coordenadas da janela - a Home usa pra alinhar
        o reflexo no mar da paisagem."""
        return QPointF(self.width() * 0.86, 70)

    def _retangulo_luar(self):
        raio = self.width() * RAIO_LUAR
        centro = self.posicao_lua()
        return QRectF(centro.x() - raio, centro.y() - raio, raio * 2, raio * 2).toAlignedRect()

    def resizeEvent(self, evento):
        super().resizeEvent(evento)
        if hasattr(self, "_barra_player"):
            self._aplicar_layout_responsivo()
            self._barra_player.ajustar_centro()
        if hasattr(self, "_camada_ondas"):
            self._camada_ondas.setGeometry(self.rect())
            self._camada_ondas.raise_()

    # ---------------- efeitos de água ----------------

    def _centro_em_janela(self, widget, ponto=None):
        ponto = ponto if ponto is not None else widget.rect().center()
        return QPointF(widget.mapTo(self, ponto))

    def _ponto_sonar(self):
        pill = self._sidebar.echo_pill
        return self._centro_em_janela(pill, QPoint(18, pill.height() // 2))

    def _sonar_necessario(self, agora):
        if not self._sidebar.echo_pill.isVisible():
            return False  # sidebar compacta esconde o indicador do ECHO, de onde o sonar sai
        worker_status = getattr(self, "_worker_status_echo", None)
        return (
            self._ctrl.aguardando_caos
            or (worker_status is not None and worker_status.isRunning())
            or self._views["home"].carregando()
        )

    def _animar_efeitos(self):
        """Relógio único de todos os efeitos: sonar do ECHO, avanço das
        ondas, transição do luar e o ambiente (reflexo da lua, cáusticas nas
        bordas)."""
        if not self.isVisible() or self.isMinimized():
            return
        agora = time.monotonic()
        self._tick_efeitos += 1

        # Cursor de redimensionar por polling: eventos de movimento sem botão
        # apertado não chegam de forma confiável nas áreas da borda (testado
        # em 2026-09-26 - só com mouseTracking o cursor não mudava).
        self._atualizar_cursor_borda(QCursor.pos())

        if self._sonar_necessario(agora) and agora - self._ultimo_sonar > INTERVALO_SONAR:
            self._camada_ondas.adicionar(self._ponto_sonar(), RAIO_SONAR, 1.2, "sonar")
            self._ultimo_sonar = agora

        self._camada_ondas.avancar()

        alvo_luar = 1.0 if self._tocando else 0.0
        luar_em_transicao = abs(alvo_luar - self._intensidade_luar) > 0.005
        if luar_em_transicao:
            # Transição curta (~1 s) e repintada a ~8 fps: a área do luar é
            # grande, e ninguém percebe degrau num brilho tão difuso.
            self._intensidade_luar += (alvo_luar - self._intensidade_luar) * 0.12
            if abs(alvo_luar - self._intensidade_luar) <= 0.02:
                self._intensidade_luar = alvo_luar
            if self._tick_efeitos % 4 == 0 or self._intensidade_luar == alvo_luar:
                self.update(self._retangulo_luar())

        ambiente_ativo = self._efeitos_ambiente and self.isActiveWindow() and self._tocando
        if ambiente_ativo and agora - self._ultimo_ambiente >= (INTERVALO_LENTO_MS - 5) / 1000:
            self._ultimo_ambiente = agora
            self._quadros_ambiente += 1
            self._views["home"].avancar_efeitos()
            if self._quadros_ambiente % CAUSTICAS_A_CADA == 0:
                angulo = (agora * 14) % 360
                for painel in (self._sidebar, self._painel_conteudo, self._barra_player):
                    painel.avancar(angulo)

        rapido = self._camada_ondas.ativa or luar_em_transicao or self._sonar_necessario(agora)
        intervalo = INTERVALO_RAPIDO_MS if rapido else INTERVALO_LENTO_MS
        if self._timer_efeitos.interval() != intervalo:
            self._timer_efeitos.setInterval(intervalo)

    def eventFilter(self, objeto, evento):
        """Gota d'água em qualquer clique dentro da janela. O mesmo clique
        pode chegar várias vezes (propaga do filho pro pai) - o carimbo de
        tempo do evento evita gotas duplicadas."""
        tipo = evento.type()
        if tipo in (QEvent.MouseMove, QEvent.HoverMove) and isinstance(objeto, QWidget) and objeto.window() is self:
            self._atualizar_cursor_borda(QCursor.pos())
        elif tipo == QEvent.Leave and objeto is self:
            self._atualizar_cursor_borda(QPoint(-100000, -100000))  # saiu da janela: cursor normal
        if tipo == QEvent.MouseButtonPress and isinstance(objeto, QWidget) and objeto.window() is self:
            if evento.button() == Qt.LeftButton:
                bordas = self._bordas_em(evento.globalPosition().toPoint())
                if bordas:
                    self.windowHandle().startSystemResize(bordas)
                    return True
        if tipo == QEvent.MouseButtonPress and self._efeitos_mouse and isinstance(objeto, QWidget) and objeto.window() is self:
            chave = (evento.timestamp(), evento.globalPosition().toPoint())
            if chave != self._ultimo_clique:
                self._ultimo_clique = chave
                centro = QPointF(self.mapFromGlobal(evento.globalPosition().toPoint()))
                self._camada_ondas.adicionar(centro, RAIO_GOTA, 0.6, "gota")
                self._camada_ondas.adicionar(centro, RAIO_GOTA * 0.55, 0.6, "gota", atraso=0.1)
                self._timer_efeitos.setInterval(INTERVALO_RAPIDO_MS)
        return False

    # ---------------- janela redimensionável ----------------

    def _bordas_em(self, ponto_global):
        """Quais bordas estão sob o ponto (vazio = nenhuma). Desligado com a
        janela maximizada, como no Windows."""
        if self.isMaximized() or self.isFullScreen():
            return Qt.Edges()
        ponto = self.mapFromGlobal(ponto_global)
        if not self.rect().contains(ponto):
            return Qt.Edges()
        bordas = Qt.Edges()
        if ponto.x() <= MARGEM_REDIMENSIONAR:
            bordas |= Qt.LeftEdge
        elif ponto.x() >= self.width() - MARGEM_REDIMENSIONAR - 1:
            bordas |= Qt.RightEdge
        if ponto.y() <= MARGEM_REDIMENSIONAR:
            bordas |= Qt.TopEdge
        elif ponto.y() >= self.height() - MARGEM_REDIMENSIONAR - 1:
            bordas |= Qt.BottomEdge
        return bordas

    def _atualizar_cursor_borda(self, ponto_global):
        bordas = self._bordas_em(ponto_global)
        formato = None
        if bordas in (Qt.LeftEdge | Qt.TopEdge, Qt.RightEdge | Qt.BottomEdge):
            formato = Qt.SizeFDiagCursor
        elif bordas in (Qt.RightEdge | Qt.TopEdge, Qt.LeftEdge | Qt.BottomEdge):
            formato = Qt.SizeBDiagCursor
        elif bordas & (Qt.LeftEdge | Qt.RightEdge):
            formato = Qt.SizeHorCursor
        elif bordas & (Qt.TopEdge | Qt.BottomEdge):
            formato = Qt.SizeVerCursor
        if formato == self._cursor_borda:
            return
        if self._cursor_borda is not None:
            QApplication.restoreOverrideCursor()
        if formato is not None:
            QApplication.setOverrideCursor(formato)
        self._cursor_borda = formato

    def _aplicar_layout_responsivo(self):
        """Sidebar só com ícones e botões do player sem texto quando a
        janela fica estreita."""
        self._sidebar.definir_compacta(self.width() < LIMITE_SIDEBAR_COMPACTA)
        self._barra_player.definir_compacto(self.width() < LIMITE_PLAYER_COMPACTO)

    def showEvent(self, evento):
        super().showEvent(evento)
        self._barra_player.ajustar_centro()
        if self._maximizar_ao_mostrar:
            self._maximizar_ao_mostrar = False
            QTimer.singleShot(0, self.showMaximized)

    def _salvar_janela(self):
        geometria = self.normalGeometry() if self.isMaximized() else self.geometry()
        sessao_mod.salvar_janela(geometria.x(), geometria.y(), geometria.width(), geometria.height(), self.isMaximized())

    def _definir_tocando(self, tocando):
        self._tocando = tocando

    # ---------------- topo e navegação ----------------

    def _construir_topbar(self):
        topo = QWidget()
        topo.setObjectName("topBar")
        topo.setAttribute(Qt.WA_StyledBackground, True)
        layout = QHBoxLayout(topo)
        layout.setContentsMargins(22, 14, 22, 8)
        layout.setSpacing(16)

        botao_inicio = botao_icone("inicio", "botaoCircular", 46, 20, dica="Início")
        botao_inicio.setStyleSheet("border-radius: 14px;")
        botao_inicio.clicked.connect(lambda: self._mudar_view("home"))

        self._campo_busca = QLineEdit()
        self._campo_busca.setObjectName("buscaGlobal")
        self._campo_busca.setPlaceholderText("O que você quer ouvir?")
        self._campo_busca.setClearButtonEnabled(True)
        self._campo_busca.setMaximumWidth(660)
        self._campo_busca.setFixedHeight(44)
        self._campo_busca.addAction(icones.icone("busca", styles.COR_TEXTO, 18), QLineEdit.LeadingPosition)
        self._campo_busca.returnPressed.connect(self._buscar)

        layout.addWidget(botao_inicio)
        layout.addWidget(self._campo_busca, stretch=1)
        layout.addStretch()
        self._botao_tema = botao_icone("paleta", "botaoCircular", 44, 19, dica=INFO_TEMA)
        self._botao_tema.clicked.connect(self._abrir_temas)
        layout.addWidget(self._botao_tema)
        return topo

    def _buscar(self):
        texto = self._campo_busca.text().strip()
        if not texto:
            return
        self._mudar_view("search", atualizar=False)
        self._views["search"].buscar(texto)

    def _criar_playlist(self):
        nome, ok = QInputDialog.getText(self, "Criar playlist", "Nome da playlist:")
        if not (ok and nome.strip()):
            return
        playlists_mod.criar(nome.strip())
        self._atualizar_sidebar_playlists()
        self._abrir_playlist(nome.strip())

    def _atualizar_sidebar_playlists(self):
        self._sidebar.atualizar()

    @staticmethod
    def _migrar_favoritos_legados():
        """Preserva estrelas antigas ao unificar Favoritos e Curtidas."""
        for faixa in favoritos_mod.carregar():
            playlists_mod.registrar_voto(faixa["titulo"], faixa["artista"], positivo=True)

    def _sincronizar_votos_echo(self, tentativa=1):
        """`tentativa` = TENTATIVAS_SYNC_VOTOS nas leituras periódicas: sem
        resposta do ECHO, espera a próxima em vez de repetir em 15 s."""
        if self._sync_votos_ativa:
            return
        self._sync_votos_ativa = True
        self._ultima_sync_votos = time.monotonic()
        worker = ImportEchoVotesWorker(self)
        worker.concluido.connect(lambda votos: self._aplicar_votos_echo(votos, tentativa))
        worker.finished.connect(self._fim_sync_votos)
        worker.finished.connect(worker.deleteLater)
        self._worker_votos = worker
        worker.start()

    def _fim_sync_votos(self):
        self._sync_votos_ativa = False

    def changeEvent(self, evento):
        super().changeEvent(evento)
        if (evento.type() == QEvent.ActivationChange and hasattr(self, "_timer_sync_votos") and self.isActiveWindow()
                and time.monotonic() - self._ultima_sync_votos >= INTERVALO_MINIMO_SYNC_FOCO_S):
            self._sincronizar_votos_echo(TENTATIVAS_SYNC_VOTOS)

    def _aplicar_votos_echo(self, votos, tentativa=1):
        # O SIREN costuma abrir alguns segundos antes do ECHO (2026-10-13,
        # achado real: 6 s de diferença). Sem resposta, tenta de novo em vez
        # de desistir até o próximo reinício.
        if votos is None:
            if tentativa < TENTATIVAS_SYNC_VOTOS:
                QTimer.singleShot(INTERVALO_SYNC_VOTOS_MS, lambda: self._sincronizar_votos_echo(tentativa + 1))
            return
        if not self._echo_conectado or self._views["home"].sem_echo():
            self._atualizar_pill_echo()  # o ECHO voltou: indicador e Início mudam juntos
        aprovadas, desaprovadas, pendentes_antes = votos
        mudaram = playlists_mod.aplicar_votos_echo(
            aprovadas, desaprovadas, pendentes_antes | votos_pendentes_mod.ids_pendentes(), remover_ausentes=True)
        if mudaram:
            registrar(f"VOTOS do ECHO sincronizados: {len(mudaram)} faixa(s)")
            self._ctrl.recarregar_votos()  # coração da faixa atual, sidebar e tela de playlist
            if self._stack.currentWidget() is self._views["home"]:
                self._views["home"].atualizar_biblioteca()

    def _abrir_playlist(self, nome):
        self._views["playlists"].abrir(nome)
        self._stack.setCurrentWidget(self._views["playlists"])
        self._marcar_navegacao(colecao=nome)

    def _tocar_playlist(self, nome):
        """Botão ▶ dos cartões da Home."""
        faixas = mixes_mod.faixas_de(nome)
        if not faixas:
            self._barra_player.mostrar_mensagem(f"\"{nome}\" ainda está vazia")
            return
        self._tocar_lista(faixas, f"playlist:{nome}")

    def _ao_atualizar_mixes(self):
        self._views["home"].atualizar_mixes()
        self._views["playlists"].atualizar_mixes()

    def _tocar_radio(self, nome):
        self._ctrl.iniciar_radio(nome)

    def _tocar_lista(self, faixas, origem):
        self._ctrl.tocar_lista(faixas, origem)

    def _enfileirar(self, faixa, origem):
        self._ctrl.enfileirar(faixa, origem)

    def _abrir_artista(self, nome):
        """Clique no nome do artista (Fila, player) - tela do artista."""
        if not nome:
            return
        self._views["artista"].abrir(nome)
        self._stack.setCurrentWidget(self._views["artista"])
        self._marcar_navegacao()

    def _abrir_album(self, artista, titulo):
        """Cartão da tela Álbuns: o álbum na tela do artista."""
        self._views["artista"].abrir(artista, album=titulo)
        self._stack.setCurrentWidget(self._views["artista"])
        self._marcar_navegacao()

    def _abrir_retrospectiva(self, ano):
        """Cartão da Retrospectiva na tela Início."""
        self._views["retrospectiva"].definir_ano(ano)
        self._mudar_view("retrospectiva")

    def _menu_de_temas(self):
        menu = QMenu(self)
        atual = config_mod.obter("tema")
        for chave, nome in OPCOES_TEMA.items():
            acao = menu.addAction(nome)
            acao.setCheckable(True)
            acao.setChecked(chave == atual)
            acao.triggered.connect(lambda _=False, c=chave: self._escolher_tema(c))
        return menu

    def _abrir_temas(self):
        self._menu_de_temas().exec(self._botao_tema.mapToGlobal(QPoint(0, self._botao_tema.height() + 6)))

    def _escolher_tema(self, chave):
        """As cores são lidas ao abrir: tema diferente reabre o Modo Completo,
        sem parar a música (a mesma troca do Modo Leve)."""
        config_mod.definir("tema", chave)
        if tema.escolhido(chave, date.today()) != tema.ATUAL:
            mode_switch.trocar_modo(QApplication.instance(), self, "full")

    def _trocar_pro_leve(self):
        mode_switch.trocar_modo(QApplication.instance(), self, "lite")

    def preparar_troca_de_modo(self):
        """`mode_switch`: tocando, esta janela segue tocando até o outro
        modo assumir (`troca_concluida` fecha esta janela); parada, devolve
        False e pode fechar na hora."""
        self._salvar_janela()
        return self._ctrl.iniciar_troca_de_modo()

    def _construir_views(self):
        views = {
            "home": ViewInicio(
                ao_tocar=self._tocar_faixa,
                ao_abrir_playlist=self._abrir_playlist,
                ao_iniciar_caos=self._iniciar_caos,
                ao_tocar_playlist=self._tocar_playlist,
                ao_abrir_retrospectiva=self._abrir_retrospectiva,
            ),
            "now": ViewTocandoAgora(
                player=self._player, fila=self._fila, ao_tocar_da_fila=self._ctrl.tocar_da_fila,
                ao_buscar_posicao=self._ctrl.buscar_posicao, ao_fechar=self._recolher_player,
            ),
            "playlists": ViewPlaylists(
                ao_tocar=self._tocar_faixa, fila=self._fila, ao_votar=self._votar_faixa_da_fila,
                ao_tocar_lista=self._tocar_lista, ao_tocar_radio=self._tocar_radio,
            ),
            "queue": ViewFila(
                self._fila, ao_tocar=self._tocar_faixa, ao_votar=self._votar_faixa_da_fila,
                ao_abrir_artista=self._abrir_artista,
            ),
            "artista": ViewArtista(
                ao_tocar=self._tocar_faixa, ao_tocar_lista=self._tocar_lista,
                ao_votar=self._votar_faixa_da_fila, ao_enfileirar=self._enfileirar,
            ),
            "search": ViewBusca(
                ao_tocar=self._tocar_faixa, ao_abrir_artista=self._abrir_artista, ao_abrir_album=self._abrir_album,
            ),
            "artistas": ViewArtistas(ao_abrir_artista=self._abrir_artista),
            "albuns": ViewAlbuns(ao_abrir_album=self._abrir_album),
            "descoberta": ViewDescoberta(ao_tocar=self._tocar_faixa, ao_abrir_artista=self._abrir_artista),
            "historico": ViewHistorico(
                ao_tocar_lista=self._tocar_lista, fila=self._fila, ao_abrir_artista=self._abrir_artista,
                ao_votar=self._ctrl.votar_e_pular,
            ),
            "retrospectiva": ViewRetrospectiva(
                ao_tocar=self._tocar_faixa, ao_tocar_lista=self._tocar_lista,
                ao_playlist_criada=self._atualizar_sidebar_playlists,
            ),
        }
        # Antes esta ligação ficava depois do `return` e nunca rodava: seguir um
        # artista só aparecia em Sua biblioteca na próxima volta ao Início.
        views["artista"].seguidos_mudaram.connect(self._atualizar_sidebar_playlists)
        return views

    def _expandir_player(self):
        """Capa ou Letras: abre o player expandido; de novo, volta à tela
        de antes. A sidebar continua marcando a tela de antes."""
        if self._stack.currentWidget() is self._views["now"]:
            self._recolher_player()
            return
        self._antes_de_expandir = self._stack.currentWidget()
        self._stack.setCurrentWidget(self._views["now"])

    def _recolher_player(self):
        self._stack.setCurrentWidget(self._antes_de_expandir)

    def _ao_trocar_tela(self, _indice):
        expandido = self._stack.currentWidget() is self._views["now"]
        self._sidebar.setVisible(not expandido)
        self._topbar.setVisible(not expandido)

    def _mudar_view(self, chave, atualizar=True):
        if chave == "now":
            self._expandir_player()
            return
        self._stack.setCurrentWidget(self._views[chave])
        if atualizar:
            self._views[chave].atualizar()
        self._marcar_navegacao(view=chave)
        if chave == "home":
            self._atualizar_sidebar_playlists()
        self._atualizar_pill_echo()

    def _marcar_navegacao(self, view=None, colecao=None):
        self._sidebar.marcar(view=view, colecao=colecao)

    def _atualizar_pill_echo(self):
        worker_atual = getattr(self, "_worker_status_echo", None)
        if worker_atual is not None and worker_atual.isRunning():
            return
        self._sidebar.definir_echo(styles.COR_TEXTO_FRACO, "verificando ECHO…")
        worker = EchoStatusWorker(self)
        worker.concluido.connect(self._mostrar_status_echo)
        worker.finished.connect(lambda w=worker: self._finalizar_status_echo(w))
        self._worker_status_echo = worker
        worker.start()

    def _mostrar_status_echo(self, conectado):
        self._echo_conectado = conectado
        if conectado:
            self._sidebar.definir_echo(styles.COR_ONLINE, "ECHO conectado")
            self._views["home"].echo_respondeu()
        else:
            self._sidebar.definir_echo(styles.COR_OFFLINE, "ECHO offline, tocando sem ele")

    def _finalizar_status_echo(self, worker):
        if worker is self._worker_status_echo:
            self._worker_status_echo = None
        worker.deleteLater()

    # ---------------- reprodução (controlador compartilhado) ----------------

    def _conectar_controlador(self):
        ctrl = self._ctrl
        # A barra do player liga os próprios sinais (faixa, progresso, voto, capa, modos).
        ctrl.faixa_mudou.connect(self._ao_mudar_faixa)
        ctrl.tocando_mudou.connect(self._definir_tocando)
        ctrl.fila_mudou.connect(self._atualizar_view_fila)
        ctrl.votos_mudaram.connect(self._atualizar_sidebar_playlists)
        ctrl.votos_mudaram.connect(self._views["playlists"].atualizar_votos)
        ctrl.votos_mudaram.connect(self._views["historico"].atualizar_votos)
        ctrl.votos_mudaram.connect(self._views["home"].atualizar_curtidas)
        ctrl.votos_mudaram.connect(lambda: self._timer_mixes.start(ATRASO_MIXES_MS))
        ctrl.troca_concluida.connect(self.close)
        ctrl.capa_mudou.connect(self._views["now"].definir_capa_video)

    def _ao_mudar_faixa(self, faixa):
        if faixa:
            self._views["now"].definir_faixa_atual(faixa["titulo"], faixa["artista"], self._ctrl.duracao or None)

    def _atualizar_view_fila(self):
        self._views["now"].atualizar_fila()
        if self._stack.currentWidget() is self._views["queue"]:
            self._views["queue"].atualizar()

    # Atalhos usados pelas telas (Início, Fila, Artista...): tudo vai pro controlador.
    def _tocar_faixa(self, titulo, artista, origem="fila", url=None):
        """`url`: vídeo exato, quando a faixa veio de um resultado da Busca."""
        self._ctrl.tocar_faixa(titulo, artista, origem=origem, url=url)

    def _iniciar_caos(self, *_):
        """Botões de Caos (o `clicked` do Qt manda um `checked` junto)."""
        self._ctrl.iniciar_caos()

    def _votar_faixa_da_fila(self, faixa, positivo):
        self._ctrl.votar_faixa(faixa, positivo)

    def closeEvent(self, event):
        if self._encerrado:
            # Achado em teste (2026-09-26): o closeEvent pode chegar 2x
            # (close() + saída da aplicação); na 2ª o MPV já foi encerrado.
            super().closeEvent(event)
            return
        self._encerrado = True
        self._salvar_janela()
        if self._cursor_borda is not None:
            QApplication.restoreOverrideCursor()
        QApplication.instance().removeEventFilter(self)
        self._timer_efeitos.stop()
        self._mixes.parar()
        self._views["playlists"].parar_buscas()
        self._views["albuns"].parar()
        self._miniatura.encerrar()
        self._ctrl.encerrar()
        super().closeEvent(event)


def criar_aplicacao():
    app = QApplication.instance() or QApplication([])
    dica.instalar()
    janela = FullWindow()
    return app, janela
