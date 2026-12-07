# componente: vidro v1 (fonte: Project-GAIA/componentes/vidro.py; atualizar com scripts/componentes.py)
"""Vidro fosco do Windows (Acrylic) nas janelas Qt, com cantos arredondados
nativos do Windows 11 e sem a borda clara do sistema.

Padrão visual do ecossistema desde 2026-12-06 ("Vidro em todas"), tirado do
ARGUS. `ctypes` puro, sem dependência do Qt além do `winId()` e de dois
atributos da janela; funciona com PySide6 e PyQt.

    vidro.preparar(janela)        # no __init__, antes do primeiro show()
    estado = vidro.aplicar(janela)  # depois de preparar; pode ser no __init__
    # estado == {"cantos": bool, "vidro": bool}

- `preparar(janela)`: fundo translúcido, com a janela pintando o próprio
  QSS. Tem de vir antes de a janela nativa existir (antes do `show()` ou de
  `winId()`).
- `aplicar(janela, cor, alfa)`: cantos, sem borda clara, barra de título
  na cor do vidro e o Acrylic tingido com `cor` (`alfa` de 0 a 255: mais alto, mais
  sólido). Serve para janela sem borda (`Qt.FramelessWindowHint`) e para
  janela com a barra de título do Windows (QDialog comum). Devolve o que deu
  certo; sem vidro (Windows antigo, erro), quem chama pinta um fundo sólido.
- `FUNDO_QSS`: o fundo do QSS da própria janela. Área com alfa zero numa
  janela translúcida deixa o clique passar para o que está atrás; este valor
  é quase invisível e segura o clique. No QSS o alfa de `rgba()` é fração
  (0 a 1): `rgba(0,0,0,1)` é preto sólido.
- Os filhos não podem pintar fundo opaco por herança: um `setStyleSheet`
  sem seletor (`"background-color: #0d0d0f"`) na janela pinta cada filho e
  esconde o vidro. Usar seletor (`QDialog { ... }`, `#nome { ... }`).

Custo: numa janela translúcida o Windows recompõe a janela inteira a cada
repintura. O SIREN mediu 83% de um núcleo com efeitos animados contra 16%
com a janela opaca. Janela com animação contínua mede antes de ligar o vidro.

Componente do ecossistema (`Project-GAIA/docs/COMPONENTES.md`): cada projeto
leva uma cópia idêntica, sem pacote compartilhado. Mudança se faz na fonte e
se espalha com `scripts/componentes.py`.
"""

import ctypes
import sys

COR_PADRAO = "#1a1a1d"
ALFA_PADRAO = 120
FUNDO_QSS = "rgba(0, 0, 0, 0.004)"

_DWMWA_USE_IMMERSIVE_DARK_MODE = 20
_DWMWA_WINDOW_CORNER_PREFERENCE = 33
_DWMWA_BORDER_COLOR = 34
_DWMWA_CAPTION_COLOR = 35
_DWMWA_COLOR_NONE = 0xFFFFFFFE
_DWMWCP_ROUND = 2
_WCA_ACCENT_POLICY = 19
_ACCENT_ENABLE_ACRYLICBLURBEHIND = 4


class _ACCENTPOLICY(ctypes.Structure):
    _fields_ = [
        ("AccentState", ctypes.c_uint),
        ("AccentFlags", ctypes.c_uint),
        ("GradientColor", ctypes.c_uint),
        ("AnimationId", ctypes.c_uint),
    ]


class _WINDOWCOMPOSITIONATTRIBDATA(ctypes.Structure):
    _fields_ = [
        ("Attribute", ctypes.c_int),
        ("Data", ctypes.POINTER(ctypes.c_int)),
        ("SizeOfData", ctypes.c_size_t),
    ]


def _windows(build_minimo=0):
    return sys.platform == "win32" and sys.getwindowsversion().build >= build_minimo


