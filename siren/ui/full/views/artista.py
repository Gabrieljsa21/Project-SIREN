# -*- coding: utf-8 -*-
"""Tela do artista, no molde da página de artista do Spotify (2026-09-26:
"o nome do artista tem que ser clicável, pra ir pra tela dele, igual no
Spotify"; 2026-12-06: "podia ter como listar tudo dele", "se inspire no
spotify").

- Cabeçalho: foto do artista (Deezer), nome, nota no ECHO (regra das 5
  chances, ver `Project-ECHO/echo/core/artistas.py`) e o estado dele.
- "Populares": as mais ouvidas no Last.fm, via ECHO (`/artista`); sem ECHO,
  as mais tocadas no Deezer. Mostra 5 e "Ver mais" abre as 10.
- "Discografia": cartões dos lançamentos (Deezer), em Álbuns ou Singles e
  EPs, uma fileira e "Mostrar tudo" para o resto. O cartão abre o álbum
  com as faixas na ordem do disco.
- "Suas curtidas": faixas desse artista em Músicas Curtidas (local).

Cada linha tem curtir, não curtir e adicionar à fila; duplo clique toca."""
from PySide6.QtCore import QSize, Qt, QThread, Signal
from PySide6.QtGui import QColor, QPainter, QPixmap
from PySide6.QtWidgets import (
    QButtonGroup, QFrame, QGridLayout, QHBoxLayout, QLabel, QPushButton, QScrollArea, QStackedWidget,
    QVBoxLayout, QWidget,
)

from siren.core import playlists as playlists_mod
from siren.integrations import capas as capas_mod
from siren.integrations import echo_client
from siren.ui.full import arte, icones, styles
from siren.ui.full import faixas as faixas_ui
from siren.ui.full import tabela_faixas as tabela_mod

LADO_CAPA_ARTISTA = 168
LADO_CARTAO = 152
LARGURA_CARTAO = LADO_CARTAO + 16
ESPACO_CARTOES = 16
POPULARES_RECOLHIDAS = 5
LARGURA_ACOES = 110
COLUNAS_ARTISTA = ("album", "visualizacoes", "data", "curtidas", "duracao")
PADRAO_ARTISTA = ("album", "duracao")
COLUNAS_ALBUM = ("visualizacoes", "data", "curtidas", "duracao")
PADRAO_ALBUM = ("duracao",)
FILTROS = (("albuns", "Álbuns", ("album", "compile")), ("singles", "Singles e EPs", ("single", "ep")))
DESCRICAO_ESTADO = {
    "em_prova": "Em prova: o ECHO está testando as músicas mais populares dele antes de decidir se continua recomendando.",
    "rejeitado": "Rejeitado: o ECHO não recomenda mais este artista. Curtir uma música dele o traz de volta.",
}


class _Tarefa(QThread):
    """Roda `funcao()` fora da interface e entrega o resultado em `pronto`."""

    pronto = Signal(object)

    def __init__(self, funcao, parent=None):
        super().__init__(parent)
        self._funcao = funcao

    def run(self):
        self.pronto.emit(self._funcao())


class _CarregarCapas(QThread):
    capa = Signal(int, bytes)

    def __init__(self, lancamentos, parent=None):
        super().__init__(parent)
        self._lancamentos = lancamentos

    def run(self):
        for lancamento in self._lancamentos:
            if self.isInterruptionRequested():
                return
            dados = capas_mod.capa_lancamento(lancamento["id"], lancamento["capa"])
            if dados:
                self.capa.emit(lancamento["id"], dados)


def _id(faixa):
    return f"{faixa['artista'].strip().lower()}::{faixa['titulo'].strip().lower()}"


def _pixmap(dados, lado, raio):
    imagem = QPixmap()
    if not dados or not imagem.loadFromData(dados):
        return None
    return arte.recortar_quadrado_arredondado(imagem, lado, raio)


def legenda_lancamento(lancamento):
    tipo = capas_mod.TIPOS_LANCAMENTO.get(lancamento["tipo"], "Álbum")
    return f"{lancamento['ano']} · {tipo}" if lancamento.get("ano") else tipo


def duracao_total(faixas):
    segundos = sum(f.get("duracao") or 0 for f in faixas)
    horas, minutos = divmod(round(segundos / 60), 60)
    return f"{horas} h {minutos} min" if horas else f"{minutos} min"


