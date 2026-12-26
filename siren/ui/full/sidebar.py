# -*- coding: utf-8 -*-
"""Sidebar do Modo Completo: logo, indicador do ECHO, navegação, coleções
automáticas (Curtidas/Não Curtidas) e "Sua biblioteca" (playlists do
usuário e artistas seguidos). Saiu da `main_window.py` em 2026-12-08."""
from PySide6.QtCore import QPointF, QRectF, QSize, Qt
from PySide6.QtGui import QColor, QFont, QPainter, QPixmap, QPolygonF, QRadialGradient
from PySide6.QtWidgets import (
    QApplication, QFrame, QHBoxLayout, QLabel, QListWidget, QListWidgetItem,
    QPushButton, QStyle, QStyledItemDelegate, QVBoxLayout,
)

from siren.core import formato
from siren.core import playlists as playlists_mod
from siren.core import seguidos as seguidos_mod
from siren.integrations import capas as capas_mod
from siren.ui.full import arte, icones, styles
from siren.ui.full.paineis import PainelVidro, botao_icone

LADO_CAPA_BIBLIOTECA = 48
LARGURA_SIDEBAR = 284
LARGURA_SIDEBAR_COMPACTA = 76

# Coleções mantidas pelo próprio SIREN a partir dos votos - ficam num grupo
# próprio da sidebar, fora de "Sua biblioteca" (só playlists do usuário).
COLECOES_AUTOMATICAS = [
    (playlists_mod.NOME_PLAYLIST_CURTIDAS, "coracao"),
    (playlists_mod.NOME_PLAYLIST_NAO_CURTIDAS, "coracao_partido"),
]


class _DelegateBiblioteca(QStyledItemDelegate):
    """Linha da biblioteca lateral: capa procedural + nome + "Playlist · N
    músicas" em cor mais fraca (um `QListWidgetItem` comum só tem uma cor de
    texto por item). Artista seguido: foto redonda e "Artista"."""

    ALTURA = 66

    def __init__(self, parent=None):
        super().__init__(parent)
        self._fotos = {}

    def _foto_redonda(self, nome):
        if nome not in self._fotos:
            foto = QPixmap()
            dados = capas_mod.foto_em_cache(nome)
            if dados and foto.loadFromData(dados):
                self._fotos[nome] = arte.recortar_quadrado_arredondado(foto, LADO_CAPA_BIBLIOTECA, LADO_CAPA_BIBLIOTECA / 2)
            else:
                return arte.capa_arredondada("generico", LADO_CAPA_BIBLIOTECA, LADO_CAPA_BIBLIOTECA / 2, f"artista::{nome}")
        return self._fotos[nome]

    def sizeHint(self, opcao, indice):
        return QSize(opcao.rect.width(), self.ALTURA)

    def paint(self, pintor, opcao, indice):
        dado = indice.data(Qt.UserRole + 1) or {}
        pintor.save()
        pintor.setRenderHint(QPainter.Antialiasing)
        retangulo = QRectF(opcao.rect).adjusted(0, 2, 0, -2)
        if opcao.state & QStyle.State_MouseOver:
            pintor.setPen(Qt.NoPen)
            pintor.setBrush(QColor(255, 255, 255, 14))
            pintor.drawRoundedRect(retangulo, 10, 10)

        artista = dado.get("tipo") == "artista"
        if artista:
            capa = self._foto_redonda(dado.get("nome", ""))
        else:
            capa = arte.capa_arredondada(dado.get("tema", "generico"), LADO_CAPA_BIBLIOTECA, 8, dado.get("nome", ""))
        topo_capa = retangulo.top() + (retangulo.height() - LADO_CAPA_BIBLIOTECA) / 2
        pintor.drawPixmap(QPointF(retangulo.left() + 4, topo_capa), capa)

        x_texto = retangulo.left() + 4 + LADO_CAPA_BIBLIOTECA + 14
        largura_texto = retangulo.right() - x_texto - 4
        centro = retangulo.center().y()
        fonte = QApplication.font()
        fonte.setFamily("Segoe UI")
        fonte.setPixelSize(14)
        pintor.setFont(fonte)
        pintor.setPen(QColor(styles.COR_TEXTO))
        nome = pintor.fontMetrics().elidedText(dado.get("nome", ""), Qt.ElideRight, int(largura_texto))
        pintor.drawText(QRectF(x_texto, centro - 20, largura_texto, 20), Qt.AlignLeft | Qt.AlignVCenter, nome)
        fonte.setPixelSize(12)
        pintor.setFont(fonte)
        pintor.setPen(QColor(styles.COR_TEXTO_FRACO))
        pintor.drawText(
            QRectF(x_texto, centro + 1, largura_texto, 18), Qt.AlignLeft | Qt.AlignVCenter,
            "Artista" if artista else f"Playlist · {formato.numero(dado.get('quantidade', 0))} músicas",
        )
        pintor.restore()