def _atributo_dwm(hwnd, atributo, valor):
    """`DwmSetWindowAttribute` com um inteiro; True se o Windows aceitou."""
    dado = ctypes.c_int(valor)
    return ctypes.windll.dwmapi.DwmSetWindowAttribute(
        hwnd, atributo, ctypes.byref(dado), ctypes.sizeof(dado)) == 0


def _cor_abgr(cor_hex, alfa):
    """"#RRGGBB" e alfa (0 a 255) no inteiro AABBGGRR que o Acrylic espera."""
    cor_hex = cor_hex.lstrip("#")
    r, g, b = (int(cor_hex[i:i + 2], 16) for i in (0, 2, 4))
    return (alfa << 24) | (b << 16) | (g << 8) | r


def preparar(janela):
    """Atributos do Qt que o vidro pede; antes de a janela nativa existir."""
    qt = _qt_do_widget(janela)
    janela.setAttribute(qt.WA_TranslucentBackground, True)
    # O fundo translúcido liga WA_NoSystemBackground, e com ele a janela de
    # topo sem borda não pinta o fundo do próprio QSS: sem o FUNDO_QSS, a
    # área vazia deixava o clique passar (medido na bandeja da GAIA).
    janela.setAttribute(qt.WA_NoSystemBackground, False)
    janela.setAttribute(qt.WA_StyledBackground, True)


def _qt_do_widget(janela):
    """Acha o módulo `Qt` da biblioteca da janela (subclasse de projeto)."""
    for classe in type(janela).__mro__:
        raiz = classe.__module__.split(".")[0]
        if raiz in ("PySide6", "PyQt6", "PyQt5", "PySide2"):
            return __import__(raiz + ".QtCore", fromlist=["Qt"]).Qt
    raise TypeError("vidro.preparar espera um widget Qt")


def cantos_redondos(janela):
    """Cantos arredondados do Windows 11 (build 22000+)."""
    if not _windows(22000):
        return False
    try:
        return _atributo_dwm(int(janela.winId()), _DWMWA_WINDOW_CORNER_PREFERENCE, _DWMWCP_ROUND)
    except Exception:
        return False


def sem_borda_clara(janela, cor=COR_PADRAO):
    """Tira o contorno de cor do sistema; a barra de título do Windows, se a
    janela tiver uma, fica escura e da cor do vidro (o Acrylic não chega nela)."""
    if not _windows():
        return False
    try:
        hwnd = int(janela.winId())
        _atributo_dwm(hwnd, _DWMWA_USE_IMMERSIVE_DARK_MODE, 1)
        _atributo_dwm(hwnd, _DWMWA_CAPTION_COLOR, _cor_abgr(cor, 0))
        return _atributo_dwm(hwnd, _DWMWA_BORDER_COLOR, _DWMWA_COLOR_NONE)
    except Exception:
        return False


def acrylic(janela, cor=COR_PADRAO, alfa=ALFA_PADRAO):
    """Acrylic tingido (`SetWindowCompositionAttribute`, Windows 10+)."""
    if not _windows():
        return False
    try:
        politica = _ACCENTPOLICY()
        politica.AccentState = _ACCENT_ENABLE_ACRYLICBLURBEHIND
        politica.GradientColor = _cor_abgr(cor, alfa)
        dados = _WINDOWCOMPOSITIONATTRIBDATA()
        dados.Attribute = _WCA_ACCENT_POLICY
        dados.SizeOfData = ctypes.sizeof(politica)
        dados.Data = ctypes.cast(ctypes.pointer(politica), ctypes.POINTER(ctypes.c_int))
        # BOOL de user32: zero é falha (o contrário do HRESULT do dwmapi).
        return ctypes.windll.user32.SetWindowCompositionAttribute(int(janela.winId()), ctypes.byref(dados)) != 0
    except Exception:
        return False


def aplicar(janela, cor=COR_PADRAO, alfa=ALFA_PADRAO):
    """Cantos, sem borda clara e Acrylic; devolve o que deu certo."""
    cantos = cantos_redondos(janela)
    sem_borda_clara(janela, cor)
    return {"cantos": cantos, "vidro": acrylic(janela, cor, alfa)}
