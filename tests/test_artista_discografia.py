# -*- coding: utf-8 -*-
"""Tela do artista no molde do Spotify (0.16.0): discografia do Deezer,
filtros, Populares com "Ver mais" e a página do álbum."""
from PySide6.QtWidgets import QApplication

from siren.integrations import capas as capas_mod
from siren.integrations import echo_client
from siren.ui.full.views import artista as artista_mod

_APP = QApplication.instance() or QApplication([])


class _Resposta:
    def __init__(self, dados):
        self._dados = dados
        self.ok = True
        self.content = b""

    def json(self):
        return self._dados


def test_discografia_do_artista_exato_do_mais_novo_ao_mais_antigo(tmp_path, monkeypatch):
    monkeypatch.setattr(capas_mod, "PASTA", str(tmp_path / "capas"))

    def falso_get(url, params=None, timeout=None):
        if url.endswith("/search/artist"):
            return _Resposta({"data": [{"id": 1, "name": "Linkin Park Tribute"}, {"id": 92, "name": "Linkin Park"}]})
        if url.endswith("/artist/92/albums"):
            return _Resposta({"data": [
                {"id": 10, "title": "Hybrid Theory", "record_type": "album", "release_date": "2000-10-24", "cover_big": "c1"},
                {"id": 11, "title": "Lost", "record_type": "single", "release_date": "2023-02-10", "cover_big": "c2"},
                {"id": 12, "title": "Demo", "record_type": "ep", "release_date": "0000-00-00"},
            ]})
        if url.endswith("/album/10/tracks"):
            return _Resposta({"data": [{"title": "Papercut", "duration": 184}, {"title": "One Step Closer", "duration": 157}]})
        raise AssertionError(url)

    monkeypatch.setattr(capas_mod.requests, "get", falso_get)
    lancamentos = capas_mod.discografia("Linkin Park")
    assert [a["titulo"] for a in lancamentos] == ["Lost", "Hybrid Theory", "Demo"]
    assert lancamentos[1]["ano"] == 2000 and lancamentos[2]["ano"] is None
    faixas = capas_mod.faixas_do_album(10, "Linkin Park", "Hybrid Theory")
    assert faixas[0] == {"titulo": "Papercut", "artista": "Linkin Park", "album": "Hybrid Theory", "duracao": 184,
                         "id_album": 10, "url_capa": None}


def test_textos_do_cartao_e_do_album():
    assert artista_mod.legenda_lancamento({"tipo": "single", "ano": 2023}) == "2023 · Single"
    assert artista_mod.legenda_lancamento({"tipo": "album", "ano": None}) == "Álbum"
    assert artista_mod.duracao_total([{"duracao": 1800}, {"duracao": 900}]) == "45 min"
    assert artista_mod.duracao_total([{"duracao": 4000}, {"duracao": None}]) == "1 h 7 min"


def _view(monkeypatch, populares_echo):
    tocadas = []
    lancamentos = [
        {"id": i, "titulo": f"Disco {i}", "tipo": "album" if i < 9 else "single", "ano": 2000 + i, "data": "", "capa": None}
        for i in range(12)
    ]
    monkeypatch.setattr(echo_client, "obter_artista", lambda nome: {"nome": nome, "populares": populares_echo})
    monkeypatch.setattr(capas_mod, "foto_em_cache", lambda nome: None)
    monkeypatch.setattr(artista_mod.ViewArtista, "_carregar_deezer", staticmethod(lambda nome: {
        "foto": None, "ouvintes": 55_712_345, "discografia": lancamentos,
        "top": [{"titulo": f"Top {i}", "artista": nome} for i in range(50)],
    }))
    monkeypatch.setattr(capas_mod, "faixas_do_album", lambda album_id, artista, titulo, capa=None: [
        {"titulo": "Faixa 1", "artista": artista, "album": titulo, "duracao": 200},
        {"titulo": "Faixa 2", "artista": artista, "album": titulo, "duracao": 100},
    ])
    monkeypatch.setattr(capas_mod, "capa_lancamento", lambda album_id, url: None)
    monkeypatch.setattr(artista_mod._CarregarCapas, "start", lambda self: None)
    view = artista_mod.ViewArtista(lambda *a, **k: None, lambda faixas, origem: tocadas.append((faixas, origem)),
                                   lambda f, p: None, lambda f, o: None)
    monkeypatch.setattr(view, "_rodar", lambda funcao, ao_terminar: ao_terminar(funcao()))
    view.resize(900, 700)
    return view, tocadas