class _BotaoNav(QPushButton):
    """Item da sidebar; quando ativo, ganha um pequeno cristal dourado à
    direita - os cristais azuis e dourados da logo do SIREN. `contador`
    (coleções Curtidas/Não Curtidas, 2026-09-26) mostra o número de músicas
    alinhado à direita."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._contador = None
        self._texto_completo = self.text()
        self._compacto = False

    def definir_compacto(self, compacto):
        """Só o ícone (sidebar estreita); o nome vira tooltip."""
        self._compacto = compacto
        self.setText("" if compacto else self._texto_completo)
        self.setToolTip(self._texto_completo.strip() if compacto else self.toolTip())
        self.update()

    def definir_contador(self, valor):
        self._contador = valor
        self.update()

    def paintEvent(self, evento):
        super().paintEvent(evento)
        pintor = QPainter(self)
        pintor.setRenderHint(QPainter.Antialiasing)
        direita = self.width() - 14.0
        if self._compacto:
            if self.isChecked():
                # No modo compacto o cristal vai pro canto, sem disputar espaço com o ícone.
                direita = self.width() - 4.0
            else:
                return
        elif self._contador is not None:
            fonte = self.font()
            fonte.setPixelSize(12)
            pintor.setFont(fonte)
            texto = formato.numero(self._contador)
            largura = pintor.fontMetrics().horizontalAdvance(texto)
            pintor.setPen(QColor(styles.COR_TEXTO_FRACO))
            pintor.drawText(QRectF(direita - largura, 0, largura, self.height()), Qt.AlignRight | Qt.AlignVCenter, texto)
            direita -= largura + 12
        if not self.isChecked():
            return
        cx, cy, r = direita - 4.0, self.height() / 2, 4.5
        cristal = QPolygonF([QPointF(cx, cy - r * 1.35), QPointF(cx + r, cy), QPointF(cx, cy + r * 1.35), QPointF(cx - r, cy)])
        brilho = QRadialGradient(QPointF(cx, cy), r * 3.2)
        brilho.setColorAt(0, QColor(232, 194, 106, 90))
        brilho.setColorAt(1, QColor(232, 194, 106, 0))
        pintor.setPen(Qt.NoPen)
        pintor.setBrush(brilho)
        pintor.drawEllipse(QPointF(cx, cy), r * 3.2, r * 3.2)
        pintor.setBrush(QColor(styles.COR_OURO))
        pintor.drawPolygon(cristal)


def _criar_divisor():
    divisor = QFrame()
    divisor.setObjectName("divisorSidebar")
    divisor.setFixedHeight(1)
    return divisor


class Sidebar(PainelVidro):
    """Três grupos, de cima pra baixo (2026-09-25): navegação, coleções
    automáticas (Curtidas/Não Curtidas - o SIREN mantém sozinho, a partir dos
    votos) e "Sua biblioteca", só com playlists criadas ou importadas pelo
    usuário e artistas seguidos. A sidebar só mostra e avisa: quem navega é a
    janela, pelas funções recebidas."""

    def __init__(self, *, ao_navegar, ao_abrir_playlist, ao_abrir_artista, ao_criar_playlist, ao_trocar_pro_leve,
                 parent=None):
        super().__init__(parent)
        self._ao_abrir_playlist = ao_abrir_playlist
        self._ao_abrir_artista = ao_abrir_artista
        self.compacta = False
        self.setObjectName("sidebar")
        self.setFixedWidth(LARGURA_SIDEBAR)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 18, 16, 16)
        self._layout = layout
        layout.setSpacing(3)

        linha_logo = QHBoxLayout()
        linha_logo.setContentsMargins(4, 0, 0, 0)
        logo = QLabel("Siren")
        logo.setObjectName("logoSiren")
        equalizador = QLabel()
        icones.no_rotulo(equalizador, "equalizador", styles.COR_ACCENT_CLARO, 24, espessura=2.4)
        botao_modo_leve = botao_icone("miniplayer", "botaoPequeno", 30, 16, dica="Miniplayer")
        botao_modo_leve.clicked.connect(ao_trocar_pro_leve)
        linha_logo.addWidget(logo)
        linha_logo.addSpacing(8)
        linha_logo.addWidget(equalizador)
        linha_logo.addStretch()
        linha_logo.addWidget(botao_modo_leve)
        layout.addLayout(linha_logo)
        self._so_expandido = [logo, botao_modo_leve]
        layout.addSpacing(6)

        self.echo_pill = QLabel("verificando ECHO...")
        self.echo_pill.setObjectName("echoPill")
        self.echo_pill.setTextFormat(Qt.RichText)
        layout.addWidget(self.echo_pill)
        layout.addSpacing(14)

        self._botoes_nav = {
            chave: self._criar_botao_nav(texto, icone, lambda _=False, c=chave: ao_navegar(c))
            for chave, texto, icone in (
                ("home", "Início", "inicio"),
                ("descoberta", "Descoberta", "descoberta"),
                ("historico", "Histórico", "historico"),
                ("artistas", "Artistas", "pessoa"),
                ("albuns", "Álbuns", "disco"),
                ("retrospectiva", "Retrospectiva", "brilho"),
            )
        }
        for botao in self._botoes_nav.values():
            layout.addWidget(botao)

        layout.addSpacing(8)
        layout.addWidget(_criar_divisor())
        layout.addSpacing(8)

        self._botoes_colecao = {}
        for nome, nome_icone in COLECOES_AUTOMATICAS:
            botao = self._criar_botao_nav(nome, nome_icone, lambda _=False, n=nome: ao_abrir_playlist(n))
            self._botoes_colecao[nome] = botao
            layout.addWidget(botao)

        layout.addSpacing(8)
        layout.addWidget(_criar_divisor())
        layout.addSpacing(10)

        linha_biblioteca = QHBoxLayout()
        linha_biblioteca.setContentsMargins(4, 0, 0, 0)
        linha_biblioteca.setSpacing(6)
        titulo_biblioteca = QLabel("SUA BIBLIOTECA")
        titulo_biblioteca.setObjectName("rotuloGrupo")
        fonte = titulo_biblioteca.font()
        fonte.setLetterSpacing(QFont.AbsoluteSpacing, 1.5)
        titulo_biblioteca.setFont(fonte)
        botao_importar = botao_icone("baixar", "botaoPequeno", 30, 15, dica="Importar playlist")
        botao_importar.clicked.connect(lambda: ao_navegar("playlists"))
        botao_criar = botao_icone("mais", "botaoPequeno", 30, 16, dica="Criar playlist")
        botao_criar.clicked.connect(ao_criar_playlist)
        linha_biblioteca.addWidget(titulo_biblioteca)
        linha_biblioteca.addStretch()
        linha_biblioteca.addWidget(botao_importar)
        linha_biblioteca.addWidget(botao_criar)
        layout.addLayout(linha_biblioteca)
        self._so_expandido += [titulo_biblioteca, botao_importar]
        layout.addSpacing(4)

        self._lista_biblioteca = QListWidget()
        self._lista_biblioteca.setObjectName("listaBiblioteca")
        self._lista_biblioteca.setItemDelegate(_DelegateBiblioteca(self._lista_biblioteca))
        self._lista_biblioteca.setMouseTracking(True)
        self._lista_biblioteca.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self._lista_biblioteca.setCursor(Qt.PointingHandCursor)
        self._lista_biblioteca.itemClicked.connect(self._abrir_item)
        layout.addWidget(self._lista_biblioteca, stretch=1)

        self._biblioteca_vazia = QLabel("Suas playlists e os artistas que você segue aparecem aqui.")
        self._biblioteca_vazia.setObjectName("bibliotecaVazia")
        self._biblioteca_vazia.setWordWrap(True)
        self._biblioteca_vazia.setAlignment(Qt.AlignTop | Qt.AlignLeft)
        layout.addWidget(self._biblioteca_vazia, stretch=1)

    @staticmethod
    def _criar_botao_nav(texto, nome_icone, ao_clicar):
        botao = _BotaoNav(f"  {texto}")
        botao.setObjectName("navBotao")
        botao.setIcon(icones.icone(nome_icone, styles.COR_TEXTO, 20))
        botao.setIconSize(QSize(20, 20))
        botao.setCursor(Qt.PointingHandCursor)
        botao.setCheckable(True)
        botao.clicked.connect(ao_clicar)
        return botao

    def _abrir_item(self, item):
        if (item.data(Qt.UserRole + 1) or {}).get("tipo") == "artista":
            self._ao_abrir_artista(item.data(Qt.UserRole))
            return
        self._ao_abrir_playlist(item.data(Qt.UserRole))

    def atualizar(self):
        """Contadores das coleções e a lista de Sua biblioteca."""
        automaticas = {nome for nome, _icone in COLECOES_AUTOMATICAS}
        for nome, botao in self._botoes_colecao.items():
            quantidade = len(playlists_mod.obter_faixas(nome))
            botao.definir_contador(quantidade)
            botao.setToolTip(f"# {nome}\n{formato.numero(quantidade)} músicas")
        self._lista_biblioteca.clear()
        for playlist in playlists_mod.listar():
            if playlist["nome"] in automaticas:
                continue
            item = QListWidgetItem()
            item.setData(Qt.UserRole, playlist["nome"])
            item.setData(Qt.UserRole + 1, {
                "nome": playlist["nome"], "quantidade": playlist["quantidade"],
                "tema": arte.tema_da_playlist(playlist["nome"]),
            })
            item.setToolTip(playlist["nome"])
            self._lista_biblioteca.addItem(item)
        for nome in seguidos_mod.listar():
            item = QListWidgetItem()
            item.setData(Qt.UserRole, nome)
            item.setData(Qt.UserRole + 1, {"nome": nome, "tipo": "artista"})
            item.setToolTip(nome)
            self._lista_biblioteca.addItem(item)
        vazia = self._lista_biblioteca.count() == 0
        self._lista_biblioteca.setVisible(not vazia and not self.compacta)
        self._biblioteca_vazia.setVisible(vazia and not self.compacta)

    def marcar(self, view=None, colecao=None):
        """Só um item aceso por vez - aba de navegação OU coleção automática
        aberta (playlist comum da biblioteca não acende nenhum)."""
        for chave, botao in self._botoes_nav.items():
            botao.setChecked(chave == view)
        for nome, botao in self._botoes_colecao.items():
            botao.setChecked(nome == colecao)

    def definir_compacta(self, compacta):
        """Só ícones (janela estreita)."""
        if compacta == self.compacta:
            return
        self.compacta = compacta
        self.setFixedWidth(LARGURA_SIDEBAR_COMPACTA if compacta else LARGURA_SIDEBAR)
        margem = 10 if compacta else 16
        self._layout.setContentsMargins(margem, 18, margem, 16)
        for widget in self._so_expandido + [self.echo_pill]:
            widget.setVisible(not compacta)
        for botao in list(self._botoes_nav.values()) + list(self._botoes_colecao.values()):
            botao.definir_compacto(compacta)
        self.atualizar()

    def definir_echo(self, cor_ponto, texto):
        self.echo_pill.setText(f'<span style="color:{styles.valor(cor_ponto)}; font-size:13px;">●</span>&nbsp; {texto}')
