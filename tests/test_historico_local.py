# -*- coding: utf-8 -*-
from siren.core import historico_local as historico_mod


def test_registrar_e_obter_recentes():
    historico_mod.registrar("Doomsday", "MF DOOM", origem="caos")
    recentes = historico_mod.obter_recentes()
    assert len(recentes) == 1
    assert recentes[0]["titulo"] == "Doomsday"
    assert recentes[0]["origem"] == "caos"


def test_mais_recente_primeiro():
    historico_mod.registrar("Song A", "Artista A")
    historico_mod.registrar("Song B", "Artista B")
    recentes = historico_mod.obter_recentes()
    assert recentes[0]["titulo"] == "Song B"
    assert recentes[1]["titulo"] == "Song A"


def test_limite_corta_as_mais_antigas():
    for i in range(5):
        historico_mod.registrar(f"Song {i}", "Artista", limite=3)
    historico = historico_mod.carregar()
    assert len(historico) == 3
    assert [h["titulo"] for h in historico] == ["Song 2", "Song 3", "Song 4"]


def test_grava_uma_linha_por_faixa_e_ignora_linha_cortada():
    historico_mod.registrar("A", "X")
    with open(historico_mod.ARQUIVO_HISTORICO, "a", encoding="utf-8") as f:
        f.write('{"titulo": "corta')  # queda de energia no meio da gravação
    historico_mod.registrar("B", "Y")
    assert [h["titulo"] for h in historico_mod.carregar()] == ["A", "B"]


def test_migra_o_json_antigo():
    import json
    import os
    with open(historico_mod.ARQUIVO_LEGADO, "w", encoding="utf-8") as f:
        json.dump([{"titulo": "Velha", "artista": "X", "origem": "caos", "tocado_em": "2026-10-01T10:00:00"}], f)
    historico_mod.registrar("Nova", "Y")
    assert [h["titulo"] for h in historico_mod.carregar()] == ["Velha", "Nova"]
    assert not os.path.exists(historico_mod.ARQUIVO_LEGADO)
    assert os.path.exists(historico_mod.ARQUIVO_LEGADO + ".migrado")


def test_segundos_reescreve_so_a_ultima_linha():
    historico_mod.registrar("A", "X")
    historico_mod.registrar("B", "Y")
    historico_mod.registrar_segundos("B", "Y", 61.6)
    historico_mod.registrar("C", "Z")
    historico = historico_mod.carregar()
    assert [h.get("segundos") for h in historico] == [None, 62, None]


def test_artistas_mais_tocados():
    historico_mod.registrar("A1", "MF DOOM")
    historico_mod.registrar("A2", "MF DOOM")
    historico_mod.registrar("B1", "Nine Grain")
    top = historico_mod.obter_artistas_mais_tocados()
    assert top[0] == ("MF DOOM", 2)
