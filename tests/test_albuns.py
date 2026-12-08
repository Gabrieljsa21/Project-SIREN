from siren.core import albuns
from siren.ui.full.views.artista import lancamento_por_titulo

INFO = {
    ("Numb", "Linkin Park"): {"album": "Meteora", "ano": 2003},
    ("Faint", "Linkin Park"): {"album": "Meteora (Bonus Edition)", "ano": 2003},
    ("In the End", "Linkin Park"): {"album": "Hybrid Theory", "ano": 2000},
    ("Toxicity", "System of a Down"): {"album": "Toxicity", "ano": 2001},
    ("Aerials", "System of a Down"): {"album": "Toxicity", "ano": 2001},
}


def _info(titulo, artista):
    return INFO.get((titulo, artista))


def _tocou(titulo, artista, origem="fila"):
    return {"titulo": titulo, "artista": artista, "origem": origem}


def test_junta_edicoes_e_pede_duas_musicas_diferentes():
    historico = [_tocou("Numb", "Linkin Park"), _tocou("Numb", "Linkin Park"), _tocou("Faint", "Linkin Park"),
                 _tocou("In the End", "Linkin Park")]
    resultado = albuns.montar(historico, [], [], _info)
    assert [(a["titulo"], a["faixas"], a["reproducoes"]) for a in resultado] == [("Meteora", 2, 3)]
    assert resultado[0]["faixa_capa"] == {"titulo": "Numb", "artista": "Linkin Park"}


def test_caos_so_conta_curtida_e_playlists_somam_faixas():
    historico = [_tocou("Toxicity", "System of a Down", origem="caos"),
                 _tocou("Aerials", "System of a Down", origem="caos")]
    assert albuns.montar(historico, [], [], _info) == []
    curtidas = [{"titulo": "Toxicity", "artista": "System of a Down"}]
    outras = [{"titulo": "Aerials", "artista": "System of a Down"}]
    resultado = albuns.montar(historico, curtidas, outras, _info)
    assert [(a["titulo"], a["faixas"], a["reproducoes"], a["curtidas"]) for a in resultado] == [("Toxicity", 2, 1, 1)]


def test_sem_album_ordena_pelas_mais_tocadas():
    historico = [_tocou("Sem Info", "X"), _tocou("Outra", "Y"), _tocou("Outra", "Y"), _tocou("Numb", "Linkin Park")]
    assert [f["titulo"] for f in albuns.sem_album(historico, [], [], _info)] == ["Outra", "Sem Info"]


def test_info_local_prefere_o_deezer_e_cai_no_echo():
    deezer = {("linkinpark", "numb"): {"album": "Meteora", "ano": 2003}}
    cache = {("Faint", "Linkin Park"): {"album": "Meteora"}}
    info = albuns.info_local(deezer, lambda titulo, artista: cache.get((titulo, artista)))
    assert info("Numb", "Linkin Park") == {"album": "Meteora", "ano": 2003}
    assert info("Faint", "Linkin Park") == {"album": "Meteora", "ano": None}
    assert info("Nada", "Ninguém") is None


def test_lancamento_por_titulo_ignora_complementos_e_prefere_album():
    discografia = [
        {"id": 1, "titulo": "Meteora (Single)", "tipo": "single"},
        {"id": 2, "titulo": "Meteora (Bonus Edition)", "tipo": "album"},
        {"id": 3, "titulo": "Hybrid Theory", "tipo": "album"},
    ]
    assert lancamento_por_titulo(discografia, "Meteora")["id"] == 2
    assert lancamento_por_titulo(discografia, "Minutes to Midnight") is None
