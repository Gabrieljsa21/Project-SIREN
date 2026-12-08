# -*- coding: utf-8 -*-
"""Resolver em processo à parte (2026-12-08).

O yt-dlp já rodava numa thread, mas disputava o interpretador (GIL) com a
interface: medido ao vivo, pausas de até 0,9 s na janela a cada faixa. Num
processo auxiliar, a thread do controlador só espera a resposta, e esperar
solta o GIL. O processo nasce uma vez (o primeiro pedido paga a importação
do yt-dlp) e fica de pé até o SIREN fechar; a troca entre o Modo Leve e o
Completo usa o mesmo processo.

Se o processo cair ou não puder nascer, a resolução volta para a thread,
como era antes: o pior caso é a pausa antiga, nunca uma faixa sem tocar."""
import logging
from concurrent.futures import ProcessPoolExecutor
from concurrent.futures.process import BrokenProcessPool

from siren.core import registro
from siren.core.log_player import registrar

PROCESSOS = 2  # a faixa pedida e a pré-resolução da próxima ao mesmo tempo

_pool = None


def _iniciar_processo(com_log):
    if com_log:
        registro.configurar("SIREN")
    import yt_dlp  # noqa: F401 - paga a importação antes do primeiro pedido


def _log_ligado():
    return any(isinstance(h, registro.ArquivoDoDia) for h in logging.getLogger().handlers)


def _obter_pool():
    global _pool
    if _pool is None:
        _pool = ProcessPoolExecutor(max_workers=PROCESSOS, initializer=_iniciar_processo, initargs=(_log_ligado(),))
    return _pool


def executar(funcao, *args):
    """Roda `funcao(*args)` no processo auxiliar e espera. `funcao` precisa
    ser de módulo (o processo a importa pelo nome). Processo quebrado: roda
    aqui mesmo e recria o processo no próximo pedido."""
    global _pool
    try:
        futuro = _obter_pool().submit(funcao, *args)
    except (OSError, RuntimeError) as e:  # não nasceu, ou já foi encerrado
        registrar(f"RESOLVER: processo auxiliar indisponível ({e}); resolvendo na thread")
        _pool = None
        return funcao(*args)
    try:
        return futuro.result()
    except BrokenProcessPool as e:
        registrar(f"RESOLVER: processo auxiliar caiu ({e}); resolvendo na thread")
        _pool = None
        return funcao(*args)


def aquecer():
    """Sobe o processo já na abertura, para a primeira faixa não esperar."""
    try:
        _obter_pool().submit(int)
    except (OSError, RuntimeError):
        pass
