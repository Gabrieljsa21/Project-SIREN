# -*- coding: utf-8 -*-
"""Histórico local de reprodução do SIREN (docs/PLANO_SIREN.md, seção 3/10) -
registra o que REALMENTE tocou no player, independente do ECHO estar no ar.

Não confundir com `Project-ECHO/echo/core/historico.py` (outro repositório):
aquele é sobre RECOMENDAÇÃO (o que o ECHO sugeriu e quando, usado pro dedup
do Radar); este é sobre REPRODUÇÃO DE VERDADE no SIREN (inclusive faixas
escolhidas na Biblioteca ou na Busca, sem o ECHO ter participado)."""
import os
import json
from datetime import datetime

from siren.core.arquivos import gravar_json

ARQUIVO_HISTORICO = "data/historico_local.json"
# A Retrospectiva precisa do ano inteiro (era 500, o que cobria só umas três
# semanas). 60 mil entradas são uns três anos de escuta, perto de 8 MB.
LIMITE_PADRAO = 60000


def carregar():
    if not os.path.exists(ARQUIVO_HISTORICO):
        return []
    try:
        with open(ARQUIVO_HISTORICO, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return []


def _salvar(historico):
    gravar_json(ARQUIVO_HISTORICO, historico)


def registrar(titulo, artista, origem="desconhecida", limite=LIMITE_PADRAO):
    """`origem`: de onde veio a faixa ("caos", "busca", "playlist:Treino",
    "redescoberta"...) - mesma etiqueta que aparece na Fila, útil pra
    entender de onde vêm as faixas mais tocadas. Corta as entradas mais
    ANTIGAS quando passa do limite - as recentes sempre ficam."""
    historico = carregar()
    historico.append({
        "titulo": titulo,
        "artista": artista,
        "origem": origem,
        "tocado_em": datetime.now().isoformat(timespec="seconds"),
    })
    if len(historico) > limite:
        historico = historico[-limite:]
    _salvar(historico)
    return historico


def registrar_segundos(titulo, artista, segundos):
    """Quanto da última faixa registrada foi ouvido (a Retrospectiva soma
    isto). Só mexe na última entrada, e só se for a mesma faixa."""
    historico = carregar()
    if not historico:
        return
    ultima = historico[-1]
    if ultima.get("titulo") != titulo or ultima.get("artista") != artista:
        return
    ultima["segundos"] = max(0, int(round(segundos)))
    _salvar(historico)


def obter_recentes(limite=20):
    return list(reversed(carregar()))[:limite]


def obter_artistas_mais_tocados(top_n=10):
    """Contagem simples de aparições por artista - alimenta a Biblioteca
    (ordenar por quanto você realmente ouve, não por ordem alfabética)."""
    contagem = {}
    for entrada in carregar():
        nome = entrada["artista"]
        contagem[nome] = contagem.get(nome, 0) + 1
    return sorted(contagem.items(), key=lambda kv: kv[1], reverse=True)[:top_n]
