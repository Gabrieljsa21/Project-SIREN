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
from datetime import date, timedelta

from PySide6.QtGui import QColor

from siren.core import config as config_mod

PASTA_FUNDOS = "data/temas"
NORMAL, LUAR = "normal", "luar"
# Brilho do destaque escolhido pelo usuário, em relação ao azul original:
# claro demais esconde o texto branco dos botões; escuro demais some no fundo.
LUZ_DO_AZUL, LUZ_MINIMA, LUZ_MAXIMA = 0.598, 0.65, 1.1

# `fundo` e `destaque`: matiz (0 a 360) e saturação (0 a 1). `luz`: quanto do
# brilho do azul original o destaque mantém. `inicio` e `fim`: mês e dia, ou
# dias contados da Páscoa nas festas móveis; sem eles, o tema não tem época.
Tema = namedtuple("Tema", "nome fundo destaque luz inicio fim", defaults=(None, None))
# O que está na tela: `fundo` e `destaque` em `None` mantêm os azuis originais.
Visual = namedtuple("Visual", "fundo destaque luz imagem")
TEMAS = {
    "aniversario": Tema("Aniversário", (262, 0.18), (232, 0.58), 1.0),
    "aurora": Tema("Aurora", (214, 0.35), (160, 0.50), 0.80),
    "cerejeira": Tema("Cerejeira", (206, 0.30), (346, 0.46), 0.98),
    "chuva": Tema("Chuva", (205, 0.22), (210, 0.38), 0.90),
    "constelacoes": Tema("Constelações", (214, 0.38), (216, 0.56), 1.0),
    "cyberpunk": Tema("Cyberpunk", (262, 0.30), (314, 0.62), 0.95),
    "espaco": Tema("Espaço", (240, 0.20), (252, 0.72), 1.0),
    "fantasia": Tema("Fantasia", (240, 0.08), (44, 0.34), 0.80),
    "floresta": Tema("Floresta", (140, 0.16), (128, 0.32), 0.80),
    "mar": Tema("Fundo do mar", (184, 0.35), (184, 0.55), 0.78),
    "gaia": Tema("GAIA", (216, 0.42), (204, 0.62), 0.92),
    "gatos": Tema("Gatos", (236, 0.16), (262, 0.38), 0.98),
    "japao": Tema("Japão", (232, 0.14), (354, 0.50), 0.92),
    "pixel": Tema("Pixel art", (216, 0.34), (176, 0.42), 0.80),
    "synthwave": Tema("Synthwave", (274, 0.26), (330, 0.72), 0.98),
    "vinil": Tema("Vinil", (240, 0.05), (40, 0.55), 0.82),
    "carnaval": Tema("Carnaval", (308, 0.24), (308, 0.56), 0.92, -51, -47),
    "sao_patricio": Tema("São Patrício", (128, 0.18), (130, 0.42), 0.76, (3, 17), (3, 17)),
    "pascoa": Tema("Páscoa", (160, 0.18), (164, 0.42), 0.80, -7, 0),
    "namorados": Tema("Namorados", (348, 0.28), (347, 0.74), 0.94, (6, 5), (6, 12)),
    "junina": Tema("Festa Junina", (208, 0.26), (24, 0.80), 0.84, (6, 13), (6, 30)),
    "rock": Tema("Dia do Rock", (240, 0.04), (358, 0.66), 0.95, (7, 13), (7, 13)),
    "primavera": Tema("Primavera", (194, 0.26), (284, 0.42), 1.0, (9, 22), (9, 30)),
    "halloween": Tema("Halloween", (240, 0.10), (14, 1.0), 0.86, (10, 24), (10, 31)),
    "natal": Tema("Natal", (207, 0.40), (200, 0.36), 0.92, (12, 1), (12, 26)),
    "ano_novo": Tema("Ano Novo", (228, 0.22), (42, 0.62), 0.86, (12, 27), (1, 2)),
}


def pascoa(ano):
    """Domingo de Páscoa (algoritmo de Meeus, Jones e Butcher)."""
    a, (b, c) = ano % 19, divmod(ano, 100)
    h = (19 * a + b - b // 4 - (b - (b + 8) // 25 + 1) // 3 + 15) % 30
    i = (32 + 2 * (b % 4) + 2 * (c // 4) - h - c % 4) % 7
    mes, dia = divmod(h + i - 7 * ((a + 11 * h + 22 * i) // 451) + 114, 31)
    return date(ano, mes, dia + 1)


def periodo(chave, ano):
    """Primeiro e último dia da época que começa em `ano`; `None` no tema sem época."""
    tema = TEMAS[chave]
    if tema.inicio is None:
        return None
    inicio, fim = (pascoa(ano) + timedelta(m) if isinstance(m, int) else date(ano, *m) for m in (tema.inicio, tema.fim))
    return inicio, fim if fim >= inicio else fim.replace(year=ano + 1)


def _epoca(dia):
    """Tema da época em `dia` e o último dia dela."""
    for ano in (dia.year, dia.year - 1):  # o Ano Novo atravessa a virada
        for chave in TEMAS:
            datas = periodo(chave, ano)
            if datas and datas[0] <= dia <= datas[1]:
                return chave, datas[1]
    return NORMAL, None


def da_epoca(dia):
    return _epoca(dia)[0]


def fim_da_epoca(dia):
    fim = _epoca(dia)[1]
    return f"{fim.day}/{fim.month}"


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
