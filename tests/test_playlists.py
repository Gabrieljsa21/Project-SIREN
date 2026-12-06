# -*- coding: utf-8 -*-
from siren.core import playlists as playlists_mod


def test_criar_e_listar():
    playlists_mod.criar("Treino")
    assert playlists_mod.listar() == [{"nome": "Treino", "quantidade": 0}]


def test_adicionar_faixa_cria_playlist_se_nao_existir():
    playlists_mod.adicionar_faixa("Piscina", "Doomsday", "MF DOOM")
    assert playlists_mod.obter_faixas("Piscina") == [{"titulo": "Doomsday", "artista": "MF DOOM"}]


def test_adicionar_faixa_nao_duplica():
    playlists_mod.adicionar_faixa("Piscina", "Doomsday", "MF DOOM")
    playlists_mod.adicionar_faixa("Piscina", "Doomsday", "MF DOOM")
    assert len(playlists_mod.obter_faixas("Piscina")) == 1


def test_remover_faixa():
    playlists_mod.adicionar_faixa("Piscina", "Doomsday", "MF DOOM")
    playlists_mod.remover_faixa("Piscina", "Doomsday", "MF DOOM")
    assert playlists_mod.obter_faixas("Piscina") == []


def test_renomear():
    playlists_mod.criar("Treino")
    assert playlists_mod.renomear("Treino", "Cardio") is True
    assert playlists_mod.obter_faixas("Treino") == []
    assert "Cardio" in [p["nome"] for p in playlists_mod.listar()]


def test_renomear_falha_se_nome_novo_ja_existir():
    playlists_mod.criar("Treino")
    playlists_mod.criar("Cardio")
    assert playlists_mod.renomear("Treino", "Cardio") is False


def test_excluir():
    playlists_mod.criar("Treino")
    assert playlists_mod.excluir("Treino") is True
    assert playlists_mod.listar() == []


def test_remover_descobertas_legada():
    playlists_mod.adicionar_faixa(playlists_mod.NOME_LEGADO_DESCOBERTAS, "Doomsday", "MF DOOM")
    playlists_mod.criar("Treino")
    assert playlists_mod.remover_descobertas_legada() is True
    assert [p["nome"] for p in playlists_mod.listar()] == ["Treino"]
    assert playlists_mod.remover_descobertas_legada() is False


def test_votos_viram_playlists_mutuamente_exclusivas():
    playlists_mod.registrar_voto("Doomsday", "MF DOOM", positivo=True)
    assert playlists_mod.obter_faixas(playlists_mod.NOME_PLAYLIST_CURTIDAS) == [
        {"titulo": "Doomsday", "artista": "MF DOOM"}
    ]

    playlists_mod.registrar_voto("Doomsday", "MF DOOM", positivo=False)
    assert playlists_mod.obter_faixas(playlists_mod.NOME_PLAYLIST_CURTIDAS) == []
    assert playlists_mod.obter_faixas(playlists_mod.NOME_PLAYLIST_NAO_CURTIDAS) == [
        {"titulo": "Doomsday", "artista": "MF DOOM"}
    ]


def test_playlists_de_voto_nao_podem_ser_excluidas():
    playlists_mod.registrar_voto("Doomsday", "MF DOOM", positivo=True)
    assert playlists_mod.excluir(playlists_mod.NOME_PLAYLIST_CURTIDAS) is False
    assert len(playlists_mod.obter_faixas(playlists_mod.NOME_PLAYLIST_CURTIDAS)) == 1


def test_arquivo_ilegivel_usa_a_copia_bak():
    """2026-10-13: arquivo ilegível virava {} e o voto seguinte apagava
    Curtidas e Não Curtidas."""
    playlists_mod.registrar_voto("Doomsday", "MF DOOM", positivo=True)
    playlists_mod.registrar_voto("Creep", "Radiohead", positivo=False)
    with open(playlists_mod.ARQUIVO_PLAYLISTS, "w", encoding="utf-8") as f:
        f.write('{"Músicas Curtidas": [{"titu')
    playlists_mod.registrar_voto("505", "Arctic Monkeys", positivo=True)
    assert len(playlists_mod.obter_faixas(playlists_mod.NOME_PLAYLIST_CURTIDAS)) == 2
    assert playlists_mod.obter_faixas(playlists_mod.NOME_PLAYLIST_NAO_CURTIDAS) == [
        {"titulo": "Creep", "artista": "Radiohead"}]


