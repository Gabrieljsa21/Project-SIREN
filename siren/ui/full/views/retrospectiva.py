# -*- coding: utf-8 -*-
"""Retrospectiva do ano, no formato do Wrapped do Spotify: uma sequência de
telas cheias (abertura, minutos, dias marcantes, artista, cartão de fã, quiz,
músicas, álbuns, era e idade musical, ritmo, gêneros, você e o Spotify,
gêmeo de áudio, perfil, ano como livro, recibo, Time Machine e resumo), com
a barra de progresso em segmentos no topo. Clique na metade
direita ou seta para a direita avança; metade esquerda ou seta para a
esquerda volta.

Os números vêm de `core/retrospectiva.py`. Fotos de artista, capas e os
gêneros (pelo ECHO) chegam depois, de uma thread: as telas aparecem na
hora e se completam quando eles chegam. Álbuns e era musical dependem do
álbum e do ano de cada faixa no Deezer; os números públicos do Spotify, o
gêmeo de áudio e o livro (pela GAIA) vêm depois. Sem ECHO, a tela de
gêneros não entra; sem GAIA, a do livro; sem foto, fica só o texto."""
import os
import random

from PySide6.QtCore import QEasingCurve, QPropertyAnimation, QRectF, QStandardPaths, Qt, QThread, QVariantAnimation, Signal
from PySide6.QtGui import (
    QColor, QFont, QGuiApplication, QLinearGradient, QPainter, QPainterPath, QPixmap, QRadialGradient,
)
from PySide6.QtWidgets import (
    QComboBox, QGraphicsOpacityEffect, QHBoxLayout, QLabel, QPushButton, QSpinBox, QScrollArea, QStackedLayout, QVBoxLayout, QWidget,
)

from siren.core import config as config_mod
from siren.core import formato
from siren.core import historico_local as historico_mod
from siren.core import playlists as playlists_mod
from siren.core import retrospectiva as retro_mod
from siren.integrations import capas as capas_mod
from siren.integrations import echo_client, gaia_textos, spotify_publico
from siren.ui.full import icones, styles
from siren.ui.kit_qt import BotaoElidido, RotuloElidido, RotuloQuebravel

INFO_RETROSPECTIVA = (
    "# Retrospectiva\nFeita do histórico do SIREN. A ordem segue o tempo ouvido.\n"
    "- Conta: faixa ouvida por mais de 30 s\n"
    "- Rankings: só o que você escolheu ou curtiu\n"
    "- Caos: entra só nos minutos\n"
    "- AMV: canais fora do ranking de artistas\n"
    "- Estimado: minutos de antes da versão 0.6.0\n"
    "- Fontes: Deezer, ECHO, Spotify, kworb.net e GAIA"
)
TOP_PARA_TOCAR = 50
LARGURA_CONTEUDO = 760  # pixels lógicos; o resto do palco fica para o fundo
LARGURA_GRAFICOS = 1400  # slide do ritmo: com espaço, mostra também as horas do dia
TAMANHO_IMAGEM = 720  # lado da imagem de Compartilhar, em pixels lógicos
ARTISTAS_PARA_GENERO = 50  # limite do ECHO por chamada; o resto quase não pesa na conta

# Fundo de cada tela (cor de cima e de baixo), na paleta do SIREN.
FUNDOS = {
    "abertura": ("#1d4ed8", "#060b18"),
    "minutos": ("#0e7490", "#071226"),
    "artista": ("#be123c", "#140a26"),
    "musicas": ("#7c3aed", "#120a24"),
    "ritmo": ("#1e3a8a", "#04201f"),
    "dias": ("#0369a1", "#0a1628"),
    "fa": ("#db2777", "#1a0b24"),
    "quiz": ("#4f46e5", "#0c0a24"),
    "albuns": ("#0f766e", "#071a1f"),
    "era": ("#9333ea", "#0e0a24"),
    "recibo": ("#334155", "#05070f"),
    "spotify": ("#15803d", "#05140c"),
    "gemeo": ("#0891b2", "#0a1024"),
    "livro": ("#be185d", "#140a1f"),
    "maquina": ("#4338ca", "#05070f"),
    "generos": ("#047857", "#061a24"),
    "perfil": ("#a21caf", "#0b0f2a"),
    "resumo": ("#1d4ed8", "#0b1022"),
    "vazia": ("#1e293b", "#060b18"),
}
ALTURA_PROGRESSO = 4
OPCOES_QUIZ = 4
FAIXAS_NO_RECIBO = 5
ARTISTAS_COM_OUVINTES = 5
INFO_IDADE = (
    "# Idade musical\nO gosto se forma por volta dos 17 anos. Se as suas músicas são, em média, do ano X, "
    "você ouve como quem tinha 17 anos em X."
)
ESTILO_OPCAO = (
    "QPushButton {{ background: {fundo}; border: 1px solid rgba(255,255,255,0.18); border-radius: 12px;"
    " color: {cor}; font-size: 16px; font-weight: 600; text-align: left; padding: 0 18px; }}"
    " QPushButton:hover {{ border-color: rgba(255,255,255,0.45); }}"
)


def _horas(minutos):
    horas, resto = divmod(minutos, 60)
    if not horas:
        return f"{resto} min"
    return f"{formato.numero(horas)} h {resto:02d} min" if resto else f"{formato.numero(horas)} h"


def _ouvintes(n):
    """9500000 -> "9,5 mi"; 457600 -> "457 mil"."""
    if n >= 1_000_000:
        return f"{formato.numero(n / 1_000_000, 1, zeros=False)} mi"
    if n >= 1_000:
        return f"{n // 1_000} mil"
    return str(n)


def _rotulo(texto, tamanho, peso=600, cor=styles.COR_TEXTO, quebra=True, display=False):
    rotulo = RotuloQuebravel(texto) if quebra else RotuloElidido(texto)
    familia = "Segoe UI Variable Display" if display else "Segoe UI Variable Text"
    rotulo.setStyleSheet(
        f"font-family: '{familia}', 'Segoe UI'; font-size: {tamanho}px; font-weight: {peso}; color: {cor};"
    )
    return rotulo


