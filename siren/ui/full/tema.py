# -*- coding: utf-8 -*-
"""Temas do Modo Completo: imagem de fundo na janela inteira e os azuis do
SIREN trocados pelas cores do tema, como na Aparência do Wallpaper Engine.
Tema pronto não se edita: o usuário cria os dele em `aparencia.py`, a partir
de um pronto. `troca_tema.py` muda o que já está na tela.

As imagens ficam em `data/temas/`, fora do repositório: são artes de
terceiros. Sem o arquivo, o tema vale só com as cores."""
import colorsys
import hashlib
import os
import re
from collections import namedtuple
from datetime import date, timedelta

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QImage, QImageReader, QLinearGradient, QPainter, QPixmap

from siren.core import config as config_mod

PASTA_FUNDOS = "data/temas"
IMPORTADAS = "importadas"  # subpasta com as imagens trazidas pelo usuário
LARGURA_IMPORTADA = 1920
# Imagem importada mais clara que isto (0 a 255) é escurecida, para os textos
# continuarem legíveis: brilho médio e brilho das partes mais claras.
MEDIA_MAXIMA, CLARO_MAXIMO = 26, 110
NOME_NOVO = "Meu tema"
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


def proxima_epoca(dia):
    """Nome e primeiro dia ("5/2") da próxima época depois de `dia`."""
    inicio, chave = min((datas[0], chave) for chave in TEMAS for ano in (dia.year, dia.year + 1)
                        if (datas := periodo(chave, ano)) and datas[0] > dia)
    return TEMAS[chave].nome, f"{inicio.day}/{inicio.month}"


def meus(config):
    """Os temas criados pelo usuário, por chave ("meu_1")."""
    salvos = config.get("meus_temas")
    if not isinstance(salvos, dict):
        return {}
    return {c: dict(m) for c, m in salvos.items() if isinstance(m, dict) and isinstance(m.get("nome"), str)}


def nome_de(config, chave):
    return meus(config)[chave]["nome"] if chave in meus(config) else TEMAS[chave].nome if chave in TEMAS else "Normal"


def chave_nova(config):
    return f"meu_{max((int(c[4:]) for c in meus(config) if c[4:].isdigit()), default=0) + 1}"


def nome_livre(config, nome, chave=None):
    """`nome` sem repetir o de outro tema do usuário: "Praia", "Praia 2"."""
    nome = nome.strip() or NOME_NOVO
    usados = {m["nome"].casefold() for c, m in meus(config).items() if c != chave}
    numero, livre = 2, nome
    while livre.casefold() in usados:
        livre, numero = f"{nome} {numero}", numero + 1
    return livre


def novo_tema(config):
    """Rascunho igual ao tema do ano todo: do pronto vem a base; de um tema do
    usuário, a cópia dele."""
    chave = fixo(config)
    return {**meus(config).get(chave, {"base": chave}), "nome": nome_livre(config, NOME_NOVO)}


def converter_ajustes(config):
    """Até a 0.31.0, as cores mudadas ficavam no próprio tema pronto
    ("tema_ajustes"); cada um deles vira um tema do usuário. Devolve se mudou."""
    antigos = config.pop("tema_ajustes", None)
    convertidos = False
    for chave, ajuste in (antigos.items() if isinstance(antigos, dict) else ()):
        if not isinstance(ajuste, dict) or not ajuste or (chave != NORMAL and chave not in TEMAS):
            continue
        nova = chave_nova(config)
        meu = {**ajuste, "base": chave, "nome": nome_livre(config, f"{nome_de(config, chave)} personalizado")}
        em_uso_antes, sazonal = fixo(config), sazonal_ligado(config)
        config["meus_temas"] = {**meus(config), nova: meu}
        if em_uso_antes == chave:
            config["tema"], config["tema_sazonal"] = nova, sazonal
        convertidos = True
    return convertidos


def fixo(config):
    """O tema do ano todo, escolhido pelo usuário."""
    return config["tema"] if config["tema"] in TEMAS or config["tema"] in meus(config) else NORMAL


def sazonal_ligado(config):
    """Sem escolha salva, vale a opção de antes da 0.28.0: o "automatico" era
    o sazonal ligado, e um tema fixo, desligado."""
    ligado = config.get("tema_sazonal")
    return config["tema"] not in (*TEMAS, *meus(config), NORMAL) if ligado is None else bool(ligado)


def em_uso(config, dia):
    """Chave do tema: o da época, com os sazonais ligados, ou o do ano todo."""
    epoca = da_epoca(dia) if sazonal_ligado(config) else NORMAL
    return epoca if epoca != NORMAL else fixo(config)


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
    """As imagens que podem ficar no fundo: as importadas, o luar e as dos temas."""
    pasta = os.path.join(PASTA_FUNDOS, IMPORTADAS)
    arquivos = sorted(os.listdir(pasta)) if os.path.isdir(pasta) else []
    importadas = {f"{IMPORTADAS}/{a[:-4]}": a[:-4].rpartition("-")[0] for a in arquivos if a.endswith(".png")}
    return {**importadas, LUAR: "Luar", **{c: t.nome for c, t in TEMAS.items() if os.path.isfile(_arquivo(c))}}


