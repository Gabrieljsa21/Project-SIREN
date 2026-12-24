# -*- coding: utf-8 -*-
"""Histórico local de reprodução do SIREN (docs/ARQUITETURA.md) - registra o
que REALMENTE tocou no player, independente do ECHO estar no ar.

Não confundir com `Project-ECHO/echo/core/historico.py` (outro repositório):
aquele é sobre RECOMENDAÇÃO (o que o ECHO sugeriu e quando, usado pro dedup
do Radar); este é sobre REPRODUÇÃO DE VERDADE no SIREN (inclusive faixas
escolhidas na Biblioteca ou na Busca, sem o ECHO ter participado).

Formato (0.8.0): JSON Lines, uma faixa por linha. Cada faixa nova é só
acrescentada ao fim do arquivo, e o tempo ouvido reescreve só a última
linha; antes o arquivo inteiro era regravado a cada faixa. Uma linha
cortada por queda de energia é ignorada na leitura, sem perder o resto.
O `historico_local.json` antigo é convertido na primeira leitura e fica
guardado como `historico_local.json.migrado`."""
import json
import os
import random
from datetime import date, datetime, timedelta

from siren.core.arquivos import gravar_texto

ARQUIVO_HISTORICO = "data/historico_local.jsonl"
ARQUIVO_LEGADO = "data/historico_local.json"
# A Retrospectiva precisa do ano inteiro. 60 mil entradas são uns três anos
# de escuta, perto de 8 MB.
LIMITE_PADRAO = 60000
DIAS_ESQUECIDA = 60
CURTIDAS_NOVAS = 20

_contagem = None  # linhas no arquivo, para cortar sem reler tudo a cada faixa


def _linha(entrada):
    return json.dumps(entrada, ensure_ascii=False) + "\n"


def _migrar_legado():
    if os.path.exists(ARQUIVO_HISTORICO) or not os.path.exists(ARQUIVO_LEGADO):
        return
    try:
        with open(ARQUIVO_LEGADO, "r", encoding="utf-8") as f:
            antigo = json.load(f)
    except (OSError, ValueError):
        return
    _salvar(antigo)
    os.replace(ARQUIVO_LEGADO, ARQUIVO_LEGADO + ".migrado")


def carregar():
    global _contagem
    _migrar_legado()
    if not os.path.exists(ARQUIVO_HISTORICO):
        _contagem = 0
        return []
    historico = []
    with open(ARQUIVO_HISTORICO, "r", encoding="utf-8", errors="replace") as f:
        for linha in f:
            try:
                entrada = json.loads(linha)
            except ValueError:
                continue  # linha cortada no meio de uma gravação
            if isinstance(entrada, dict):
                historico.append(entrada)
    _contagem = len(historico)
    return historico


def _salvar(historico):
    """Regrava o arquivo inteiro (corte do limite, importadores)."""
    global _contagem
    gravar_texto(ARQUIVO_HISTORICO, "".join(_linha(e) for e in historico))
    _contagem = len(historico)


def registrar(titulo, artista, origem="desconhecida", limite=LIMITE_PADRAO):
    """`origem`: de onde veio a faixa ("caos", "busca", "playlist:Treino",
    "redescoberta"...) - mesma etiqueta que aparece na Fila, útil pra
    entender de onde vêm as faixas mais tocadas. Corta as entradas mais
    ANTIGAS quando passa do limite - as recentes sempre ficam."""
    global _contagem
    if _contagem is None:
        carregar()
    entrada = {
        "titulo": titulo,
        "artista": artista,
        "origem": origem,
        "tocado_em": datetime.now().isoformat(timespec="seconds"),
    }
    os.makedirs(os.path.dirname(ARQUIVO_HISTORICO) or ".", exist_ok=True)
    with open(ARQUIVO_HISTORICO, "ab+") as f:
        f.seek(0, os.SEEK_END)
        if f.tell():
            f.seek(-1, os.SEEK_END)
            if f.read(1) != b"\n":
                f.write(b"\n")  # linha anterior cortada: a nova começa limpa
        f.write(_linha(entrada).encode("utf-8"))
    _contagem += 1
    if _contagem > limite:
        _salvar(carregar()[-limite:])


def registrar_segundos(titulo, artista, segundos):
    """Quanto da última faixa registrada foi ouvido (a Retrospectiva soma
    isto). Só mexe na última linha, e só se for a mesma faixa."""
    if not os.path.exists(ARQUIVO_HISTORICO):
        return
    with open(ARQUIVO_HISTORICO, "rb+") as f:
        f.seek(0, os.SEEK_END)
        fim = f.tell()
        inicio = max(0, fim - 4096)
        f.seek(inicio)
        bloco = f.read()
        corpo = bloco.rstrip(b"\n")
        corte = corpo.rfind(b"\n") + 1  # 0 se a última linha começa no bloco
        if corte == 0 and inicio > 0:
            return  # linha maior que o bloco: não acontece com faixas normais
        try:
            ultima = json.loads(corpo[corte:].decode("utf-8"))
        except ValueError:
            return
        if ultima.get("titulo") != titulo or ultima.get("artista") != artista:
            return
        ultima["segundos"] = max(0, int(round(segundos)))
        f.seek(inicio + corte)
        f.truncate()
        f.write(_linha(ultima).encode("utf-8"))


def obter_recentes(limite=20):
    return list(reversed(carregar()))[:limite]


def recentes_distintas(limite=20, historico=None):
    """As últimas faixas ouvidas, sem repetir, da mais recente para a mais antiga."""
    vistas, recentes = set(), []
    for entrada in reversed(carregar() if historico is None else historico):
        chave = (entrada["artista"].strip().lower(), entrada["titulo"].strip().lower())
        if chave not in vistas:
            vistas.add(chave)
            recentes.append({"titulo": entrada["titulo"], "artista": entrada["artista"]})
            if len(recentes) >= limite:
                break
    return recentes


def curtidas_esquecidas(curtidas, historico, hoje=None, limite=20):
    """Curtidas que não tocam há `DIAS_ESQUECIDA` dias ou mais. O sorteio
    muda uma vez por dia. As últimas curtidas da lista ficam de fora: podem
    ter sido votadas agora, sem tocar aqui."""
    hoje = hoje or date.today()
    corte = (hoje - timedelta(days=DIAS_ESQUECIDA)).isoformat()
    ouvidas = {(e["artista"].strip().lower(), e["titulo"].strip().lower())
               for e in historico if e.get("tocado_em", "") >= corte}
    esquecidas = [f for f in curtidas[:-CURTIDAS_NOVAS]
                  if (f["artista"].strip().lower(), f["titulo"].strip().lower()) not in ouvidas]
    return random.Random(hoje.toordinal()).sample(esquecidas, min(limite, len(esquecidas)))


def obter_artistas_mais_tocados(top_n=10):
    """Contagem simples de aparições por artista - alimenta a Biblioteca
    (ordenar por quanto você realmente ouve, não por ordem alfabética)."""
    contagem = {}
    for entrada in carregar():
        nome = entrada["artista"]
        contagem[nome] = contagem.get(nome, 0) + 1
    return sorted(contagem.items(), key=lambda kv: kv[1], reverse=True)[:top_n]
