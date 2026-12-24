# -*- coding: utf-8 -*-
"""Início: aviso do ECHO e título dos cartões."""
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest

from siren.ui.full.views import inicio as mod
from tests.test_controlador import _APP


@pytest.fixture
def view(monkeypatch):
    v = mod.ViewInicio(*[lambda *a, **k: None] * 4)
    v.consultas = []
    monkeypatch.setattr(v, "_consultar_echo", lambda: v.consultas.append(1))
    yield v
    v.deleteLater()
    _APP.processEvents()


def test_echo_no_ar_sem_sugestao_nao_diz_offline(view):
    view._concluir(None, True, [], [])
    assert view._secao_feito.isHidden()
    assert view._carregado and not view.sem_echo()
    view.echo_respondeu()
    assert view.consultas == []


def test_echo_que_volta_refaz_a_consulta(view):
    view._concluir(None, False, [], [])
    assert not view._secao_feito.isHidden()
    assert view.sem_echo() and not view._carregado
    view.echo_respondeu()
    assert view.consultas == [1]


@pytest.mark.parametrize("respondeu", [True, False])
def test_worker_separa_lista_vazia_de_echo_fora(monkeypatch, respondeu):
    monkeypatch.setattr(mod.echo_client, "obter_em_alta", lambda: [])
    monkeypatch.setattr(mod.echo_client, "obter_redescobertas", lambda: [])
    monkeypatch.setattr(mod.echo_client, "esta_disponivel", lambda: respondeu)
    recebido = []
    worker = mod._CarregarInicioWorker()
    worker.concluido.connect(lambda *dados: recebido.append(dados))
    worker.run()
    assert recebido == [(respondeu, [], [])]


def test_titulo_do_cartao_quebra_em_duas_linhas():
    titulo = mod._TituloCartao("Descobertas da semana", "tituloCartao")
    medida = titulo.fontMetrics()
    texto = titulo._em_duas_linhas(medida.horizontalAdvance("Descobertas da") + 2)
    assert texto == "Descobertas da\nsemana"
    assert titulo._em_duas_linhas(medida.horizontalAdvance("Descobertas da semana") + 2) == "Descobertas da semana"
    assert titulo._em_duas_linhas(medida.horizontalAdvance("Desco")).endswith("…")