def importar_imagem(caminho):
    """Copia a imagem para o SIREN, no tamanho da tela e escura o bastante para
    os textos. Devolve a chave dela em `imagens()`, ou `None` se não abrir."""
    leitor = QImageReader(caminho)
    leitor.setAutoTransform(True)  # foto de celular vem deitada
    leitor.setDecideFormatFromContent(True)
    imagem = leitor.read()
    if imagem.isNull():
        return None
    if imagem.width() > LARGURA_IMPORTADA:
        imagem = imagem.scaledToWidth(LARGURA_IMPORTADA, Qt.SmoothTransformation)
    fundo = QImage(imagem.size(), QImage.Format_RGB32)
    fundo.fill(Qt.black)
    pintor = QPainter(fundo)
    pintor.setOpacity(_brilho_que_cabe(imagem))
    pintor.drawImage(0, 0, imagem)
    pintor.end()
    nome = re.sub(r"[^\w ]+", " ", os.path.splitext(os.path.basename(caminho))[0]).strip()[:40] or "Imagem"
    with open(caminho, "rb") as f:
        chave = f"{IMPORTADAS}/{nome}-{hashlib.sha256(f.read()).hexdigest()[:8]}"
    os.makedirs(os.path.join(PASTA_FUNDOS, IMPORTADAS), exist_ok=True)
    return chave if fundo.save(_arquivo(chave)) else None


def fundo_da_janela(imagem, tamanho, inteira):
    """`imagem` (QPixmap) em `tamanho`, sem distorcer. A dos temas cobre a janela,
    presa no topo. A importada (`inteira`) aparece toda, e o que sobra dos
    lados é ela mesma desfocada."""
    cobrindo = imagem.scaled(tamanho, Qt.KeepAspectRatioByExpanding, Qt.SmoothTransformation)
    fundo = cobrindo.copy((cobrindo.width() - tamanho.width()) // 2, 0, tamanho.width(), tamanho.height())
    if not inteira:
        return fundo
    toda = imagem.scaled(tamanho, Qt.KeepAspectRatio, Qt.SmoothTransformation)
    x, y = (tamanho.width() - toda.width()) // 2, (tamanho.height() - toda.height()) // 2
    if not x and not y:
        return toda
    for largura in (24, 160):  # encolher e ampliar em dois passos desfoca sem deixar quadrados
        fundo = fundo.scaledToWidth(largura, Qt.SmoothTransformation)
    fundo = fundo.scaled(tamanho, Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
    pintor = QPainter(fundo)
    pintor.drawPixmap(x, y, _bordas_suaves(toda, na_horizontal=x > 0))
    pintor.end()
    return fundo


def _bordas_suaves(imagem, na_horizontal):
    """As duas bordas que encostam no desfoque somem aos poucos, sem emenda."""
    suave = QPixmap(imagem.size())
    suave.fill(Qt.transparent)
    mascara = QLinearGradient(0, 0, imagem.width() if na_horizontal else 0, 0 if na_horizontal else imagem.height())
    for ponto, alfa in ((0, 0), (0.04, 255), (0.96, 255), (1, 0)):
        mascara.setColorAt(ponto, QColor(0, 0, 0, alfa))
    pintor = QPainter(suave)
    pintor.drawPixmap(0, 0, imagem)
    pintor.setCompositionMode(QPainter.CompositionMode_DestinationIn)
    pintor.fillRect(suave.rect(), mascara)
    pintor.end()
    return suave


def _brilho_que_cabe(imagem):
    """De 0 a 1: quanto do brilho fica. Arte já escura passa inteira."""
    amostra = imagem.scaled(48, 48, Qt.IgnoreAspectRatio, Qt.SmoothTransformation).convertToFormat(QImage.Format_RGB32)
    tons = sorted(amostra.pixelColor(x, y).lightness() for x in range(48) for y in range(48))
    claros = tons[int(len(tons) * 0.97)]
    return min(1.0, MEDIA_MAXIMA / max(1, sum(tons) / len(tons)), CLARO_MAXIMO / max(1, claros))


def limpar_importadas(config):
    """Apaga as cópias importadas que nenhum tema do usuário usa."""
    usadas = {m.get("imagem") for m in meus(config).values()}
    for chave in imagens():
        if chave.startswith(IMPORTADAS + "/") and chave not in usadas:
            try:
                os.remove(_arquivo(chave))
            except OSError:
                pass  # fica para a próxima limpeza


def imagem_do_tema(chave):
    return chave if chave in imagens() else LUAR


def visual(config, chave):
    """Cores e imagem do tema `chave`; o do usuário parte da base dele."""
    ajuste = meus(config).get(chave, {})
    chave = ajuste.get("base", chave)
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


def _abrir():
    config = config_mod.carregar()
    if converter_ajustes(config):
        config_mod.salvar(config)
    definir(config)


_abrir()


def tem_paisagem():
    """O mar da Home é azul: só combina com o visual de sempre."""
    return VISUAL.fundo is None and VISUAL.imagem == LUAR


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


def imagem_inteira(visual=None):
    """A imagem trazida pelo usuário aparece inteira; a dos temas cobre a janela."""
    return (visual or VISUAL).imagem.startswith(IMPORTADAS + "/")


def imagem_de_fundo(visual=None):
    """Caminho da imagem do visual, ou `None` no luar."""
    visual = visual or VISUAL
    return _arquivo(visual.imagem) if visual.imagem in imagens() and visual.imagem != LUAR else None
