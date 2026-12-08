# -*- coding: utf-8 -*-
import json
from datetime import date

from siren.core import mixes as mixes_mod
from siren.core import playlists as playlists_mod
from siren.integrations import capas as capas_mod


def _faixas(artista, quantidade, prefixo="Faixa"):
    return [{"titulo": f"{prefixo} {i}", "artista": artista} for i in range(quantidade)]


def test_familia_pela_primeira_tag_que_e_genero():
    assert mixes_mod.familia(["seen live", "nu metal", "rock"]) == "Rock"
    assert mixes_mod.familia(["pop punk"]) == "Rock"
    assert mixes_mod.familia(["dance-pop", "electronic"]) == "Pop"
    assert mixes_mod.familia(["rap rock"]) == "Rock"
    assert mixes_mod.familia(["sertanejo universitário", "country"]) == "Sertanejo"
    assert mixes_mod.familia(["house", "edm"]) == "Eletrônica"
    assert mixes_mod.familia(["brazilian", "2000s", "female vocalists"]) is None
    assert mixes_mod.familia([]) is None


def test_nome_decada():
    assert mixes_mod.nome_decada(1987) == "Anos 80"
    assert mixes_mod.nome_decada(2004) == "Anos 2000"
    assert mixes_mod.nome_decada(2015) == "Anos 2010"


def test_montar_respeita_minimos_e_ordem():
    curtidas = _faixas("Linkin Park", 10) + _faixas("Avicii", 9) + _faixas("Solo", 3)
    familias = {"linkin park": "Rock", "avicii": "Eletrônica", "solo": "Rock"}
    anos = {f"linkin park::faixa {i}": 2003 for i in range(10)}
    anos.update({f"avicii::faixa {i}": 2013 for i in range(9)})
    mixes = {m["nome"]: m for m in mixes_mod.montar(curtidas, familias, anos)}
    # Rock tem 13 (abaixo de 15) e Eletrônica 9: nenhum mix de gênero.
    assert not [m for m in mixes.values() if m["tipo"] == "genero"]
    assert "Mix Linkin Park" in mixes and "Mix Avicii" in mixes and "Mix Solo" not in mixes
    assert "Mix Anos 2000" not in mixes  # só 10 faixas com ano de 2000s


def test_montar_genero_decada_e_artista():
    curtidas = _faixas("Linkin Park", 12) + _faixas("Three Days Grace", 8)
    familias = {"linkin park": "Rock", "three days grace": "Rock"}
    anos = {f"linkin park::faixa {i}": 2003 for i in range(12)}
    anos.update({f"three days grace::faixa {i}": 2006 for i in range(8)})
    mixes = mixes_mod.montar(curtidas, familias, anos)
    nomes = [m["nome"] for m in mixes]
    assert nomes == ["Mix Rock", "Mix Anos 2000", "Mix Linkin Park", "Mix Three Days Grace"]
    # Capas sem repetir: os mixes de artista ficam com o próprio, e Rock e
    # Anos 2000 não podem repetir Linkin Park nem Three Days Grace.
    assert [m["capa"] for m in mixes][2:] == ["Linkin Park", "Three Days Grace"]
    assert mixes[0]["capa"] == "Linkin Park"  # sem artista livre, fica o mais frequente
    rock = mixes[0]["faixas"]
    assert len(rock) == 20
    assert rock[0] == curtidas[-1]  # a curtida mais recente primeiro


def test_montar_deixa_desconhecido_fora_dos_artistas():
    mixes = mixes_mod.montar(_faixas("Desconhecido", 12), {}, {})
    assert mixes == []


def test_faixas_de_prefere_playlist_do_usuario(monkeypatch):
    mixes_mod._gravar(_faixas("Linkin Park", 9), {}, {})
    assert len(mixes_mod.faixas_de("Mix Linkin Park")) == 9
    playlists_mod.adicionar_faixa("Mix Linkin Park", "Numb", "Linkin Park")
    assert mixes_mod.faixas_de("Mix Linkin Park") == [{"titulo": "Numb", "artista": "Linkin Park"}]
    assert mixes_mod.listar() == [{"nome": "Mix Linkin Park", "tipo": "artista", "quantidade": 9, "capa": "Linkin Park"}]


def test_anos_conhecidos_le_so_o_cache(tmp_path, monkeypatch):
    monkeypatch.setattr(capas_mod, "PASTA", str(tmp_path / "capas"))
    (tmp_path / "capas").mkdir()
    info = {
        "faixa::linkinpark::numb": {"em": "2026-01-01", "album": "Meteora", "ano": 2003},
        "faixa::avicii::levels": {"em": date.today().isoformat(), "album": None, "ano": None},
        "faixa::avicii::wakemeup": {"em": "2020-01-01", "album": None, "ano": None},
    }
    (tmp_path / "capas" / "info.json").write_text(json.dumps(info), encoding="utf-8")
    faixas = [
        {"titulo": "Numb", "artista": "Linkin Park"},
        {"titulo": "Levels", "artista": "Avicii"},
        {"titulo": "Wake Me Up", "artista": "Avicii"},
        {"titulo": "Nova", "artista": "Alguém"},
    ]
    anos, faltando = capas_mod.anos_conhecidos(faixas)
    assert anos == {"linkin park::numb": 2003}
    assert [f["titulo"] for f in faltando] == ["Wake Me Up", "Nova"]


