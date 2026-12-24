# -*- coding: utf-8 -*-
import unicodedata
from collections import Counter

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QComboBox, QHBoxLayout, QInputDialog, QLabel, QLineEdit, QListWidget, QListWidgetItem,
    QPushButton, QStackedWidget, QVBoxLayout, QWidget,
)

from siren.core import importador_texto
from siren.core import mixes as mixes_mod
from siren.core import playlists as playlists_mod
from siren.integrations import capas as capas_mod
from siren.ui.full.import_worker import ImportYoutubeWorker
from siren.ui.full import faixas as faixas_ui
from siren.ui.full import icones, styles
from siren.ui.full import tabela_faixas as tabela_mod
from siren.ui.full.widgets import PainelAcoesFaixa


COLUNAS_PLAYLIST = ("album", "visualizacoes", "data", "curtidas", "duracao")
PADRAO_PLAYLIST = ("visualizacoes", "data", "curtidas", "duracao")
LARGURA_ACOES = 90
DICA_SEM_CURTIDAS = "# Sem curtidas\nToca só faixas em que você ainda não votou, no estilo deste mix. Quem sugere é o ECHO."
DICA_MAIS_VISTAS = "Mais vistas\nVolta à ordem padrão: mais visualizações no YouTube primeiro."
DICA_MIXES = "# Mixes\nMontados com as Músicas Curtidas, por gênero, década e artista. Mudam junto com elas."


def _normalizar(texto):
    """Sem acento e em minúsculas: "é" acha "e", "BEYONCÉ" acha "beyonce"."""
    sem_acento = unicodedata.normalize("NFKD", texto or "")
    return "".join(c for c in sem_acento if not unicodedata.combining(c)).lower()


def faixa_combina(faixa, busca):
    """Busca da tela de playlist (2026-09-26): todas as palavras digitadas
    precisam aparecer no título ou no artista, em qualquer ordem."""
    alvo = _normalizar(f"{faixa['titulo']} {faixa['artista']}")
    return all(palavra in alvo for palavra in _normalizar(busca).split())