class _CartaoLancamento(QFrame):
    """Capa, título e "ano · tipo"; clicar abre o álbum."""

    def __init__(self, lancamento, ao_abrir, parent=None):
        super().__init__(parent)
        self._ao_abrir = lambda: ao_abrir(lancamento)
        self._hover = False
        self.setCursor(Qt.PointingHandCursor)
        self.setFixedWidth(LARGURA_CARTAO)
        self.setToolTip(lancamento["titulo"])
        self._capa = QLabel()
        self._capa.setFixedSize(LADO_CARTAO, LADO_CARTAO)
        self._capa.setPixmap(arte.capa_arredondada("generico", LADO_CARTAO, 8, f"album::{lancamento['id']}"))
        titulo = faixas_ui.RotuloElidido(
            lancamento["titulo"], f"font-size: 14px; font-weight: 600; color: {styles.COR_TEXTO};")
        legenda = QLabel(legenda_lancamento(lancamento))
        legenda.setStyleSheet(f"font-size: 12px; color: {styles.COR_TEXTO_FRACO};")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 8, 8, 10)
        layout.setSpacing(4)
        layout.addWidget(self._capa)
        layout.addSpacing(4)
        layout.addWidget(titulo)
        layout.addWidget(legenda)

    def definir_capa(self, dados):
        imagem = _pixmap(dados, LADO_CARTAO, 8)
        if imagem is not None:
            self._capa.setPixmap(imagem)

    def enterEvent(self, evento):
        self._hover = True
        self.update()
        super().enterEvent(evento)

    def leaveEvent(self, evento):
        self._hover = False
        self.update()
        super().leaveEvent(evento)

    def mouseReleaseEvent(self, evento):
        if evento.button() == Qt.LeftButton and self.rect().contains(evento.position().toPoint()):
            self._ao_abrir()
        super().mouseReleaseEvent(evento)

    def paintEvent(self, evento):
        if self._hover:
            pintor = QPainter(self)
            pintor.setRenderHint(QPainter.Antialiasing)
            pintor.setPen(Qt.NoPen)
            pintor.setBrush(QColor(255, 255, 255, 14))
            pintor.drawRoundedRect(self.rect(), 10, 10)
            pintor.end()
        super().paintEvent(evento)


