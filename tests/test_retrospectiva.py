# -*- coding: utf-8 -*-
import os
import sys
from datetime import date

from siren.core import historico_local as historico_mod
from siren.core import retrospectiva as retro_mod

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(__file__)), "scripts"))
import importar_historico_logs as importador  # noqa: E402


def _entrada(titulo, artista, quando, segundos=None, origem="busca"):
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


def test_sem_hora_fica_fora_do_horario_e_amv_fora_do_ranking():
    historico = [
        _entrada("Velha", "Banda", "2026-03-01T12:00:00", segundos=600),
        _entrada("Gurenge", "Canal AMV", "2026-03-02T23:00:00", segundos=900),
        _entrada("Nova", "Banda", "2026-03-03T23:10:00", segundos=300),
    ]
    historico[0]["sem_hora"] = True
    r = retro_mod.calcular(2026, historico, _sem_duracao, sem_ranking={"canal amv"})
    assert [a["nome"] for a in r["top_artistas"]] == ["Banda"]
    assert r["minutos"] == 30  # o canal conta nos minutos
    assert r["periodo_pico"] == "noite"  # a escuta sem hora não puxa para a tarde
    assert r["minutos_por_artista"] == {"Banda": 15}


def test_canais_da_playlist_amvs_ficam_sem_ranking():
    from siren.core import playlists as playlists_mod
    playlists_mod.adicionar_faixa(retro_mod.PLAYLIST_AMVS, "Gurenge", "Canal AMV")
    assert "canal amv" in retro_mod.artistas_sem_ranking()
    assert "desconhecido" in retro_mod.artistas_sem_ranking()


def test_top_generos_pondera_minutos_e_ignora_tags_que_nao_sao_genero():
    generos = {
        "banda": ["seen live", "rock", "80s", "pop"],
        "dj": ["electronic"],
    }
    top = retro_mod.top_generos({"Banda": 100, "DJ": 30}, generos)
    assert [g["nome"] for g in top] == ["rock", "pop", "electronic"]
    assert abs(sum(g["fatia"] for g in top) - 1) < 1e-9
    assert retro_mod.top_generos({"X": 10}, {}) == []


def test_ano_em_destaque():
    assert retro_mod.ano_em_destaque(date(2026, 12, 6)) == 2026
    assert retro_mod.ano_em_destaque(date(2027, 1, 15)) == 2026
    assert retro_mod.ano_em_destaque(date(2026, 6, 1)) is None


def test_corrigir_amv_troca_so_pares_conhecidos():
    import corrigir_amv_historico as corretor
    historico = [_entrada("Giants", "NCS", "2026-10-01T10:00:00"), _entrada("Outra", "NCS", "2026-10-01T10:05:00")]
    trocadas = corretor.corrigir(historico, {("NCS", "Giants"): ("V O E", "Giants")})
    assert trocadas == 1
    assert historico[0]["artista"] == "V O E" and historico[1]["artista"] == "NCS"


def test_importar_escutas_echo_converte_so_as_anteriores():
    import importar_escutas_echo as importador_echo
    eventos = [
        {"titulo": "A", "artista": "X", "registrado_em": "2026-09-01T00:00:00", "pulado": True,
         "momento_do_skip_segundos": 42},
        {"titulo": "B", "artista": "Y", "registrado_em": "2026-09-02T00:00:00", "fracao_tocada": 0.5},
        {"titulo": "C", "artista": "Z", "registrado_em": "2026-10-06T00:00:00"},
        {"titulo": "", "artista": "Z", "registrado_em": "2026-09-03T00:00:00"},
    ]
    entradas = importador_echo.converter(eventos, "2026-10-06", duracao=lambda t, a: 200)
    assert [e["titulo"] for e in entradas] == ["A", "B"]
    assert [e["segundos"] for e in entradas] == [42, 100]
    assert entradas[0]["tocado_em"] == "2026-09-01T12:00:00" and entradas[0]["sem_hora"]
    assert entradas[0]["origem"] == "echo"


def test_ranking_conta_so_escolhidas_ou_curtidas():
    historico = [
        _entrada("Aleatoria", "Caos Band", "2026-04-01T10:00:00", segundos=900, origem="caos"),
        _entrada("Curtida", "Caos Band 2", "2026-04-01T10:20:00", segundos=300, origem="caos"),
        _entrada("Buscada", "Escolhida", "2026-04-01T10:30:00", segundos=200, origem="busca"),
    ]
    curtidas = {("caos band 2", "curtida")}
    r = retro_mod.calcular(2026, historico, _sem_duracao, sem_ranking=set(), curtidas=curtidas)
    assert [a["nome"] for a in r["top_artistas"]] == ["Caos Band 2", "Escolhida"]
    assert [f["titulo"] for f in r["top_faixas"]] == ["Curtida", "Buscada"]
    assert r["minutos"] == (900 + 300 + 200) // 60  # minutos contam tudo
    assert r["artistas_distintos"] == 3
    faixas = retro_mod.faixas_mais_tocadas(2026, historico=historico, duracao=_sem_duracao, curtidas=curtidas)
    assert [f["titulo"] for f in faixas] == ["Curtida", "Buscada"]


def test_curtidas_vem_da_playlist():
    from siren.core import playlists as playlists_mod
    playlists_mod.adicionar_faixa(playlists_mod.NOME_PLAYLIST_CURTIDAS, "Numb", "Linkin Park")
    assert ("linkin park", "numb") in retro_mod.faixas_curtidas()


