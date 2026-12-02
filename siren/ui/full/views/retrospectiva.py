# -*- coding: utf-8 -*-
"""Retrospectiva do ano, no formato da do Spotify: uma sequência de telas
cheias (abertura, minutos, artista, músicas, ritmo, perfil e resumo), com a
barra de progresso em segmentos no topo. Clique na metade direita ou seta
para a direita avança; metade esquerda ou seta para a esquerda volta.

Os números vêm de `core/retrospectiva.py`."""
from PySide6.QtCore import QEasingCurve, QPropertyAnimation, QRectF, Qt, QVariantAnimation
from PySide6.QtGui import QColor, QFont, QLinearGradient, QPainter, QPainterPath, QRadialGradient
from PySide6.QtWidgets import (
    QGraphicsOpacityEffect, QHBoxLayout, QLabel, QPushButton, QStackedLayout, QVBoxLayout, QWidget,
)

from siren.core import playlists as playlists_mod
from siren.core import retrospectiva as retro_mod
from siren.ui.full import icones, styles

INFO_RETROSPECTIVA = (
    "Feita do histórico local do SIREN. Conta como ouvida a faixa que passou de 30 s; "
    "o ranking segue o tempo ouvido. Minutos de antes da versão 0.6.0 são estimados."
)
TOP_PARA_TOCAR = 50

# Fundo de cada tela (cores de cima e de baixo), na paleta do SIREN.
FUNDOS = [
    ("#1d4ed8", "#060b18"),  # abertura
    ("#0e7490", "#071226"),  # minutos
    ("#b45309", "#1a1030"),  # artista
    ("#be185d", "#120a24"),  # músicas
    ("#1e3a8a", "#04201f"),  # ritmo
    ("#6d28d9", "#0b0f2a"),  # perfil
    ("#1d4ed8", "#0b1022"),  # resumo: fecha com a cor da abertura
]
ALTURA_PROGRESSO = 4


def _numero(n):
    return f"{n:,}".replace(",", ".")


def _horas(minutos):
    horas, resto = divmod(minutos, 60)
    if not horas:
        return f"{resto} min"
    return f"{horas} h {resto:02d} min" if resto else f"{horas} h"


def _rotulo(texto, tamanho, peso=600, cor=styles.COR_TEXTO, quebra=True, display=False):
    rotulo = QLabel(texto)
    familia = "Segoe UI Variable Display" if display else "Segoe UI Variable Text"
    rotulo.setStyleSheet(
        f"font-family: '{familia}', 'Segoe UI'; font-size: {tamanho}px; font-weight: {peso}; color: {cor};"
    )
    rotulo.setWordWrap(quebra)
    return rotulo


class _BarrasMeses(QWidget):
    """Minutos por mês; o mês mais ouvido em dourado."""

    def __init__(self, minutos_por_mes):
        super().__init__()
        self._valores = minutos_por_mes
        self.setMinimumHeight(170)

    def paintEvent(self, _evento):
        pintor = QPainter(self)
        pintor.setRenderHint(QPainter.Antialiasing)
        largura, altura = self.width(), self.height()
        base = altura - 22
        maior = max(self._valores) or 1
        passo = largura / 12
        barra = min(34.0, passo * 0.62)
        topo = self._valores.index(max(self._valores))
        fonte = QFont("Segoe UI", 9, QFont.DemiBold)
        pintor.setFont(fonte)
        for mes, valor in enumerate(self._valores):
            x = passo * mes + (passo - barra) / 2
            h = max(3.0, (base - 6) * valor / maior) if valor else 3.0
            cor = QColor(styles.COR_OURO) if mes == topo and valor else QColor(255, 255, 255, 70 if valor else 30)
            caminho = QPainterPath()
            caminho.addRoundedRect(QRectF(x, base - h, barra, h), 5, 5)
            pintor.fillPath(caminho, cor)
            pintor.setPen(QColor(styles.COR_TEXTO if mes == topo else styles.COR_TEXTO_FRACO))
            pintor.drawText(QRectF(passo * mes, base + 4, passo, 18), Qt.AlignCenter, retro_mod.MESES[mes][0])
        pintor.end()


class _Palco(QWidget):
    """Área das telas: pinta o fundo da tela atual e a barra de progresso."""

    def __init__(self, ao_mudar):
        super().__init__()
        self._ao_mudar = ao_mudar
        self._indice = 0
        self._total = 0
        self.setFocusPolicy(Qt.StrongFocus)
        self.setCursor(Qt.PointingHandCursor)
        self.setMinimumHeight(420)

    def definir(self, indice, total):
        self._indice, self._total = indice, total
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
        cima, baixo = FUNDOS[min(self._indice, len(FUNDOS) - 1)]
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


