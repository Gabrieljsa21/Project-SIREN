# -*- coding: utf-8 -*-
"""Tabela de faixas comum a todas as listas do Modo Completo (0.15.0).

Busca, Playlists, Fila, Artista, Histórico e Descoberta usam esta mesma
tabela: número, título (capa, nome e artista), as colunas que você escolher
e as ações da linha. Cada tela diz quais colunas oferece e quais vêm ligadas;
a escolha fica em `config.json` (uma chave por tela) e se muda pelo clique
direito no cabeçalho ou pelo botão "Colunas".

Os dados que faltam chegam em segundo plano, em threads daemon (uma QThread
ainda rodando ao fechar a janela derruba o processo): álbum e duração pelo
ECHO, visualizações, data e curtidas pelo YouTube. Cada um só é buscado se a
coluna dele estiver à mostra, menos o YouTube das playlists, que também
define a ordem padrão (mais vistas primeiro).

As células com widget (título e ações) são criadas só para as linhas que
aparecem na tela: montar as 998 de Não Curtidas de uma vez travava a janela.
O arraste de linhas (Fila e Playlists) segue o padrão do editor da Gesture
Wheel do LOKI: retrato semitransparente da linha e uma linha dourada onde
ela vai entrar."""
import queue
import threading
import time
import weakref
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime

from PySide6.QtCore import QEvent, QMimeData, QObject, QPoint, QRect, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QCursor, QDrag, QFont, QIcon, QPainter, QPen, QPixmap
from PySide6.QtWidgets import (
    QAbstractItemView, QApplication, QHBoxLayout, QHeaderView, QMenu, QPushButton,
    QTableWidget, QTableWidgetItem, QWidget,
)

from shiboken6 import isValid

from siren.core import cache_faixas as cache_mod
from siren.core import formato
from siren.core import config as config_mod
from siren.integrations import capas as capas_mod
from siren.integrations import echo_client
from siren.playback import resolver
from siren.ui.full import faixas as faixas_ui
from siren.ui.full import icones, styles

# chave -> (título no cabeçalho, largura), na ordem em que aparecem
COLUNAS = {
    "album": ("Álbum", 200),
    "visualizacoes": ("Visualizações", 130),
    "data": ("Publicada", 120),
    "curtidas": ("Curtidas", 100),
    "origem": ("Origem", 190),
    "adicionada_em": ("Adicionada em", 120),
    "tocada_em": ("Tocada em", 120),
    "duracao": ("Duração", 80),
}
COLUNAS_YOUTUBE = ("visualizacoes", "data", "curtidas")
COLUNAS_ECHO = ("album", "duracao")
A_DIREITA = ("visualizacoes", "curtidas", "duracao")
LARGURA_NUMERO = 44
LARGURA_NUMERO_MIL = 62  # de "1.000" para cima, o número não cabe em 44 px
APERTO_MAXIMO = 0.7
ALTURA_SEPARADOR = 46
YOUTUBE_PARALELAS = 4
LADO_BOTAO = 34
DICA_COLUNAS = "Colunas\nEscolhe o que a tabela mostra. O clique direito no cabeçalho abre a mesma lista."
ALTURA_BOTAO_COLUNAS = 26
LARGURA_CANTO = 112  # a última coluna sempre cabe o botão Colunas do cabeçalho

_tabelas = weakref.WeakSet()  # para as tabelas da mesma tela mudarem juntas


def descrever_origem(origem):
    origem = origem or "fila"
    if origem.startswith("caos:"):
        return f"Rádio · {origem.split(':', 1)[1]}"
    if origem.startswith("playlist:"):
        return f"Playlist · {origem.split(':', 1)[1]}"
    if origem.startswith("album:"):
        return f"Álbum · {origem.split(':', 1)[1]}"
    if origem.startswith("artista:"):
        return f"Artista · {origem.split(':', 1)[1]}"
    return {
        "caos": "Caos", "descoberta": "Descoberta", "busca": "Busca", "fila": "Adicionada por você",
        "historico": "Histórico", "curtidas": "Curtidas", "desconhecida": "-",
    }.get(origem, origem.capitalize())


def texto_ano(instante):
    """Ano de publicação ("2007"), no lugar do "há 19 anos" de antes
    (2026-12-07)."""
    if not instante:
        return None
    try:
        return str(datetime.fromtimestamp(float(instante)).year)
    except (OverflowError, OSError, ValueError):
        return None


