import os

from concurrent.futures.process import BrokenProcessPool

from siren.playback import processo_resolver


def test_executa_em_outro_processo():
    try:
        assert processo_resolver.executar(os.getpid) != os.getpid()
    finally:
        pool, processo_resolver._pool = processo_resolver._pool, None
        if pool is not None:
            pool.shutdown(wait=True)


def test_processo_quebrado_resolve_na_thread(monkeypatch):
    class _PoolQuebrado:
        def submit(self, funcao, *args):
            class _Futuro:
                def result(self):
                    raise BrokenProcessPool("caiu")
            return _Futuro()

    monkeypatch.setattr(processo_resolver, "_pool", _PoolQuebrado())
    assert processo_resolver.executar(os.getpid) == os.getpid()
    assert processo_resolver._pool is None  # recria no próximo pedido


def test_processo_que_nao_nasce_resolve_na_thread(monkeypatch):
    def _sem_processo():
        raise OSError("sem processo")

    monkeypatch.setattr(processo_resolver, "_obter_pool", _sem_processo)
    assert processo_resolver.executar(os.getpid) == os.getpid()
