# -*- coding: utf-8 -*-
"""Botões na prévia da barra de tarefas: curtir, anterior, tocar/pausar e
próxima, como no Spotify (pedido do usuário, 2026-12-24).

É a barra de botões da miniatura do Windows (`ITaskbarList3`), por `ctypes`
puro. O Explorer avisa a janela com a mensagem `TaskbarButtonCreated` sempre
que cria o botão dela na barra: na abertura, depois de esconder e reabrir e
quando o próprio Explorer reinicia. Os botões são postos ali, e o clique
volta como `WM_COMMAND`. Serve às duas janelas: só lê o controlador e chama
as ações dele."""
import ctypes
import sys
from ctypes import wintypes

from PySide6.QtCore import QAbstractNativeEventFilter, QCoreApplication, QTimer
from PySide6.QtGui import QGuiApplication

from siren.core.log_player import registrar
from siren.ui.full import icones, styles

CURTIR, ANTERIOR, TOCAR, PROXIMA = range(1, 5)

LADO_ICONE = 16  # tamanho do ícone pequeno do Windows em 100% de escala
COR_BARRA_ESCURA = "#ffffff"
COR_BARRA_CLARA = "#0b1226"
COR_APAGADO = "#7d8496"  # o Windows não escurece sozinho o ícone do botão desligado

_WM_SETTINGCHANGE = 0x001A
_WM_COMMAND = 0x0111
_THBN_CLICKED = 0x1800
_THB_ICONE_DICA_ESTADO = 0x2 | 0x4 | 0x8
_THBF_ENABLED = 0x0
_THBF_DISABLED = 0x1
_CLSCTX_INPROC_SERVER = 1
_VT_RELEASE, _VT_HRINIT, _VT_ADICIONAR, _VT_ATUALIZAR = 2, 3, 15, 16


class _GUID(ctypes.Structure):
    _fields_ = [("a", ctypes.c_uint32), ("b", ctypes.c_uint16), ("c", ctypes.c_uint16), ("d", ctypes.c_ubyte * 8)]


class _THUMBBUTTON(ctypes.Structure):
    _fields_ = [
        ("dwMask", ctypes.c_uint32), ("iId", ctypes.c_uint), ("iBitmap", ctypes.c_uint),
        ("hIcon", ctypes.c_void_p), ("szTip", ctypes.c_wchar * 260), ("dwFlags", ctypes.c_uint32),
    ]


_CLSID_TASKBAR_LIST = _GUID(0x56FDF344, 0xFD6D, 0x11D0, (ctypes.c_ubyte * 8)(0x95, 0x8A, 0x00, 0x60, 0x97, 0xC9, 0xA0, 0x90))
_IID_TASKBAR_LIST3 = _GUID(0xEA1AFB91, 0x9E28, 0x4B86, (ctypes.c_ubyte * 8)(0x90, 0xE9, 0x9E, 0x9F, 0x8A, 0x5E, 0xEF, 0xAF))


def estado_dos_botoes(faixa, tocando, voto):
    """`[(id, ícone, dica, habilitado)]`, na ordem da miniatura. Tocar vale
    mesmo sem música: começa um Caos."""
    ativo = faixa is not None
    curtida = ativo and voto == "positivo"
    pausar = ativo and tocando
    return [
        (CURTIR, "coracao_cheio" if curtida else "coracao", "Curtir", ativo),
        (ANTERIOR, "anterior", "Anterior", ativo),
        (TOCAR, "pause" if pausar else "play", "Pausar" if pausar else "Tocar", True),
        (PROXIMA, "proximo", "Próxima", ativo),
    ]


def _barra_clara():
    """A miniatura segue o tema da barra de tarefas, que pode ser diferente
    do tema dos aplicativos."""
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize") as chave:
            return bool(winreg.QueryValueEx(chave, "SystemUsesLightTheme")[0])
    except (ImportError, OSError):
        return False


class _ListaTarefas:
    """O `ITaskbarList3` já ligado ao Explorer que está rodando."""

    def __init__(self):
        self._ponteiro = ctypes.c_void_p()
        ctypes.OleDLL("ole32").CoCreateInstance(
            ctypes.byref(_CLSID_TASKBAR_LIST), None, _CLSCTX_INPROC_SERVER,
            ctypes.byref(_IID_TASKBAR_LIST3), ctypes.byref(self._ponteiro),
        )
        self._metodo(_VT_HRINIT)(self._ponteiro)

    def _metodo(self, indice, *tipos, retorno=ctypes.HRESULT):
        tabela = ctypes.cast(self._ponteiro, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p))).contents
        return ctypes.WINFUNCTYPE(retorno, ctypes.c_void_p, *tipos)(tabela[indice])

    def _enviar(self, indice, hwnd, botoes):
        vetor = (_THUMBBUTTON * len(botoes))(*botoes)
        metodo = self._metodo(indice, wintypes.HWND, ctypes.c_uint, ctypes.POINTER(_THUMBBUTTON))
        metodo(self._ponteiro, hwnd, len(botoes), vetor)

    def adicionar(self, hwnd, botoes):
        self._enviar(_VT_ADICIONAR, hwnd, botoes)

    def atualizar(self, hwnd, botoes):
        self._enviar(_VT_ATUALIZAR, hwnd, botoes)

    def liberar(self):
        if self._ponteiro:
            self._metodo(_VT_RELEASE, retorno=ctypes.c_ulong)(self._ponteiro)
            self._ponteiro = ctypes.c_void_p()


