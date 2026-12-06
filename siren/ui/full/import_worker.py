# -*- coding: utf-8 -*-
"""Threads de importação - nunca travam a janela, todas fazem chamada de
rede de verdade (YouTube ou ECHO)."""
from PySide6.QtCore import QThread, Signal

from siren.core import votos_pendentes
from siren.integrations import echo_client
from siren.integrations import importador_youtube


class ImportYoutubeWorker(QThread):
    concluido = Signal(list)  # lista de {"titulo", "artista"} (vazia se falhou)

    def __init__(self, url, parent=None):
        super().__init__(parent)
        self._url = url

    def run(self):
        faixas = importador_youtube.importar_playlist(self._url)
        self.concluido.emit(faixas)


class ImportEchoAprovadasWorker(QThread):
    """Busca as faixas com 👍 do ECHO (mesmo discord_user_id que o Modo
    Música do ERIS usa) - só busca, quem aplica (favoritar + Músicas
    Curtidas) é `core/importar_votos_echo.py`, chamado por quem conecta
    esse sinal."""
    concluido = Signal(list)  # lista de entradas do ECHO (vazia se o ECHO estiver fora do ar)

    def run(self):
        self.concluido.emit(echo_client.obter_aprovados())


class ImportEchoVotesWorker(QThread):
    """Sincroniza as duas coleções de voto sem bloquear a interface.
    Emite `(aprovadas, desaprovadas, pendentes)` ou None com o ECHO fora do
    ar. `pendentes`: ids da fila de votos lidos ANTES de consultar o ECHO,
    para um voto entregue durante a consulta não ser tirado por engano."""

    concluido = Signal(object)

    def run(self):
        pendentes = votos_pendentes.ids_pendentes()
        votos = echo_client.obter_votos()
        self.concluido.emit(None if votos is None else (*votos, pendentes))


class EchoStatusWorker(QThread):
    concluido = Signal(bool)

    def run(self):
        self.concluido.emit(echo_client.esta_disponivel())
