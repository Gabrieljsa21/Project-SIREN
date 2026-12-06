# -*- coding: utf-8 -*-
import unicodedata

from PySide6.QtCore import QEvent, QSize, Qt, QTimer
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QAbstractItemView, QHBoxLayout, QInputDialog, QLabel, QLineEdit, QListWidget, QListWidgetItem,
    QPushButton, QStackedWidget, QVBoxLayout, QWidget,
)

from siren.core import cache_faixas as cache_mod
from siren.core import importador_texto
from siren.core import mixes as mixes_mod
from siren.core import playlists as playlists_mod
from siren.ui.full.import_worker import ImportYoutubeWorker
from siren.ui.full import faixas as faixas_ui
from siren.ui.full import icones, styles
from siren.ui.full.widgets import PainelAcoesFaixa


ALTURA_LINHA = 74  # a mesma da Busca: título, visualizações e artista
DICA_SEM_CURTIDAS = "Toca só faixas que você ainda não votou, no estilo deste mix. Quem sugere é o ECHO."
DICA_MAIS_VISTAS = "Volta à ordem padrão: mais visualizações no YouTube primeiro."
DICA_MIXES = "Montados sozinhos com Músicas Curtidas, por gênero, década e artista. Mudam quando as curtidas mudam."
LADO_BOTAO_VOTO = 28


def _normalizar(texto):
    """Sem acento e em minúsculas: "é" acha "e", "BEYONCÉ" acha "beyonce"."""
    sem_acento = unicodedata.normalize("NFKD", texto or "")
    return "".join(c for c in sem_acento if not unicodedata.combining(c)).lower()


def faixa_combina(faixa, busca):
    """Busca da tela de playlist (2026-09-26): todas as palavras digitadas
    precisam aparecer no título ou no artista, em qualquer ordem."""
    alvo = _normalizar(f"{faixa['titulo']} {faixa['artista']}")
    return all(palavra in alvo for palavra in _normalizar(busca).split())


