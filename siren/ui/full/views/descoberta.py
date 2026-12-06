# -*- coding: utf-8 -*-
from PySide6.QtCore import QThread, Signal
from PySide6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from siren.integrations import echo_client
from siren.ui.full import tabela_faixas as tabela_mod

COLUNAS_DESCOBERTA = ("album", "visualizacoes", "data", "curtidas", "duracao")
PADRAO_DESCOBERTA = ("album", "duracao")


class _CarregarDescobertaWorker(QThread):
    """`echo_client.obter_em_alta`/`obter_redescobertas` são chamadas de rede
    de verdade (até 15s de timeout cada) - achado do usuário (2026-09-06):
    "porque está demorando pra entrar na página Descoberta... entrando,
    saindo e entrando de novo também demora". Rodar na GUI thread (como era
    antes) travava a janela inteira TODA VEZ que a view era mostrada, não só
    na 1ª. Ver também o cache adicionado no Project-ECHO
    (`echo/providers/lastfm.py`) pro outro lado real do problema: sem
    cache, `/em_alta` resolvia o gênero de até 50 artistas com 1 chamada
    HTTP CADA, sempre do zero."""
    concluido = Signal(list, list)  # em_alta, redescobertas

    def run(self):
        self.concluido.emit(echo_client.obter_em_alta(), echo_client.obter_redescobertas())


class ViewDescoberta(QWidget):
    """Camada de inteligência do ECHO - some sozinha (sem travar o resto do
    SIREN) quando ele está fora do ar, cada lista só fica vazia com um
    aviso (docs/ARQUITETURA.md)."""

    def __init__(self, ao_tocar, ao_abrir_artista=None):
        super().__init__()
        self._ao_tocar = ao_tocar
        self._ao_abrir_artista = ao_abrir_artista
        self._worker = None
        self._tem_dados = False  # 1ª carga mostra "Carregando...", as próximas atualizam em silêncio (ver atualizar())

        layout = QVBoxLayout(self)
        layout.setContentsMargins(30, 30, 30, 30)
        layout.setSpacing(10)

        titulo = QLabel("Descoberta")
        titulo.setObjectName("tituloView")
        legenda = QLabel("Caos, Em Alta e Redescobertas do ECHO - sem ele no ar, fica vazio, sem travar o resto do SIREN.")
        legenda.setObjectName("legendaView")
        legenda.setWordWrap(True)

        botao_caos = QPushButton("🎲 Caos")
        botao_caos.setObjectName("botaoAccent")
        botao_caos.setFixedWidth(140)
        botao_caos.clicked.connect(self._pedir_caos)

        rotulo_em_alta = QLabel("Em Alta")
        rotulo_em_alta.setStyleSheet("font-weight: 700; margin-top: 8px;")
        self._lista_em_alta = self._nova_tabela()
        self._aviso_em_alta = self._novo_aviso()

        rotulo_redescobertas = QLabel("Redescobertas")
        rotulo_redescobertas.setStyleSheet("font-weight: 700; margin-top: 8px;")
        self._lista_redescobertas = self._nova_tabela()
        self._aviso_redescobertas = self._novo_aviso()

        layout.addWidget(titulo)
        layout.addWidget(legenda)
        linha_botoes = QHBoxLayout()
        linha_botoes.addWidget(botao_caos)
        linha_botoes.addStretch()
        linha_botoes.addWidget(tabela_mod.botao_colunas(self._lista_em_alta))
        layout.addLayout(linha_botoes)
        layout.addWidget(rotulo_em_alta)
        layout.addWidget(self._aviso_em_alta)
        layout.addWidget(self._lista_em_alta, stretch=1)
        layout.addWidget(rotulo_redescobertas)
        layout.addWidget(self._aviso_redescobertas)
        layout.addWidget(self._lista_redescobertas, stretch=1)

    def _nova_tabela(self):
        # As duas tabelas usam a mesma chave: mudar as colunas de uma muda a outra.
        return tabela_mod.TabelaFaixas(
            "descoberta_colunas", COLUNAS_DESCOBERTA, PADRAO_DESCOBERTA, ao_tocar=self._tocar_linha,
            ao_abrir_artista=self._ao_abrir_artista, ordenavel=True,
        )

    @staticmethod
    def _novo_aviso():
        aviso = QLabel("")
        aviso.setObjectName("legendaView")
        aviso.hide()
        return aviso

    def _pedir_caos(self):
        faixa = echo_client.sugerir_semente()
        if faixa:
            self._ao_tocar(faixa["titulo"], faixa["artista"], origem="caos")

    def _tocar_linha(self, _linha, faixa):
        self._ao_tocar(faixa["titulo"], faixa["artista"], origem="descoberta")

    def atualizar(self):
        # 🔥 Achado do usuário (2026-09-06): "por que precisa carregar toda
        # vez que clico em Descoberta?" - antes, TODA entrada na view limpava
        # as 2 listas e mostrava "Carregando..." de novo, mesmo o ECHO já
        # tendo cache (10min, ver `echo/providers/lastfm.py`) e os dados
        # quase certamente não tendo mudado desde a última vez. Só a 1ª
        # carga de verdade mostra "Carregando..." - as próximas mantêm o que
        # já estava na tela (sem piscar/limpar) e só trocam o conteúdo
        # quando a resposta nova chega, atualização silenciosa em segundo
        # plano.
        if not self._tem_dados:
            self._mostrar_aviso(self._lista_em_alta, self._aviso_em_alta, "Carregando...")
            self._mostrar_aviso(self._lista_redescobertas, self._aviso_redescobertas, "Carregando...")
        worker = _CarregarDescobertaWorker(self)
        worker.concluido.connect(lambda em_alta, redescobertas, w=worker: self._ao_carregar(w, em_alta, redescobertas))
        self._worker = worker
        worker.start()

    def _ao_carregar(self, worker, em_alta, redescobertas):
        # Descarta resultado de uma chamada antiga se a view já pediu outra
        # `atualizar()` no meio do caminho (ex.: usuário saiu e voltou rápido).
        if worker is not self._worker:
            return
        self._tem_dados = True
        self._preencher(self._lista_em_alta, self._aviso_em_alta, em_alta)
        self._preencher(self._lista_redescobertas, self._aviso_redescobertas, redescobertas)

    @staticmethod
    def _mostrar_aviso(tabela, aviso, texto):
        aviso.setText(texto)
        aviso.setVisible(bool(texto))
        tabela.setVisible(not texto)

    def _preencher(self, tabela, aviso, faixas):
        self._mostrar_aviso(tabela, aviso, "" if faixas else "ECHO indisponível ou sem sugestão agora")
        tabela.mostrar(faixas or [])
