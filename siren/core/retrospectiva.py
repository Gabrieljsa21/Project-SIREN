# -*- coding: utf-8 -*-
"""Retrospectiva do ano (no estilo da do Spotify), calculada do histórico
local de reprodução (`core/historico_local.py`).

Tempo ouvido de cada faixa: o campo `segundos` quando o player registrou
(desde a 0.6.0); nas entradas mais antigas, estimado pelo intervalo até a
faixa seguinte, limitado pela duração conhecida da faixa
(`core/cache_faixas.py`). Sem nenhuma das duas, conta uma duração típica."""
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta

from siren.core import cache_faixas as cache_faixas_mod
from siren.core import historico_local as historico_mod

DURACAO_TIPICA = 210  # segundos, para faixa sem duração conhecida
INTERVALO_MAXIMO = 2 * 3600  # acima disso entre duas faixas, a sessão já tinha acabado
MINIMO_PARA_CONTAR = 30  # segundos: faixa pulada antes disso soma minutos, mas não conta como ouvida
TOP = 5

MESES = ["Janeiro", "Fevereiro", "Março", "Abril", "Maio", "Junho", "Julho",
         "Agosto", "Setembro", "Outubro", "Novembro", "Dezembro"]

PERIODOS = [(0, 6, "madrugada"), (6, 12, "manhã"), (12, 18, "tarde"), (18, 24, "noite")]


def _quando(entrada):
    try:
        return datetime.fromisoformat(entrada["tocado_em"])
    except (KeyError, TypeError, ValueError):
        return None


def _duracao_cache(titulo, artista):
    try:
        return (cache_faixas_mod.obter(titulo, artista) or {}).get("duracao")
    except Exception:
        return None


def estimar_segundos(entradas, duracao=_duracao_cache):
    """Lista de segundos ouvidos, na ordem de `entradas` (já em ordem de
    tempo)."""
    resultado = []
    for i, entrada in enumerate(entradas):
        if entrada.get("segundos") is not None:
            resultado.append(int(entrada["segundos"]))
            continue
        total = duracao(entrada["titulo"], entrada["artista"])
        inicio = _quando(entrada)
        fim = _quando(entradas[i + 1]) if i + 1 < len(entradas) else None
        intervalo = (fim - inicio).total_seconds() if inicio and fim else None
        if intervalo is not None and 0 <= intervalo <= INTERVALO_MAXIMO:
            resultado.append(int(min(intervalo, total or DURACAO_TIPICA)))
        else:
            resultado.append(int(total or DURACAO_TIPICA))
    return resultado


def anos_disponiveis(historico=None):
    historico = historico_mod.carregar() if historico is None else historico
    return sorted({q.year for q in map(_quando, historico) if q}, reverse=True)


def _maior_sequencia(dias):
    """Maior número de dias seguidos com música."""
    melhor = atual = 0
    anterior = None
    for dia in sorted(dias):
        atual = atual + 1 if anterior and dia - anterior == timedelta(days=1) else 1
        melhor = max(melhor, atual)
        anterior = dia
    return melhor


def _periodo(hora):
    return next(nome for inicio, fim, nome in PERIODOS if inicio <= hora < fim)


def _perfil(r):
    """Um rótulo curto para o jeito de ouvir do ano."""
    plays = r["total_faixas"]
    madrugada = r["por_periodo"].get("madrugada", 0)
    top_artista = r["top_artistas"][0] if r["top_artistas"] else None
    if madrugada / plays >= 0.3:
        return "Coruja", "Boa parte do seu ano tocou de madrugada."
    if top_artista and top_artista["faixas"] / plays >= 0.12:
        return "Fiel", f"Você sempre volta para {top_artista['nome']}."
    if r["artistas_distintos"] / plays >= 0.35:
        return "Explorador", f"{r['artistas_distintos']} artistas diferentes num ano só."
    if r["dia_recorde"] and r["dia_recorde"]["minutos"] >= 240:
        return "Maratonista", "Teve dia de música do começo ao fim."
    return "Eclético", "Um pouco de tudo, sem pressa."


