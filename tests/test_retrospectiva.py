# -*- coding: utf-8 -*-
import os
import sys
from datetime import date

from siren.core import historico_local as historico_mod
from siren.core import retrospectiva as retro_mod

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(__file__)), "scripts"))
import importar_historico_logs as importador  # noqa: E402


def _entrada(titulo, artista, quando, segundos=None, origem="caos"):
    entrada = {"titulo": titulo, "artista": artista, "origem": origem, "tocado_em": quando}
    if segundos is not None:
        entrada["segundos"] = segundos
    return entrada


def _sem_duracao(_titulo, _artista):
    return None


def test_estimar_segundos_usa_campo_intervalo_e_duracao():
    entradas = [
        _entrada("A", "X", "2026-03-01T10:00:00", segundos=50),
        _entrada("B", "X", "2026-03-01T10:00:50"),  # intervalo de 100 s, duração 80: conta 80
        _entrada("C", "X", "2026-03-01T10:02:30"),  # última, sem próxima: duração típica
    ]
    duracoes = {"B": 80}
    segundos = retro_mod.estimar_segundos(entradas, lambda t, a: duracoes.get(t))
    assert segundos == [50, 80, retro_mod.DURACAO_TIPICA]


def test_intervalo_longo_nao_conta_como_escuta():
    entradas = [
        _entrada("A", "X", "2026-03-01T10:00:00"),
        _entrada("B", "X", "2026-03-01T20:00:00"),
    ]
    assert retro_mod.estimar_segundos(entradas, lambda t, a: 200)[0] == 200


def test_calcular_ranking_por_tempo_e_pulo_curto_nao_conta():
    historico = [
        _entrada("Curta", "Pulado", "2026-05-01T10:00:00", segundos=10),
        _entrada("Curta", "Pulado", "2026-05-01T10:01:00", segundos=10),
        _entrada("Curta", "Pulado", "2026-05-01T10:02:00", segundos=10),
        _entrada("Longa", "Fiel", "2026-05-02T23:00:00", segundos=600),
        _entrada("Outra", "Fiel", "2026-05-03T23:30:00", segundos=300),
        _entrada("Velha", "Antigo", "2025-12-31T23:00:00", segundos=300),
    ]
    r = retro_mod.calcular(2026, historico, _sem_duracao)
    assert r["total_faixas"] == 2  # as 3 puladas em 10 s não contam
    assert r["top_artistas"][0]["nome"] == "Fiel"
    assert r["top_artistas"][0]["minutos"] == 15
    assert r["top_faixas"][0]["titulo"] == "Longa"
    assert r["minutos"] == (30 + 900) // 60
    assert r["mes_top"]["nome"] == "Maio"
    assert r["maior_sequencia"] == 3
    assert r["periodo_pico"] == "noite"
    assert r["primeira_faixa"]["data"] == date(2026, 5, 1)
    assert retro_mod.anos_disponiveis(historico) == [2026, 2025]


def test_calcular_ano_vazio():
    assert retro_mod.calcular(2030, [_entrada("A", "X", "2026-01-01T10:00:00", 100)], _sem_duracao) is None


def test_faixas_mais_tocadas_segue_o_tempo():
    historico = [
        _entrada("Pulada", "X", "2026-01-01T10:00:00", segundos=5),
        _entrada("Pulada", "X", "2026-01-01T10:01:00", segundos=5),
        _entrada("Ouvida", "Y", "2026-01-01T10:02:00", segundos=240),
    ]
    faixas = retro_mod.faixas_mais_tocadas(2026, historico=historico, duracao=_sem_duracao)
    assert faixas[0] == {"titulo": "Ouvida", "artista": "Y"}


def test_registrar_segundos_so_na_ultima_e_mesma_faixa():
    historico_mod.registrar("A", "X")
    historico_mod.registrar("B", "Y")
    historico_mod.registrar_segundos("A", "X", 99)  # não é a última: ignora
    historico_mod.registrar_segundos("B", "Y", 123.4)
    historico = historico_mod.carregar()
    assert "segundos" not in historico[0]
    assert historico[1]["segundos"] == 123


def test_importador_le_log_e_nao_duplica(tmp_path):
    pasta = tmp_path / "logs"
    pasta.mkdir()
    (pasta / "2026-10-06.log").write_text(
        "[10:00:00] TOCANDO Ira! - Envelheço na cidade | origem: caos | voto: - | fila: 3\n"
        "[10:03:00] ESCUTA Ira! - Envelheço na cidade: pulada em 42s (20%)\n"
        "[10:03:01] TOCANDO Hinder - Lips of an Angel | origem: playlist:Treino | voto: - | fila: 2\n",
        encoding="utf-8",
    )
    (pasta / "2026-10-07.log").write_text(
        "2026-10-07 09:00:00,123 INFO siren.player: TOCANDO Ira! - Girassol | origem: caos | voto: - | fila: 1\n"
        "2026-10-07 09:02:00,456 INFO siren.player: ESCUTA Ira! - Girassol: pulada em 30s (10%)\n",
        encoding="utf-8",
    )
    (pasta / "anotacoes.txt").write_text("ignorar", encoding="utf-8")
    do_log = importador.ler_logs(str(pasta))
    assert do_log[-1]["tocado_em"] == "2026-10-07T09:00:00" and do_log[-1]["segundos"] == 30
    do_log = do_log[:2]
    assert do_log[0]["tocado_em"] == "2026-10-06T10:00:00"
    assert do_log[0]["segundos"] == 42
    assert do_log[1]["origem"] == "playlist:Treino"

    existente = [_entrada("Lips of an Angel", "Hinder", "2026-10-06T10:03:05")]
    juntado, novas = importador.juntar(existente, do_log)
    assert novas == 1
    assert [e["titulo"] for e in juntado] == ["Envelheço na cidade", "Lips of an Angel"]