class BotoesMiniatura(QAbstractNativeEventFilter):
    """Quem cria guarda a referência e chama `encerrar()` ao fechar a janela."""

    def __init__(self, janela, ctrl):
        super().__init__()
        self._janela = janela
        self._ctrl = ctrl
        self._lista = None
        self._mostrado = None  # último estado enviado ao Windows
        self._icones = {}  # (nome, cor, lado) -> HICON, vivo até o processo acabar
        self._acoes = {
            CURTIR: ctrl.curtir, ANTERIOR: ctrl.anterior, TOCAR: ctrl.alternar_play_pause, PROXIMA: ctrl.proxima,
        }
        # O Qt mostra ao filtro duas vezes a mesma mensagem postada (na fila e na
        # janela): o timer junta as duas numa criação só.
        self._timer_criar = QTimer(janela)
        self._timer_criar.setSingleShot(True)
        self._timer_criar.setInterval(0)
        self._timer_criar.timeout.connect(self._criar)
        self._msg_botao_criado = None
        if sys.platform != "win32":
            return
        self._msg_botao_criado = ctypes.windll.user32.RegisterWindowMessageW("TaskbarButtonCreated")
        QCoreApplication.instance().installNativeEventFilter(self)
        for sinal in (ctrl.faixa_mudou, ctrl.tocando_mudou, ctrl.voto_mudou):
            sinal.connect(self._ao_mudar)

    # ---------------- mensagens do Windows ----------------

    def nativeEventFilter(self, _tipo, mensagem):
        msg = wintypes.MSG.from_address(int(mensagem))
        if msg.message == self._msg_botao_criado:
            if msg.hWnd == int(self._janela.winId()):
                self._timer_criar.start()
        elif msg.message == _WM_COMMAND:
            if (msg.wParam >> 16) & 0xFFFF == _THBN_CLICKED and msg.hWnd == int(self._janela.winId()):
                self.clicar(msg.wParam & 0xFFFF)
                return True, 0
        elif msg.message == _WM_SETTINGCHANGE:
            QTimer.singleShot(0, self.atualizar)  # o tema da barra pode ter mudado
        return False, 0

    def clicar(self, identificador):
        """Fora do tratamento da mensagem, para não segurar o Explorer."""
        acao = self._acoes.get(identificador)
        if acao is not None and (identificador == TOCAR or self._ctrl.faixa_atual is not None):
            QTimer.singleShot(0, lambda: acao())

    # ---------------- estado ----------------

    def _ao_mudar(self, *_):
        self.atualizar()

    def _estado(self):
        cor = COR_BARRA_CLARA if _barra_clara() else COR_BARRA_ESCURA
        return cor, estado_dos_botoes(self._ctrl.faixa_atual, self._ctrl.tocando, self._ctrl.voto_atual)

    def _criar(self):
        """Botão novo na barra: lista nova, porque a antiga aponta para o
        Explorer que pode ter acabado de fechar."""
        if self._lista is not None:
            self._lista.liberar()
            self._lista = None
        try:
            self._lista = _ListaTarefas()
            estado = self._estado()
            self._lista.adicionar(int(self._janela.winId()), self._montar(*estado))
            self._mostrado = estado
        except OSError as erro:
            registrar(f"ERRO nos botões da miniatura: {erro}")

    def atualizar(self):
        if self._lista is None:
            return
        estado = self._estado()
        if estado == self._mostrado:
            return
        try:
            self._lista.atualizar(int(self._janela.winId()), self._montar(*estado))
            self._mostrado = estado
        except OSError as erro:
            registrar(f"ERRO ao atualizar os botões da miniatura: {erro}")

    def _montar(self, cor, botoes):
        return [
            _THUMBBUTTON(
                _THB_ICONE_DICA_ESTADO, identificador, 0,
                self._hicon(nome, self._cor_do_icone(nome, cor, habilitado)), dica,
                _THBF_ENABLED if habilitado else _THBF_DISABLED,
            )
            for identificador, nome, dica, habilitado in botoes
        ]

    @staticmethod
    def _cor_do_icone(nome, cor, habilitado):
        if not habilitado:
            return COR_APAGADO
        return styles.COR_LIKE if nome == "coracao_cheio" else cor

    def _hicon(self, nome, cor):
        # Na escala da tela de maior escala: nítido em todas.
        escala = max((tela.devicePixelRatio() for tela in QGuiApplication.screens()), default=1.0)
        chave = (nome, cor, round(LADO_ICONE * escala))
        if chave not in self._icones:
            self._icones[chave] = icones.pixmap(nome, cor, LADO_ICONE, escala=escala).toImage().toHICON()
        return self._icones[chave]

    def encerrar(self):
        self._timer_criar.stop()
        app = QCoreApplication.instance()
        if self._msg_botao_criado is not None and app is not None:
            app.removeNativeEventFilter(self)
        if self._lista is not None:
            self._lista.liberar()
            self._lista = None