def test_atualizar_pede_generos_que_faltam_e_grava(monkeypatch):
    for faixa in _faixas("Linkin Park", 16):
        playlists_mod.adicionar_faixa(playlists_mod.NOME_PLAYLIST_CURTIDAS, faixa["titulo"], faixa["artista"])
    pedidos = []
    monkeypatch.setattr(mixes_mod.echo_client, "esta_disponivel", lambda: True)

    def generos(nomes):
        pedidos.append(list(nomes))
        return {n.lower(): ["nu metal"] for n in nomes}

    monkeypatch.setattr(mixes_mod.echo_client, "obter_generos", generos)
    monkeypatch.setattr(mixes_mod.capas, "anos_conhecidos", lambda faixas: ({}, []))
    fotos = []
    monkeypatch.setattr(mixes_mod.capas, "foto_em_cache", lambda nome: None)
    monkeypatch.setattr(mixes_mod.capas, "foto_artista", lambda nome: fotos.append(nome))
    parciais = []
    mixes = mixes_mod.atualizar(ao_parcial=lambda: parciais.append(1))
    assert [m["nome"] for m in mixes] == ["Mix Rock", "Mix Linkin Park"]
    assert pedidos == [["Linkin Park"]] and len(parciais) == 2
    assert fotos == ["Linkin Park", "Linkin Park"]
    # Na segunda vez a família já está guardada: o ECHO não é consultado.
    mixes_mod.atualizar()
    assert len(pedidos) == 1


def test_atualizar_sem_echo_monta_so_por_artista(monkeypatch):
    for faixa in _faixas("Avicii", 8):
        playlists_mod.adicionar_faixa(playlists_mod.NOME_PLAYLIST_CURTIDAS, faixa["titulo"], faixa["artista"])
    monkeypatch.setattr(mixes_mod.echo_client, "esta_disponivel", lambda: False)
    monkeypatch.setattr(mixes_mod.capas, "anos_conhecidos", lambda faixas: ({}, []))
    monkeypatch.setattr(mixes_mod.capas, "foto_em_cache", lambda nome: b"jpg")
    assert [m["nome"] for m in mixes_mod.atualizar()] == ["Mix Avicii"]


def test_montar_poe_descobertas_primeiro():
    curtidas = _faixas("Avicii", 8)
    descobertas = [{"titulo": "Nova", "artista": "Banda Nova"}]
    mixes = mixes_mod.montar(curtidas, {}, {}, descobertas)
    assert [m["nome"] for m in mixes] == [mixes_mod.NOME_DESCOBERTAS, "Mix Avicii"]
    assert mixes[0]["tipo"] == "descobertas" and mixes[0]["capa"] == "Banda Nova"
    assert mixes_mod.combina(mixes[0], {"titulo": "X", "artista": "Qualquer"}, {})


def _sem_rede(monkeypatch):
    monkeypatch.setattr(mixes_mod.echo_client, "esta_disponivel", lambda: False)
    monkeypatch.setattr(mixes_mod.capas, "anos_conhecidos", lambda faixas: ({}, []))
    monkeypatch.setattr(mixes_mod.capas, "foto_em_cache", lambda nome: b"jpg")
    monkeypatch.setattr(mixes_mod.time, "sleep", lambda s: None)


def test_atualizar_guarda_descobertas_e_usa_a_guardada_sem_echo(monkeypatch):
    _sem_rede(monkeypatch)
    resposta = {"semana": "2026-W50", "faixas": [{"titulo": "Nova", "artista": "Banda Nova", "generos": ["rock"]}]}
    monkeypatch.setattr(mixes_mod.echo_client, "obter_descobertas", lambda: resposta)
    assert mixes_mod.obter_faixas(mixes_mod.NOME_DESCOBERTAS) == []
    mixes_mod.atualizar()
    assert mixes_mod.obter_faixas(mixes_mod.NOME_DESCOBERTAS) == [{"titulo": "Nova", "artista": "Banda Nova"}]
    monkeypatch.setattr(mixes_mod.echo_client, "obter_descobertas", lambda: None)
    mixes_mod.atualizar()
    assert mixes_mod.carregar()["descobertas"]["semana"] == "2026-W50"
    assert len(mixes_mod.obter_faixas(mixes_mod.NOME_DESCOBERTAS)) == 1


def test_atualizar_espera_o_echo_montar_a_lista(monkeypatch):
    _sem_rede(monkeypatch)
    respostas = [
        {"semana": "2026-W50", "faixas": [], "gerando": True},
        {"semana": "2026-W50", "faixas": [], "gerando": True},
        {"semana": "2026-W50", "faixas": [{"titulo": "Nova", "artista": "Banda Nova"}], "nova": False},
    ]
    monkeypatch.setattr(mixes_mod.echo_client, "obter_descobertas", lambda: respostas.pop(0))
    parciais = []
    mixes = mixes_mod.atualizar(ao_parcial=lambda: parciais.append(1))
    assert [m["nome"] for m in mixes] == [mixes_mod.NOME_DESCOBERTAS]
    assert respostas == [] and len(parciais) == 3


def test_espera_das_descobertas_para_quando_interrompido(monkeypatch):
    _sem_rede(monkeypatch)
    chamadas = []
    monkeypatch.setattr(mixes_mod.echo_client, "obter_descobertas",
                        lambda: chamadas.append(1) or {"semana": "W", "faixas": [], "gerando": True})
    mixes_mod.atualizar(interrompido=lambda: len(chamadas) >= 1 and True)
    assert len(chamadas) == 1