def test_salvar_nao_deixa_temporario():
    playlists_mod.criar("Treino")
    import os
    assert not os.path.exists(playlists_mod.ARQUIVO_PLAYLISTS + ".tmp")


def test_votos_locais_e_voto_local():
    playlists_mod.registrar_voto("Doomsday", "MF DOOM", positivo=True)
    playlists_mod.registrar_voto("Rapp Snitch Knishes", "MF DOOM", positivo=False)
    votos = playlists_mod.votos_locais()
    assert playlists_mod.voto_local("doomsday ", "mf doom", votos) == "positivo"
    assert playlists_mod.voto_local("Rapp Snitch Knishes", "MF DOOM") == "negativo"
    assert playlists_mod.voto_local("Accordion", "Madvillain", votos) is None


def test_aplicar_votos_echo_traz_curtida_nova_e_troca_voto():
    playlists_mod.registrar_voto("Creep", "Radiohead", positivo=False)
    mudaram = playlists_mod.aplicar_votos_echo(
        [{"titulo": "Creep", "artista": "Radiohead"}, {"titulo": "Doomsday", "artista": "MF DOOM"}],
        [{"titulo": "Riot", "artista": "Three Days Grace"}],
    )
    assert len(mudaram) == 3
    assert playlists_mod.voto_local("Creep", "Radiohead") == "positivo"
    assert playlists_mod.voto_local("Doomsday", "MF DOOM") == "positivo"
    assert playlists_mod.voto_local("Riot", "Three Days Grace") == "negativo"
    assert playlists_mod.obter_faixas(playlists_mod.NOME_PLAYLIST_NAO_CURTIDAS) == [{"titulo": "Riot", "artista": "Three Days Grace"}]


def test_aplicar_votos_echo_sem_mudanca_nao_grava(monkeypatch):
    playlists_mod.registrar_voto("Creep", "Radiohead", positivo=True)
    gravacoes = []
    monkeypatch.setattr(playlists_mod, "_salvar", gravacoes.append)
    assert playlists_mod.aplicar_votos_echo([{"titulo": "creep", "artista": "radiohead"}], []) == []
    assert gravacoes == []


def test_aplicar_votos_echo_respeita_voto_local_pendente():
    playlists_mod.registrar_voto("Creep", "Radiohead", positivo=False)
    mudaram = playlists_mod.aplicar_votos_echo([{"titulo": "Creep", "artista": "Radiohead"}], [], ignorar={"radiohead::creep"})
    assert mudaram == []
    assert playlists_mod.voto_local("Creep", "Radiohead") == "negativo"


def test_aplicar_votos_echo_tira_voto_que_sumiu_do_echo():
    playlists_mod.registrar_voto("Creep", "Radiohead", positivo=True)
    playlists_mod.registrar_voto("Riot", "Three Days Grace", positivo=False)
    playlists_mod.registrar_voto("Doomsday", "MF DOOM", positivo=True)
    mudaram = playlists_mod.aplicar_votos_echo([{"titulo": "Doomsday", "artista": "MF DOOM"}], [], remover_ausentes=True)
    assert {(m["titulo"], m["voto"]) for m in mudaram} == {("Creep", None), ("Riot", None)}
    assert playlists_mod.voto_local("Creep", "Radiohead") is None
    assert playlists_mod.voto_local("Riot", "Three Days Grace") is None
    assert playlists_mod.voto_local("Doomsday", "MF DOOM") == "positivo"


def test_aplicar_votos_echo_sem_remover_ausentes_mantem_voto_local():
    playlists_mod.registrar_voto("Creep", "Radiohead", positivo=True)
    assert playlists_mod.aplicar_votos_echo([], []) == []
    assert playlists_mod.voto_local("Creep", "Radiohead") == "positivo"


def test_aplicar_votos_echo_nao_tira_voto_pendente():
    playlists_mod.registrar_voto("Creep", "Radiohead", positivo=True)
    assert playlists_mod.aplicar_votos_echo([], [], ignorar={"radiohead::creep"}, remover_ausentes=True) == []
    assert playlists_mod.voto_local("Creep", "Radiohead") == "positivo"


def test_aplicar_votos_echo_nao_remove_em_massa(monkeypatch):
    monkeypatch.setattr(playlists_mod, "LIMITE_REMOCOES_SYNC", 2)
    for titulo in ("A", "B", "C"):
        playlists_mod.registrar_voto(titulo, "X", positivo=True)
    assert playlists_mod.aplicar_votos_echo([], [], remover_ausentes=True) == []
    assert playlists_mod.voto_local("A", "X") == "positivo"
