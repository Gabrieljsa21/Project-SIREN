# -*- coding: utf-8 -*-
"""Temas do Modo Completo: imagem de fundo na janela inteira e os azuis do
SIREN trocados pelas cores do tema, como na Aparência do Wallpaper Engine.
Cada tema aceita ajustes do usuário (destaque, fundo e imagem), feitos em
`aparencia.py`; `troca_tema.py` muda o que já está na tela.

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
NORMAL, LUAR = "normal", "luar"
# Brilho do destaque escolhido pelo usuário, em relação ao azul original:
# claro demais esconde o texto branco dos botões; escuro demais some no fundo.
LUZ_DO_AZUL, LUZ_MINIMA, LUZ_MAXIMA = 0.598, 0.65, 1.1

# `fundo` e `destaque`: matiz (0 a 360) e saturação (0 a 1). `luz`: quanto do
# brilho do azul original o destaque mantém. `inicio` e `fim`: mês e dia.
Tema = namedtuple("Tema", "nome fundo destaque luz inicio fim")
# O que está na tela: `fundo` e `destaque` em `None` mantêm os azuis originais.
Visual = namedtuple("Visual", "fundo destaque luz imagem")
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


def fim_da_epoca(chave):
    mes, dia = TEMAS[chave].fim
    return f"{dia}/{mes}"


def nomes():
    return {NORMAL: "Normal", **{chave: tema.nome for chave, tema in TEMAS.items()}}


def fixo(config):
    """O tema do ano todo."""
    return config["tema"] if config["tema"] in TEMAS else NORMAL


def sazonal_ligado(config):
    """Sem escolha salva, vale a opção de antes da 0.28.0: o "automatico" era
    o sazonal ligado, e um tema fixo, desligado."""
    ligado = config.get("tema_sazonal")
    return config["tema"] not in (*TEMAS, NORMAL) if ligado is None else bool(ligado)


def em_uso(config, dia):
    """Chave do tema: o da época, com os sazonais ligados, ou o do ano todo."""
    epoca = da_epoca(dia) if sazonal_ligado(config) else NORMAL
    return epoca if epoca != NORMAL else fixo(config)


def ajustes(config):
    """O que o usuário mudou em cada tema: `destaque`, `fundo` e `imagem`."""
    salvos = config.get("tema_ajustes")
    return {c: dict(a) for c, a in salvos.items() if isinstance(a, dict)} if isinstance(salvos, dict) else {}


def codigo_de_cor(texto):
    """`#rrggbb` a partir do que foi digitado, com ou sem `#`; `None` se não for cor."""
    codigo = re.fullmatch(r"#?([0-9a-fA-F]{6})", str(texto).strip())
    return "#" + codigo[1].lower() if codigo else None


def _matiz_luz_saturacao(codigo):
    matiz, luz, saturacao = colorsys.rgb_to_hls(*(v / 255 for v in bytes.fromhex(codigo[1:])))
    return matiz * 360, luz, saturacao


def _arquivo(imagem):
    return os.path.join(PASTA_FUNDOS, f"{imagem}.png")


def imagens():
    """As imagens que podem ficar no fundo: o luar e as que estão na pasta."""
    return {LUAR: "Luar", **{c: t.nome for c, t in TEMAS.items() if os.path.isfile(_arquivo(c))}}


def imagem_do_tema(chave):
    return chave if chave in imagens() else LUAR


def visual(config, chave):
    """Cores e imagem do tema `chave`, já com os ajustes do usuário."""
    ajuste = ajustes(config).get(chave, {})
    tema = TEMAS.get(chave)
    fundo, destaque, luz = (tema.fundo, tema.destaque, tema.luz) if tema else (None, None, 1.0)
    if codigo := codigo_de_cor(ajuste.get("fundo")):
        matiz, _luz, saturacao = _matiz_luz_saturacao(codigo)
        fundo = (matiz, saturacao)
    if codigo := codigo_de_cor(ajuste.get("destaque")):
        matiz, brilho, saturacao = _matiz_luz_saturacao(codigo)
        destaque = (matiz, saturacao)
        luz = min(LUZ_MAXIMA, max(LUZ_MINIMA, brilho / LUZ_DO_AZUL))
    imagem = ajuste.get("imagem")
    return Visual(fundo, destaque, luz, imagem if imagem in imagens() else imagem_do_tema(chave))


def definir(config):
    """Passa a valer o visual de `config`. Quem já está na tela só muda por
    `troca_tema.aplicar`."""
    global ATUAL, VISUAL
    ATUAL = em_uso(config, date.today())
    VISUAL = visual(config, ATUAL)


definir(config_mod.carregar())


def tem_paisagem():
    """O mar da Home é azul: só combina com o visual de sempre."""
    return ATUAL == NORMAL and VISUAL.fundo is None and VISUAL.imagem == LUAR


def _trocar(r, g, b, visual):
    """Só os azuis mudam: escuros e apagados viram o fundo, vivos viram o
    destaque e quase brancos ganham um leve tom dele. Sem fundo ou sem
    destaque no visual, essa parte fica como está."""
    matiz, luz, saturacao = colorsys.rgb_to_hls(r / 255, g / 255, b / 255)
    if not 170 <= matiz * 360 <= 285 or saturacao < 0.12:
        return r, g, b
    if luz < 0.30 or saturacao < 0.45:
        if visual.fundo is None:
            return r, g, b
        novo_matiz, saturacao = visual.fundo[0], min(saturacao, visual.fundo[1])
    elif visual.destaque is None:
        return r, g, b
    elif luz > 0.80:
        novo_matiz, saturacao = visual.destaque[0], min(saturacao, visual.destaque[1], 0.35)
    else:
        (novo_matiz, saturacao), luz = visual.destaque, min(0.92, luz * visual.luz)
    return tuple(round(v * 255) for v in colorsys.hls_to_rgb(novo_matiz / 360, luz, saturacao))


def cor(r, g, b, alfa=255, visual=None):
    return QColor(*_trocar(r, g, b, visual or VISUAL), alfa)


def recolorir(texto, visual=None):
    """Troca as cores de um QSS (`#rrggbb` e `rgba(r, g, b, a)`)."""
    visual = visual or VISUAL
    texto = re.sub(r"#([0-9a-fA-F]{6})\b", lambda m: "#%02x%02x%02x" % _trocar(*bytes.fromhex(m[1]), visual), texto)
    return re.sub(r"(rgba?\()(\d+), ?(\d+), ?(\d+)",
                  lambda m: m[1] + "%d, %d, %d" % _trocar(int(m[2]), int(m[3]), int(m[4]), visual), texto)


def imagem_de_fundo(visual=None):
    """Caminho da imagem do visual, ou `None` no luar."""
    visual = visual or VISUAL
    return _arquivo(visual.imagem) if visual.imagem in imagens() and visual.imagem != LUAR else None
