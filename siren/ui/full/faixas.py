# -*- coding: utf-8 -*-
"""Peças compartilhadas das listas de faixas em tabela (tela Fila e tela do
artista, 2026-09-26): célula de título com capa e artista clicável, botões
de ação por linha e o worker que busca álbum/duração no ECHO."""
import threading
import time
from concurrent.futures import ThreadPoolExecutor

from PySide6.QtCore import QObject, QSize, Qt, QThread, Signal
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QSizePolicy, QVBoxLayout, QWidget

from siren.core import cache_faixas as cache_mod
from siren.integrations import echo_client
from siren.playback import resolver
from siren.ui.full import arte, icones, styles

LADO_CAPA = 40
ALTURA_LINHA = 58
LARGURA_MINIMA_TITULO = 260  # abaixo disso a tabela ganha barra de rolagem horizontal


class RotuloElidido(QLabel):
    """Corta com "…" quando não cabe, em vez de vazar pra cima da coluna
    vizinha."""

    def __init__(self, texto, estilo=""):
        super().__init__(texto)
        self._completo = texto
        self.setStyleSheet(estilo)
        self.setMinimumWidth(20)
        self.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        self.setToolTip(texto)

    def resizeEvent(self, evento):
        super().resizeEvent(evento)
        self.setText(self.fontMetrics().elidedText(self._completo, Qt.ElideRight, max(0, self.width())))


class RotuloLink(QLabel):
    """Texto clicável (nome do artista): sublinha no hover e emite
    `clicado`, como no Spotify."""

    clicado = Signal()

    def __init__(self, texto, cor=styles.COR_TEXTO_FRACO, tamanho=12):
        super().__init__(texto)
        self._estilo = f"font-size: {tamanho}px; color: {cor};"
        self.setStyleSheet(self._estilo)
        self.setCursor(Qt.PointingHandCursor)
        self.setSizePolicy(QSizePolicy.Maximum, QSizePolicy.Preferred)

    def enterEvent(self, evento):
        self.setStyleSheet(self._estilo.replace(f"color: {styles.COR_TEXTO_FRACO}", f"color: {styles.COR_TEXTO}") + " text-decoration: underline;")
        super().enterEvent(evento)

    def leaveEvent(self, evento):
        self.setStyleSheet(self._estilo)
        super().leaveEvent(evento)

    def mousePressEvent(self, evento):
        if evento.button() == Qt.LeftButton:
            evento.accept()
            return
        super().mousePressEvent(evento)

    def mouseReleaseEvent(self, evento):
        if evento.button() == Qt.LeftButton and self.rect().contains(evento.position().toPoint()):
            self.clicado.emit()
            evento.accept()
            return
        super().mouseReleaseEvent(evento)


class CelulaTitulo(QWidget):
    """Capa + título + artista. Com `ao_abrir_artista`, o nome do artista é
    clicável. Só o nome recebe clique: o resto deixa o mouse passar pra
    tabela (arrastar a linha, duplo clique pra tocar)."""

    def __init__(self, faixa, ao_abrir_artista=None, pulada=False):
        super().__init__()
        capa = QLabel()
        capa.setFixedSize(LADO_CAPA, LADO_CAPA)
        capa.setPixmap(arte.capa_arredondada("generico", LADO_CAPA, 6, f"{faixa['artista']}::{faixa['titulo']}"))
        capa.setAttribute(Qt.WA_TransparentForMouseEvents, True)

        cor_titulo = styles.COR_TEXTO_FRACO if pulada else styles.COR_TEXTO
        titulo = RotuloElidido(faixa["titulo"], f"font-size: 14px; color: {cor_titulo};")
        titulo.setAttribute(Qt.WA_TransparentForMouseEvents, True)

        linha_artista = QHBoxLayout()
        linha_artista.setSpacing(0)
        if ao_abrir_artista is not None:
            artista = RotuloLink(faixa["artista"])
            artista.setToolTip(f"Abrir {faixa['artista']}")
            artista.clicado.connect(lambda: ao_abrir_artista(faixa["artista"]))
        else:
            artista = QLabel(faixa["artista"])
            artista.setStyleSheet(f"font-size: 12px; color: {styles.COR_TEXTO_FRACO};")
            artista.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        linha_artista.addWidget(artista)
        if pulada:
            aviso = QLabel("  ·  não curtida, será pulada")
            aviso.setStyleSheet(f"font-size: 12px; color: {styles.COR_TEXTO_FRACO};")
            aviso.setAttribute(Qt.WA_TransparentForMouseEvents, True)
            linha_artista.addWidget(aviso)
        linha_artista.addStretch()

        textos = QVBoxLayout()
        textos.setSpacing(1)
        textos.addStretch()
        textos.addWidget(titulo)
        textos.addLayout(linha_artista)
        textos.addStretch()

        layout = QHBoxLayout(self)
        layout.setContentsMargins(4, 0, 8, 0)
        layout.setSpacing(12)
        layout.addWidget(capa)
        layout.addLayout(textos, stretch=1)