def test_populares_mostra_cinco_e_ver_mais_abre_o_resto(monkeypatch):
    populares = [{"titulo": f"Pop {i}", "artista": "Banda"} for i in range(10)]
    view, _ = _view(monkeypatch, populares)
    view.abrir("Banda")
    assert view._tabela_populares.rowCount() == 5
    view._alternar_populares()
    assert view._tabela_populares.rowCount() == 10
    assert view._botao_ver_mais.text() == "Mostrar menos"


def test_sem_populares_do_echo_usa_as_do_deezer(monkeypatch):
    view, _ = _view(monkeypatch, [])
    view.abrir("Banda")
    assert view._populares[0]["titulo"] == "Top 0"
    assert len(view._populares) == 10
    assert "55,7 mi ouvintes mensais" in view._banner.linha.text()


def test_aleatorio_junta_populares_e_top_sem_repetir(monkeypatch):
    populares = [{"titulo": "Numb", "artista": "Banda"}, {"titulo": "Faint", "artista": "Banda"}]
    top = [{"titulo": "numb", "artista": "Banda"}, {"titulo": "Crawling", "artista": "Banda"}]
    lista = artista_mod.lista_aleatoria(populares, top, embaralhar=lambda faixas: faixas.reverse())
    assert [f["titulo"] for f in lista] == ["Crawling", "Faint", "Numb"]
    view, tocadas = _view(monkeypatch, populares)
    view.abrir("Banda")
    view._tocar_aleatorio()
    assert len(tocadas[-1][0]) == 52 and tocadas[-1][1] == "artista:Banda"


def test_ouvintes_e_barra_fixa_ao_rolar(monkeypatch):
    assert artista_mod.texto_ouvintes(55_712_345) == "55,7 mi ouvintes mensais"
    assert artista_mod.texto_ouvintes(2_000_000_000) == "2 bi ouvintes mensais"
    assert artista_mod.texto_ouvintes(278_588) == "278,6 mil ouvintes mensais"
    assert artista_mod.texto_ouvintes(None) == ""
    view, _ = _view(monkeypatch, [{"titulo": f"Pop {i}", "artista": "Banda"} for i in range(10)])
    view.show()
    view.abrir("Banda")
    pagina = view._pagina_artista
    _APP.processEvents()
    assert not pagina.barra_visivel()
    pagina.rolagem.verticalScrollBar().setValue(pagina.rolagem.verticalScrollBar().maximum())
    assert pagina.barra_visivel()
    assert pagina.titulo.text() == "Banda"
    view.hide()


def test_filtros_da_discografia_e_album_toca_na_ordem_do_disco(monkeypatch):
    view, tocadas = _view(monkeypatch, [])
    view.abrir("Banda")
    assert len(view.lancamentos_do_filtro("albuns")) == 9
    assert len(view.lancamentos_do_filtro("singles")) == 3
    view._abrir_album(view.lancamentos_do_filtro("albuns")[0])
    assert view._pilha.currentIndex() == 1
    assert view._tabela_album.rowCount() == 2
    assert "2 músicas, 5 min" in view._info_album.text()
    view._tocar_do_album(view._faixas_album[1])
    assert [f["titulo"] for f in tocadas[-1][0]] == ["Faixa 2"]
    assert tocadas[-1][1] == "album:Disco 0"


def test_seguir_guarda_na_biblioteca_e_avisa_o_echo(monkeypatch):
    from siren.core import seguidos as seguidos_mod

    avisados = []
    monkeypatch.setattr(echo_client, "seguir_artista", avisados.append)
    monkeypatch.setattr(capas_mod, "foto_artista", lambda nome: None)

    class _ThreadNaHora:
        def __init__(self, target, args, **_k):
            self._alvo, self._args = target, args

        def start(self):
            self._alvo(*self._args)

    monkeypatch.setattr(artista_mod.threading, "Thread", _ThreadNaHora)
    view, _ = _view(monkeypatch, [])
    mudancas = []
    view.seguidos_mudaram.connect(lambda: mudancas.append(1))
    view.abrir("Banda")
    assert view._botao_seguir.text() == "Seguir"
    view._alternar_seguir()
    assert seguidos_mod.listar() == ["Banda"] and avisados == ["Banda"]
    assert view._botao_seguir.text() == "Seguindo" and view._botao_seguir.isChecked()
    seguidos_mod.seguir("Outra")
    assert seguidos_mod.listar() == ["Outra", "Banda"]  # o último seguido primeiro
    view._alternar_seguir()
    assert seguidos_mod.listar() == ["Outra"] and avisados == ["Banda"]
    assert view._botao_seguir.text() == "Seguir" and mudancas == [1, 1]