def _pixmap_recortado(dados, tamanho, redondo):
    """Imagem quadrada cortada ao centro, em círculo ou com cantos
    arredondados. `None` se os bytes não forem imagem."""
    origem = QPixmap()
    if not dados or not origem.loadFromData(dados):
        return None
    escala = QGuiApplication.primaryScreen().devicePixelRatio() if QGuiApplication.primaryScreen() else 1.0
    lado = int(tamanho * escala)
    origem = origem.scaled(lado, lado, Qt.KeepAspectRatioByExpanding, Qt.SmoothTransformation)
    final = QPixmap(lado, lado)
    final.fill(Qt.transparent)
    pintor = QPainter(final)
    pintor.setRenderHint(QPainter.Antialiasing)
    forma = QPainterPath()
    if redondo:
        forma.addEllipse(0, 0, lado, lado)
    else:
        forma.addRoundedRect(0, 0, lado, lado, lado * 0.08, lado * 0.08)
    pintor.setClipPath(forma)
    pintor.drawPixmap((lado - origem.width()) // 2, (lado - origem.height()) // 2, origem)
    pintor.end()
    final.setDevicePixelRatio(escala)
    return final


class _Imagem(QLabel):
    """Lugar de uma foto ou capa: some enquanto a imagem não chega."""

    def __init__(self, tamanho, redondo):
        super().__init__()
        self._tamanho, self._redondo = tamanho, redondo
        self.setFixedSize(tamanho, tamanho)
        self.hide()

    def definir(self, dados):
        pixmap = _pixmap_recortado(dados, self._tamanho, self._redondo)
        if pixmap is not None:
            self.setPixmap(pixmap)
            self.show()


class _ExtrasWorker(QThread):
    """Fotos, capas e gêneros e, depois, álbum e ano das faixas: rede, fora
    da thread da interface. Dois sinais para o gênero não esperar o Deezer
    conferir cem faixas."""
    pronto = Signal(object)
    metadados = Signal(object)
    publicos = Signal(object)
    textos = Signal(object)

    def __init__(self, dados, parent=None):
        super().__init__(parent)
        self._dados = dados
        self._artistas = [a["nome"] for a in dados["top_artistas"]]
        self._faixas, self._minutos = dados["top_faixas"], dados["minutos_por_artista"]
        self._por_faixa = dados["minutos_por_faixa"]

    def run(self):
        fotos = {nome: capas_mod.foto_artista(nome) for nome in self._artistas}
        capas = {(f["titulo"], f["artista"]): capas_mod.capa_faixa(f["titulo"], f["artista"]) for f in self._faixas}
        maiores = sorted(self._minutos, key=self._minutos.get, reverse=True)[:ARTISTAS_PARA_GENERO]
        # Mês: só as telas curtas, sem gêneros, álbuns, paradas e textos.
        generos = [] if self._dados["mes"] else retro_mod.top_generos(
            {nome: self._minutos[nome] for nome in maiores}, echo_client.obter_generos(maiores),
        )
        self.pronto.emit({"fotos": fotos, "capas": capas, "generos": generos})
        if self._dados["mes"]:
            return
        info = {}
        for faixa in self._por_faixa:
            if self.isInterruptionRequested():
                return
            dados = capas_mod.info_faixa(faixa["titulo"], faixa["artista"])
            if dados:
                info[(faixa["titulo"], faixa["artista"])] = dados
        albuns = retro_mod.top_albuns(self._por_faixa, info)
        capas_albuns = {
            (a["faixa"]["titulo"], a["faixa"]["artista"]): capas_mod.capa_faixa(a["faixa"]["titulo"], a["faixa"]["artista"])
            for a in albuns
        }
        era = retro_mod.era_musical(self._por_faixa, info)
        self.metadados.emit({"albuns": albuns, "capas": capas_albuns, "era": era})
        if self.isInterruptionRequested():
            return
        self.publicos.emit(self._publicos())
        if self.isInterruptionRequested():
            return
        self.textos.emit(gaia_textos.textos_do_ano(self._resumo(generos, era)))

    def _publicos(self):
        """Ouvintes mensais, paradas do Spotify e o gêmeo de áudio."""
        ouvintes = {}
        for nome in self._artistas[:ARTISTAS_COM_OUVINTES]:
            valor = spotify_publico.ouvintes_mensais(nome)
            if valor:
                ouvintes[nome] = valor

        def chave(faixa):
            return spotify_publico.normalizar(faixa["artista"]), spotify_publico.normalizar_titulo(faixa["titulo"])

        paradas = retro_mod.comparar_paradas(
            self._por_faixa, spotify_publico.hits("br"), spotify_publico.hits("global"), chave,
        )
        conhecidas = {(spotify_publico.normalizar(e["artista"]), spotify_publico.normalizar(e["titulo"]))
                      for e in historico_mod.carregar()}
        maiores = sorted(self._minutos, key=self._minutos.get, reverse=True)
        return {"ouvintes": ouvintes, "paradas": paradas, "gemeo": capas_mod.gemeo_de_audio(maiores, conhecidas)}

    def _resumo(self, generos, era):
        d = self._dados
        return {
            "ano": d["ano"],
            "artistas": self._artistas,
            "musicas": [f["titulo"] for f in self._faixas],
            "generos": [g["nome"] for g in generos[:3]],
            "decada": era["decada"] if era else None,
            "perfil": d["perfil"],
            "mes": d["mes_top"]["nome"],
            "periodo": d["periodo_pico"],
        }


class _Barras(QWidget):
    """Barras verticais com rótulo embaixo e, se houver, o valor em cima.
    A barra de `destaque` fica em dourado; as outras, em branco suave."""

    def __init__(self, valores, rotulos, destaque, textos=None, largura_max=56):
        super().__init__()
        self._valores, self._rotulos, self._destaque = valores, rotulos, destaque
        self._textos, self._largura_max = textos, largura_max
        self.setMinimumHeight(170)

    def paintEvent(self, _evento):
        pintor = QPainter(self)
        pintor.setRenderHint(QPainter.Antialiasing)
        largura, altura = self.width(), self.height()
        topo_livre = 22 if self._textos else 4
        base = altura - 22
        maior = max(self._valores) or 1
        passo = largura / len(self._valores)
        barra = min(self._largura_max, passo * 0.62)
        pintor.setFont(QFont("Segoe UI", 9, QFont.DemiBold))
        for i, valor in enumerate(self._valores):
            x = passo * i + (passo - barra) / 2
            h = max(3.0, (base - topo_livre) * valor / maior) if valor else 3.0
            destaque = i == self._destaque
            cor = QColor(styles.COR_OURO) if destaque else QColor(255, 255, 255, 80 if valor else 30)
            caminho = QPainterPath()
            caminho.addRoundedRect(QRectF(x, base - h, barra, h), 5, 5)
            pintor.fillPath(caminho, cor)
            pintor.setPen(QColor(styles.COR_TEXTO if destaque else styles.COR_TEXTO_FRACO))
            if self._rotulos[i]:
                pintor.drawText(QRectF(passo * i - 10, base + 4, passo + 20, 18), Qt.AlignCenter, self._rotulos[i])
            if self._textos and valor:
                pintor.drawText(QRectF(passo * i - 10, base - h - 20, passo + 20, 18), Qt.AlignCenter, self._textos[i])
        pintor.end()


def _barras_meses(minutos_por_mes, mes_top):
    """Só do primeiro ao último mês com música: o ano de quem começou em
    outubro não vira nove barras vazias."""
    com_musica = [m for m, v in enumerate(minutos_por_mes) if v]
    inicio, fim = (com_musica[0], com_musica[-1]) if com_musica else (0, 11)
    meses = range(inicio, fim + 1)
    return _Barras(
        [minutos_por_mes[m] for m in meses],
        [retro_mod.MESES[m][:3] for m in meses],
        mes_top - inicio,
        [_horas(minutos_por_mes[m]) if minutos_por_mes[m] >= 60 else f"{minutos_por_mes[m]} min" for m in meses],
    )


class _GraficosRitmo(QWidget):
    """Meses e, com largura sobrando, as horas do dia ao lado."""

    LARGURA_PARA_HORAS = 900

    def __init__(self, meses, horas):
        super().__init__()
        linha = QHBoxLayout(self)
        linha.setContentsMargins(0, 0, 0, 0)
        linha.setSpacing(48)
        self._horas = horas
        linha.addWidget(meses, stretch=2)
        if horas is not None:
            linha.addWidget(horas, stretch=3)

    def resizeEvent(self, evento):
        if self._horas is not None:
            self._horas.setVisible(self.width() >= self.LARGURA_PARA_HORAS)
        super().resizeEvent(evento)


class _BarraFatia(QWidget):
    """Fatia de um gênero: barra horizontal proporcional."""

    def __init__(self, fatia, destaque):
        super().__init__()
        self._fatia, self._destaque = fatia, destaque
        self.setFixedHeight(10)

    def paintEvent(self, _evento):
        pintor = QPainter(self)
        pintor.setRenderHint(QPainter.Antialiasing)
        trilho = QPainterPath()
        trilho.addRoundedRect(QRectF(0, 0, self.width(), self.height()), 5, 5)
        pintor.fillPath(trilho, QColor(255, 255, 255, 30))
        cheio = QPainterPath()
        cheio.addRoundedRect(QRectF(0, 0, max(10.0, self.width() * self._fatia), self.height()), 5, 5)
        pintor.fillPath(cheio, QColor(styles.COR_OURO) if self._destaque else QColor(255, 255, 255, 190))
        pintor.end()


ALTURA_MINIMA_PALCO = 460  # cabe o resumo, a tela mais cheia


class _Palco(QWidget):
    """Área das telas: pinta o fundo da tela atual e a barra de progresso."""

    def __init__(self, ao_mudar):
        super().__init__()
        self._ao_mudar = ao_mudar
        self._indice = 0
        self._total = 0
        self._fundo = FUNDOS["vazia"]
        self.setFocusPolicy(Qt.StrongFocus)
        self.setCursor(Qt.PointingHandCursor)
        self.setMinimumHeight(ALTURA_MINIMA_PALCO)

    def definir(self, indice, total, fundo):
        self._indice, self._total, self._fundo = indice, total, fundo
        self.update()

    def mousePressEvent(self, evento):
        if evento.button() == Qt.LeftButton:
            self._ao_mudar(1 if evento.position().x() > self.width() / 2 else -1)
        self.setFocus()

    def keyPressEvent(self, evento):
        if evento.key() in (Qt.Key_Right, Qt.Key_Space):
            self._ao_mudar(1)
        elif evento.key() == Qt.Key_Left:
            self._ao_mudar(-1)
        else:
            super().keyPressEvent(evento)

    def paintEvent(self, _evento):
        pintor = QPainter(self)
        pintor.setRenderHint(QPainter.Antialiasing)
        area = QRectF(self.rect())
        forma = QPainterPath()
        forma.addRoundedRect(area, 18, 18)
        cima, baixo = self._fundo
        gradiente = QLinearGradient(0, 0, area.width() * 0.4, area.height())
        gradiente.setColorAt(0, QColor(cima))
        gradiente.setColorAt(1, QColor(baixo))
        pintor.fillPath(forma, gradiente)
        pintor.setClipPath(forma)
        brilho = QRadialGradient(area.width() * 0.85, area.height() * 0.1, area.width() * 0.55)
        brilho.setColorAt(0, QColor(255, 255, 255, 46))
        brilho.setColorAt(1, QColor(255, 255, 255, 0))
        pintor.fillRect(area, brilho)
        if self._total:
            margem, folga = 22.0, 6.0
            segmento = (area.width() - 2 * margem - folga * (self._total - 1)) / self._total
            for i in range(self._total):
                cor = QColor(255, 255, 255, 235 if i <= self._indice else 70)
                trilho = QPainterPath()
                trilho.addRoundedRect(QRectF(margem + i * (segmento + folga), 16, segmento, ALTURA_PROGRESSO), 2, 2)
                pintor.fillPath(trilho, cor)
        pintor.end()


class _RolagemPalco(QScrollArea):
    """Janela baixa: o palco rola em vez de passar por cima das setas. O
    `widgetResizable` do Qt daria a ele a altura preferida dos textos, bem
    maior que a necessária, e rolaria até em janela grande. Aqui ele tem a
    altura da área ou, se a tela atual precisar de mais, a dela."""

    def __init__(self, palco):
        super().__init__()
        self._tela = None
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setWidget(palco)

    def resizeEvent(self, evento):
        super().resizeEvent(evento)
        self.ajustar()

    def ajustar(self, tela=None):
        self._tela = tela or self._tela
        area = self.viewport().size()
        precisa = self._tela.layout().minimumHeightForWidth(area.width()) if self._tela else 0
        self.widget().resize(area.width(), max(ALTURA_MINIMA_PALCO, area.height(), precisa))


class ViewRetrospectiva(QWidget):
    def __init__(self, ao_tocar, ao_tocar_lista, ao_playlist_criada=None):
        super().__init__()
        self._ao_tocar = ao_tocar
        self._ao_tocar_lista = ao_tocar_lista
        self._ao_playlist_criada = ao_playlist_criada
        self._ano = None
        self._mes = None  # 1 a 12; `None` é o ano inteiro
        self._dados = None
        self._indice = 0
        self._telas = []
        self._fotos = {}  # nome do artista -> [_Imagem]
        self._capas = {}  # (título, artista) -> [_Imagem]
        self._worker = None
        self._acoes_resumo = None
        self._rotulo_ouvintes = None
        self._fotos_baixadas = {}

        layout = QVBoxLayout(self)
        layout.setContentsMargins(30, 26, 30, 24)
        layout.setSpacing(14)

        cabecalho = QHBoxLayout()
        cabecalho.setSpacing(8)
        titulo = QLabel("Retrospectiva")
        titulo.setObjectName("tituloView")
        info = QLabel("ⓘ")
        info.setToolTip(INFO_RETROSPECTIVA)
        info.setStyleSheet(f"color: {styles.COR_TEXTO_FRACO}; font-size: 15px;")
        self._linha_anos = QHBoxLayout()
        self._linha_anos.setSpacing(6)
        cabecalho.addWidget(titulo)
        cabecalho.addWidget(info)
        cabecalho.addStretch()
        self._seletor_mes = QComboBox()
        self._seletor_mes.activated.connect(lambda _i: self._escolher_mes(self._seletor_mes.currentData()))
        cabecalho.addWidget(self._seletor_mes)
        cabecalho.addLayout(self._linha_anos)
        layout.addLayout(cabecalho)

        self._palco = _Palco(self._mudar)
        self._pilha = QStackedLayout(self._palco)
        self._pilha.setContentsMargins(0, 0, 0, 0)
        self._rolagem = _RolagemPalco(self._palco)
        layout.addWidget(self._rolagem, stretch=1)

        rodape = QHBoxLayout()
        self._botao_voltar = self._botao_seta("seta_esquerda", -1, "Voltar")
        self._botao_avancar = self._botao_seta("seta_direita", 1, "Avançar")
        self._status = QLabel("")
        self._status.setObjectName("legendaView")
        rodape.addWidget(self._botao_voltar)
        rodape.addWidget(self._botao_avancar)
        rodape.addSpacing(10)
        rodape.addWidget(self._status, stretch=1)
        layout.addLayout(rodape)

    def _botao_seta(self, nome_icone, passo, dica):
        botao = QPushButton()
        botao.setObjectName("botaoContorno")
        botao.setFixedSize(40, 40)
        botao.setCursor(Qt.PointingHandCursor)
        botao.setToolTip(dica)
        botao.setIcon(icones.icone(nome_icone, styles.COR_TEXTO, 18))
        botao.clicked.connect(lambda: self._mudar(passo))
        return botao

    # ---------------- dados ----------------

    def definir_ano(self, ano):
        """Abre direto num ano (o cartão da tela Início em janeiro aponta
        para o ano que acabou)."""
        self._ano, self._mes = ano, None

    def atualizar(self):
        anos = retro_mod.anos_disponiveis()
        if self._ano not in anos:
            self._ano = anos[0] if anos else None
        self._montar_anos(anos)
        self._montar_meses()
        self._dados = retro_mod.calcular(self._ano, mes=self._mes) if self._ano else None
        self._montar_telas()
        self._carregar_extras()

    def _montar_anos(self, anos):
        while self._linha_anos.count():
            item = self._linha_anos.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        if len(anos) < 2:
            return
        for ano in anos:
            botao = QPushButton(str(ano))
            botao.setObjectName("botaoSecundario")
            botao.setCheckable(True)
            botao.setChecked(ano == self._ano)
            botao.setCursor(Qt.PointingHandCursor)
            botao.clicked.connect(lambda _=False, a=ano: self._escolher_ano(a))
            self._linha_anos.addWidget(botao)

    def _escolher_ano(self, ano):
        self.definir_ano(ano)
        self.atualizar()

    def _montar_meses(self):
        meses = retro_mod.meses_disponiveis(self._ano) if self._ano else []
        if self._mes not in meses:
            self._mes = None
        self._seletor_mes.clear()
        self._seletor_mes.addItem("Ano todo", None)
        for mes in meses:
            self._seletor_mes.addItem(retro_mod.MESES[mes - 1], mes)
        self._seletor_mes.setCurrentIndex(self._seletor_mes.findData(self._mes) if self._mes else 0)
        self._seletor_mes.setVisible(bool(meses))

    def _escolher_mes(self, mes):
        self._mes = mes
        self.atualizar()

    def _periodo(self):
        """"2026" ou "Dezembro de 2026"."""
        return f"{retro_mod.MESES[self._mes - 1]} de {self._ano}" if self._mes else str(self._ano)

    def _montar_telas(self):
        for tela in self._telas:
            self._pilha.removeWidget(tela)
            tela.deleteLater()
        self._fotos, self._capas = {}, {}
        self._rotulo_ouvintes = None
        d = self._dados
        if not d:
            telas = [self._tela_vazia()]
        elif self._mes:
            telas = [self._tela_abertura(d), self._tela_minutos(d)]
            if len(d["dias_marcantes"]) > 1:
                telas.append(self._tela_dias(d))
            if d["top_artistas"]:
                telas.append(self._tela_artista(d))
            if d["top_faixas"]:
                telas.append(self._tela_musicas(d))
            telas.append(self._tela_resumo(d))
        else:
            telas = [self._tela_abertura(d), self._tela_minutos(d)]
            if len(d["dias_marcantes"]) > 1:
                telas.append(self._tela_dias(d))
            if d["top_artistas"]:
                telas.append(self._tela_artista(d))
            if d["fa"]:
                telas.append(self._tela_fa(d["fa"]))
            if len(d["top_faixas"]) >= 3:
                telas.append(self._tela_quiz(d))
            if d["top_faixas"]:
                telas.append(self._tela_musicas(d))
            telas += [self._tela_ritmo(d), self._tela_perfil(d), self._tela_recibo(d)]
            linha = retro_mod.linha_do_tempo()
            if linha:
                telas.append(self._tela_maquina(linha))
            telas.append(self._tela_resumo(d))
        self._telas = []
        for tela in telas:
            self._inserir_tela(len(self._telas), tela)
        self._indice = 0
        self._status.setText("")
        self._mostrar(animar=False)

    def _inserir_tela(self, posicao, tela):
        tela.layout_conteudo.addStretch(1)
        self._telas.insert(posicao, tela)
        self._pilha.insertWidget(posicao, tela)

    def _carregar_extras(self):
        if not self._dados:
            return
        d = self._dados
        if self._worker is not None:
            try:
                self._worker.requestInterruption()
            except RuntimeError:
                pass  # já terminou e foi apagado
        worker = _ExtrasWorker(d, self)
        worker.pronto.connect(lambda extras, w=worker, ano=self._ano: self._aplicar_extras(w, ano, extras))
        worker.metadados.connect(lambda dados, w=worker, ano=self._ano: self._aplicar_metadados(w, ano, dados))
        worker.publicos.connect(lambda dados, w=worker, ano=self._ano: self._aplicar_publicos(w, ano, dados))
        worker.textos.connect(lambda dados, w=worker, ano=self._ano: self._aplicar_textos(w, ano, dados))
        worker.finished.connect(worker.deleteLater)
        self._worker = worker
        worker.start()

    def _aplicar_extras(self, worker, ano, extras):
        if worker is not self._worker or ano != self._ano:
            return  # outro ano foi aberto no meio do caminho
        self._fotos_baixadas = dict(extras["fotos"])
        for nome, dados in extras["fotos"].items():
            for imagem in self._fotos.get(nome, []):
                imagem.definir(dados)
        for chave, dados in extras["capas"].items():
            for imagem in self._capas.get(chave, []):
                imagem.definir(dados)
        if extras["generos"]:
            self._encaixar(self._posicao_de("perfil"), self._tela_generos(extras["generos"]))

    def _aplicar_metadados(self, worker, ano, dados):
        if worker is not self._worker or ano != self._ano:
            return
        if dados["albuns"]:
            self._encaixar(self._posicao_de("ritmo"), self._tela_albuns(dados["albuns"], dados["capas"]))
        if dados["era"]:
            self._encaixar(self._posicao_de("ritmo"), self._tela_era(dados["era"]))

    def _aplicar_publicos(self, worker, ano, dados):
        if worker is not self._worker or ano != self._ano:
            return
        fa = self._dados["fa"]
        if fa and self._rotulo_ouvintes is not None and dados["ouvintes"].get(fa["nome"]):
            self._rotulo_ouvintes.setText(
                f"Um dos {_ouvintes(dados['ouvintes'][fa['nome']])} de ouvintes mensais dele no Spotify."
            )
            self._rotulo_ouvintes.show()
        if dados["paradas"]["total"] and (dados["ouvintes"] or dados["paradas"]["br"]):
            self._encaixar(self._posicao_de("perfil"), self._tela_spotify(dados))
        if dados["gemeo"]:
            self._encaixar(self._posicao_de("perfil"), self._tela_gemeo(dados["gemeo"]))

    def _aplicar_textos(self, worker, ano, textos):
        if worker is not self._worker or ano != self._ano or not textos:
            return
        self._encaixar(self._posicao_de("recibo"), self._tela_livro(textos))

    def _posicao_de(self, chave):
        return next(i for i, t in enumerate(self._telas) if t.chave == chave)

    def _encaixar(self, posicao, tela):
        """Tela que chegou depois entra sem tirar o usuário de onde está."""
        self._inserir_tela(posicao, tela)
        if self._indice >= posicao:
            self._indice += 1
        self._mostrar(animar=False)

    # ---------------- navegação ----------------

    def _mudar(self, passo):
        novo = max(0, min(len(self._telas) - 1, self._indice + passo))
        if novo != self._indice:
            self._indice = novo
            self._mostrar()

    def _mostrar(self, animar=True):
        tela = self._telas[self._indice]
        self._pilha.setCurrentWidget(tela)
        self._rolagem.ajustar(tela)
        total = len(self._telas) if self._dados else 0
        self._palco.definir(self._indice, total, FUNDOS[tela.chave])
        self._botao_voltar.setEnabled(self._indice > 0)
        self._botao_avancar.setEnabled(self._indice < len(self._telas) - 1)
        if animar:
            self._aparecer(tela)
            contador = getattr(tela, "contador", None)
            if contador:
                self._contar(*contador)
        self._palco.setFocus()

    def _aparecer(self, tela):
        efeito = QGraphicsOpacityEffect(tela)
        tela.setGraphicsEffect(efeito)
        animacao = QPropertyAnimation(efeito, b"opacity", tela)
        animacao.setDuration(260)
        animacao.setStartValue(0.0)
        animacao.setEndValue(1.0)
        animacao.setEasingCurve(QEasingCurve.OutCubic)
        animacao.finished.connect(lambda t=tela: t.setGraphicsEffect(None))
        animacao.start()

    def _contar(self, rotulo, valor):
        """Número grande subindo do zero, como na retrospectiva do Spotify."""
        animacao = QVariantAnimation(rotulo)
        animacao.setDuration(1100)
        animacao.setStartValue(0)
        animacao.setEndValue(int(valor))
        animacao.setEasingCurve(QEasingCurve.OutCubic)
        animacao.valueChanged.connect(lambda v, r=rotulo: r.setText(formato.numero(int(v))))
        animacao.start()

    # ---------------- telas ----------------

    @staticmethod
    def _tela(chave, largura=None):
        """Conteúdo centralizado na vertical por espaçadores (alinhar o
        layout encolheria os textos até a largura mínima) e com largura
        máxima: em tela cheia, o play de cada música ficava do outro lado
        da janela, longe do nome dela."""
        tela = QWidget()
        tela.chave = chave
        externo = QHBoxLayout(tela)
        externo.setContentsMargins(56, 52, 56, 40)
        conteudo = QWidget()
        conteudo.setMaximumWidth(largura or LARGURA_CONTEUDO)
        externo.addWidget(conteudo, stretch=1)
        externo.addStretch(0)
        layout = QVBoxLayout(conteudo)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(6)
        layout.addStretch(1)
        tela.layout_conteudo = layout
        return tela, layout

    def _foto(self, nome, tamanho):
        imagem = _Imagem(tamanho, redondo=True)
        self._fotos.setdefault(nome, []).append(imagem)
        return imagem

    def _capa(self, faixa, tamanho):
        imagem = _Imagem(tamanho, redondo=False)
        self._capas.setdefault((faixa["titulo"], faixa["artista"]), []).append(imagem)
        return imagem

    def _unidade(self):
        return "mês" if self._mes else "ano"

    def _tela_vazia(self):
        tela, layout = self._tela("vazia")
        texto = _rotulo("Nada tocado ainda.", 26, 700, display=True)
        texto.setAlignment(Qt.AlignCenter)
        layout.addWidget(texto)
        return tela

    def _tela_abertura(self, d):
        tela, layout = self._tela("abertura")
        layout.addWidget(_rotulo("Sua retrospectiva", 22, 600, styles.COR_LUAR))
        if self._mes:
            layout.addWidget(_rotulo(retro_mod.MESES[self._mes - 1], 92, 800, display=True))
            layout.addWidget(_rotulo(str(d["ano"]), 30, 700, styles.COR_LUAR, display=True))
        else:
            layout.addWidget(_rotulo(str(d["ano"]), 120, 800, display=True))
        layout.addSpacing(10)
        inicio = retro_mod.formatar_data(d["primeira_faixa"]["data"])
        layout.addWidget(_rotulo(
            f"Começou em {inicio} com {d['primeira_faixa']['titulo']}, de {d['primeira_faixa']['artista']}.",
            17, 500, styles.COR_LUAR,
        ))
        layout.addSpacing(26)
        layout.addWidget(_rotulo("Clique para continuar  ›", 13, 600, styles.COR_TEXTO_FRACO))
        return tela

    def _tela_minutos(self, d):
        tela, layout = self._tela("minutos")
        layout.addWidget(_rotulo("Você ouviu", 24, 600, styles.COR_LUAR))
        numero = _rotulo(formato.numero(d["minutos"]), 104, 800, display=True, quebra=False)
        layout.addWidget(numero)
        layout.addWidget(_rotulo("minutos de música", 24, 600, styles.COR_LUAR))
        layout.addSpacing(22)
        dias = d["dias_com_musica"]
        layout.addWidget(_rotulo(
            f"{dias} {'dia' if dias == 1 else 'dias'} com música, {d['maior_sequencia']} seguidos no máximo.", 17, 500,
        ))
        recorde = d["dia_recorde"]
        layout.addWidget(_rotulo(
            f"Recorde: {retro_mod.formatar_data(recorde['data'])}, {_horas(recorde['minutos'])} num dia só.", 17, 500,
        ))
        tela.contador = (numero, d["minutos"])
        return tela

    def _tela_artista(self, d):
        tela, layout = self._tela("artista")
        primeiro, *resto = d["top_artistas"]
        layout.addWidget(self._foto(primeiro["nome"], 180))
        layout.addSpacing(14)
        layout.addWidget(_rotulo(f"Seu artista do {self._unidade()}", 22, 600, styles.COR_LUAR))
        layout.addWidget(_rotulo(primeiro["nome"], 64, 800, display=True))
        layout.addWidget(_rotulo(
            f"{_horas(primeiro['minutos'])} juntos, em {formato.numero(primeiro['faixas'])} faixas.", 18, 600, styles.COR_OURO,
        ))
        if resto:
            layout.addSpacing(20)
            for posicao, artista in enumerate(resto, start=2):
                layout.addWidget(self._linha_ranking(posicao, artista))
        return tela

    def _tela_musicas(self, d):
        tela, layout = self._tela("musicas")
        layout.addWidget(_rotulo(f"Suas músicas do {self._unidade()}", 30, 800, display=True))
        layout.addSpacing(14)
        for posicao, faixa in enumerate(d["top_faixas"], start=1):
            layout.addWidget(self._linha_faixa(posicao, faixa))
        return tela

    def _tela_dias(self, d):
        tela, layout = self._tela("dias")
        layout.addWidget(_rotulo("Seus dias marcantes", 30, 800, display=True))
        layout.addSpacing(14)
        for posicao, dia in enumerate(d["dias_marcantes"]):
            linha = QHBoxLayout()
            linha.setSpacing(18)
            data = _rotulo(retro_mod.formatar_data(dia["data"]), 19, 700,
                           styles.COR_OURO if posicao == 0 else styles.COR_TEXTO, quebra=False)
            data.setFixedWidth(190)
            textos = QVBoxLayout()
            textos.setSpacing(0)
            textos.addWidget(_rotulo(_horas(dia["minutos"]), 17, 700, quebra=False))
            textos.addWidget(_rotulo(f"Mais tocada: {dia['faixa']['titulo']}, de {dia['faixa']['artista']}",
                                     14, 500, styles.COR_LUAR, quebra=False))
            linha.addWidget(data)
            linha.addLayout(textos, stretch=1)
            layout.addLayout(linha)
            layout.addSpacing(8)
        return tela

    def _tela_fa(self, fa):
        tela, layout = self._tela("fa")
        layout.addWidget(self._foto(fa["nome"], 120))
        layout.addSpacing(12)
        layout.addWidget(_rotulo(f"Você e {fa['nome']}", 22, 600, styles.COR_LUAR))
        numero = _rotulo(formato.numero(fa["plays"]), 96, 800, display=True, quebra=False)
        layout.addWidget(numero)
        layout.addWidget(_rotulo("faixas ouvidas juntos", 22, 600, styles.COR_LUAR))
        layout.addSpacing(18)
        for texto in (
            f"Primeira vez: {retro_mod.formatar_data(fa['primeira_vez'])}.",
            f"{fa['dias']} {'dia' if fa['dias'] == 1 else 'dias'} juntos, mais em {fa['mes_pico'].lower()}.",
            f"Favorita: {fa['faixa_favorita']}.",
        ):
            layout.addWidget(_rotulo(texto, 17, 500))
        self._rotulo_ouvintes = _rotulo("", 17, 600, styles.COR_OURO)
        self._rotulo_ouvintes.hide()
        layout.addWidget(self._rotulo_ouvintes)
        tela.contador = (numero, fa["plays"])
        return tela

    def _tela_quiz(self, d):
        tela, layout = self._tela("quiz")
        layout.addWidget(_rotulo("Quiz", 22, 600, styles.COR_LUAR))
        layout.addWidget(_rotulo("Qual foi sua música do ano?", 44, 800, display=True))
        layout.addSpacing(18)
        certa = d["top_faixas"][0]
        opcoes = list(d["top_faixas"][:OPCOES_QUIZ])
        random.Random(d["ano"]).shuffle(opcoes)
        resposta = _rotulo("", 18, 700, styles.COR_OURO)
        botoes = []
        for faixa in opcoes:
            botao = BotaoElidido(f"{faixa['titulo']}  ·  {faixa['artista']}")
            botao.setStyleSheet(ESTILO_OPCAO.format(fundo="rgba(255,255,255,0.10)", cor=styles.COR_TEXTO))
            botao.setFixedHeight(50)
            botao.setCursor(Qt.PointingHandCursor)
            botao.faixa = faixa
            botoes.append(botao)
            layout.addWidget(botao)
            layout.addSpacing(4)
        for botao in botoes:
            botao.clicked.connect(lambda _=False, b=botao: self._responder_quiz(botoes, b, certa, resposta))
        layout.addSpacing(8)
        layout.addWidget(resposta)
        return tela

    @staticmethod
    def _responder_quiz(botoes, escolhido, certa, resposta):
        if resposta.text():
            return  # já respondeu
        for botao in botoes:
            if botao.faixa is certa:
                botao.setStyleSheet(ESTILO_OPCAO.format(fundo=styles.COR_OURO, cor="#0b1022"))
            elif botao is escolhido:
                botao.setStyleSheet(ESTILO_OPCAO.format(fundo="rgba(239,68,68,0.40)", cor=styles.COR_TEXTO))
        resposta.setText("Acertou!" if escolhido.faixa is certa else f"Era {certa['titulo']}.")

    def _tela_albuns(self, albuns, capas):
        tela, layout = self._tela("albuns")
        layout.addWidget(_rotulo("Seus álbuns do ano", 30, 800, display=True))
        layout.addSpacing(14)
        for posicao, album in enumerate(albuns, start=1):
            linha = QHBoxLayout()
            linha.setSpacing(16)
            numero = _rotulo(str(posicao), 34, 800, styles.COR_OURO if posicao == 1 else styles.COR_TEXTO,
                             quebra=False, display=True)
            numero.setFixedWidth(40)
            capa = _Imagem(52, redondo=False)
            textos = QVBoxLayout()
            textos.setSpacing(0)
            textos.addWidget(_rotulo(album["album"], 19, 700, quebra=False))
            textos.addWidget(_rotulo(f"{album['artista']}  ·  {_horas(album['minutos'])}", 14, 500,
                                     styles.COR_LUAR, quebra=False))
            linha.addWidget(numero)
            linha.addWidget(capa)
            linha.addLayout(textos, stretch=1)
            layout.addLayout(linha)
            # Só depois de entrar na tela: mostrada sem pai, a capa abriria uma janela.
            capa.definir(capas.get((album["faixa"]["titulo"], album["faixa"]["artista"])))
            layout.addSpacing(6)
        return tela

    def _tela_era(self, era):
        tela, layout = self._tela("era")
        decada = era["decada"]
        layout.addWidget(_rotulo("Sua era musical", 22, 600, styles.COR_LUAR))
        layout.addWidget(_rotulo(f"Anos {decada % 100:02d}" if decada < 2000 else f"Anos {decada}", 88, 800,
                                 display=True))
        layout.addWidget(_rotulo(f"{era['fatia']:.0%} do que você mais ouviu saiu nessa década.", 18, 600,
                                 styles.COR_OURO))
        layout.addWidget(_rotulo(f"Metade das suas músicas é de antes de {era['ano_mediano']}.", 17, 500))
        layout.addSpacing(10)
        layout.addWidget(self._linha_idade(era))
        layout.addSpacing(14)
        decadas = [d for d, _m in era["por_decada"]]
        layout.addWidget(_Barras(
            [m for _d, m in era["por_decada"]],
            [str(d) for d in decadas],
            decadas.index(decada),
            largura_max=48,
        ))
        return tela

    def _linha_idade(self, era):
        """Idade musical e, se o ano de nascimento já foi dado, a de verdade.
        Sem ele, pergunta ali mesmo (uma vez só: fica no config)."""
        caixa = QWidget()
        linha = QHBoxLayout(caixa)
        linha.setContentsMargins(0, 0, 0, 0)
        linha.setSpacing(10)
        texto = _rotulo("", 18, 700, quebra=False)
        info = QLabel("ⓘ")
        info.setToolTip(INFO_IDADE)
        info.setStyleSheet(f"color: {styles.COR_TEXTO_FRACO}; font-size: 14px;")
        linha.addWidget(texto)
        linha.addWidget(info)
        pergunta = QWidget()
        linha_pergunta = QHBoxLayout(pergunta)
        linha_pergunta.setContentsMargins(12, 0, 0, 0)
        linha_pergunta.setSpacing(8)
        ano = QSpinBox()
        ano.setRange(1930, self._dados["ano"])
        ano.setValue(self._dados["ano"] - 25)
        ano.setFixedHeight(34)
        ok = QPushButton("Comparar")
        ok.setObjectName("botaoContorno")
        ok.setFixedHeight(34)
        ok.setCursor(Qt.PointingHandCursor)
        linha_pergunta.addWidget(_rotulo("Nasceu em", 14, 600, styles.COR_LUAR, quebra=False))
        linha_pergunta.addWidget(ano)
        linha_pergunta.addWidget(ok)
        linha.addWidget(pergunta)
        linha.addStretch()

        def atualizar():
            idade = retro_mod.idade_musical(era, self._dados["ano"], config_mod.obter("ano_nascimento"))
            frase = f"Idade musical: {idade['musical']} anos."
            if idade["real"] is not None:
                frase += f" Você tem {idade['real']}."
            texto.setText(frase)
            pergunta.setVisible(idade["real"] is None)

        def salvar():
            config_mod.definir("ano_nascimento", ano.value())
            atualizar()

        ok.clicked.connect(salvar)
        atualizar()
        return caixa

    def _tela_spotify(self, publicos):
        """Você e o resto do Spotify: o lugar da Wrapped Party e do ranking
        de fã, que pedem dados de outros usuários."""
        tela, layout = self._tela("spotify")
        paradas = publicos["paradas"]
        layout.addWidget(_rotulo("Você e o Spotify", 22, 600, styles.COR_LUAR))
        layout.addWidget(_rotulo(f"{len(paradas['br'])} de {paradas['total']}", 88, 800, display=True))
        layout.addWidget(_rotulo(
            f"das suas mais ouvidas já foram top 200 no Brasil; {len(paradas['global'])} no mundo.",
            18, 600, styles.COR_OURO,
        ))
        if publicos["ouvintes"]:
            layout.addSpacing(18)
            layout.addWidget(_rotulo("OUVINTES MENSAIS", 12, 700, styles.COR_TEXTO_FRACO))
            ordem = sorted(publicos["ouvintes"].items(), key=lambda kv: kv[1])
            for posicao, (nome, valor) in enumerate(ordem):
                linha = QHBoxLayout()
                linha.setSpacing(14)
                linha.addWidget(self._foto(nome, 30))
                rotulo = _rotulo(nome, 17, 700, quebra=False)
                linha.addWidget(rotulo)
                linha.addWidget(_rotulo(_ouvintes(valor), 15, 600,
                                        styles.COR_OURO if posicao == 0 else styles.COR_LUAR, quebra=False))
                if posicao == 0:
                    linha.addWidget(_rotulo("o mais de nicho", 13, 600, styles.COR_TEXTO_FRACO, quebra=False))
                linha.addStretch()
                layout.addLayout(linha)
            self._aplicar_fotos_conhecidas()
        return tela

    def _tela_gemeo(self, gemeo):
        tela, layout = self._tela("gemeo")
        layout.addWidget(_rotulo("Seu gêmeo de áudio", 22, 600, styles.COR_LUAR))
        layout.addWidget(_rotulo(f"“{gemeo['playlist']}”", 52, 800, display=True))
        layout.addWidget(_rotulo(
            f"Uma playlist de alguém no Deezer com {len(gemeo['em_comum'])} dos seus artistas.", 18, 600,
            styles.COR_OURO,
        ))
        layout.addWidget(_rotulo(", ".join(gemeo["em_comum"][:5]) + ("..." if len(gemeo["em_comum"]) > 5 else ""),
                                 15, 500, styles.COR_LUAR))
        sugestao = gemeo.get("sugestao")
        if sugestao:
            layout.addSpacing(18)
            layout.addWidget(_rotulo("SUGESTÃO PARA VOCÊ", 12, 700, styles.COR_TEXTO_FRACO))
            layout.addWidget(self._linha_faixa("♪", {**sugestao, "faixas": 0, "minutos": 0}, detalhes=False))
        return tela

    def _tela_livro(self, textos):
        tela, layout = self._tela("livro")
        layout.addWidget(_rotulo("Seu ano em livro", 22, 600, styles.COR_LUAR))
        layout.addWidget(_rotulo(f"“{textos['livro']}”", 56, 800, display=True))
        layout.addSpacing(26)
        layout.addWidget(_rotulo("SEU LUGAR DE ESCUTA", 12, 700, styles.COR_TEXTO_FRACO))
        layout.addWidget(_rotulo(textos["lugar"], 22, 600))
        return tela

    def _tela_maquina(self, linha):
        """A Time Machine do Wrapped 2026: cada ano lado a lado."""
        tela, layout = self._tela("maquina", LARGURA_GRAFICOS)
        layout.addWidget(_rotulo("Time Machine", 22, 600, styles.COR_LUAR))
        layout.addWidget(_rotulo("Seus anos no SIREN", 44, 800, display=True))
        layout.addSpacing(18)
        colunas = QHBoxLayout()
        colunas.setSpacing(36)
        for ano in linha:
            coluna = QVBoxLayout()
            coluna.setSpacing(3)
            coluna.addWidget(_rotulo(str(ano["ano"]), 30, 800, styles.COR_OURO if ano is linha[-1] else styles.COR_TEXTO,
                                     display=True, quebra=False))
            coluna.addWidget(_rotulo(f"{formato.numero(ano['minutos'])} min", 16, 700, quebra=False))
            for titulo, valor in (("ARTISTA", ano["artista"]), ("MÚSICA", ano["faixa"]), ("PERFIL", ano["perfil"])):
                if valor:
                    coluna.addSpacing(6)
                    coluna.addWidget(_rotulo(titulo, 11, 700, styles.COR_TEXTO_FRACO))
                    coluna.addWidget(_rotulo(valor, 15, 600))
            coluna.addStretch()
            colunas.addLayout(coluna, stretch=1)
        layout.addLayout(colunas)
        return tela

    def _aplicar_fotos_conhecidas(self):
        """Foto que já chegou do primeiro estágio vale também nas telas novas."""
        for nome, imagens in self._fotos.items():
            dados = self._fotos_baixadas.get(nome)
            if dados:
                for imagem in imagens:
                    if imagem.pixmap() is None or imagem.pixmap().isNull():
                        imagem.definir(dados)

    def _tela_recibo(self, d):
        """O "recibo" do Wrapped 2026: os números por trás do ranking."""
        tela, layout = self._tela("recibo")
        cartao = QWidget()
        cartao.setObjectName("recibo")
        cartao.setStyleSheet(
            "#recibo { background: rgba(0,0,0,0.30); border: 1px dashed rgba(255,255,255,0.28); border-radius: 14px; }"
        )
        cartao.setMaximumWidth(560)
        coluna = QVBoxLayout(cartao)
        coluna.setContentsMargins(26, 22, 26, 22)
        coluna.setSpacing(3)

        def mono(texto, tamanho=14, peso=500, cor=styles.COR_TEXTO):
            rotulo = _rotulo(texto, tamanho, peso, cor, quebra=False)
            rotulo.setStyleSheet(rotulo.styleSheet() + " font-family: 'Cascadia Mono', 'Consolas', monospace;")
            return rotulo

        def linha(esquerda, direita, cor=styles.COR_TEXTO, peso=500):
            caixa = QHBoxLayout()
            caixa.addWidget(mono(esquerda, peso=peso, cor=cor), stretch=1)
            caixa.addWidget(mono(direita, peso=peso, cor=cor))
            coluna.addLayout(caixa)

        def separador():
            coluna.addWidget(mono("- " * 30, 12, cor=styles.COR_TEXTO_FRACO))

        coluna.addWidget(mono("RECIBO DE ESCUTA", 18, 800))
        coluna.addWidget(mono(f"SIREN · {d['ano']}", 13, 500, styles.COR_TEXTO_FRACO))
        separador()
        for posicao, faixa in enumerate(d["minutos_por_faixa"][:FAIXAS_NO_RECIBO], start=1):
            nome = faixa["titulo"] if len(faixa["titulo"]) <= 30 else faixa["titulo"][:29] + "…"
            linha(f"{posicao:02d} {nome}", f"{formato.numero(faixa['faixas'])}x  {formato.numero(faixa['minutos'])} min")
        separador()
        linha("Faixas ouvidas", formato.numero(d["total_faixas"]))
        linha("Diferentes", formato.numero(d["faixas_distintas"]))
        linha("Repetição média", f"{formato.numero(d['repeticao'], 1)}x")
        if d["taxa_pulos"] is not None:
            linha("Puladas", f"{d['taxa_pulos']:.0%}")
        if d["top_playlists"]:
            linha("Playlist do ano", d["top_playlists"][0]["nome"])
        separador()
        linha("TOTAL", f"{formato.numero(d['minutos'])} min", styles.COR_OURO, 800)
        layout.addWidget(cartao)
        return tela

    def _tela_ritmo(self, d):
        tela, layout = self._tela("ritmo", LARGURA_GRAFICOS)
        layout.addWidget(_rotulo("O mês mais musical foi", 22, 600, styles.COR_LUAR))
        layout.addWidget(_rotulo(d["mes_top"]["nome"], 64, 800, display=True))
        layout.addWidget(_rotulo(f"{_horas(d['mes_top']['minutos'])} de música.", 18, 600, styles.COR_OURO))
        layout.addSpacing(18)
        mes_top = retro_mod.MESES.index(d["mes_top"]["nome"])
        horas = None
        if d["hora_pico"] is not None:
            caixa = QWidget()
            coluna = QVBoxLayout(caixa)
            coluna.setContentsMargins(0, 0, 0, 0)
            coluna.addWidget(_rotulo("HORAS DO DIA", 12, 700, styles.COR_TEXTO_FRACO))
            coluna.addWidget(_Barras(d["faixas_por_hora"], [f"{h}h" if h % 3 == 0 else "" for h in range(24)],
                                     d["hora_pico"], largura_max=18))
            horas = caixa
        layout.addWidget(_GraficosRitmo(_barras_meses(d["minutos_por_mes"], mes_top), horas))
        if d["hora_pico"] is not None:
            layout.addSpacing(10)
            layout.addWidget(_rotulo(
                f"Seu horário é a {d['periodo_pico']}: o pico foi às {d['hora_pico']}h.", 17, 500,
            ))
        return tela

    def _tela_generos(self, generos):
        tela, layout = self._tela("generos")
        layout.addWidget(_rotulo("Seu gênero do ano", 22, 600, styles.COR_LUAR))
        layout.addWidget(_rotulo(generos[0]["nome"].title(), 64, 800, display=True))
        layout.addWidget(_rotulo(f"{generos[0]['fatia']:.0%} do que você ouviu.", 18, 600, styles.COR_OURO))
        layout.addSpacing(22)
        for posicao, genero in enumerate(generos):
            linha = QHBoxLayout()
            linha.setSpacing(16)
            nome = _rotulo(genero["nome"].title(), 17, 700, quebra=False)
            nome.setFixedWidth(220)
            porcentagem = _rotulo(f"{genero['fatia']:.0%}", 15, 600, styles.COR_LUAR, quebra=False)
            porcentagem.setFixedWidth(48)
            linha.addWidget(nome)
            linha.addWidget(_BarraFatia(genero["fatia"] / generos[0]["fatia"], posicao == 0), stretch=1)
            linha.addWidget(porcentagem)
            layout.addLayout(linha)
            layout.addSpacing(4)
        return tela

    def _tela_perfil(self, d):
        tela, layout = self._tela("perfil")
        layout.addWidget(_rotulo("Seu jeito de ouvir", 22, 600, styles.COR_LUAR))
        layout.addWidget(_rotulo(d["perfil"], 88, 800, display=True))
        layout.addWidget(_rotulo(d["perfil_texto"], 20, 600))
        layout.addSpacing(22)
        layout.addWidget(_rotulo(
            f"{formato.numero(d['total_faixas'])} faixas ouvidas, {formato.numero(d['faixas_distintas'])} diferentes, "
            f"de {formato.numero(d['artistas_distintos'])} artistas.", 16, 500, styles.COR_LUAR,
        ))
        return tela

    def _tela_resumo(self, d):
        tela, layout = self._tela("resumo")
        tela.layout().setContentsMargins(56, 48, 56, 32)
        topo = QHBoxLayout()
        topo.setSpacing(18)
        if d["top_artistas"]:
            topo.addWidget(self._foto(d["top_artistas"][0]["nome"], 72))
        topo.addWidget(_rotulo(f"Seu {self._periodo()[0].lower() + self._periodo()[1:]} no SIREN", 30, 800, display=True), stretch=1)
        layout.addLayout(topo)
        layout.addSpacing(16)

        colunas = QHBoxLayout()
        colunas.setSpacing(40)
        for titulo, linhas in (
            ("ARTISTAS", [a["nome"] for a in d["top_artistas"]]),
            ("MÚSICAS", [f["titulo"] for f in d["top_faixas"]]),
        ):
            coluna = QVBoxLayout()
            coluna.setSpacing(5)
            coluna.addWidget(_rotulo(titulo, 12, 700, styles.COR_TEXTO_FRACO))
            for posicao, texto in enumerate(linhas, start=1):
                coluna.addWidget(_rotulo(f"{posicao}  {texto}", 16, 600, quebra=False))
            coluna.addStretch()
            colunas.addLayout(coluna, stretch=1)
        layout.addLayout(colunas)
        layout.addSpacing(18)

        numeros = QHBoxLayout()
        numeros.setSpacing(40)
        ultimo = ("MÊS", d["mes_top"]["nome"])
        if self._mes:
            ultimo = ("MELHOR DIA", retro_mod.formatar_data(d["dia_recorde"]["data"]))
        for titulo, valor in (("MINUTOS", formato.numero(d["minutos"])), ("PERFIL", d["perfil"]), ultimo):
            bloco = QVBoxLayout()
            bloco.setSpacing(2)
            bloco.addWidget(_rotulo(titulo, 12, 700, styles.COR_TEXTO_FRACO))
            bloco.addWidget(_rotulo(valor, 26, 800, styles.COR_OURO if titulo == "MINUTOS" else styles.COR_TEXTO,
                                    display=True, quebra=False))
            numeros.addLayout(bloco)
        numeros.addStretch()
        layout.addLayout(numeros)
        layout.addSpacing(22)

        acoes = QWidget()
        linha_acoes = QHBoxLayout(acoes)
        linha_acoes.setContentsMargins(0, 0, 0, 0)
        linha_acoes.setSpacing(10)
        tocar = QPushButton("  Tocar top 50")
        tocar.setObjectName("botaoAccent")
        tocar.setIcon(icones.icone("play", styles.COR_ACCENT_TINTA, 16))
        tocar.clicked.connect(self._tocar_top)
        linha_acoes.addWidget(tocar)
        for texto, acao in (("Salvar playlist", self._salvar_playlist), ("Compartilhar", self._compartilhar)):
            botao = QPushButton(texto)
            botao.setObjectName("botaoContorno")
            botao.clicked.connect(acao)
            linha_acoes.addWidget(botao)
        for botao in acoes.findChildren(QPushButton):
            botao.setCursor(Qt.PointingHandCursor)
            botao.setFixedHeight(40)
        linha_acoes.addStretch()
        layout.addWidget(acoes)
        self._acoes_resumo = acoes
        return tela

    def _linha_ranking(self, posicao, artista):
        linha = QWidget()
        layout = QHBoxLayout(linha)
        layout.setContentsMargins(0, 3, 0, 3)
        layout.setSpacing(14)
        numero = _rotulo(str(posicao), 20, 800, styles.COR_TEXTO_FRACO, quebra=False, display=True)
        numero.setFixedWidth(26)
        layout.addWidget(numero)
        layout.addWidget(self._foto(artista["nome"], 34))
        layout.addWidget(_rotulo(artista["nome"], 19, 700, quebra=False))
        layout.addWidget(_rotulo(_horas(artista["minutos"]), 14, 500, styles.COR_LUAR, quebra=False))
        layout.addStretch()
        return linha

    def _linha_faixa(self, posicao, faixa, detalhes=True):
        linha = QWidget()
        layout = QHBoxLayout(linha)
        layout.setContentsMargins(0, 4, 0, 4)
        layout.setSpacing(16)
        numero = _rotulo(str(posicao), 34, 800, styles.COR_OURO if posicao == 1 else styles.COR_TEXTO,
                         quebra=False, display=True)
        numero.setFixedWidth(40)
        textos = QVBoxLayout()
        textos.setSpacing(0)
        textos.addWidget(_rotulo(faixa["titulo"], 19, 700, quebra=False))
        textos.addWidget(_rotulo(
            f"{faixa['artista']}  ·  {formato.numero(faixa['faixas'])}x  ·  {_horas(faixa['minutos'])}" if detalhes else faixa["artista"],
            14, 500, styles.COR_LUAR, quebra=False,
        ))
        tocar = QPushButton()
        tocar.setObjectName("botaoContorno")
        tocar.setFixedSize(36, 36)
        tocar.setIcon(icones.icone("play", styles.COR_TEXTO, 14))
        tocar.setCursor(Qt.PointingHandCursor)
        tocar.setToolTip("Tocar")
        tocar.clicked.connect(
            lambda _=False, f=faixa: self._ao_tocar(f["titulo"], f["artista"], origem="retrospectiva")
        )
        layout.addWidget(numero)
        layout.addWidget(self._capa(faixa, 52))
        layout.addLayout(textos, stretch=1)
        layout.addWidget(tocar)
        return linha

    # ---------------- ações ----------------

    def _tocar_top(self):
        faixas = retro_mod.faixas_mais_tocadas(self._ano, TOP_PARA_TOCAR, mes=self._mes)
        if faixas:
            self._ao_tocar_lista(faixas, f"retrospectiva:{self._ano}")
            self._status.setText(f"Tocando suas {len(faixas)} mais ouvidas de {self._periodo()}.")

    def _salvar_playlist(self):
        nome = f"Top {self._periodo()}"
        faixas = retro_mod.faixas_mais_tocadas(self._ano, TOP_PARA_TOCAR, mes=self._mes)
        if nome not in {p["nome"] for p in playlists_mod.listar()}:
            playlists_mod.criar(nome)
        existentes = {(f["titulo"], f["artista"]) for f in playlists_mod.obter_faixas(nome)}
        for faixa in faixas:
            if (faixa["titulo"], faixa["artista"]) not in existentes:
                playlists_mod.adicionar_faixa(nome, faixa["titulo"], faixa["artista"])
        self._status.setText(f"Playlist \"{nome}\" salva com {len(faixas)} músicas.")
        if self._ao_playlist_criada:
            self._ao_playlist_criada()

    def imagem_resumo(self):
        """O resumo como imagem quadrada (tamanho de post), sem a barra de
        progresso e os botões. O palco muda de tamanho só durante a captura."""
        self._acoes_resumo.hide()
        total = self._palco._total
        self._palco._total = 0
        tamanho_antes = self._palco.size()
        self._palco.setFixedSize(TAMANHO_IMAGEM, TAMANHO_IMAGEM)
        try:
            self._palco.layout().activate()
            return self._palco.grab()
        finally:
            self._palco.setMinimumSize(0, ALTURA_MINIMA_PALCO)
            self._palco.setMaximumSize(16777215, 16777215)
            self._palco.resize(tamanho_antes)
            self._palco._total = total
            self._acoes_resumo.show()

    def _compartilhar(self):
        imagem = self.imagem_resumo()
        pasta = QStandardPaths.writableLocation(QStandardPaths.PicturesLocation) or os.path.expanduser("~")
        caminho = os.path.join(pasta, f"SIREN Retrospectiva {self._periodo()}.png")
        imagem.save(caminho, "PNG")
        QGuiApplication.clipboard().setPixmap(imagem)
        self._status.setText(f"Imagem copiada e salva em {caminho}.")