def botao_acao(nome_icone, dica, cor=styles.COR_TEXTO_FRACO, icone_ativo=None):
    botao = QPushButton()
    botao.setObjectName("botaoAcaoLinha")
    botao.setFixedSize(30, 30)
    botao.setIconSize(QSize(16, 16))
    botao.setCursor(Qt.PointingHandCursor)
    botao.setToolTip(dica)
    if icone_ativo is not None:
        icone = QIcon()
        icone.addPixmap(icones.pixmap(nome_icone, cor, 16), QIcon.Normal, QIcon.Off)
        icone.addPixmap(icone_ativo, QIcon.Normal, QIcon.On)
        botao.setIcon(icone)
        botao.setCheckable(True)
    else:
        botao.setIcon(icones.icone(nome_icone, cor, 16))
    return botao


def icone_curtir(tamanho=16, cor_contorno=styles.COR_TEXTO_FRACO):
    """O MESMO coração em todo botão de curtir do SIREN (player do Completo,
    Fila, tela do artista, miniplayer - 2026-09-26, pedido do usuário):
    contorno quando não curtido, cheio e rosa (`COR_LIKE`) quando curtido
    (estado `checked` do botão). Todos chamam o mesmo voto no controlador
    (`curtir`/`votar_faixa`)."""
    icone = QIcon()
    icone.addPixmap(icones.pixmap("coracao", cor_contorno, tamanho), QIcon.Normal, QIcon.Off)
    icone.addPixmap(icones.pixmap("coracao_cheio", styles.COR_LIKE, tamanho), QIcon.Normal, QIcon.On)
    return icone


def icone_nao_curtir(tamanho=16, cor_contorno=styles.COR_TEXTO_FRACO):
    """O MESMO polegar pra baixo em todo botão de não curtir (mesma ideia de
    `icone_curtir`): cor normal quando não votado, `COR_DISLIKE` quando
    marcado."""
    icone = QIcon()
    icone.addPixmap(icones.pixmap("dislike", cor_contorno, tamanho), QIcon.Normal, QIcon.Off)
    icone.addPixmap(icones.pixmap("dislike", styles.COR_DISLIKE, tamanho), QIcon.Normal, QIcon.On)
    return icone


def botoes_voto(voto, ao_votar):
    """Par curtir/não curtir, já marcado conforme `voto`."""
    curtir = botao_acao("coracao", "Curtir")
    curtir.setCheckable(True)
    curtir.setIcon(icone_curtir(16))
    curtir.setChecked(voto == "positivo")
    curtir.clicked.connect(lambda _=False: ao_votar("positivo"))
    nao_curtir = botao_acao("dislike", "Não curtir")
    nao_curtir.setCheckable(True)
    nao_curtir.setIcon(icone_nao_curtir(16))
    nao_curtir.setChecked(voto == "negativo")
    nao_curtir.clicked.connect(lambda _=False: ao_votar("negativo"))
    return curtir, nao_curtir


def texto_album(faixa):
    info = cache_mod.obter(faixa["titulo"], faixa["artista"]) or {}
    return info.get("album") or ("…" if cache_mod.precisa_consultar(faixa["titulo"], faixa["artista"]) else "-")


def texto_duracao(faixa):
    info = cache_mod.obter(faixa["titulo"], faixa["artista"]) or {}
    if info.get("duracao"):
        return cache_mod.formatar_duracao(info["duracao"])
    return "…" if cache_mod.precisa_consultar(faixa["titulo"], faixa["artista"]) else "-"


_UNIDADES_TEMPO = (
    (365 * 86400, "ano", "anos"),
    (30 * 86400, "mês", "meses"),
    (7 * 86400, "semana", "semanas"),
    (86400, "dia", "dias"),
    (3600, "hora", "horas"),
    (60, "minuto", "minutos"),
)