def descrever_quando(instante):
    if not instante:
        return "-"
    minutos = int((time.time() - instante) // 60)
    if minutos < 1:
        return "agora"
    if minutos < 60:
        return f"há {minutos} min"
    return datetime.fromtimestamp(instante).strftime("%H:%M")


def descrever_tocada(iso):
    try:
        quando = datetime.fromisoformat(iso)
    except (TypeError, ValueError):
        return "-"
    return quando.strftime("%H:%M" if quando.date() == datetime.now().date() else "%d/%m %H:%M")


def chave_faixa(faixa):
    return f"{faixa['artista'].strip().lower()}::{faixa['titulo'].strip().lower()}"


def dados_youtube(faixa):
    """O que a própria faixa traz (resultado da Busca) por cima do cache."""
    dados = dict(cache_mod.dados_youtube(faixa["titulo"], faixa["artista"]) or {})
    for campo in ("visualizacoes", "data", "curtidas"):
        if faixa.get(campo) is not None:
            dados[campo] = faixa[campo]
    return dados


def _segundos(faixa):
    if faixa.get("duracao"):
        return faixa["duracao"]
    info = cache_mod.obter(faixa["titulo"], faixa["artista"]) or {}
    return info.get("duracao") or dados_youtube(faixa).get("duracao")


def valor(coluna, faixa):
    """Valor cru da coluna, para ordenar (None vai para o fim)."""
    if coluna in COLUNAS_YOUTUBE:
        return dados_youtube(faixa).get(coluna)
    if coluna == "duracao":
        return _segundos(faixa)
    if coluna == "album":
        return ((cache_mod.obter(faixa["titulo"], faixa["artista"]) or {}).get("album") or "").lower() or None
    if coluna == "titulo":
        return faixa["titulo"].lower()
    return faixa.get({"tocada_em": "tocado_em"}.get(coluna, coluna))


def texto(coluna, faixa, aguardando=False):
    """Texto da célula; `aguardando` mostra "…" enquanto a busca do dado não
    terminou."""
    vazio = "…" if aguardando else "-"
    if coluna == "visualizacoes":
        return faixas_ui.formatar_contagem(valor(coluna, faixa)) or vazio
    if coluna == "curtidas":
        return faixas_ui.formatar_contagem(valor(coluna, faixa)) or vazio
    if coluna == "data":
        return texto_ano(valor(coluna, faixa)) or vazio
    if coluna == "duracao":
        segundos = _segundos(faixa)
        return cache_mod.formatar_duracao(segundos) if segundos else faixas_ui.texto_duracao(faixa)
    if coluna == "album":
        return faixas_ui.texto_album(faixa)
    if coluna == "origem":
        return descrever_origem(faixa.get("origem"))
    if coluna == "adicionada_em":
        return descrever_quando(faixa.get("adicionada_em"))
    if coluna == "tocada_em":
        return descrever_tocada(faixa.get("tocado_em"))
    return ""


def celula_acoes(botoes):
    celula = QWidget()
    layout = QHBoxLayout(celula)
    layout.setContentsMargins(0, 0, 8, 0)
    layout.setSpacing(2)
    layout.addStretch()
    for botao in botoes:
        layout.addWidget(botao)
    return celula


def _botao_colunas(tabela):
    """Botão Colunas no canto direito do cabeçalho, dentro da tabela, ao
    lado dos títulos que ele liga e desliga (2026-12-07: solto no topo da
    tela ficava longe das colunas; só o ícone ficou feio, então volta o
    botão com texto, menor, na altura do cabeçalho)."""
    botao = QPushButton("  Colunas", tabela.horizontalHeader())
    botao.setObjectName("botaoColunas")
    botao.setFixedHeight(ALTURA_BOTAO_COLUNAS)
    botao.setIcon(icones.icone("fila", styles.COR_TEXTO_FRACO, 14))
    botao.setIconSize(QSize(14, 14))
    botao.setCursor(Qt.PointingHandCursor)
    botao.setToolTip(DICA_COLUNAS)
    botao.setFocusPolicy(Qt.NoFocus)  # sem o contorno de foco depois do clique

    def redesenhar():
        botao.setAttribute(Qt.WA_UnderMouse, botao.rect().contains(botao.mapFromGlobal(QCursor.pos())))
        janela = botao.window()
        canto = botao.mapTo(janela, QPoint(0, 0))
        janela.update(canto.x(), canto.y(), botao.width(), botao.height())

    def abrir():
        # O menu abre embaixo do botão, com a borda direita alinhada à dele.
        tabela.abrir_menu_colunas(botao.mapToGlobal(QPoint(botao.width(), botao.height() + 4)), alinhar_direita=True)
        # O menu prende o mouse e a dica fica por cima: o fundo translúcido do
        # botão ficava com uma mancha mais clara onde foi clicado até a
        # janela repintar. Repinta a área inteira depois que o menu some.
        QTimer.singleShot(60, redesenhar)

    botao.clicked.connect(abrir)
    return botao


class _MenuColunas(QMenu):
    """Menu que continua aberto ao marcar uma coluna, para escolher várias
    de uma vez; a marca é um check azul à esquerda (o indicador nativo do
    QMenu some no tema escuro)."""

    def __init__(self, parent=None):
        super().__init__(parent)
        vazio = QPixmap(16, 16)
        vazio.fill(Qt.transparent)
        self._sem_check = QIcon(vazio)
        self._check = icones.icone("check", styles.COR_ACCENT_CLARO, 16, espessura=2.4)

    def adicionar(self, texto, marcada, ao_mudar):
        acao = self.addAction(self._check if marcada else self._sem_check, texto)
        acao.setData(marcada)

        def alternar():
            nova = not acao.data()
            acao.setData(nova)
            acao.setIcon(self._check if nova else self._sem_check)
            ao_mudar(nova)

        acao.triggered.connect(alternar)

    def mouseReleaseEvent(self, evento):
        acao = self.activeAction()
        if acao is not None and acao.isEnabled():
            acao.trigger()
            return
        super().mouseReleaseEvent(evento)


class _TabelaArrastavel(QTableWidget):
    """`QTableWidget` que reordena linhas por arraste, sem o `InternalMove`
    nativo (que não carrega os widgets de célula junto com a linha). Emite
    `linha_movida(origem, destino)`; quem reordena de fato é a tela."""

    linha_movida = Signal(int, int)
    MIME = "application/x-siren-linha"

    def __init__(self, parent=None):
        super().__init__(parent)
        self.arrastar_ativo = False
        self._linha_pressionada = None
        self._pos_pressionada = None
        self._y_indicador = None
        self._linha_hover = None
        self.viewport().installEventFilter(self)
        self.verticalScrollBar().valueChanged.connect(lambda _v: self._atualizar_hover())

    # O hover pinta a linha inteira, como a seleção: o `::item:hover` do QSS
    # acende só a célula, e as células com widget (título, ações) nem recebem
    # o movimento do mouse, por isso a linha sai do cursor.
    def setCellWidget(self, linha, coluna, widget):
        widget.installEventFilter(self)
        super().setCellWidget(linha, coluna, widget)

    def eventFilter(self, alvo, evento):
        if evento.type() in (QEvent.Enter, QEvent.Leave):
            self._atualizar_hover()
        return super().eventFilter(alvo, evento)

    def _atualizar_hover(self):
        viewport = self.viewport()
        pos = viewport.mapFromGlobal(QCursor.pos())
        linha = self.rowAt(pos.y()) if viewport.rect().contains(pos) else -1
        linha = linha if linha >= 0 else None
        if linha != self._linha_hover:
            self._linha_hover = linha
            viewport.update()

    def leaveEvent(self, evento):
        self._linha_hover = None
        self.viewport().update()
        super().leaveEvent(evento)

    def definir_arraste(self, ativo):
        self.arrastar_ativo = ativo
        self.setAcceptDrops(ativo)
        self.viewport().setAcceptDrops(ativo)

    def mousePressEvent(self, evento):
        if evento.button() == Qt.LeftButton and self.arrastar_ativo:
            self._linha_pressionada = self.rowAt(int(evento.position().y()))
            self._pos_pressionada = evento.position()
        super().mousePressEvent(evento)

    def mouseMoveEvent(self, evento):
        if (
            self._linha_pressionada is not None and self._linha_pressionada >= 0
            and evento.buttons() & Qt.LeftButton
            and (evento.position() - self._pos_pressionada).manhattanLength() >= QApplication.startDragDistance()
        ):
            linha = self._linha_pressionada
            self._linha_pressionada = None
            self._iniciar_arraste(linha, evento.position())
            return
        self._atualizar_hover()
        super().mouseMoveEvent(evento)

    def mouseReleaseEvent(self, evento):
        self._linha_pressionada = None
        super().mouseReleaseEvent(evento)

    def _retangulo_linha(self, linha):
        return QRect(0, self.rowViewportPosition(linha), self.viewport().width(), self.rowHeight(linha))

    def _iniciar_arraste(self, linha, posicao):
        retangulo = self._retangulo_linha(linha)
        retrato = self.viewport().grab(retangulo)
        semi_transparente = QPixmap(retrato.size())
        semi_transparente.setDevicePixelRatio(retrato.devicePixelRatio())
        semi_transparente.fill(Qt.transparent)
        pintor = QPainter(semi_transparente)
        pintor.setOpacity(0.75)
        pintor.drawPixmap(0, 0, retrato)
        pintor.end()

        mime = QMimeData()
        mime.setData(self.MIME, str(linha).encode("ascii"))
        drag = QDrag(self)
        drag.setMimeData(mime)
        drag.setPixmap(semi_transparente)
        drag.setHotSpot(QPoint(int(posicao.x()), int(posicao.y()) - retangulo.top()))
        drag.exec(Qt.MoveAction)
        self._definir_indicador(None)

    def _destino(self, y):
        """Posição de inserção (0..rowCount) para um `y` do viewport."""
        linha = self.rowAt(int(y))
        if linha < 0:
            return self.rowCount() if y > 0 else 0
        return linha + 1 if y > self._retangulo_linha(linha).center().y() else linha

    def _definir_indicador(self, destino):
        if destino is None or self.rowCount() == 0:
            self._y_indicador = None
        elif destino >= self.rowCount():
            self._y_indicador = self._retangulo_linha(self.rowCount() - 1).bottom()
        else:
            self._y_indicador = self.rowViewportPosition(destino)
        self.viewport().update()

    def dragEnterEvent(self, evento):
        if evento.source() is self and evento.mimeData().hasFormat(self.MIME):
            evento.acceptProposedAction()
        else:
            evento.ignore()

    def dragMoveEvent(self, evento):
        if evento.source() is not self:
            evento.ignore()
            return
        self._definir_indicador(self._destino(evento.position().y()))
        evento.acceptProposedAction()

    def dragLeaveEvent(self, evento):
        self._definir_indicador(None)

    def dropEvent(self, evento):
        if evento.source() is not self or not evento.mimeData().hasFormat(self.MIME):
            evento.ignore()
            return
        origem = int(bytes(evento.mimeData().data(self.MIME)).decode("ascii"))
        destino = self._destino(evento.position().y())
        self._definir_indicador(None)
        evento.acceptProposedAction()
        if destino not in (origem, origem + 1):
            self.linha_movida.emit(origem, destino)

    def paintEvent(self, evento):
        super().paintEvent(evento)
        linha = self._linha_hover
        if linha is not None and linha < self.rowCount() and not self.selectionModel().isRowSelected(linha):
            pintor = QPainter(self.viewport())
            pintor.fillRect(self._retangulo_linha(linha), QColor(255, 255, 255, 13))
            pintor.end()
        if self._y_indicador is None:
            return
        pintor = QPainter(self.viewport())
        pintor.setRenderHint(QPainter.Antialiasing)
        pintor.setPen(QPen(QColor(styles.COR_OURO), 2))
        y = max(1, min(self._y_indicador, self.viewport().height() - 1))
        pintor.drawLine(8, y, self.viewport().width() - 8, y)
        pintor.setBrush(QColor(styles.COR_OURO))
        pintor.drawEllipse(QPoint(8, y), 3, 3)


class _Sinais(QObject):
    """Ponte das threads daemon para a tela."""

    youtube = Signal(int, str)
    youtube_fim = Signal(int)
    echo = Signal(int, str)
    capa = Signal(str, bytes)


# Capas do álbum de cada linha (Deezer, cache em `data/capas/`). Ficam na
# memória para a mesma faixa não ir ao disco de novo em outra lista; duas
# threads daemon atendem todas as tabelas, só as linhas visíveis pedem.
CAPAS_PARALELAS = 2
_capas_memoria = {}
_capas_pedidas = {}  # chave -> quem espera a capa (a mesma faixa pode estar em várias listas)
# Pilha (a última pedida sai primeiro): a lista que acabou de aparecer
# ganha capa antes das que já estavam na fila.
_fila_capas = queue.LifoQueue()
_trabalhadores_capas = []


def _baixar_capa(faixa):
    if faixa.get("id_album"):
        return capas_mod.capa_lancamento(faixa["id_album"], faixa.get("url_capa"))
    return capas_mod.capa_faixa(faixa["titulo"], faixa["artista"])


def _trabalhar_capas():
    while True:
        chave, faixa = _fila_capas.get()
        esperando = [(e, p) for e, p in _capas_pedidas.get(chave, []) if not p.is_set()]
        if not esperando:
            _capas_pedidas.pop(chave, None)  # as listas sumiram: pede de novo quando aparecer
            continue
        try:
            dados = _baixar_capa(faixa) or b""
        except Exception:  # noqa: BLE001 - uma capa nunca derruba a thread
            dados = b""
        _capas_memoria[chave] = dados
        for entregar, parar in _capas_pedidas.pop(chave, []):
            if not parar.is_set():
                entregar(chave, dados)


def _pedir_capa(chave, faixa, entregar, parar):
    ja_pedida = chave in _capas_pedidas
    _capas_pedidas.setdefault(chave, []).append((entregar, parar))
    if ja_pedida:
        return
    while len(_trabalhadores_capas) < CAPAS_PARALELAS:
        thread = threading.Thread(target=_trabalhar_capas, daemon=True, name="siren-capas")
        thread.start()
        _trabalhadores_capas.append(thread)
    _fila_capas.put((chave, faixa))


class _EntregaCapas(QObject):
    """Leva as capas das threads até a interface. Uma só, para o app todo, e
    a thread guarda apenas o número do pedido: soltar numa thread a última
    referência a um objeto do Qt o destrói fora da interface. O widget pode
    sumir antes da capa; isso se vê na entrega, com `isValid`: conectar
    função Python ao sinal `destroyed` derrubava o processo (2026-12-24)."""

    _chegou = Signal(int, bytes)

    def __init__(self):
        super().__init__()
        self._pedidos = {}
        self._ultimo = 0
        self._chegou.connect(self._entregar, Qt.QueuedConnection)

    def registrar(self, dono, ao_chegar):
        self._ultimo += 1
        self._pedidos[self._ultimo] = (dono, ao_chegar)
        return self._ultimo

    def enviar(self, numero, dados):
        self._chegou.emit(numero, dados)

    def _entregar(self, numero, dados):
        dono, ao_chegar = self._pedidos.pop(numero)
        if isValid(dono):
            ao_chegar(dados)


_entrega_capas = None


def carregar_capa(dono, faixa, ao_chegar):
    """Capa da faixa para um widget avulso (cartão, tela do player):
    `ao_chegar(bytes)` na hora, se já estiver na memória, ou quando chegar.
    `dono`: o widget; destruído, o pedido é esquecido."""
    chave = chave_faixa(faixa)
    if chave in _capas_memoria:
        ao_chegar(_capas_memoria[chave])
        return
    global _entrega_capas
    if _entrega_capas is None:
        _entrega_capas = _EntregaCapas()
    entrega = _entrega_capas
    numero = entrega.registrar(dono, ao_chegar)
    _pedir_capa(chave, faixa, lambda _chave, dados: entrega.enviar(numero, dados), threading.Event())


def separador(texto):
    """Linha de título entre as faixas ("Hoje", "Ontem"), para `mostrar`."""
    return {"separador": texto, "titulo": "", "artista": ""}


class TabelaFaixas(_TabelaArrastavel):
    """`chave_config`: onde a escolha de colunas fica salva. `disponiveis` e
    `padrao`: colunas de `COLUNAS` que a tela oferece e as que vêm ligadas.
    `acoes(faixa, linha)`: botões da linha (sem ela, a tabela não tem a
    coluna de ações). `ao_tocar(linha, faixa)`: duplo clique ou Enter.
    `youtube`: "colunas" busca os dados do YouTube só com uma coluna deles à
    mostra, "sempre" busca de qualquer jeito (ordem das playlists), "nunca"
    usa só o que a faixa traz (Busca). `ordenavel`: clicar no cabeçalho
    ordena (só onde a ordem não é sua). `altura_pelo_conteudo`: sem rolagem
    própria, para telas que rolam inteiras (Artista). `marcar_puladas`: título
    apagado nas não curtidas (True lê `faixa["voto"]`; ou uma função)."""

    youtube_andamento = Signal(int, int)  # feitos, total
    youtube_pronto = Signal()

    def __init__(self, chave_config, disponiveis, padrao, *, acoes=None, largura_acoes=0, ao_tocar=None,
                 ao_abrir_artista=None, youtube="colunas", ordenavel=False, arrastavel=False,
                 altura_pelo_conteudo=False, marcar_puladas=False, parent=None):
        super().__init__(parent)
        _tabelas.add(self)
        self._chave_config = chave_config
        self._disponiveis = [c for c in COLUNAS if c in disponiveis]
        self._padrao = list(padrao)
        self._acoes = acoes
        self._largura_acoes = max(largura_acoes if acoes is not None else 0, LARGURA_CANTO)
        self._ao_tocar = ao_tocar
        self._ao_abrir_artista = ao_abrir_artista
        self._modo_youtube = youtube
        self._ordenavel = ordenavel
        self._altura_pelo_conteudo = altura_pelo_conteudo
        self._marcar_puladas = marcar_puladas
        self._faixas = []
        self._posicoes = {}
        self._ordem = None  # (coluna, crescente) ou None = ordem original
        self._criadas = set()
        self._colunas = self._ler_colunas()
        self._sinais = _Sinais(self)
        self._sinais.youtube.connect(self._ao_chegar_youtube)
        self._sinais.youtube_fim.connect(self._ao_terminar_youtube)
        self._sinais.echo.connect(self._ao_chegar_echo)
        self._sinais.capa.connect(self._ao_chegar_capa)
        self._geracao = 0
        self._parar = threading.Event()
        self._youtube_pendentes = set()
        self._youtube_feitos = 0
        self._youtube_total = 0
        self._echo_rodando = False
        self.definir_arraste(arrastavel)

        self.setObjectName("tabelaFaixas")
        self.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.setSelectionMode(QAbstractItemView.SingleSelection)
        self.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.setShowGrid(False)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setMouseTracking(True)
        self.setHorizontalScrollMode(QAbstractItemView.ScrollPerPixel)
        self.setVerticalScrollMode(QAbstractItemView.ScrollPerPixel)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        if altura_pelo_conteudo:
            self.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.verticalHeader().setVisible(False)
        self.verticalHeader().setDefaultSectionSize(faixas_ui.ALTURA_LINHA)
        cabecalho = self.horizontalHeader()
        cabecalho.setHighlightSections(False)
        cabecalho.setStretchLastSection(False)
        cabecalho.setDefaultAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        cabecalho.setContextMenuPolicy(Qt.CustomContextMenu)
        cabecalho.customContextMenuRequested.connect(lambda pos: self.abrir_menu_colunas(cabecalho.mapToGlobal(pos)))
        cabecalho.setSectionsClickable(ordenavel)
        cabecalho.sectionClicked.connect(self._ao_clicar_cabecalho)
        self.botao_colunas = _botao_colunas(self)
        cabecalho.sectionResized.connect(lambda *_a: self._posicionar_botao_colunas())
        cabecalho.geometriesChanged.connect(self._posicionar_botao_colunas)
        self.horizontalScrollBar().valueChanged.connect(lambda _v: self._posicionar_botao_colunas())
        self.cellDoubleClicked.connect(lambda linha, _c: self._tocar(linha))
        self.verticalScrollBar().valueChanged.connect(lambda _v: self._criar_visiveis())
        self._configurar_colunas()

    # ---------------- colunas ----------------

    def _ler_colunas(self):
        salvas = config_mod.obter(self._chave_config)
        escolhidas = self._padrao if salvas is None else salvas
        return [c for c in self._disponiveis if c in escolhidas]

    def colunas(self):
        """Ordem final: #, Título, opcionais à mostra e ações."""
        # "acoes" sempre fecha a tabela: mesmo sem botões de linha, o canto do
        # cabeçalho guarda o botão de colunas.
        return ["numero", "titulo"] + self._colunas + ["acoes"]

    def abrir_menu_colunas(self, posicao_global, alinhar_direita=False):
        menu = _MenuColunas(self)
        for chave in self._disponiveis:
            menu.adicionar(COLUNAS[chave][0], chave in self._colunas,
                           lambda marcada, c=chave: self.alternar_coluna(c, marcada))
        if alinhar_direita:
            posicao_global = QPoint(posicao_global.x() - menu.sizeHint().width(), posicao_global.y())
        menu.exec(posicao_global)

    def alternar_coluna(self, chave, visivel):
        escolhidas = [c for c in self._colunas if c != chave] + ([chave] if visivel else [])
        config_mod.definir(self._chave_config, [c for c in self._disponiveis if c in escolhidas])
        for tabela in list(_tabelas):
            if tabela._chave_config == self._chave_config:
                tabela._recarregar_colunas()

    def _recarregar_colunas(self):
        self._colunas = self._ler_colunas()
        self._montar()
        self._buscar_dados()

    def _configurar_colunas(self):
        colunas = self.colunas()
        rotulos = {"numero": "#", "titulo": "Título", "acoes": ""}
        rotulos.update({c: r for c, (r, _l) in COLUNAS.items()})
        self.setColumnCount(len(colunas))
        self.setHorizontalHeaderLabels([rotulos[c] for c in colunas])
        cabecalho = self.horizontalHeader()
        for indice, coluna in enumerate(colunas):
            cabecalho.setSectionResizeMode(indice, QHeaderView.Fixed)
            if coluna in A_DIREITA:
                self.horizontalHeaderItem(indice).setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
        if self._ordem is not None and self._ordem[0] in colunas:
            cabecalho.setSortIndicatorShown(True)
            cabecalho.setSortIndicator(colunas.index(self._ordem[0]),
                                       Qt.AscendingOrder if self._ordem[1] else Qt.DescendingOrder)
        else:
            cabecalho.setSortIndicatorShown(False)
        self._ajustar_larguras()

    def _largura(self, coluna):
        if coluna == "numero":
            return LARGURA_NUMERO if len(self._faixas) < 1000 else LARGURA_NUMERO_MIL
        if coluna == "acoes":
            return self._largura_acoes
        return COLUNAS[coluna][1]

    def resizeEvent(self, evento):
        super().resizeEvent(evento)
        self._ajustar_larguras()
        self._posicionar_botao_colunas()

    def _posicionar_botao_colunas(self):
        cabecalho = self.horizontalHeader()
        ultima = self.columnCount() - 1
        if ultima < 0:
            return
        direita = cabecalho.sectionViewportPosition(ultima) + cabecalho.sectionSize(ultima)
        self.botao_colunas.adjustSize()
        x = min(direita, cabecalho.width()) - self.botao_colunas.width() - 8
        self.botao_colunas.move(max(0, x), (cabecalho.height() - ALTURA_BOTAO_COLUNAS) // 2)
        self.botao_colunas.raise_()
        QTimer.singleShot(0, self._criar_visiveis)

    def showEvent(self, evento):
        super().showEvent(evento)
        QTimer.singleShot(0, self._criar_visiveis)

    def _ajustar_larguras(self):
        """Título fica com o que sobra, nunca menos que
        `LARGURA_MINIMA_TITULO`. Em janela estreita as colunas opcionais do
        meio cedem até `APERTO_MAXIMO`; só com colunas demais aparece
        rolagem horizontal."""
        colunas = self.colunas()
        if self.columnCount() != len(colunas):
            return
        disponivel = self.viewport().width()
        if self.verticalScrollBar().isVisible():
            disponivel = self.width() - self.verticalScrollBar().width() - 2
        larguras = {c: self._largura(c) for c in colunas if c != "titulo"}
        # A última fica inteira: o botão Colunas mora no cabeçalho dela.
        flexiveis = [c for c in colunas[:-1] if c in COLUNAS]
        falta = sum(larguras.values()) + faixas_ui.LARGURA_MINIMA_TITULO - disponivel
        if falta > 0 and flexiveis:
            total = sum(larguras[c] for c in flexiveis)
            fator = max(APERTO_MAXIMO, (total - falta) / total)
            larguras.update({c: int(larguras[c] * fator) for c in flexiveis})
        for indice, coluna in enumerate(colunas):
            if coluna != "titulo":
                self.setColumnWidth(indice, larguras[coluna])
        soma = sum(larguras.values())
        self.setColumnWidth(1, max(faixas_ui.LARGURA_MINIMA_TITULO, disponivel - soma))

    # ---------------- conteúdo ----------------

    def mostrar(self, faixas):
        """Troca as faixas e busca o que falta delas. Pode ter linhas de
        `separador`, que somem quando você ordena por uma coluna."""
        self._faixas_originais = list(faixas)
        self._posicoes = {id(f): i for i, f in enumerate(f for f in self._faixas_originais if "separador" not in f)}
        self._aplicar_ordem()
        self._montar()
        self._buscar_dados()

    def reordenar(self, faixas):
        """Mesmas faixas em outra ordem (arraste, ordem padrão): sem buscar
        nada de novo."""
        self._faixas_originais = list(faixas)
        self._posicoes = {id(f): i for i, f in enumerate(self._faixas_originais)}
        self._aplicar_ordem()
        rolagem = self.verticalScrollBar().value()
        self._montar()
        self.verticalScrollBar().setValue(rolagem)

    def faixas(self):
        return list(self._faixas)

    def faixa(self, linha):
        faixa = self._faixas[linha] if 0 <= linha < len(self._faixas) else None
        return None if faixa is None or "separador" in faixa else faixa

    def faixa_selecionada(self):
        return self.faixa(self.currentRow())

    def _aplicar_ordem(self):
        faixas = list(getattr(self, "_faixas_originais", []))
        if self._ordem is not None and self._ordem[0] != "numero":
            coluna, crescente = self._ordem
            faixas = [f for f in faixas if "separador" not in f]
            com_valor = [f for f in faixas if valor(coluna, f) is not None]
            sem_valor = [f for f in faixas if valor(coluna, f) is None]
            com_valor.sort(key=lambda f: valor(coluna, f), reverse=not crescente)
            faixas = com_valor + sem_valor
        self._faixas = faixas

    def _ao_clicar_cabecalho(self, indice):
        if not self._ordenavel:
            return
        coluna = self.colunas()[indice]
        if coluna == "acoes":
            return
        if coluna == "numero":
            self._ordem = None
        elif self._ordem and self._ordem[0] == coluna:
            self._ordem = (coluna, not self._ordem[1])
        else:
            # números grandes primeiro (mais vistas, mais longas); texto de A a Z
            self._ordem = (coluna, coluna in ("titulo", "album", "origem"))
        self._aplicar_ordem()
        self._montar()

    def _montar(self):
        # Zera antes: `setItem` não tira um widget de célula antigo.
        self.clearContents()
        self.clearSpans()
        self.setRowCount(0)
        self._criadas = set()
        self._configurar_colunas()
        self.setRowCount(len(self._faixas))
        cor_fraca = QColor(styles.COR_TEXTO_FRACO)
        for linha, faixa in enumerate(self._faixas):
            if "separador" in faixa:
                self._montar_separador(linha, faixa["separador"])
                continue
            for indice, coluna in enumerate(self.colunas()):
                if coluna in ("titulo", "acoes"):
                    self.setItem(linha, indice, QTableWidgetItem(""))
                    continue
                item = QTableWidgetItem(self._texto(coluna, faixa, linha))
                if coluna == "album":
                    item.setToolTip(item.text())
                alinhamento = Qt.AlignRight | Qt.AlignVCenter if coluna in A_DIREITA else Qt.AlignLeft | Qt.AlignVCenter
                item.setTextAlignment(Qt.AlignCenter if coluna == "numero" else alinhamento)
                item.setForeground(cor_fraca)
                self.setItem(linha, indice, item)
        if self._altura_pelo_conteudo:
            self.setFixedHeight(self.horizontalHeader().height() + faixas_ui.ALTURA_LINHA * len(self._faixas) + 18)
        self._ajustar_larguras()
        QTimer.singleShot(0, self._criar_visiveis)

    def _montar_separador(self, linha, texto_linha):
        item = QTableWidgetItem(texto_linha)
        item.setFlags(Qt.NoItemFlags)
        fonte = QFont(self.font())
        fonte.setPixelSize(15)
        fonte.setBold(True)
        item.setFont(fonte)
        item.setForeground(QColor(styles.COR_TEXTO))
        item.setTextAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        self.setItem(linha, 0, item)
        self.setSpan(linha, 0, 1, self.columnCount())
        self.setRowHeight(linha, ALTURA_SEPARADOR)

    def _texto(self, coluna, faixa, linha):
        if coluna == "numero":
            return formato.numero(self._posicoes.get(id(faixa), linha) + 1)
        aguardando = (coluna in COLUNAS_YOUTUBE and chave_faixa(faixa) in self._youtube_pendentes)
        return texto(coluna, faixa, aguardando)

    def atualizar_textos(self, chave=None):
        """Refaz as células de texto (todas, ou só as da faixa `chave`)."""
        colunas = self.colunas()
        for linha, faixa in enumerate(self._faixas):
            if "separador" in faixa or (chave is not None and chave_faixa(faixa) != chave):
                continue
            for indice, coluna in enumerate(colunas):
                if coluna not in ("numero", "titulo", "acoes") and self.item(linha, indice) is not None:
                    self.item(linha, indice).setText(self._texto(coluna, faixa, linha))

    def recriar_widgets(self):
        """Votos mudaram em outro lugar: refaz título e ações das linhas."""
        for linha in self._criadas:
            for indice in (1, self.columnCount() - 1):
                self.removeCellWidget(linha, indice)
        self._criadas = set()
        self._criar_visiveis()

    def _criar_visiveis(self):
        if not self._faixas or not self.isVisible():
            return
        altura = self.viewport().height()
        primeira = max(0, self.rowAt(0))
        ultima = self.rowAt(altura - 1)
        ultima = len(self._faixas) - 1 if ultima < 0 else ultima
        tem_acoes = self._acoes is not None
        for linha in range(primeira, ultima + 1):
            if linha in self._criadas or self.isRowHidden(linha):
                continue
            faixa = self._faixas[linha]
            if "separador" in faixa:
                continue
            if callable(self._marcar_puladas):
                pulada = self._marcar_puladas(faixa)
            else:
                pulada = self._marcar_puladas and faixa.get("voto") == "negativo"
            celula = faixas_ui.CelulaTitulo(faixa, self._ao_abrir_artista, pulada=pulada)
            self.setCellWidget(linha, 1, celula)
            self._mostrar_capa(celula, faixa)
            if tem_acoes:
                self.setCellWidget(linha, self.columnCount() - 1, celula_acoes(self._acoes(faixa, linha)))
            self._criadas.add(linha)

    def filtrar(self, combina):
        """Esconde as linhas em que `combina(faixa)` é falso; devolve
        quantas ficaram."""
        visiveis = 0
        for linha, faixa in enumerate(self._faixas):
            mostrar = combina(faixa)
            self.setRowHidden(linha, not mostrar)
            visiveis += mostrar
        QTimer.singleShot(0, self._criar_visiveis)
        return visiveis

    def _tocar(self, linha):
        faixa = self.faixa(linha)
        if faixa is not None and self._ao_tocar is not None:
            self._ao_tocar(linha, faixa)

    def keyPressEvent(self, evento):
        if evento.key() in (Qt.Key_Return, Qt.Key_Enter) and self.currentRow() >= 0:
            self._tocar(self.currentRow())
            return
        super().keyPressEvent(evento)

    # ---------------- dados em segundo plano ----------------

    def _buscar_dados(self):
        self._parar.set()
        self._parar = threading.Event()
        self._geracao += 1
        self._youtube_pendentes = set()
        self._youtube_feitos = self._youtube_total = 0
        self._echo_rodando = False
        mostrar_youtube = any(c in self._colunas for c in COLUNAS_YOUTUBE)
        faixas = [f for f in self._faixas if "separador" not in f]
        if self._modo_youtube == "sempre" or (self._modo_youtube == "colunas" and mostrar_youtube):
            pendentes = {}
            for faixa in faixas:
                if cache_mod.precisa_youtube(faixa["titulo"], faixa["artista"]):
                    pendentes.setdefault(chave_faixa(faixa), faixa)
            self._youtube_pendentes = set(pendentes)
            self._youtube_total = len(pendentes)
            if pendentes:
                threading.Thread(target=self._rodar_youtube, args=(self._geracao, list(pendentes.values()), self._parar),
                                 name="youtube-tabela", daemon=True).start()
            self.youtube_andamento.emit(0, self._youtube_total)
            if self._youtube_pendentes:
                self.atualizar_textos()
        if any(c in self._colunas for c in COLUNAS_ECHO):
            vistas, pendentes = set(), []
            for faixa in faixas:
                chave = (faixa["titulo"], faixa["artista"])
                if chave not in vistas and cache_mod.precisa_consultar(*chave):
                    vistas.add(chave)
                    pendentes.append(chave)
            if pendentes:
                self._echo_rodando = True
                threading.Thread(target=self._rodar_echo, args=(self._geracao, pendentes, self._parar),
                                 name="echo-tabela", daemon=True).start()

    def parar(self):
        self._parar.set()

    def _mostrar_capa(self, celula, faixa):
        chave = chave_faixa(faixa)
        if chave in _capas_memoria:
            celula.definir_capa(_capas_memoria[chave])
        else:
            _pedir_capa(chave, faixa, lambda c, d: self._emitir(self._sinais.capa, c, d), self._parar)

    def _ao_chegar_capa(self, chave, dados):
        if not dados:
            return
        for linha in self._criadas:
            if linha < len(self._faixas) and chave_faixa(self._faixas[linha]) == chave:
                celula = self.cellWidget(linha, 1)
                if celula is not None:
                    celula.definir_capa(dados)

    def _emitir(self, sinal, *args):
        try:
            sinal.emit(*args)
        except RuntimeError:
            pass  # a tela já foi fechada

    def _rodar_youtube(self, geracao, faixas, parar):
        def uma(faixa):
            if parar.is_set():
                return
            dados = resolver.dados_youtube(faixa["titulo"], faixa["artista"])
            if parar.is_set():
                return  # trocou de lista ou fechou: o dado vem na próxima vez
            cache_mod.registrar_youtube(faixa["titulo"], faixa["artista"], dados)
            if not parar.is_set():
                self._emitir(self._sinais.youtube, geracao, chave_faixa(faixa))

        with ThreadPoolExecutor(max_workers=YOUTUBE_PARALELAS) as executor:
            list(executor.map(uma, faixas))
        if not parar.is_set():
            self._emitir(self._sinais.youtube_fim, geracao)

    def _rodar_echo(self, geracao, faixas, parar):
        for titulo, artista in faixas:
            if parar.is_set():
                return
            info = echo_client.obter_info_faixa(artista, titulo)
            if info is None:
                return  # ECHO fora do ar: tenta de novo na próxima vez que a lista abrir
            cache_mod.registrar(titulo, artista, album=info.get("album"), duracao=info.get("duracao"), consultado=True)
            self._emitir(self._sinais.echo, geracao, chave_faixa({"titulo": titulo, "artista": artista}))

    def _ao_chegar_youtube(self, geracao, chave):
        if geracao != self._geracao:
            return
        self._youtube_pendentes.discard(chave)
        self._youtube_feitos += 1
        self.atualizar_textos(chave)
        self.youtube_andamento.emit(self._youtube_feitos, self._youtube_total)

    def _ao_terminar_youtube(self, geracao):
        if geracao != self._geracao:
            return
        self._youtube_pendentes = set()
        self._youtube_feitos = self._youtube_total
        self.atualizar_textos()
        self.youtube_andamento.emit(self._youtube_feitos, self._youtube_total)
        self.youtube_pronto.emit()

    def _ao_chegar_echo(self, geracao, chave):
        if geracao == self._geracao:
            self.atualizar_textos(chave)
