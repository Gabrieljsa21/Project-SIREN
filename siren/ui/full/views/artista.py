# -*- coding: utf-8 -*-
"""Tela do artista (2026-09-26, pedido do usuário: "o nome do artista tem
que ser clicável, pra ir pra tela dele, igual no Spotify").

- Cabeçalho: nome, nota do artista no ECHO (regra das 5 chances, ver
  `Project-ECHO/echo/core/artistas.py`) e o estado dele (normal, em prova,
  rejeitado).
- "Populares": as faixas mais ouvidas do artista no Last.fm, via ECHO
  (`/artista`). Sem ECHO, a seção avisa e o resto da tela continua.
- "Suas curtidas": faixas desse artista na playlist Músicas Curtidas (local,
  funciona sem ECHO).

Cada linha tem curtir, não curtir e adicionar à fila; duplo clique toca."""
from PySide6.QtCore import QSize, Qt, QThread, Signal
from PySide6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QScrollArea, QVBoxLayout, QWidget

from siren.core import playlists as playlists_mod
from siren.integrations import echo_client
from siren.ui.full import arte, icones
from siren.ui.full import faixas as faixas_ui
from siren.ui.full import tabela_faixas as tabela_mod

LADO_CAPA_ARTISTA = 168
LARGURA_ACOES = 110
COLUNAS_ARTISTA = ("album", "visualizacoes", "data", "curtidas", "duracao")
PADRAO_ARTISTA = ("album", "duracao")
DESCRICAO_ESTADO = {
    "em_prova": "Em prova: o ECHO está testando as músicas mais populares dele antes de decidir se continua recomendando.",
    "rejeitado": "Rejeitado: o ECHO não recomenda mais este artista. Curtir uma música dele o traz de volta.",
}


class _CarregarArtistaWorker(QThread):
    concluido = Signal(str, object)

    def __init__(self, nome, parent=None):
        super().__init__(parent)
        self._nome = nome

    def run(self):
        self.concluido.emit(self._nome, echo_client.obter_artista(self._nome))


def _id(faixa):
    return f"{faixa['artista'].strip().lower()}::{faixa['titulo'].strip().lower()}"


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
        self._worker = None
        self._votos = {}

        self._capa = QLabel()
        self._capa.setFixedSize(LADO_CAPA_ARTISTA, LADO_CAPA_ARTISTA)
        sobrelinha = QLabel("ARTISTA")
        sobrelinha.setObjectName("rotuloSobrelinha")
        self._rotulo_nome = QLabel("")
        self._rotulo_nome.setObjectName("tituloArtista")
        self._rotulo_nota = QLabel("")
        self._rotulo_nota.setObjectName("subtituloSecao")
        self._rotulo_estado = QLabel("")
        self._rotulo_estado.setObjectName("avisoEstadoArtista")
        self._rotulo_estado.setWordWrap(True)

        self._botao_tocar = QPushButton()
        self._botao_tocar.setObjectName("botaoPlay")
        self._botao_tocar.setFixedSize(52, 52)
        self._botao_tocar.setIcon(icones.icone("play", "#ffffff", 20))
        self._botao_tocar.setIconSize(QSize(20, 20))
        self._botao_tocar.setCursor(Qt.PointingHandCursor)
        self._botao_tocar.setToolTip("Tocar as populares")
        self._botao_tocar.clicked.connect(self._tocar_populares)

        titulo_populares = QLabel("Populares")
        titulo_populares.setObjectName("tituloSecao")
        self._aviso_populares = QLabel("")
        self._aviso_populares.setObjectName("subtituloSecao")
        self._tabela_populares = self._nova_tabela(self._tocar_popular)

        titulo_curtidas = QLabel("Suas curtidas")
        titulo_curtidas.setObjectName("tituloSecao")
        self._aviso_curtidas = QLabel("")
        self._aviso_curtidas.setObjectName("subtituloSecao")
        self._tabela_curtidas = self._nova_tabela(self._tocar_curtida)

        textos = QVBoxLayout()
        textos.setSpacing(4)
        textos.addStretch()
        textos.addWidget(sobrelinha)
        textos.addWidget(self._rotulo_nome)
        textos.addWidget(self._rotulo_nota)
        textos.addWidget(self._rotulo_estado)
        textos.addStretch()

        cabecalho = QHBoxLayout()
        cabecalho.setSpacing(24)
        cabecalho.addWidget(self._capa)
        cabecalho.addLayout(textos, stretch=1)
        cabecalho.addWidget(self._botao_tocar, alignment=Qt.AlignBottom)
        cabecalho.addWidget(tabela_mod.botao_colunas(self._tabela_populares), alignment=Qt.AlignBottom)

        corpo = QWidget()
        layout = QVBoxLayout(corpo)
        layout.setContentsMargins(32, 24, 32, 28)
        layout.setSpacing(10)
        layout.addLayout(cabecalho)
        layout.addSpacing(14)
        for widget in (titulo_populares, self._aviso_populares, self._tabela_populares,
                       titulo_curtidas, self._aviso_curtidas, self._tabela_curtidas):
            layout.addWidget(widget)
        layout.addStretch()

        rolagem = QScrollArea()
        rolagem.setWidgetResizable(True)
        rolagem.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        rolagem.setWidget(corpo)
        raiz = QVBoxLayout(self)
        raiz.setContentsMargins(0, 0, 0, 0)
        raiz.addWidget(rolagem)

    def _nova_tabela(self, ao_tocar):
        # As duas seções usam a mesma chave: mudar as colunas de uma muda a outra.
        return tabela_mod.TabelaFaixas(
            "artista_colunas", COLUNAS_ARTISTA, PADRAO_ARTISTA, acoes=self._botoes_linha, largura_acoes=LARGURA_ACOES,
            ao_tocar=lambda _linha, faixa: ao_tocar(faixa), ordenavel=True, altura_pelo_conteudo=True,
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
        self._tabela_populares.recriar_widgets()
        self._tabela_curtidas.recriar_widgets()

    # ---------------- abrir ----------------

    def abrir(self, nome):
        self._nome = nome
        self._populares = []
        self._capa.setPixmap(arte.capa_arredondada("generico", LADO_CAPA_ARTISTA, 16, f"artista::{nome.lower()}"))
        self._rotulo_nome.setText(nome)
        self._rotulo_nota.setText("Consultando o ECHO…")
        self._rotulo_estado.hide()
        self._aviso_populares.setText("Buscando as músicas mais ouvidas…")
        self._aviso_populares.show()
        self._votos = self._votos_locais()
        self._tabela_populares.mostrar([])
        self._tabela_populares.hide()
        self._mostrar_curtidas()
        worker = _CarregarArtistaWorker(nome, self)
        worker.concluido.connect(self._ao_carregar)
        worker.finished.connect(worker.deleteLater)
        self._worker = worker
        worker.start()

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

    def _ao_carregar(self, nome, dados):
        if nome != self._nome:
            return  # abriu outro artista enquanto este carregava
        if not dados:
            self._rotulo_nota.setText("ECHO offline: sem nota nem populares agora.")
            self._aviso_populares.setText("As populares vêm do ECHO, que não respondeu.")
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
        self._populares = dados.get("populares") or []
        if not self._populares:
            self._aviso_populares.setText("O Last.fm não trouxe músicas populares deste artista.")
            return
        self._aviso_populares.hide()
        self._votos = self._votos_locais()
        self._tabela_populares.mostrar(self._populares)
        self._tabela_populares.show()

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

    def _enfileirar(self, faixa):
        self._ao_enfileirar(faixa, self._origem())
