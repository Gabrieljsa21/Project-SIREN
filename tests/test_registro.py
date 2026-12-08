import datetime
import logging

from siren.core import log_player, registro


def test_pasta_no_localappdata(monkeypatch, tmp_path):
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    assert registro.pasta_logs("SIREN") == tmp_path / "Ecossistema" / "SIREN" / "Logs"


def test_limpar_so_os_logs_do_dia_antigos(tmp_path):
    hoje = datetime.date(2026, 11, 14)
    for nome in ("2026-10-01.log", "2026-11-01.log", "anotacoes.log", "2026-13-99.log"):
        (tmp_path / nome).write_text("x")
    assert registro.limpar(tmp_path, dias=30, hoje=hoje) == 1
    assert sorted(p.name for p in tmp_path.iterdir()) == ["2026-11-01.log", "2026-13-99.log", "anotacoes.log"]


def test_arquivo_do_dia(tmp_path):
    manipulador = registro.ArquivoDoDia(tmp_path)
    manipulador.setFormatter(logging.Formatter(registro.FORMATO))
    log = logging.getLogger("teste.registro")
    log.addHandler(manipulador)
    log.propagate = False
    try:
        log.warning("algo aconteceu")
    finally:
        log.removeHandler(manipulador)
        manipulador.arquivo.close()
    texto = (tmp_path / f"{datetime.date.today().isoformat()}.log").read_text(encoding="utf-8")
    assert "WARNING teste.registro: algo aconteceu" in texto


def test_falha_do_log_nao_vira_laco(monkeypatch, tmp_path):
    """Se o log falhar ao escrever, o erro não pode voltar para o log (laço da 0.18)."""
    import sys
    saida = registro._SaidaParaLog("teste.laco", logging.WARNING)
    chamadas = []

    class Quebrado(logging.Handler):
        def emit(self, registro_):
            chamadas.append(1)
            sys.stderr.write("erro ao escrever\n")   # como o logging.handleError faz

    log = logging.getLogger("teste.laco")
    log.addHandler(Quebrado())
    log.propagate = False
    monkeypatch.setattr(sys, "stderr", saida)
    saida.write("primeira linha\n")
    assert chamadas == [1]


def test_print_em_pedacos_vira_uma_linha():
    saida = registro._SaidaParaLog("teste.pedacos", logging.INFO)
    linhas = []

    class Coleta(logging.Handler):
        def emit(self, registro_):
            linhas.append(registro_.getMessage())

    log = logging.getLogger("teste.pedacos")
    log.setLevel(logging.INFO)
    log.addHandler(Coleta())
    log.propagate = False
    print("a", "b", file=saida)
    saida.write("sem quebra")
    assert linhas == ["a b"]
    saida.flush()
    assert linhas == ["a b", "sem quebra"]


def test_registrar_vira_linha_do_player_com_nivel_pelo_texto():
    linhas = []

    class Coleta(logging.Handler):
        def emit(self, registro_):
            linhas.append((registro_.levelname, registro_.name, registro_.getMessage()))

    log = logging.getLogger("siren.player")
    log.setLevel(logging.INFO)
    coleta = Coleta()
    log.addHandler(coleta)
    try:
        log_player.registrar("TOCANDO A - B | origem: caos |")
        log_player.registrar('ERRO do yt-dlp ao resolver "A - B": vídeo indisponível')
    finally:
        log.removeHandler(coleta)
    assert linhas == [
        ("INFO", "siren.player", "TOCANDO A - B | origem: caos |"),
        ("WARNING", "siren.player", 'ERRO do yt-dlp ao resolver "A - B": vídeo indisponível'),
    ]