def calcular(ano, historico=None, duracao=_duracao_cache):
    """Resumo do ano, ou `None` se nada tocou nele."""
    historico = historico_mod.carregar() if historico is None else historico
    entradas = sorted((e for e in historico if _quando(e)), key=_quando)
    segundos = estimar_segundos(entradas, duracao)
    do_ano = [(e, s) for e, s in zip(entradas, segundos) if _quando(e).year == ano]
    if not do_ano:
        return None

    por_artista = defaultdict(lambda: {"faixas": 0, "segundos": 0})
    por_faixa = defaultdict(lambda: {"faixas": 0, "segundos": 0})
    nomes = {}
    por_mes = [0] * 12
    por_dia = Counter()
    por_hora = Counter()
    por_periodo = Counter()
    por_origem = Counter()
    ouvidas = 0
    for entrada, seg in do_ano:
        quando = _quando(entrada)
        artista = entrada["artista"].strip()
        chave_artista = artista.lower()
        chave_faixa = (chave_artista, entrada["titulo"].strip().lower())
        nomes.setdefault(chave_artista, artista)
        nomes.setdefault(chave_faixa, (entrada["titulo"].strip(), artista))
        ouvida = seg >= MINIMO_PARA_CONTAR
        for alvo in (por_artista[chave_artista], por_faixa[chave_faixa]):
            alvo["faixas"] += ouvida
            alvo["segundos"] += seg
        por_mes[quando.month - 1] += seg
        por_dia[quando.date()] += seg
        if ouvida:
            ouvidas += 1
            por_hora[quando.hour] += 1
            por_periodo[_periodo(quando.hour)] += 1
            por_origem[(entrada.get("origem") or "outra").split(":")[0]] += 1
    if not ouvidas:
        return None

    def ordenar(tabela):
        """Pelo tempo ouvido, como no Spotify: faixa pulada não sobe no ranking."""
        return sorted(tabela.items(), key=lambda kv: (kv[1]["segundos"], kv[1]["faixas"]), reverse=True)

    top_artistas = [
        {"nome": nomes[chave], "faixas": v["faixas"], "minutos": v["segundos"] // 60}
        for chave, v in ordenar(por_artista)[:TOP]
    ]
    top_faixas = [
        {"titulo": nomes[chave][0], "artista": nomes[chave][1], "faixas": v["faixas"], "minutos": v["segundos"] // 60}
        for chave, v in ordenar(por_faixa)[:TOP]
    ]
    mes_top = max(range(12), key=lambda m: por_mes[m])
    dia_recorde, seg_recorde = por_dia.most_common(1)[0]
    hora_pico = por_hora.most_common(1)[0][0]

    resultado = {
        "ano": ano,
        "total_faixas": ouvidas,
        "minutos": sum(s for _e, s in do_ano) // 60,
        "artistas_distintos": len(por_artista),
        "faixas_distintas": len(por_faixa),
        "dias_com_musica": len(por_dia),
        "maior_sequencia": _maior_sequencia(por_dia),
        "top_artistas": top_artistas,
        "top_faixas": top_faixas,
        "minutos_por_mes": [s // 60 for s in por_mes],
        "mes_top": {"nome": MESES[mes_top], "minutos": por_mes[mes_top] // 60},
        "dia_recorde": {"data": dia_recorde, "minutos": seg_recorde // 60},
        "hora_pico": hora_pico,
        "periodo_pico": _periodo(hora_pico),
        "por_periodo": dict(por_periodo),
        "por_origem": dict(por_origem),
        "primeira_faixa": {"titulo": do_ano[0][0]["titulo"], "artista": do_ano[0][0]["artista"],
                           "data": _quando(do_ano[0][0]).date()},
    }
    resultado["perfil"], resultado["perfil_texto"] = _perfil(resultado)
    return resultado


def faixas_mais_tocadas(ano, limite=50, historico=None, duracao=_duracao_cache):
    """Para tocar ou salvar como playlist ("Top 2026"), na mesma ordem do
    ranking da tela (tempo ouvido)."""
    historico = historico_mod.carregar() if historico is None else historico
    entradas = sorted((e for e in historico if _quando(e)), key=_quando)
    tempo = Counter()
    nomes = {}
    for entrada, seg in zip(entradas, estimar_segundos(entradas, duracao)):
        if _quando(entrada).year != ano:
            continue
        chave = (entrada["artista"].strip().lower(), entrada["titulo"].strip().lower())
        tempo[chave] += seg
        nomes.setdefault(chave, {"titulo": entrada["titulo"].strip(), "artista": entrada["artista"].strip()})
    return [nomes[chave] for chave, _s in tempo.most_common(limite)]


def formatar_data(dia):
    if isinstance(dia, date):
        return f"{dia.day} de {MESES[dia.month - 1].lower()}"
    return str(dia)