def test_faixas_por_hora_tem_24_posicoes():
    historico = [
        _entrada("A", "X", "2026-04-01T15:00:00", segundos=200),
        _entrada("B", "X", "2026-04-01T15:10:00", segundos=200),
        _entrada("C", "Y", "2026-04-02T03:00:00", segundos=200),
    ]
    r = retro_mod.calcular(2026, historico, _sem_duracao, sem_ranking=set(), curtidas=set())
    assert len(r["faixas_por_hora"]) == 24
    assert r["faixas_por_hora"][15] == 2 and r["faixas_por_hora"][3] == 1
    assert r["hora_pico"] == 15


def _historico_wrapped():
    return [
        _entrada("Numb", "Linkin Park", "2026-03-01T10:00:00", segundos=200),
        _entrada("Numb", "Linkin Park", "2026-03-01T10:05:00", segundos=200),
        _entrada("In the End", "Linkin Park", "2026-05-02T10:00:00", segundos=210),
        _entrada("Faint", "Linkin Park", "2026-05-03T10:00:00", segundos=10),  # pulada
        _entrada("Toxic", "Britney", "2026-05-03T11:00:00", segundos=190, origem="playlist:Pop"),
        _entrada("Aleatoria", "Caos", "2026-05-03T12:00:00", segundos=900, origem="caos"),
    ]


def test_dias_marcantes_fa_playlists_e_pulos():
    r = retro_mod.calcular(2026, _historico_wrapped(), _sem_duracao, sem_ranking=set(), curtidas=set())
    assert r["dias_marcantes"][0]["data"].isoformat() == "2026-05-03"
    assert r["dias_marcantes"][0]["faixa"]["titulo"] == "Aleatoria"  # o dia conta tudo
    fa = r["fa"]
    assert fa["nome"] == "Linkin Park" and fa["plays"] == 3 and fa["dias"] == 3
    assert fa["faixa_favorita"] == "Numb" and fa["mes_pico"] == "Março"
    assert r["top_playlists"] == [{"nome": "Pop", "faixas": 1, "minutos": 3}]
    assert r["taxa_pulos"] is None  # menos de 20 faixas com segundos: não dá para medir
    assert r["minutos_por_faixa"][0]["titulo"] == "Numb"


def test_albuns_e_era_pesados_pelos_minutos():
    por_faixa = [
        {"titulo": "Numb", "artista": "Linkin Park", "faixas": 5, "minutos": 30},
        {"titulo": "Faint", "artista": "Linkin Park", "faixas": 3, "minutos": 20},
        {"titulo": "Toxic", "artista": "Britney", "faixas": 2, "minutos": 40},
        {"titulo": "Sem Info", "artista": "X", "faixas": 1, "minutos": 10},
    ]
    info = {
        ("Numb", "Linkin Park"): {"album": "Meteora", "ano": 2003},
        ("Faint", "Linkin Park"): {"album": "Meteora", "ano": 2003},
        ("Toxic", "Britney"): {"album": "In the Zone", "ano": 2003},
    }
    albuns = retro_mod.top_albuns(por_faixa, info)
    assert [(a["album"], a["minutos"]) for a in albuns] == [("Meteora", 50), ("In the Zone", 40)]
    assert albuns[0]["faixa"]["titulo"] == "Numb"
    era = retro_mod.era_musical(por_faixa, info)
    assert era["decada"] == 2000 and era["ano_mediano"] == 2003 and era["fatia"] == 1.0
    assert retro_mod.era_musical(por_faixa, {}) is None


def test_idade_musical():
    era = {"ano_mediano": 2017}
    assert retro_mod.idade_musical(era, 2026) == {"musical": 26, "real": None}
    assert retro_mod.idade_musical(era, 2026, 1997) == {"musical": 26, "real": 29}


def test_comparar_paradas():
    faixas = [{"titulo": "Numb", "artista": "Linkin Park"}, {"titulo": "Raro", "artista": "X"}]
    r = retro_mod.comparar_paradas(faixas, {("linkinpark", "numb")}, set(), lambda f: (
        f["artista"].lower().replace(" ", ""), f["titulo"].lower()))
    assert r["total"] == 2 and [f["titulo"] for f in r["br"]] == ["Numb"] and r["global"] == []


def test_linha_do_tempo_so_com_dois_anos(monkeypatch):
    monkeypatch.setattr(retro_mod, "artistas_sem_ranking", lambda: set())
    monkeypatch.setattr(retro_mod, "faixas_curtidas", lambda: set())
    um_ano = [_entrada("Numb", "Linkin Park", "2026-03-01T10:00:00", segundos=200)]
    assert retro_mod.linha_do_tempo(um_ano, _sem_duracao) == []
    dois = um_ano + [_entrada("Toxic", "Britney", "2025-03-01T10:00:00", segundos=200)]
    linha = retro_mod.linha_do_tempo(dois, _sem_duracao)
    assert [(a["ano"], a["artista"], a["faixa"]) for a in linha] == [
        (2025, "Britney", "Toxic"), (2026, "Linkin Park", "Numb")]


def test_escuta_do_echo_so_entra_no_ranking_curtida():
    historico = [
        _entrada("Antiga", "Muse", "2026-09-01T12:00:00", segundos=300, origem="echo"),
        _entrada("Curtida", "Paramore", "2026-09-01T12:00:00", segundos=200, origem="echo"),
        _entrada("Buscada", "Ira!", "2026-10-06T12:00:00", segundos=100),
    ]
    r = retro_mod.calcular(2026, historico, _sem_duracao, sem_ranking=set(), curtidas={("paramore", "curtida")})
    assert [a["nome"] for a in r["top_artistas"]] == ["Paramore", "Ira!"]
    assert r["minutos"] == 600 // 60