class ViewPlaylists(QWidget):
    def __init__(self, ao_tocar, fila=None, ao_votar=None, ao_tocar_lista=None, ao_tocar_radio=None):
        """`ao_votar(faixa, positivo)`: mesmo caminho dos votos da Fila
        (ECHO + playlists locais); `positivo=None` tira o voto.
        `ao_tocar_lista(faixas, origem)`: toca a 1ª e põe o resto na fila.
        `ao_tocar_radio(nome)`: o mix só com faixas sem voto (rádio do ECHO)."""
        super().__init__()
        self._ao_tocar = ao_tocar
        self._ao_tocar_lista = ao_tocar_lista
        self._ao_votar = ao_votar
        self._ao_tocar_radio = ao_tocar_radio
        self._playlist_atual = None
        self._worker_importacao = None
        self._youtube = (0, 0)  # feitos, total
        self._filtro_visiveis = None
        self._reordenada = False

        layout = QVBoxLayout(self)
        layout.setContentsMargins(30, 30, 30, 30)
        layout.setSpacing(10)

        titulo = QLabel("Playlists")
        titulo.setObjectName("tituloView")
        legenda = QLabel("Criadas por você, ou pelo SIREN a partir do que você aprova. Salvas localmente.")
        legenda.setObjectName("legendaView")

        topo = QWidget()
        linha_topo = QHBoxLayout(topo)
        linha_topo.setContentsMargins(0, 0, 0, 0)
        botao_nova = QPushButton("+ Nova playlist")
        botao_nova.setObjectName("botaoSecundario")
        botao_nova.clicked.connect(self._criar_playlist)
        self._botao_importar_youtube = QPushButton("Importar do YouTube")
        self._botao_importar_youtube.setObjectName("botaoSecundario")
        self._botao_importar_youtube.clicked.connect(self._importar_do_youtube)
        botao_importar_texto = QPushButton("Colar playlist (texto)")
        botao_importar_texto.setObjectName("botaoSecundario")
        botao_importar_texto.clicked.connect(self._importar_de_texto)
        linha_topo.addWidget(botao_nova)
        linha_topo.addWidget(self._botao_importar_youtube)
        linha_topo.addWidget(botao_importar_texto)
        linha_topo.addStretch()
        self._label_status_importacao = QLabel("")
        self._label_status_importacao.setObjectName("legendaView")

        self._pilha = QStackedWidget()

        self._lista_playlists = QListWidget()
        self._lista_playlists.itemActivated.connect(self._abrir_playlist)

        painel_detalhe = QWidget()
        layout_detalhe = QVBoxLayout(painel_detalhe)
        layout_detalhe.setContentsMargins(0, 0, 0, 0)
        botao_voltar = QPushButton("← todas as playlists")
        botao_voltar.setObjectName("botaoSecundario")
        botao_voltar.clicked.connect(lambda: self._pilha.setCurrentIndex(0))
        self._rotulo_playlist_atual = QLabel("")
        self._rotulo_playlist_atual.setObjectName("tituloView")
        self._botao_sem_curtidas = QPushButton("Sem curtidas")
        self._botao_sem_curtidas.setObjectName("botaoSecundario")
        self._botao_sem_curtidas.setToolTip(DICA_SEM_CURTIDAS)
        self._botao_sem_curtidas.clicked.connect(self._tocar_sem_curtidas)
        self._botao_mais_vistas = QPushButton("Mais vistas")
        self._botao_mais_vistas.setObjectName("botaoSecundario")
        self._botao_mais_vistas.setToolTip(DICA_MAIS_VISTAS)
        self._botao_mais_vistas.clicked.connect(self._voltar_ordem_padrao)
        # Filtro das faixas (pedido do usuário, 2026-09-26) - vale pra
        # qualquer playlist, inclusive Músicas Curtidas e Não Curtidas.
        self._busca = QLineEdit()
        self._busca.setObjectName("buscaGlobal")
        self._busca.setPlaceholderText("Buscar nesta playlist (título ou artista)")
        self._busca.setClearButtonEnabled(True)
        self._busca.setFixedHeight(42)
        self._busca.setMaximumWidth(420)
        self._busca.addAction(icones.icone("busca", styles.COR_TEXTO, 16), QLineEdit.LeadingPosition)
        self._busca.textChanged.connect(self._filtrar_faixas)
        self._busca.setMinimumWidth(180)
        # Gênero e década, como as pílulas das Músicas Curtidas do Spotify.
        self._grupos = {}  # chave da faixa -> (família de gênero, década)
        self._genero, self._decada = QComboBox(), QComboBox()
        for filtro in (self._genero, self._decada):
            filtro.currentIndexChanged.connect(lambda _i: self._filtrar_faixas(self._busca.text()))
        self._rotulo_resultado = QLabel("")
        self._rotulo_resultado.setObjectName("legendaView")
        # Arrastar reordena e a ordem fica salva (desligado durante a busca,
        # que esconde faixas e deixaria a ordem ambígua).
        self._tabela = tabela_mod.TabelaFaixas(
            "playlists_colunas", COLUNAS_PLAYLIST, PADRAO_PLAYLIST,
            acoes=self._botoes_voto if ao_votar is not None else None, largura_acoes=LARGURA_ACOES,
            ao_tocar=self._tocar_da_linha, youtube="sempre", arrastavel=True,
        )
        self._tabela.linha_movida.connect(self._ao_reordenar)
        self._tabela.youtube_andamento.connect(self._ao_andar_youtube)
        self._tabela.youtube_pronto.connect(self._ao_terminar_youtube)
        layout_detalhe.addWidget(botao_voltar)
        linha_nome = QHBoxLayout()
        linha_nome.addWidget(self._rotulo_playlist_atual)
        linha_nome.addStretch()
        linha_nome.addWidget(self._botao_mais_vistas)
        linha_nome.addWidget(self._botao_sem_curtidas)
        layout_detalhe.addLayout(linha_nome)
        linha_busca = QHBoxLayout()
        linha_busca.addWidget(self._busca, stretch=1)
        linha_busca.addWidget(self._genero)
        linha_busca.addWidget(self._decada)
        linha_busca.addWidget(self._rotulo_resultado)
        linha_busca.addStretch()
        layout_detalhe.addLayout(linha_busca)
        layout_detalhe.addWidget(self._tabela, stretch=1)
        self._painel_acoes = PainelAcoesFaixa(self._tabela, fila=fila, origem_padrao="playlist")
        layout_detalhe.addWidget(self._painel_acoes)

        self._pilha.addWidget(self._lista_playlists)
        self._pilha.addWidget(painel_detalhe)

        layout.addWidget(titulo)
        layout.addWidget(legenda)
        layout.addWidget(topo)
        layout.addWidget(self._label_status_importacao)
        layout.addWidget(self._pilha, stretch=1)
        # Com uma playlist aberta, o espaço é das faixas dela.
        self._pilha.currentChanged.connect(
            lambda indice: [w.setVisible(indice == 0) for w in (titulo, legenda, topo)])

    def _criar_playlist(self):
        nome, ok = QInputDialog.getText(self, "Nova playlist", "Nome:")
        if ok and nome.strip():
            playlists_mod.criar(nome.strip())
            self.atualizar()

    def _importar_do_youtube(self):
        if self._worker_importacao is not None and self._worker_importacao.isRunning():
            self._label_status_importacao.setText("Uma playlist do YouTube já está sendo importada.")
            return
        nome, ok = QInputDialog.getText(self, "Importar do YouTube", "Nome da nova playlist:")
        if not (ok and nome.strip()):
            return
        url, ok = QInputDialog.getText(self, "Importar do YouTube", "URL da playlist do YouTube:")
        if not (ok and url.strip()):
            return

        nome = nome.strip()
        self._label_status_importacao.setText(f"Importando \"{url.strip()}\"...")
        self._botao_importar_youtube.setEnabled(False)
        self._worker_importacao = ImportYoutubeWorker(url.strip(), parent=self)
        self._worker_importacao.concluido.connect(lambda faixas: self._ao_concluir_importacao(nome, faixas))
        self._worker_importacao.finished.connect(self._finalizar_importacao_youtube)
        self._worker_importacao.start()

    def _finalizar_importacao_youtube(self):
        worker = self._worker_importacao
        self._worker_importacao = None
        self._botao_importar_youtube.setEnabled(True)
        if worker is not None:
            worker.deleteLater()

    def _importar_de_texto(self):
        nome, ok = QInputDialog.getText(self, "Colar playlist", "Nome da nova playlist:")
        if not (ok and nome.strip()):
            return
        texto, ok = QInputDialog.getMultiLineText(
            self, "Colar playlist",
            "Uma faixa por linha, no formato \"Artista - Título\" (ex.: copiado do Spotify):",
        )
        if not (ok and texto.strip()):
            return

        faixas = importador_texto.parsear_texto(texto)
        self._ao_concluir_importacao(nome.strip(), faixas)

    def _ao_concluir_importacao(self, nome, faixas):
        if not faixas:
            self._label_status_importacao.setText("Não consegui importar nenhuma faixa - confira a URL/o texto.")
            return
        playlists_mod.criar(nome)
        for faixa in faixas:
            playlists_mod.adicionar_faixa(nome, faixa["titulo"], faixa["artista"])
        self._label_status_importacao.setText(f"\"{nome}\" criada com {len(faixas)} faixa(s).")
        self.atualizar()

    def _abrir_playlist(self, item):
        self.abrir(item.data(Qt.UserRole))

    def abrir(self, nome):
        """Abre diretamente uma playlist escolhida na biblioteca lateral."""
        self._playlist_atual = nome
        self._painel_acoes.definir_origem_padrao(f"playlist:{nome}")
        self._rotulo_playlist_atual.setText(nome)
        eh_mix = nome not in playlists_mod.carregar() and mixes_mod.e_mix(nome)
        self._botao_sem_curtidas.setVisible(eh_mix and self._ao_tocar_radio is not None)
        self._reordenada = False
        self._pilha.setCurrentIndex(1)
        self._busca.blockSignals(True)
        self._busca.clear()
        self._busca.blockSignals(False)
        self._botao_mais_vistas.setVisible(playlists_mod.tem_ordem(nome))
        faixas = mixes_mod.faixas_de(nome)
        self._tabela.mostrar(faixas)
        self._montar_filtros(faixas)
        self._filtrar_faixas("")

    def _montar_filtros(self, faixas):
        """Só o que já está guardado dos mixes: gênero do artista e ano do
        Deezer. Filtro com uma opção só não aparece."""
        familias = mixes_mod.carregar()["familias"]
        anos = capas_mod.anos_conhecidos(faixas)[0]
        self._grupos = {}
        for faixa in faixas:
            ano = anos.get(tabela_mod.chave_faixa(faixa))
            self._grupos[tabela_mod.chave_faixa(faixa)] = (
                familias.get(faixa["artista"].strip().lower()) or None, ano // 10 * 10 if ano else None)
        contagem = Counter(genero for genero, _decada in self._grupos.values() if genero)
        generos = [(nome, nome) for nome, _total in contagem.most_common()]
        decadas = [(mixes_mod.nome_decada(d), d) for d in sorted({d for _g, d in self._grupos.values() if d})]
        for filtro, todos, opcoes in ((self._genero, "Gênero", generos), (self._decada, "Década", decadas)):
            filtro.blockSignals(True)
            filtro.clear()
            filtro.addItem(todos, None)
            for texto, valor in opcoes:
                filtro.addItem(texto, valor)
            filtro.blockSignals(False)
            filtro.setVisible(len(opcoes) > 1)

    def _no_grupo(self, faixa):
        genero, decada = self._grupos.get(tabela_mod.chave_faixa(faixa), (None, None))
        return (self._genero.currentData() in (None, genero)) and (self._decada.currentData() in (None, decada))

    def _agrupada(self):
        return self._genero.currentData() is not None or self._decada.currentData() is not None

    def _botoes_voto(self, faixa, _linha):
        voto = playlists_mod.voto_local(faixa["titulo"], faixa["artista"])
        curtir, nao_curtir = faixas_ui.botoes_voto(voto, lambda novo: None)
        for botao in (curtir, nao_curtir):
            botao.clicked.disconnect()

        def votar(clicado):
            atual = playlists_mod.voto_local(faixa["titulo"], faixa["artista"])
            novo = None if atual == clicado else clicado  # reclicar no marcado tira o voto (mesma regra da Fila)
            curtir.setChecked(novo == "positivo")
            nao_curtir.setChecked(novo == "negativo")
            self._ao_votar(faixa, None if novo is None else novo == "positivo")

        curtir.clicked.connect(lambda _=False: votar("positivo"))
        nao_curtir.clicked.connect(lambda _=False: votar("negativo"))
        return [curtir, nao_curtir]

    def atualizar_votos(self):
        """Voto dado em outro lugar (player, Fila, miniplayer) aparece na
        lista aberta sem recarregá-la."""
        if self._pilha.currentIndex() == 1 and self._ao_votar is not None:
            self._tabela.recriar_widgets()

    def _filtrar_faixas(self, texto):
        filtrando = bool(texto.strip()) or self._agrupada()
        visiveis = self._tabela.filtrar(lambda faixa: self._no_grupo(faixa) and faixa_combina(faixa, texto))
        self._filtro_visiveis = visiveis if filtrando else None
        self._tabela.definir_arraste(not filtrando)
        self._mostrar_contagem()

    def _mostrar_contagem(self):
        total = self._tabela.rowCount()
        visiveis = self._filtro_visiveis
        texto = f"{visiveis} de {total}" if visiveis is not None else f"{total} faixas"
        feitos, pendentes = self._youtube
        if feitos < pendentes:
            texto += f" · YouTube {feitos}/{pendentes}"
        self._rotulo_resultado.setText(texto)

    def _ao_andar_youtube(self, feitos, total):
        self._youtube = (feitos, total)
        self._mostrar_contagem()

    def _ao_terminar_youtube(self):
        """Com os dados todos, reordena por visualizações, se você ainda não
        arrumou a ordem à mão nem está buscando dentro da playlist."""
        reordenar = (self._pilha.currentIndex() == 1 and not self._reordenada and self._filtro_visiveis is None
                     and not playlists_mod.tem_ordem(self._playlist_atual))
        if reordenar:
            self._tabela.reordenar(mixes_mod.faixas_de(self._playlist_atual))

    def _ao_reordenar(self, origem, destino):
        """Arrastou uma faixa: grava a ordem da lista inteira."""
        if self._playlist_atual is None:
            return
        faixas = self._tabela.faixas()
        faixa = faixas.pop(origem)
        faixas.insert(destino - 1 if destino > origem else destino, faixa)
        playlists_mod.salvar_ordem(self._playlist_atual, faixas)
        self._reordenada = True
        self._botao_mais_vistas.setVisible(True)
        self._tabela.reordenar(faixas)

    def _voltar_ordem_padrao(self):
        playlists_mod.limpar_ordem(self._playlist_atual)
        self._botao_mais_vistas.setVisible(False)
        self._reordenada = False
        self._tabela.reordenar(mixes_mod.faixas_de(self._playlist_atual))
        self._filtrar_faixas(self._busca.text())

    def _tocar_sem_curtidas(self):
        if self._ao_tocar_radio is not None and self._playlist_atual:
            self._ao_tocar_radio(self._playlist_atual)

    def parar_buscas(self):
        self._tabela.parar()

    def _tocar_da_linha(self, linha, faixa):
        """Duplo clique toca a playlist a partir daquela faixa, com o resto
        dela na fila (2026-10-14: tocava só a faixa e o Caos assumia em
        seguida - "n ta seguindo a playlist")."""
        origem = f"playlist:{self._playlist_atual}"
        if self._ao_tocar_lista is not None:
            # Com gênero ou década escolhidos, a fila leva só eles.
            self._ao_tocar_lista([f for f in self._tabela.faixas()[linha:] if self._no_grupo(f)], origem)
            return
        self._ao_tocar(faixa["titulo"], faixa["artista"], origem=origem)

    def atualizar(self):
        self._pilha.setCurrentIndex(0)
        self._lista_playlists.clear()
        playlists = playlists_mod.listar()
        if not playlists:
            item = QListWidgetItem("Nenhuma playlist ainda - crie uma acima.")
            item.setFlags(Qt.NoItemFlags)
            self._lista_playlists.addItem(item)
            return
        for pl in playlists:
            item = QListWidgetItem(f"{pl['nome']} ({pl['quantidade']} faixas)")
            item.setData(Qt.UserRole, pl["nome"])
            self._lista_playlists.addItem(item)
        mixes = mixes_mod.listar()
        if mixes:
            cabecalho = QListWidgetItem("SEUS MIXES")
            cabecalho.setFlags(Qt.NoItemFlags)
            cabecalho.setForeground(QColor(styles.COR_TEXTO_FRACO))
            fonte = cabecalho.font()
            fonte.setBold(True)
            fonte.setPointSizeF(fonte.pointSizeF() * 0.85)
            cabecalho.setFont(fonte)
            cabecalho.setToolTip(DICA_MIXES)
            self._lista_playlists.addItem(cabecalho)
        for mix in mixes:
            item = QListWidgetItem(f"{mix['nome']} ({mix['quantidade']} faixas)")
            item.setData(Qt.UserRole, mix["nome"])
            self._lista_playlists.addItem(item)

    def atualizar_mixes(self):
        """Mixes refeitos: só a lista geral muda; a playlist aberta fica."""
        if self._pilha.currentIndex() == 0:
            self.atualizar()