class LinhaFaixa(QWidget):
    """Linha da lista de uma playlist (2026-10-14, pedido do usuário: "podia
    mostrar quais estao curtidas, e permitir trocar entre os 3 status"):
    título, "visualizações · data · curtidas" e artista, como na Busca
    (2026-12-06), duração e o mesmo par curtir/não curtir da Fila. O texto
    deixa o mouse passar pra lista (selecionar, arrastar, duplo clique)."""

    def __init__(self, faixa, voto, ao_votar, dados=None):
        super().__init__()
        self._faixa = faixa
        self._ao_votar = ao_votar
        fraco = f"font-size: 12px; color: {styles.COR_TEXTO_FRACO};"
        titulo = faixas_ui.RotuloElidido(faixa["titulo"], f"font-size: 14px; color: {styles.COR_TEXTO};")
        self._info = QLabel()
        self._info.setStyleSheet(fraco)
        artista = faixas_ui.RotuloElidido(faixa["artista"], fraco)
        self._duracao = QLabel()
        self._duracao.setStyleSheet(fraco)
        textos = QVBoxLayout()
        textos.setContentsMargins(0, 0, 0, 0)
        textos.setSpacing(2)
        for rotulo in (titulo, self._info, artista):
            rotulo.setAttribute(Qt.WA_TransparentForMouseEvents, True)
            textos.addWidget(rotulo)
        self._duracao.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(4, 0, 8, 0)
        layout.setSpacing(6)
        layout.addLayout(textos, stretch=1)
        layout.addWidget(self._duracao)
        layout.addSpacing(10)
        self._curtir, self._nao_curtir = faixas_ui.botoes_voto(voto, self._votar)
        # A linha só tem ALTURA_LINHA menos o padding do item da lista (8 px
        # em cima e embaixo): o botão de 30 px da Fila ficava cortado.
        for botao in (self._curtir, self._nao_curtir):
            botao.setFixedSize(LADO_BOTAO_VOTO, LADO_BOTAO_VOTO)
            botao.setIconSize(QSize(14, 14))
            botao.setStyleSheet(f"border-radius: {LADO_BOTAO_VOTO // 2}px;")
            layout.addWidget(botao)
        self.definir_voto(voto)
        self.aplicar_youtube(dados or {})

    def aplicar_youtube(self, dados):
        self._info.setText(faixas_ui.texto_info_youtube(dados))
        segundos = dados.get("duracao") or (cache_mod.obter(self._faixa["titulo"], self._faixa["artista"]) or {}).get("duracao")
        self._duracao.setText(cache_mod.formatar_duracao(segundos) if segundos else "")

    def definir_voto(self, voto):
        self._voto = voto
        self._curtir.setChecked(voto == "positivo")
        self._nao_curtir.setChecked(voto == "negativo")

    def _votar(self, voto):
        # Reclicar no botão já marcado tira o voto (mesma regra da Fila).
        novo = None if self._voto == voto else voto
        self.definir_voto(novo)
        self._ao_votar(self._faixa, None if novo is None else novo == "positivo")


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
        self._buscador = faixas_ui.BuscadorYoutube(self)
        self._buscador.dado.connect(self._ao_chegar_dado_youtube)
        self._buscador.fim.connect(self._ao_terminar_youtube)
        self._geracao_youtube = 0
        self._youtube_total = 0
        self._youtube_feitos = 0
        self._reordenada = False

        layout = QVBoxLayout(self)
        layout.setContentsMargins(30, 30, 30, 30)
        layout.setSpacing(10)

        titulo = QLabel("Playlists")
        titulo.setObjectName("tituloView")
        legenda = QLabel("Criadas por você, ou pelo SIREN a partir do que você aprova. Salvas localmente.")
        legenda.setObjectName("legendaView")

        linha_topo = QHBoxLayout()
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
        self._rotulo_playlist_atual.setStyleSheet("font-weight: 700; font-size: 16px; margin-top: 8px;")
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
        self._busca.setFixedHeight(38)
        self._busca.setMaximumWidth(420)
        self._busca.addAction(icones.icone("busca", styles.COR_TEXTO, 16), QLineEdit.LeadingPosition)
        self._busca.textChanged.connect(self._filtrar_faixas)
        self._rotulo_resultado = QLabel("")
        self._rotulo_resultado.setObjectName("legendaView")
        self._lista_faixas = QListWidget()
        self._lista_faixas.itemActivated.connect(self._tocar_faixa_selecionada)
        # Arrastar reordena e a ordem fica salva (desligado durante a busca,
        # que esconde faixas e deixaria a ordem ambígua).
        self._lista_faixas.setDefaultDropAction(Qt.MoveAction)
        self._lista_faixas.model().rowsMoved.connect(self._ao_reordenar)
        self._lista_faixas.verticalScrollBar().valueChanged.connect(self._criar_linhas_visiveis)
        self._lista_faixas.installEventFilter(self)
        layout_detalhe.addWidget(botao_voltar)
        linha_nome = QHBoxLayout()
        linha_nome.addWidget(self._rotulo_playlist_atual)
        linha_nome.addStretch()
        linha_nome.addWidget(self._botao_mais_vistas)
        linha_nome.addWidget(self._botao_sem_curtidas)
        layout_detalhe.addLayout(linha_nome)
        linha_busca = QHBoxLayout()
        linha_busca.addWidget(self._busca)
        linha_busca.addWidget(self._rotulo_resultado)
        linha_busca.addStretch()
        layout_detalhe.addLayout(linha_busca)
        layout_detalhe.addWidget(self._lista_faixas, stretch=1)
        self._painel_acoes = PainelAcoesFaixa(self._lista_faixas, fila=fila, origem_padrao="playlist")
        layout_detalhe.addWidget(self._painel_acoes)

        self._pilha.addWidget(self._lista_playlists)
        self._pilha.addWidget(painel_detalhe)

        layout.addWidget(titulo)
        layout.addWidget(legenda)
        layout.addLayout(linha_topo)
        layout.addWidget(self._label_status_importacao)
        layout.addWidget(self._pilha, stretch=1)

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
        self._preencher_faixas(nome)
        self._busca.clear()
        self._filtrar_faixas("")
        self._pilha.setCurrentIndex(1)
        faixas = [self._lista_faixas.item(i).data(Qt.UserRole) for i in range(self._lista_faixas.count())]
        self._reordenada = False
        self._youtube_feitos = 0
        self._youtube_total = sum(cache_mod.precisa_youtube(f["titulo"], f["artista"]) for f in faixas)
        self._geracao_youtube = self._buscador.buscar(faixas)
        self._mostrar_contagem()
        QTimer.singleShot(0, self._criar_linhas_visiveis)

    def _preencher_faixas(self, nome):
        self._lista_faixas.clear()
        self._botao_mais_vistas.setVisible(playlists_mod.tem_ordem(nome))
        for faixa in mixes_mod.faixas_de(nome):
            if self._ao_votar is None:
                entrada = QListWidgetItem(f"{faixa['titulo']} - {faixa['artista']}")
            else:
                entrada = QListWidgetItem()  # o texto fica na LinhaFaixa
                entrada.setSizeHint(QSize(0, ALTURA_LINHA))
            entrada.setData(Qt.UserRole, faixa)
            self._lista_faixas.addItem(entrada)

    def _criar_linhas_visiveis(self):
        """Cria a `LinhaFaixa` só das linhas que aparecem na tela: montar as
        998 de Não Curtidas de uma vez travava a janela por ~1,3 s. As já
        criadas ficam (rolar de volta não recria nada)."""
        if self._ao_votar is None or self._pilha.currentIndex() != 1:
            return
        lista = self._lista_faixas
        area = lista.viewport().rect()
        primeira = lista.indexAt(area.topLeft())
        if not primeira.isValid():
            return
        votos = None
        for indice in range(primeira.row(), lista.count()):
            item = lista.item(indice)
            if item.isHidden():
                continue
            if lista.visualItemRect(item).top() > area.bottom():
                break
            if lista.itemWidget(item) is None:
                if votos is None:
                    votos = playlists_mod.votos_locais()
                faixa = item.data(Qt.UserRole)
                voto = playlists_mod.voto_local(faixa["titulo"], faixa["artista"], votos)
                dados = cache_mod.dados_youtube(faixa["titulo"], faixa["artista"])
                lista.setItemWidget(item, LinhaFaixa(faixa, voto, self._ao_votar, dados))

    def eventFilter(self, objeto, evento):
        if objeto is self._lista_faixas and evento.type() in (QEvent.Resize, QEvent.Show):
            QTimer.singleShot(0, self._criar_linhas_visiveis)
        return super().eventFilter(objeto, evento)

    def atualizar_votos(self):
        """Voto dado em outro lugar (player, Fila, miniplayer) aparece na
        lista aberta sem recarregá-la."""
        if self._pilha.currentIndex() != 1 or self._ao_votar is None:
            return
        votos = playlists_mod.votos_locais()
        for indice in range(self._lista_faixas.count()):
            item = self._lista_faixas.item(indice)
            linha = self._lista_faixas.itemWidget(item)
            if linha is not None:
                faixa = item.data(Qt.UserRole)
                linha.definir_voto(playlists_mod.voto_local(faixa["titulo"], faixa["artista"], votos))

    def _filtrar_faixas(self, texto):
        total = self._lista_faixas.count()
        visiveis = 0
        for indice in range(total):
            item = self._lista_faixas.item(indice)
            mostrar = faixa_combina(item.data(Qt.UserRole), texto)
            item.setHidden(not mostrar)
            visiveis += mostrar
        self._filtro_visiveis = visiveis if texto.strip() else None
        self._lista_faixas.setDragDropMode(
            QAbstractItemView.NoDragDrop if texto.strip() else QAbstractItemView.InternalMove)
        self._mostrar_contagem()
        QTimer.singleShot(0, self._criar_linhas_visiveis)

    def _mostrar_contagem(self):
        total = self._lista_faixas.count()
        visiveis = getattr(self, "_filtro_visiveis", None)
        texto = f"{visiveis} de {total}" if visiveis is not None else f"{total} faixas"
        if self._youtube_feitos < self._youtube_total:
            texto += f" · YouTube {self._youtube_feitos}/{self._youtube_total}"
        self._rotulo_resultado.setText(texto)

    def _item_da_chave(self, chave):
        for indice in range(self._lista_faixas.count()):
            item = self._lista_faixas.item(indice)
            faixa = item.data(Qt.UserRole)
            if f"{faixa['artista'].strip().lower()}::{faixa['titulo'].strip().lower()}" == chave:
                return item
        return None

    def _ao_chegar_dado_youtube(self, geracao, chave, dados):
        if geracao != self._geracao_youtube:
            return
        self._youtube_feitos += 1
        item = self._item_da_chave(chave)
        linha = item and self._lista_faixas.itemWidget(item)
        if linha is not None:
            linha.aplicar_youtube(dados)
        self._mostrar_contagem()

    def _ao_terminar_youtube(self, geracao):
        """Com os dados todos, reordena por visualizações, se você ainda não
        arrumou a ordem à mão nem está buscando dentro da playlist."""
        if geracao != self._geracao_youtube:
            return
        self._youtube_feitos = self._youtube_total
        reordenar = (self._youtube_total and self._pilha.currentIndex() == 1 and not self._reordenada
                     and not self._busca.text().strip() and not playlists_mod.tem_ordem(self._playlist_atual))
        if reordenar:
            rolagem = self._lista_faixas.verticalScrollBar().value()
            self._preencher_faixas(self._playlist_atual)
            self._filtrar_faixas("")
            self._lista_faixas.verticalScrollBar().setValue(rolagem)
        self._mostrar_contagem()

    def _ao_reordenar(self, *_):
        """Arrastou uma faixa: grava a ordem da lista inteira."""
        if self._playlist_atual is None:
            return
        faixas = [self._lista_faixas.item(i).data(Qt.UserRole) for i in range(self._lista_faixas.count())]
        playlists_mod.salvar_ordem(self._playlist_atual, faixas)
        self._reordenada = True
        self._botao_mais_vistas.setVisible(True)
        QTimer.singleShot(0, self._criar_linhas_visiveis)

    def _voltar_ordem_padrao(self):
        playlists_mod.limpar_ordem(self._playlist_atual)
        self._preencher_faixas(self._playlist_atual)
        self._filtrar_faixas(self._busca.text())

    def _tocar_sem_curtidas(self):
        if self._ao_tocar_radio is not None and self._playlist_atual:
            self._ao_tocar_radio(self._playlist_atual)

    def parar_buscas(self):
        self._buscador.parar()

    def _tocar_faixa_selecionada(self, item):
        """Duplo clique toca a playlist a partir daquela faixa, com o resto
        dela na fila (2026-10-14: tocava só a faixa e o Caos assumia em
        seguida - "n ta seguindo a playlist")."""
        origem = f"playlist:{self._playlist_atual}"
        if self._ao_tocar_lista is not None:
            faixas = [self._lista_faixas.item(i).data(Qt.UserRole) for i in range(self._lista_faixas.count())]
            self._ao_tocar_lista(faixas[self._lista_faixas.row(item):], origem)
            return
        faixa = item.data(Qt.UserRole)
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