class _GradeCartoes(QWidget):
    """Cartões em grade. Recolhida, mostra só a primeira fileira, como a
    Discografia do Spotify."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._cartoes = []
        self._colunas = 0
        self.recolhida = True
        self._grade = QGridLayout(self)
        self._grade.setContentsMargins(0, 0, 0, 0)
        self._grade.setHorizontalSpacing(ESPACO_CARTOES)
        self._grade.setVerticalSpacing(ESPACO_CARTOES)
        self._grade.setAlignment(Qt.AlignLeft | Qt.AlignTop)

    def definir(self, cartoes):
        for cartao in self._cartoes:
            self._grade.removeWidget(cartao)
            cartao.deleteLater()
        self._cartoes = cartoes
        self.recolhida = True
        self._colunas = 0
        self._arrumar()

    def colunas(self):
        return max(1, (self.width() + ESPACO_CARTOES) // (LARGURA_CARTAO + ESPACO_CARTOES))

    def cabem_todos(self):
        return len(self._cartoes) <= self.colunas()

    def alternar(self):
        self.recolhida = not self.recolhida
        self._colunas = 0
        self._arrumar()

    def _arrumar(self):
        colunas = self.colunas()
        if colunas == self._colunas:
            return
        self._colunas = colunas
        for cartao in self._cartoes:
            self._grade.removeWidget(cartao)
        quantos = colunas if self.recolhida else len(self._cartoes)
        for indice, cartao in enumerate(self._cartoes):
            cartao.setVisible(indice < quantos)
            if indice < quantos:
                self._grade.addWidget(cartao, indice // colunas, indice % colunas)

    def resizeEvent(self, evento):
        super().resizeEvent(evento)
        self._arrumar()


class ViewArtista(QWidget):
    def __init__(self, ao_tocar, ao_tocar_lista, ao_votar, ao_enfileirar):
        """`ao_tocar(titulo, artista, origem)`, `ao_tocar_lista(faixas,
        origem)`, `ao_votar(faixa, positivo)`, `ao_enfileirar(faixa, origem)`
        - todos da janela principal."""
        super().__init__()
        self._ao_tocar = ao_tocar
        self._ao_tocar_lista = ao_tocar_lista
        self._ao_votar = ao_votar
        self._ao_enfileirar = ao_enfileirar
        self._nome = ""
        self._populares = []
        self._top_deezer = []
        self._echo_falhou = False
        self._populares_abertas = False
        self._discografia = []
        self._album = None
        self._faixas_album = []
        self._tarefas = set()
        self._capas = None
        self._votos = {}

        self._pilha = QStackedWidget()
        self._pilha.addWidget(self._montar_artista())
        self._pilha.addWidget(self._montar_album())
        raiz = QVBoxLayout(self)
        raiz.setContentsMargins(0, 0, 0, 0)
        raiz.addWidget(self._pilha)

    # ---------------- montagem ----------------

    @staticmethod
    def _rolagem(corpo):
        rolagem = QScrollArea()
        rolagem.setWidgetResizable(True)
        rolagem.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        rolagem.setWidget(corpo)
        return rolagem

    @staticmethod
    def _rotulo(texto, nome_objeto):
        rotulo = QLabel(texto)
        rotulo.setObjectName(nome_objeto)
        return rotulo

    @staticmethod
    def _botao_play(dica, ao_clicar):
        botao = QPushButton()
        botao.setObjectName("botaoPlay")
        botao.setFixedSize(52, 52)
        botao.setIcon(icones.icone("play", "#ffffff", 20))
        botao.setIconSize(QSize(20, 20))
        botao.setCursor(Qt.PointingHandCursor)
        botao.setToolTip(dica)
        botao.clicked.connect(lambda _=False: ao_clicar())
        return botao

    @staticmethod
    def _botao_texto(texto, ao_clicar):
        botao = QPushButton(texto)
        botao.setObjectName("botaoSecundario")
        botao.setCursor(Qt.PointingHandCursor)
        botao.setFocusPolicy(Qt.NoFocus)
        botao.clicked.connect(lambda _=False: ao_clicar())
        return botao

    def _montar_artista(self):
        self._capa = QLabel()
        self._capa.setFixedSize(LADO_CAPA_ARTISTA, LADO_CAPA_ARTISTA)
        self._rotulo_nome = self._rotulo("", "tituloArtista")
        self._rotulo_nota = self._rotulo("", "subtituloSecao")
        self._rotulo_estado = self._rotulo("", "avisoEstadoArtista")
        self._rotulo_estado.setWordWrap(True)
        textos = QVBoxLayout()
        textos.setSpacing(4)
        textos.addStretch()
        textos.addWidget(self._rotulo("ARTISTA", "rotuloSobrelinha"))
        textos.addWidget(self._rotulo_nome)
        textos.addWidget(self._rotulo_nota)
        textos.addWidget(self._rotulo_estado)
        textos.addStretch()
        cabecalho = QHBoxLayout()
        cabecalho.setSpacing(24)
        cabecalho.addWidget(self._capa)
        cabecalho.addLayout(textos, stretch=1)

        self._aviso_populares = self._rotulo("", "subtituloSecao")
        self._tabela_populares = self._nova_tabela("artista_colunas", COLUNAS_ARTISTA, PADRAO_ARTISTA,
                                                   self._tocar_popular, ordenavel=True)
        self._botao_ver_mais = self._botao_texto("Ver mais", self._alternar_populares)
        acoes = QHBoxLayout()
        acoes.setSpacing(16)
        acoes.addWidget(self._botao_play("Tocar as populares", self._tocar_populares))
        acoes.addStretch()
        acoes.addWidget(tabela_mod.botao_colunas(self._tabela_populares), alignment=Qt.AlignVCenter)

        self._grade = _GradeCartoes()
        self._aviso_discografia = self._rotulo("", "subtituloSecao")
        self._botao_mostrar_tudo = self._botao_texto("Mostrar tudo", self._alternar_discografia)
        titulo_discografia = QHBoxLayout()
        titulo_discografia.addWidget(self._rotulo("Discografia", "tituloSecao"))
        titulo_discografia.addStretch()
        titulo_discografia.addWidget(self._botao_mostrar_tudo, alignment=Qt.AlignBottom)
        self._filtros = QButtonGroup(self)
        self._filtros.setExclusive(True)
        linha_filtros = QHBoxLayout()
        linha_filtros.setSpacing(8)
        for indice, (chave, rotulo, _tipos) in enumerate(FILTROS):
            botao = self._botao_texto(rotulo, lambda c=chave: self._mostrar_discografia(c))
            botao.setCheckable(True)
            botao.setChecked(indice == 0)
            self._filtros.addButton(botao, indice)
            linha_filtros.addWidget(botao)
        linha_filtros.addStretch()

        self._aviso_curtidas = self._rotulo("", "subtituloSecao")
        self._tabela_curtidas = self._nova_tabela("artista_colunas", COLUNAS_ARTISTA, PADRAO_ARTISTA,
                                                  self._tocar_curtida, ordenavel=True)

        corpo = QWidget()
        layout = QVBoxLayout(corpo)
        layout.setContentsMargins(32, 24, 32, 28)
        layout.setSpacing(10)
        layout.addLayout(cabecalho)
        layout.addSpacing(10)
        layout.addLayout(acoes)
        layout.addSpacing(6)
        layout.addWidget(self._rotulo("Populares", "tituloSecao"))
        layout.addWidget(self._aviso_populares)
        layout.addWidget(self._tabela_populares)
        layout.addWidget(self._botao_ver_mais, alignment=Qt.AlignLeft)
        layout.addSpacing(18)
        layout.addLayout(titulo_discografia)
        layout.addLayout(linha_filtros)
        layout.addWidget(self._aviso_discografia)
        layout.addWidget(self._grade)
        layout.addSpacing(18)
        layout.addWidget(self._rotulo("Suas curtidas", "tituloSecao"))
        layout.addWidget(self._aviso_curtidas)
        layout.addWidget(self._tabela_curtidas)
        layout.addStretch()
        return self._rolagem(corpo)

    def _montar_album(self):
        voltar = QPushButton()
        voltar.setObjectName("botaoIcone")
        voltar.setFixedSize(36, 36)
        voltar.setIcon(icones.icone("seta_esquerda", styles.COR_TEXTO, 18))
        voltar.setCursor(Qt.PointingHandCursor)
        voltar.setFocusPolicy(Qt.NoFocus)
        voltar.setToolTip("Voltar ao artista")
        voltar.clicked.connect(lambda _=False: self._pilha.setCurrentIndex(0))

        self._capa_album = QLabel()
        self._capa_album.setFixedSize(LADO_CAPA_ARTISTA, LADO_CAPA_ARTISTA)
        self._tipo_album = self._rotulo("", "rotuloSobrelinha")
        self._titulo_album = self._rotulo("", "tituloArtista")
        self._titulo_album.setWordWrap(True)
        self._info_album = self._rotulo("", "subtituloSecao")
        textos = QVBoxLayout()
        textos.setSpacing(4)
        textos.addStretch()
        textos.addWidget(self._tipo_album)
        textos.addWidget(self._titulo_album)
        textos.addWidget(self._info_album)
        textos.addStretch()
        cabecalho = QHBoxLayout()
        cabecalho.setSpacing(24)
        cabecalho.addWidget(self._capa_album)
        cabecalho.addLayout(textos, stretch=1)

        self._aviso_album = self._rotulo("", "subtituloSecao")
        self._tabela_album = self._nova_tabela("album_colunas", COLUNAS_ALBUM, PADRAO_ALBUM, self._tocar_do_album)
        acoes = QHBoxLayout()
        acoes.setSpacing(16)
        acoes.addWidget(self._botao_play("Tocar o álbum", lambda: self._tocar_do_album(None)))
        acoes.addStretch()
        acoes.addWidget(tabela_mod.botao_colunas(self._tabela_album), alignment=Qt.AlignVCenter)

        corpo = QWidget()
        layout = QVBoxLayout(corpo)
        layout.setContentsMargins(32, 16, 32, 28)
        layout.setSpacing(10)
        layout.addWidget(voltar, alignment=Qt.AlignLeft)
        layout.addLayout(cabecalho)
        layout.addSpacing(10)
        layout.addLayout(acoes)
        layout.addWidget(self._aviso_album)
        layout.addWidget(self._tabela_album)
        layout.addStretch()
        return self._rolagem(corpo)

    def _nova_tabela(self, chave, disponiveis, padrao, ao_tocar, ordenavel=False):
        # Populares e Suas curtidas usam a mesma chave: mudar as colunas de uma muda a outra.
        return tabela_mod.TabelaFaixas(
            chave, disponiveis, padrao, acoes=self._botoes_linha, largura_acoes=LARGURA_ACOES,
            ao_tocar=lambda _linha, faixa: ao_tocar(faixa), ordenavel=ordenavel, altura_pelo_conteudo=True,
            marcar_puladas=lambda faixa: self._votos.get(_id(faixa)) == "negativo",
        )

    def _botoes_linha(self, faixa, _linha):
        botoes = list(faixas_ui.botoes_voto(self._votos.get(_id(faixa)), lambda voto: self._votar(faixa, voto)))
        enfileirar = faixas_ui.botao_acao("mais", "Adicionar à fila")
        enfileirar.clicked.connect(lambda _=False: self._enfileirar(faixa))
        return botoes + [enfileirar]

    def _votar(self, faixa, voto):
        if self._votos.get(_id(faixa)) == voto:
            self._votos.pop(_id(faixa), None)  # reclicar no botão já marcado tira o voto (2026-10-12)
            self._ao_votar(faixa, None)
        else:
            self._votos[_id(faixa)] = voto
            self._ao_votar(faixa, voto == "positivo")
        for tabela in (self._tabela_populares, self._tabela_curtidas, self._tabela_album):
            tabela.recriar_widgets()

    def _rodar(self, funcao, ao_terminar):
        """Tarefa em segundo plano cujo resultado só vale para o artista que
        estava aberto quando ela começou."""
        nome = self._nome
        tarefa = _Tarefa(funcao, self)
        tarefa.pronto.connect(lambda resultado: ao_terminar(resultado) if nome == self._nome else None)
        tarefa.finished.connect(lambda: self._tarefas.discard(tarefa))
        tarefa.finished.connect(tarefa.deleteLater)
        self._tarefas.add(tarefa)
        tarefa.start()

    # ---------------- abrir ----------------

    def abrir(self, nome):
        self._nome = nome
        self._populares = []
        self._top_deezer = []
        self._echo_falhou = False
        self._populares_abertas = False
        self._discografia = []
        self._pilha.setCurrentIndex(0)
        self._capa.setPixmap(self._foto_artista(capas_mod.foto_em_cache(nome)))
        self._rotulo_nome.setText(nome)
        self._rotulo_nota.setText("Consultando o ECHO…")
        self._rotulo_estado.hide()
        self._aviso_populares.setText("Buscando as músicas mais ouvidas…")
        self._aviso_populares.show()
        self._botao_ver_mais.hide()
        self._votos = self._votos_locais()
        self._tabela_populares.mostrar([])
        self._tabela_populares.hide()
        self._aviso_discografia.setText("Buscando a discografia…")
        self._aviso_discografia.show()
        self._grade.definir([])
        self._botao_mostrar_tudo.hide()
        for botao in self._filtros.buttons():
            botao.hide()
        self._mostrar_curtidas()
        self._rodar(lambda: echo_client.obter_artista(nome), lambda dados: self._ao_carregar(nome, dados))
        self._rodar(lambda: self._carregar_deezer(nome), self._ao_carregar_deezer)

    @staticmethod
    def _carregar_deezer(nome):
        return {"foto": capas_mod.foto_artista(nome), "discografia": capas_mod.discografia(nome),
                "top": capas_mod.top_do_artista(nome, 10)}

    def _foto_artista(self, dados):
        foto = _pixmap(dados, LADO_CAPA_ARTISTA, LADO_CAPA_ARTISTA / 2)
        if foto is not None:
            return foto
        return arte.capa_arredondada("generico", LADO_CAPA_ARTISTA, LADO_CAPA_ARTISTA / 2,
                                     f"artista::{self._nome.lower()}")

    def atualizar(self):
        """Chamado ao voltar pra tela (`_mudar_view`) - só refaz o que é
        local, sem reconsultar o ECHO."""
        if self._nome:
            self._mostrar_curtidas()

    def _votos_locais(self):
        votos = {}
        for faixa in playlists_mod.obter_faixas(playlists_mod.NOME_PLAYLIST_CURTIDAS):
            votos[_id(faixa)] = "positivo"
        for faixa in playlists_mod.obter_faixas(playlists_mod.NOME_PLAYLIST_NAO_CURTIDAS):
            votos[_id(faixa)] = "negativo"
        return votos

    def _mostrar_curtidas(self):
        nome = self._nome.strip().lower()
        curtidas = [
            f for f in playlists_mod.obter_faixas(playlists_mod.NOME_PLAYLIST_CURTIDAS)
            if f["artista"].strip().lower() == nome
        ]
        self._votos = self._votos_locais()
        self._tabela_curtidas.mostrar(curtidas)
        self._tabela_curtidas.setVisible(bool(curtidas))
        self._aviso_curtidas.setText(
            f"{len(curtidas)} música{'s' if len(curtidas) != 1 else ''} dele em Músicas Curtidas." if curtidas
            else "Você ainda não curtiu nenhuma música deste artista."
        )

    # ---------------- populares ----------------

    def _ao_carregar(self, nome, dados):
        if not dados:
            self._rotulo_nota.setText("ECHO offline: sem nota agora.")
            self._echo_falhou = True
            self._usar_top_deezer()
            return
        self._rotulo_nome.setText(dados.get("nome") or nome)
        nota = dados.get("nota") or 0.0
        curtidas = dados.get("curtidas", 0)
        descurtidas = dados.get("descurtidas", 0)
        self._rotulo_nota.setText(
            f"Sua nota no ECHO: {nota:+.2f}".replace(".", ",")
            + f"  ·  {curtidas} curtida{'s' if curtidas != 1 else ''}"
            + f"  ·  {descurtidas} não curtida{'s' if descurtidas != 1 else ''}"
        )
        estado = DESCRICAO_ESTADO.get(dados.get("estado"))
        self._rotulo_estado.setText(estado or "")
        self._rotulo_estado.setVisible(bool(estado))
        populares = dados.get("populares") or []
        if not populares:
            self._echo_falhou = True
            self._usar_top_deezer()
            return
        self._mostrar_populares(populares)

    def _usar_top_deezer(self):
        """Sem as populares do ECHO, as mais tocadas no Deezer."""
        if self._top_deezer:
            self._mostrar_populares(self._top_deezer)
        elif self._echo_falhou:
            self._aviso_populares.setText("Sem músicas populares deste artista agora.")

    def _mostrar_populares(self, faixas):
        self._populares = faixas
        self._aviso_populares.hide()
        self._votos = self._votos_locais()
        self._exibir_populares()
        self._tabela_populares.show()

    def _exibir_populares(self):
        limite = None if self._populares_abertas else POPULARES_RECOLHIDAS
        self._tabela_populares.mostrar(self._populares[:limite])
        self._botao_ver_mais.setText("Ver menos" if self._populares_abertas else "Ver mais")
        self._botao_ver_mais.setVisible(len(self._populares) > POPULARES_RECOLHIDAS)

    def _alternar_populares(self):
        self._populares_abertas = not self._populares_abertas
        self._exibir_populares()

    # ---------------- discografia ----------------

    def _ao_carregar_deezer(self, dados):
        if dados["foto"]:
            self._capa.setPixmap(self._foto_artista(dados["foto"]))
        self._top_deezer = dados["top"] or []
        if self._echo_falhou and not self._populares:
            self._usar_top_deezer()
        if dados["discografia"] is None:
            self._aviso_discografia.setText("Sem conexão com o Deezer: discografia indisponível.")
            return
        self._discografia = dados["discografia"]
        if not self._discografia:
            self._aviso_discografia.setText("O Deezer não tem a discografia deste artista.")
            return
        self._aviso_discografia.hide()
        primeiro = None
        for indice, (_chave, _rotulo, tipos) in enumerate(FILTROS):
            tem = any(a["tipo"] in tipos for a in self._discografia)
            self._filtros.button(indice).setVisible(tem)
            if tem and primeiro is None:
                primeiro = indice
        if primeiro is None:  # só tipos desconhecidos: mostra tudo em Álbuns
            primeiro = 0
            self._filtros.button(0).show()
        self._filtros.button(primeiro).setChecked(True)
        self._mostrar_discografia(FILTROS[primeiro][0])

    def lancamentos_do_filtro(self, chave):
        tipos = next(t for c, _r, t in FILTROS if c == chave)
        conhecidos = {tipo for _c, _r, ts in FILTROS for tipo in ts}
        return [a for a in self._discografia
                if a["tipo"] in tipos or (chave == FILTROS[0][0] and a["tipo"] not in conhecidos)]

    def _mostrar_discografia(self, chave):
        lancamentos = self.lancamentos_do_filtro(chave)
        cartoes = {a["id"]: _CartaoLancamento(a, self._abrir_album) for a in lancamentos}
        self._grade.definir(list(cartoes.values()))
        self._botao_mostrar_tudo.setText("Mostrar tudo")
        self._botao_mostrar_tudo.setVisible(not self._grade.cabem_todos())
        if self._capas is not None:
            self._capas.requestInterruption()
        capas = _CarregarCapas(lancamentos, self)
        capas.capa.connect(lambda album_id, dados: cartoes[album_id].definir_capa(dados)
                           if capas is self._capas else None)
        capas.finished.connect(capas.deleteLater)
        self._capas = capas
        capas.start()

    def _alternar_discografia(self):
        self._grade.alternar()
        self._botao_mostrar_tudo.setText("Mostrar tudo" if self._grade.recolhida else "Mostrar menos")

    # ---------------- álbum ----------------

    def _abrir_album(self, lancamento):
        self._album = lancamento
        self._faixas_album = []
        self._pilha.setCurrentIndex(1)
        self._pilha.currentWidget().verticalScrollBar().setValue(0)
        self._capa_album.setPixmap(arte.capa_arredondada("generico", LADO_CAPA_ARTISTA, 12, f"album::{lancamento['id']}"))
        self._tipo_album.setText(capas_mod.TIPOS_LANCAMENTO.get(lancamento["tipo"], "Álbum").upper())
        self._titulo_album.setText(lancamento["titulo"])
        self._info_album.setText(self._nome + (f"  ·  {lancamento['ano']}" if lancamento.get("ano") else ""))
        self._aviso_album.setText("Buscando as faixas…")
        self._aviso_album.show()
        self._tabela_album.mostrar([])
        self._tabela_album.hide()
        album_id, nome = lancamento["id"], self._nome
        self._rodar(lambda: {"capa": capas_mod.capa_lancamento(album_id, lancamento["capa"]),
                             "faixas": capas_mod.faixas_do_album(album_id, nome, lancamento["titulo"])},
                    lambda dados: self._ao_carregar_album(album_id, dados))

    def _ao_carregar_album(self, album_id, dados):
        if self._album is None or self._album["id"] != album_id:
            return
        imagem = _pixmap(dados["capa"], LADO_CAPA_ARTISTA, 12)
        if imagem is not None:
            self._capa_album.setPixmap(imagem)
        faixas = dados["faixas"]
        if faixas is None:
            self._aviso_album.setText("Sem conexão com o Deezer: faixas indisponíveis.")
            return
        self._faixas_album = faixas
        quantidade = f"{len(faixas)} música{'s' if len(faixas) != 1 else ''}"
        ano = f"  ·  {self._album['ano']}" if self._album.get("ano") else ""
        self._info_album.setText(f"{self._nome}{ano}  ·  {quantidade}, {duracao_total(faixas)}")
        self._aviso_album.hide()
        self._votos = self._votos_locais()
        self._tabela_album.mostrar(faixas)
        self._tabela_album.show()

    # ---------------- ações ----------------

    def _origem(self):
        return f"artista:{self._nome}"

    def _tocar_popular(self, faixa):
        indice = self._populares.index(faixa) if faixa in self._populares else 0
        self._ao_tocar_lista(self._populares[indice:], self._origem())

    def _tocar_curtida(self, faixa):
        self._ao_tocar(faixa["titulo"], faixa["artista"], origem=self._origem())

    def _tocar_populares(self):
        if self._populares:
            self._ao_tocar_lista(self._populares, self._origem())

    def _tocar_do_album(self, faixa):
        """Toca o álbum na ordem do disco, a partir da faixa clicada."""
        if not self._faixas_album:
            return
        indice = self._faixas_album.index(faixa) if faixa in self._faixas_album else 0
        self._ao_tocar_lista(self._faixas_album[indice:], f"album:{self._album['titulo']}")

    def _enfileirar(self, faixa):
        self._ao_enfileirar(faixa, self._origem())