class ViewRetrospectiva(QWidget):
    def __init__(self, ao_tocar, ao_tocar_lista, ao_playlist_criada=None):
        super().__init__()
        self._ao_tocar = ao_tocar
        self._ao_tocar_lista = ao_tocar_lista
        self._ao_playlist_criada = ao_playlist_criada
        self._ano = None
        self._dados = None
        self._indice = 0
        self._telas = []
        self._animacoes = []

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
        cabecalho.addLayout(self._linha_anos)
        layout.addLayout(cabecalho)

        self._palco = _Palco(self._mudar)
        self._pilha = QStackedLayout(self._palco)
        self._pilha.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self._palco, stretch=1)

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

    def atualizar(self):
        anos = retro_mod.anos_disponiveis()
        if self._ano not in anos:
            self._ano = anos[0] if anos else None
        self._montar_anos(anos)
        self._dados = retro_mod.calcular(self._ano) if self._ano else None
        self._montar_telas()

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
        self._ano = ano
        self.atualizar()

    def _montar_telas(self):
        for tela in self._telas:
            self._pilha.removeWidget(tela)
            tela.deleteLater()
        dados = self._dados
        if not dados:
            self._telas = [self._tela_vazia()]
        else:
            self._telas = [
                self._tela_abertura(dados), self._tela_minutos(dados), self._tela_artista(dados),
                self._tela_musicas(dados), self._tela_ritmo(dados), self._tela_perfil(dados),
                self._tela_resumo(dados),
            ]
        for tela in self._telas:
            tela.layout().addStretch(1)
            self._pilha.addWidget(tela)
        self._indice = 0
        self._status.setText("")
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
        total = len(self._telas) if self._dados else 0
        self._palco.definir(self._indice, total)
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
        animacao.valueChanged.connect(lambda v, r=rotulo: r.setText(_numero(int(v))))
        animacao.start()

    # ---------------- telas ----------------

    @staticmethod
    def _tela():
        """Conteúdo centralizado na vertical por espaçadores (alinhar o
        layout encolheria os textos até a largura mínima)."""
        tela = QWidget()
        layout = QVBoxLayout(tela)
        layout.setContentsMargins(56, 52, 56, 40)
        layout.setSpacing(6)
        layout.addStretch(1)
        return tela, layout

    def _tela_vazia(self):
        tela, layout = self._tela()
        texto = _rotulo("Nada tocado ainda.", 26, 700, display=True)
        texto.setAlignment(Qt.AlignCenter)
        layout.addWidget(texto)
        return tela

    def _tela_abertura(self, d):
        tela, layout = self._tela()
        layout.addWidget(_rotulo("Sua retrospectiva", 22, 600, styles.COR_LUAR))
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
        tela, layout = self._tela()
        layout.addWidget(_rotulo("Você ouviu", 24, 600, styles.COR_LUAR))
        numero = _rotulo("0", 104, 800, display=True, quebra=False)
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
        tela, layout = self._tela()
        primeiro, *resto = d["top_artistas"]
        layout.addWidget(_rotulo("Seu artista do ano", 22, 600, styles.COR_LUAR))
        layout.addWidget(_rotulo(primeiro["nome"], 64, 800, display=True))
        layout.addWidget(_rotulo(
            f"{_horas(primeiro['minutos'])} juntos, em {primeiro['faixas']} faixas.", 18, 600, styles.COR_OURO,
        ))
        if resto:
            layout.addSpacing(24)
            for posicao, artista in enumerate(resto, start=2):
                layout.addWidget(self._linha_ranking(posicao, artista["nome"], _horas(artista["minutos"])))
        return tela

    def _tela_musicas(self, d):
        tela, layout = self._tela()
        layout.addWidget(_rotulo("Suas músicas do ano", 30, 800, display=True))
        layout.addSpacing(14)
        for posicao, faixa in enumerate(d["top_faixas"], start=1):
            layout.addWidget(self._linha_faixa(posicao, faixa))
        return tela

    def _tela_ritmo(self, d):
        tela, layout = self._tela()
        layout.addWidget(_rotulo("O mês mais musical foi", 22, 600, styles.COR_LUAR))
        layout.addWidget(_rotulo(d["mes_top"]["nome"], 64, 800, display=True))
        layout.addWidget(_rotulo(f"{_horas(d['mes_top']['minutos'])} de música.", 18, 600, styles.COR_OURO))
        layout.addSpacing(18)
        layout.addWidget(_BarrasMeses(d["minutos_por_mes"]))
        layout.addSpacing(10)
        layout.addWidget(_rotulo(
            f"Seu horário é a {d['periodo_pico']}: o pico foi às {d['hora_pico']}h.", 17, 500,
        ))
        return tela

    def _tela_perfil(self, d):
        tela, layout = self._tela()
        layout.addWidget(_rotulo("Seu jeito de ouvir", 22, 600, styles.COR_LUAR))
        layout.addWidget(_rotulo(d["perfil"], 88, 800, display=True))
        layout.addWidget(_rotulo(d["perfil_texto"], 20, 600))
        layout.addSpacing(22)
        layout.addWidget(_rotulo(
            f"{_numero(d['total_faixas'])} faixas ouvidas, {_numero(d['faixas_distintas'])} diferentes, "
            f"de {_numero(d['artistas_distintos'])} artistas.", 16, 500, styles.COR_LUAR,
        ))
        return tela

    def _tela_resumo(self, d):
        tela, layout = self._tela()
        layout.setContentsMargins(56, 48, 56, 32)
        layout.addWidget(_rotulo(f"Seu {d['ano']} no SIREN", 30, 800, display=True))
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
                rotulo = _rotulo(f"{posicao}  {texto}", 16, 600, quebra=False)
                rotulo.setToolTip(texto)
                coluna.addWidget(rotulo)
            coluna.addStretch()
            colunas.addLayout(coluna, stretch=1)
        layout.addLayout(colunas)
        layout.addSpacing(18)

        numeros = QHBoxLayout()
        numeros.setSpacing(40)
        for titulo, valor in (
            ("MINUTOS", _numero(d["minutos"])), ("PERFIL", d["perfil"]), ("MÊS", d["mes_top"]["nome"]),
        ):
            bloco = QVBoxLayout()
            bloco.setSpacing(2)
            bloco.addWidget(_rotulo(titulo, 12, 700, styles.COR_TEXTO_FRACO))
            bloco.addWidget(_rotulo(valor, 26, 800, styles.COR_OURO if titulo == "MINUTOS" else styles.COR_TEXTO,
                                    display=True, quebra=False))
            numeros.addLayout(bloco)
        numeros.addStretch()
        layout.addLayout(numeros)
        layout.addSpacing(22)

        acoes = QHBoxLayout()
        acoes.setSpacing(10)
        tocar = QPushButton("  Tocar top 50")
        tocar.setObjectName("botaoAccent")
        tocar.setIcon(icones.icone("play", styles.COR_ACCENT_TINTA, 16))
        tocar.setCursor(Qt.PointingHandCursor)
        tocar.setFixedHeight(40)
        tocar.clicked.connect(self._tocar_top)
        salvar = QPushButton("Salvar playlist")
        salvar.setObjectName("botaoContorno")
        salvar.setCursor(Qt.PointingHandCursor)
        salvar.setFixedHeight(40)
        salvar.clicked.connect(self._salvar_playlist)
        acoes.addWidget(tocar)
        acoes.addWidget(salvar)
        acoes.addStretch()
        layout.addLayout(acoes)
        return tela

    @staticmethod
    def _linha_ranking(posicao, nome, detalhe):
        linha = QWidget()
        layout = QHBoxLayout(linha)
        layout.setContentsMargins(0, 3, 0, 3)
        layout.setSpacing(14)
        numero = _rotulo(str(posicao), 20, 800, styles.COR_TEXTO_FRACO, quebra=False, display=True)
        numero.setFixedWidth(26)
        layout.addWidget(numero)
        layout.addWidget(_rotulo(nome, 19, 700, quebra=False))
        layout.addWidget(_rotulo(detalhe, 14, 500, styles.COR_LUAR, quebra=False))
        layout.addStretch()
        return linha

    def _linha_faixa(self, posicao, faixa):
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
            f"{faixa['artista']}  ·  {faixa['faixas']}x  ·  {_horas(faixa['minutos'])}", 14, 500, styles.COR_LUAR,
            quebra=False,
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
        layout.addLayout(textos, stretch=1)
        layout.addWidget(tocar)
        return linha

    # ---------------- ações ----------------

    def _tocar_top(self):
        faixas = retro_mod.faixas_mais_tocadas(self._ano, TOP_PARA_TOCAR)
        if faixas:
            self._ao_tocar_lista(faixas, f"retrospectiva:{self._ano}")
            self._status.setText(f"Tocando suas {len(faixas)} mais ouvidas de {self._ano}.")

    def _salvar_playlist(self):
        nome = f"Top {self._ano}"
        faixas = retro_mod.faixas_mais_tocadas(self._ano, TOP_PARA_TOCAR)
        if nome not in {p["nome"] for p in playlists_mod.listar()}:
            playlists_mod.criar(nome)
        existentes = {(f["titulo"], f["artista"]) for f in playlists_mod.obter_faixas(nome)}
        for faixa in faixas:
            if (faixa["titulo"], faixa["artista"]) not in existentes:
                playlists_mod.adicionar_faixa(nome, faixa["titulo"], faixa["artista"])
        self._status.setText(f"Playlist \"{nome}\" salva com {len(faixas)} músicas.")
        if self._ao_playlist_criada:
            self._ao_playlist_criada()
