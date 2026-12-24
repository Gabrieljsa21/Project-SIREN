# -*- coding: utf-8 -*-
"""Temas de época do Modo Completo: imagem de fundo na janela inteira e os
azuis do SIREN trocados pela cor da época, como nos temas de estação do
Wallpaper Engine. O tema é decidido uma vez, ao abrir (as cores vão para
constantes de `styles`); trocar de tema reabre o SIREN.

As imagens ficam em `data/temas/`, fora do repositório: são artes de
terceiros. Sem o arquivo, o tema vale só com as cores."""
import colorsys
import os
import re
from collections import namedtuple
from datetime import date

from PySide6.QtGui import QColor

from siren.core import config as config_mod

PASTA_FUNDOS = "data/temas"
AUTOMATICO, NORMAL = "automatico", "normal"

# `fundo` e `destaque`: matiz (0 a 360) e saturação (0 a 1). `luz`: quanto do
# brilho do azul original o destaque mantém. `inicio` e `fim`: mês e dia.
Tema = namedtuple("Tema", "nome fundo destaque luz inicio fim")
TEMAS = {
    "natal": Tema("Natal", (207, 0.40), (200, 0.36), 0.92, (12, 1), (12, 26)),
    "ano_novo": Tema("Ano Novo", (228, 0.22), (42, 0.62), 0.86, (12, 27), (1, 2)),
    "halloween": Tema("Halloween", (240, 0.10), (14, 1.0), 0.86, (10, 24), (10, 31)),
}


def da_epoca(dia):
    for chave, tema in TEMAS.items():
        hoje = (dia.month, dia.day)
        if tema.inicio <= tema.fim:
            dentro = tema.inicio <= hoje <= tema.fim
        else:  # atravessa a virada do ano
            dentro = hoje >= tema.inicio or hoje <= tema.fim
        if dentro:
            return chave
    return NORMAL


def escolhido(opcao, dia):
    """Chave do tema em uso: a opção salva ou, no automático, a da data."""
    return opcao if opcao in TEMAS or opcao == NORMAL else da_epoca(dia)


ATUAL = escolhido(config_mod.obter("tema"), date.today())


def _trocar(r, g, b, chave):
    """Só os azuis mudam: escuros e apagados viram o fundo, vivos viram o
    destaque e quase brancos ganham um leve tom dele."""
    tema = TEMAS.get(chave)
    matiz, luz, saturacao = colorsys.rgb_to_hls(r / 255, g / 255, b / 255)
    if tema is None or not 170 <= matiz * 360 <= 285 or saturacao < 0.12:
        return r, g, b
    if luz < 0.30 or saturacao < 0.45:
        novo_matiz, saturacao = tema.fundo[0], min(saturacao, tema.fundo[1])
    elif luz > 0.80:
        novo_matiz, saturacao = tema.destaque[0], min(saturacao, 0.35)
    else:
        (novo_matiz, saturacao), luz = tema.destaque, luz * tema.luz
    return tuple(round(v * 255) for v in colorsys.hls_to_rgb(novo_matiz / 360, luz, saturacao))


def cor(r, g, b, alfa=255):
    return QColor(*_trocar(r, g, b, ATUAL), alfa)


def recolorir(texto, chave=None):
    """Troca as cores de um QSS (`#rrggbb` e `rgba(r, g, b, a)`)."""
    chave = chave or ATUAL
    texto = re.sub(r"#([0-9a-fA-F]{6})\b", lambda m: "#%02x%02x%02x" % _trocar(*bytes.fromhex(m[1]), chave), texto)
    return re.sub(r"(rgba?\()(\d+), ?(\d+), ?(\d+)",
                  lambda m: m[1] + "%d, %d, %d" % _trocar(int(m[2]), int(m[3]), int(m[4]), chave), texto)


def imagem_de_fundo():
    """Caminho da imagem do tema em uso, ou `None`."""
    caminho = os.path.join(PASTA_FUNDOS, f"{ATUAL}.png")
    return caminho if ATUAL in TEMAS and os.path.isfile(caminho) else None