def formatar_contagem(numero):
    """Contagem curta como o YouTube em português: 950, 1,8 mil, 7,4 mi."""
    if numero is None:
        return None
    for base, sufixo in ((1_000_000_000, "bi"), (1_000_000, "mi"), (1_000, "mil")):
        if numero >= base:
            valor = numero / base
            # trunca como o YouTube: 7.492.948 vira "7,4 mi", nunca "7,5 mi"
            texto = f"{int(valor * 10) / 10:.1f}" if valor < 10 else f"{int(valor)}"
            return f"{texto.removesuffix('.0').replace('.', ',')} {sufixo}"
    return str(int(numero))


def formatar_data_relativa(timestamp, agora=None):
    """"há 4 anos", "há 1 mês" - mesma escala do YouTube."""
    if not timestamp:
        return None
    segundos = max(0, (agora or time.time()) - timestamp)
    for tamanho, singular, plural in _UNIDADES_TEMPO:
        if segundos >= tamanho:
            quantidade = int(segundos // tamanho)
            return f"há {quantidade} {singular if quantidade == 1 else plural}"
    return "agora há pouco"


def texto_info_youtube(dados):
    """ "7,4 mi visualizações · há 4 anos · 51 mil curtidas", com o que houver."""
    partes = []
    visualizacoes = formatar_contagem(dados.get("visualizacoes"))
    if visualizacoes:
        partes.append(f"{visualizacoes} visualizações")
    data = formatar_data_relativa(dados.get("data"))
    if data:
        partes.append(data)
    curtidas = formatar_contagem(dados.get("curtidas"))
    if curtidas:
        partes.append(f"{curtidas} curtidas")
    return " · ".join(partes)


class BuscadorYoutube(QObject):
    """Busca no YouTube os dados que a Busca mostra para as faixas de uma
    playlist, várias ao mesmo tempo, e guarda no cache de faixas. Thread
    daemon: a primeira passada num mix grande leva minutos, e uma QThread
    ainda rodando ao fechar a janela derruba o processo. `dado` sai por
    faixa (com a chave `artista::título`); `fim`, quando acabar."""

    dado = Signal(int, str, dict)
    fim = Signal(int)

    PARALELAS = 4

    def __init__(self, parent=None):
        super().__init__(parent)
        self._geracao = 0
        self._parar = threading.Event()

    def buscar(self, faixas):
        """Troca o trabalho em andamento pelo destas faixas; devolve a
        geração que os sinais vão trazer."""
        self._parar.set()
        self._parar = threading.Event()
        self._geracao += 1
        pendentes = [f for f in faixas if cache_mod.precisa_youtube(f["titulo"], f["artista"])]
        threading.Thread(target=self._rodar, args=(self._geracao, pendentes, self._parar),
                         name="youtube-playlist", daemon=True).start()
        return self._geracao

    def parar(self):
        self._parar.set()

    def _rodar(self, geracao, faixas, parar):
        def uma(faixa):
            if parar.is_set():
                return
            dados = resolver.dados_youtube(faixa["titulo"], faixa["artista"])
            cache_mod.registrar_youtube(faixa["titulo"], faixa["artista"], dados)
            if not parar.is_set():
                chave = f"{faixa['artista'].strip().lower()}::{faixa['titulo'].strip().lower()}"
                self.dado.emit(geracao, chave, dados or {})

        with ThreadPoolExecutor(max_workers=self.PARALELAS) as executor:
            list(executor.map(uma, faixas))
        if not parar.is_set():
            self.fim.emit(geracao)


class InfoFaixasWorker(QThread):
    """Pede ao ECHO álbum/duração das faixas que o cache ainda não
    consultou, uma por vez, e grava no cache. Emite `info_pronta(titulo,
    artista)` a cada uma - a tela só atualiza as duas células daquela
    linha."""

    info_pronta = Signal(str, str)

    def __init__(self, faixas, parent=None):
        super().__init__(parent)
        self.falhou = False
        vistas = set()
        self._faixas = []
        for faixa in faixas:
            chave = (faixa["titulo"], faixa["artista"])
            if chave not in vistas and cache_mod.precisa_consultar(*chave):
                vistas.add(chave)
                self._faixas.append(chave)

    @property
    def tem_trabalho(self):
        return bool(self._faixas)

    def run(self):
        for titulo, artista in self._faixas:
            info = echo_client.obter_info_faixa(artista, titulo)
            if info is None:
                self.falhou = True
                return  # ECHO fora do ar: tenta de novo na próxima vez que a lista abrir
            cache_mod.registrar(titulo, artista, album=info.get("album"), duracao=info.get("duracao"), consultado=True)
            self.info_pronta.emit(titulo, artista)
