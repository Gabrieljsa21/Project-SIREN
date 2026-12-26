# -*- coding: utf-8 -*-
"""Retrospectiva do ano (no estilo da do Spotify), calculada do histórico
local de reprodução (`core/historico_local.py`).

Tempo ouvido de cada faixa: o campo `segundos` quando o player registrou
(desde a 0.6.0); nas entradas mais antigas, estimado pelo intervalo até a
faixa seguinte, limitado pela duração conhecida da faixa
(`core/cache_faixas.py`). Sem nenhuma das duas, conta uma duração típica.

Entradas com `sem_hora` (escutas antigas trazidas do ECHO, só com o dia)
contam em tudo, menos no horário de pico. Canais de AMV (os artistas da
playlist "AMVs") e "Desconhecido" contam nos minutos e nas músicas, mas
ficam fora do ranking de artistas: o canal não é quem canta.

Os rankings (artistas, músicas, top 50 e gênero) contam só o que você
escolheu ou curtiu (0.9.1): faixa vinda de busca, playlist ou tela de artista,
ou faixa do Caos (ou trazida do ECHO, 0.12.1) que está em Músicas Curtidas. O Caos era 94% do tempo
ouvido e enchia o ranking de artista que você nunca curtiu. Minutos, mês,
horário e perfil continuam contando tudo o que tocou."""
import re
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta

from siren.core import cache_faixas as cache_faixas_mod
from siren.core import formato
from siren.core import historico_local as historico_mod
from siren.core import playlists as playlists_mod

DURACAO_TIPICA = 210  # segundos, para faixa sem duração conhecida
INTERVALO_MAXIMO = 2 * 3600  # acima disso entre duas faixas, a sessão já tinha acabado
MINIMO_PARA_CONTAR = 30  # segundos: faixa pulada antes disso soma minutos, mas não conta como ouvida
TOP = 5
DIAS_MARCANTES = 5
FAIXAS_PARA_ALBUM = 100  # faixas mais ouvidas que vão ao Deezer buscar álbum e ano
IDADE_DO_GOSTO = 17  # o gosto musical se forma por volta dessa idade (o "pico de reminiscência")
FAIXAS_PARA_PARADAS = 50
MINIMO_PARA_ERA = 0.3  # fração dos minutos com ano conhecido para o slide da era aparecer

MESES = ["Janeiro", "Fevereiro", "Março", "Abril", "Maio", "Junho", "Julho",
         "Agosto", "Setembro", "Outubro", "Novembro", "Dezembro"]

PERIODOS = [(0, 6, "madrugada"), (6, 12, "manhã"), (12, 18, "tarde"), (18, 24, "noite")]

PLAYLIST_AMVS = "AMVs"
ARTISTAS_DESCONHECIDOS = {"desconhecido", "amv"}

# Tags do Last.fm que não são gênero.
TAGS_IGNORADAS = {
    "seen live", "favorites", "favourite", "favorite", "female vocalists", "male vocalists",
    "female vocalist", "male vocalist", "under 2000 listeners", "beautiful", "awesome", "love",
    "brazil", "brazilian", "british", "american", "japanese", "korean", "usa", "uk",
}
RE_DECADA = re.compile(r"^\d0s$|^\d{4}s?$")
PESOS_TAG = (1.0, 0.6, 0.35)  # a primeira tag do artista pesa mais que as seguintes


def ano_em_destaque(hoje=None):
    """Ano que a tela Início destaca: o atual em dezembro, o anterior em
    janeiro; `None` no resto do ano."""
    hoje = hoje or date.today()
    if hoje.month == 12:
        return hoje.year
    if hoje.month == 1:
        return hoje.year - 1
    return None


def artistas_sem_ranking():
    """Canais de AMV (artistas da playlist "AMVs") e artista desconhecido,
    em minúsculas."""
    try:
        canais = {f["artista"].strip().lower() for f in playlists_mod.obter_faixas(PLAYLIST_AMVS)}
    except Exception:
        canais = set()
    return canais | ARTISTAS_DESCONHECIDOS


def faixas_curtidas():
    """(artista, título) em minúsculas de Músicas Curtidas."""
    try:
        return {(f["artista"].strip().lower(), f["titulo"].strip().lower())
                for f in playlists_mod.obter_faixas(playlists_mod.NOME_PLAYLIST_CURTIDAS)}
    except Exception:
        return set()


def escolhida(entrada, curtidas):
    """Entra no ranking: veio de uma escolha sua, ou você curtiu. Caos e as
    escutas trazidas do ECHO (que não dizem se foram escolhidas) só entram
    curtidas."""
    origem = entrada.get("origem") or ""
    if not (origem.startswith("caos") or origem == "echo"):
        return True
    return (entrada["artista"].strip().lower(), entrada["titulo"].strip().lower()) in curtidas


def top_generos(minutos_por_artista, generos_por_artista, limite=TOP):
    """Gêneros mais ouvidos, ponderados pelos minutos de cada artista.
    `generos_por_artista`: {nome em minúsculas: [tags do Last.fm]}.
    Devolve [{"nome", "fatia"}], com a fatia em fração de 0 a 1."""
    peso = Counter()
    for nome, minutos in minutos_por_artista.items():
        tags = [t.strip().lower() for t in generos_por_artista.get(nome.lower(), [])
                if t.strip().lower() not in TAGS_IGNORADAS and not RE_DECADA.match(t.strip().lower())]
        for tag, fator in zip(tags, PESOS_TAG):
            peso[tag] += minutos * fator
    total = sum(peso.values())
    if not total:
        return []
    return [{"nome": nome, "fatia": valor / total} for nome, valor in peso.most_common(limite)]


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


def meses_disponiveis(ano, historico=None):
    """Meses do ano (1 a 12) com alguma música, em ordem."""
    historico = historico_mod.carregar() if historico is None else historico
    return sorted({q.month for q in map(_quando, historico) if q and q.year == ano})


def _no_periodo(entrada, ano, mes):
    quando = _quando(entrada)
    return quando.year == ano and mes in (None, quando.month)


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
    if madrugada / max(1, sum(r["por_periodo"].values())) >= 0.3:
        return "Coruja", "Boa parte do seu ano tocou de madrugada."
    if r["taxa_pulos"] is not None and r["taxa_pulos"] >= 0.4:
        return "Exigente", f"Você pulou {r['taxa_pulos']:.0%} do que tocou."
    if r["repeticao"] >= 4:
        return "Repetidor", f"Cada música tocou {formato.numero(r['repeticao'], 1)} vezes, em média."
    if top_artista and top_artista["faixas"] / plays >= 0.12:
        return "Fiel", f"Você sempre volta para {top_artista['nome']}."
    if r["artistas_distintos"] / plays >= 0.35:
        return "Explorador", f"{formato.numero(r['artistas_distintos'])} artistas diferentes num ano só."
    if r["dia_recorde"] and r["dia_recorde"]["minutos"] >= 240:
        return "Maratonista", "Teve dia de música do começo ao fim."
    return "Eclético", "Um pouco de tudo, sem pressa."


def _fa(artista, do_ano, curtidas):
    """Você e o artista do ano: o que o Spotify mostra no cartão de fã."""
    alvo = artista.strip().lower()
    dias, meses, faixas = Counter(), Counter(), Counter()
    plays, primeira = 0, None
    for entrada, seg in do_ano:
        if entrada["artista"].strip().lower() != alvo or not escolhida(entrada, curtidas):
            continue
        quando = _quando(entrada)
        primeira = primeira or quando.date()
        plays += seg >= MINIMO_PARA_CONTAR
        dias[quando.date()] += seg
        meses[quando.month - 1] += seg
        faixas[entrada["titulo"].strip()] += seg
    if not plays:
        return None
    return {
        "nome": artista,
        "plays": plays,
        "dias": len(dias),
        "primeira_vez": primeira,
        "mes_pico": MESES[meses.most_common(1)[0][0]],
        "faixa_favorita": faixas.most_common(1)[0][0],
    }


def top_albuns(minutos_por_faixa, info, limite=TOP):
    """Álbuns mais ouvidos. `info`: {(título, artista): {"album", "ano"}}
    (de `capas.info_faixa`). Devolve [{"album", "artista", "minutos",
    "faixa"}], com `faixa` a mais ouvida dele (para a capa)."""
    albuns = {}
    for faixa in minutos_por_faixa:
        dados = info.get((faixa["titulo"], faixa["artista"]))
        if not dados or not dados.get("album"):
            continue
        chave = (dados["album"].strip().lower(), faixa["artista"].strip().lower())
        album = albuns.setdefault(chave, {"album": dados["album"], "artista": faixa["artista"],
                                          "minutos": 0, "faixa": faixa})
        album["minutos"] += faixa["minutos"]
    return sorted(albuns.values(), key=lambda a: a["minutos"], reverse=True)[:limite]


def era_musical(minutos_por_faixa, info):
    """Década de lançamento que mais tocou, pesada pelos minutos: a "idade
    musical" do Spotify sem a comparação com outros ouvintes. `None` se
    menos de `MINIMO_PARA_ERA` dos minutos tem ano conhecido."""
    por_decada = Counter()
    anos = []
    for faixa in minutos_por_faixa:
        ano = (info.get((faixa["titulo"], faixa["artista"])) or {}).get("ano")
        if ano and faixa["minutos"]:
            por_decada[ano // 10 * 10] += faixa["minutos"]
            anos.append((ano, faixa["minutos"]))
    total = sum(f["minutos"] for f in minutos_por_faixa)
    conhecido = sum(por_decada.values())
    if not total or conhecido / total < MINIMO_PARA_ERA:
        return None
    anos.sort()
    meio, acumulado = conhecido / 2, 0
    mediano = anos[-1][0]
    for ano, minutos in anos:
        acumulado += minutos
        if acumulado >= meio:
            mediano = ano
            break
    decada, minutos = por_decada.most_common(1)[0]
    return {
        "decada": decada,
        "fatia": minutos / conhecido,
        "ano_mediano": mediano,
        "por_decada": sorted(por_decada.items()),
    }


def idade_musical(era, ano, nascimento=None):
    """Idade de quem ouve o que você ouviu: o gosto se forma por volta dos
    `IDADE_DO_GOSTO` anos, então quem ouve música de `ano_mediano` "tem"
    `ano - ano_mediano + IDADE_DO_GOSTO` anos. Com o ano de nascimento,
    traz também a idade de verdade para comparar."""
    musical = ano - era["ano_mediano"] + IDADE_DO_GOSTO
    return {"musical": musical, "real": ano - nascimento if nascimento else None}


def comparar_paradas(minutos_por_faixa, hits_br, hits_global, chave):
    """Quantas das suas mais ouvidas já entraram no top 200 semanal do
    Spotify. `chave(faixa)`: (artista, título) normalizados, como em
    `hits_*`. Devolve {"total", "br": [faixas], "global": [faixas]}."""
    faixas = minutos_por_faixa[:FAIXAS_PARA_PARADAS]
    return {
        "total": len(faixas),
        "br": [f for f in faixas if chave(f) in hits_br],
        "global": [f for f in faixas if chave(f) in hits_global],
    }


def linha_do_tempo(historico=None, duracao=_duracao_cache):
    """A "Time Machine": um resumo por ano, do mais antigo ao mais novo.
    Só faz sentido com dois anos ou mais de histórico."""
    historico = historico_mod.carregar() if historico is None else historico
    anos = sorted(anos_disponiveis(historico))
    if len(anos) < 2:
        return []
    sem_ranking, curtidas = artistas_sem_ranking(), faixas_curtidas()
    resumo = []
    for ano in anos:
        r = calcular(ano, historico, duracao, sem_ranking, curtidas)
        if r:
            resumo.append({
                "ano": ano,
                "minutos": r["minutos"],
                "artista": r["top_artistas"][0]["nome"] if r["top_artistas"] else None,
                "faixa": r["top_faixas"][0]["titulo"] if r["top_faixas"] else None,
                "perfil": r["perfil"],
            })
    return resumo


def calcular(ano, historico=None, duracao=_duracao_cache, sem_ranking=None, curtidas=None, mes=None):
    """Resumo do ano, ou só do `mes` (1 a 12), ou `None` se nada tocou nele. `sem_ranking`: artistas
    (em minúsculas) que ficam fora do ranking de artistas; por padrão,
    `artistas_sem_ranking()`. `curtidas`: (artista, título) em minúsculas que
    contam no ranking mesmo vindo do Caos; por padrão, `faixas_curtidas()`."""
    historico = historico_mod.carregar() if historico is None else historico
    sem_ranking = artistas_sem_ranking() if sem_ranking is None else sem_ranking
    curtidas = faixas_curtidas() if curtidas is None else curtidas
    entradas = sorted((e for e in historico if _quando(e)), key=_quando)
    segundos = estimar_segundos(entradas, duracao)
    do_ano = [(e, s) for e, s in zip(entradas, segundos) if _no_periodo(e, ano, mes)]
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
    por_playlist = defaultdict(lambda: {"faixas": 0, "segundos": 0})
    faixa_do_dia = defaultdict(Counter)
    registradas = puladas = 0
    artistas_vistos = set()
    faixas_vistas = set()
    ouvidas = 0
    for entrada, seg in do_ano:
        quando = _quando(entrada)
        artista = entrada["artista"].strip()
        chave_artista = artista.lower()
        chave_faixa = (chave_artista, entrada["titulo"].strip().lower())
        nomes.setdefault(chave_artista, artista)
        nomes.setdefault(chave_faixa, (entrada["titulo"].strip(), artista))
        ouvida = seg >= MINIMO_PARA_CONTAR
        artistas_vistos.add(chave_artista)
        faixas_vistas.add(chave_faixa)
        alvos = []
        if escolhida(entrada, curtidas):
            alvos.append(por_faixa[chave_faixa])
            if chave_artista not in sem_ranking:
                alvos.append(por_artista[chave_artista])
        for alvo in alvos:
            alvo["faixas"] += ouvida
            alvo["segundos"] += seg
        por_mes[quando.month - 1] += seg
        por_dia[quando.date()] += seg
        faixa_do_dia[quando.date()][chave_faixa] += seg
        if entrada.get("segundos") is not None:  # estimado não diz se pulou
            registradas += 1
            puladas += not ouvida
        origem = entrada.get("origem") or ""
        if origem.startswith("playlist:"):
            playlist = por_playlist[origem.split(":", 1)[1]]
            playlist["faixas"] += ouvida
            playlist["segundos"] += seg
        if ouvida:
            ouvidas += 1
            por_origem[(entrada.get("origem") or "outra").split(":")[0]] += 1
            if not entrada.get("sem_hora"):
                por_hora[quando.hour] += 1
                por_periodo[_periodo(quando.hour)] += 1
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
    hora_pico = por_hora.most_common(1)[0][0] if por_hora else None
    dias_marcantes = [
        {"data": dia, "minutos": seg // 60, "faixa": {"titulo": nomes[faixa_do_dia[dia].most_common(1)[0][0]][0],
                                                      "artista": nomes[faixa_do_dia[dia].most_common(1)[0][0]][1]}}
        for dia, seg in por_dia.most_common(DIAS_MARCANTES)
    ]
    top_playlists = [
        {"nome": nome, "faixas": v["faixas"], "minutos": v["segundos"] // 60}
        for nome, v in ordenar(por_playlist)[:TOP] if v["faixas"]
    ]

    resultado = {
        "ano": ano,
        "mes": mes,
        "total_faixas": ouvidas,
        "minutos": sum(s for _e, s in do_ano) // 60,
        "artistas_distintos": len(artistas_vistos),
        "faixas_distintas": len(faixas_vistas),
        "dias_com_musica": len(por_dia),
        "maior_sequencia": _maior_sequencia(por_dia),
        "top_artistas": top_artistas,
        "top_faixas": top_faixas,
        "minutos_por_mes": [s // 60 for s in por_mes],
        "mes_top": {"nome": MESES[mes_top], "minutos": por_mes[mes_top] // 60},
        "dia_recorde": {"data": dia_recorde, "minutos": seg_recorde // 60},
        "minutos_por_artista": {nomes[chave]: v["segundos"] // 60 for chave, v in por_artista.items()},
        "hora_pico": hora_pico,
        "faixas_por_hora": [por_hora[h] for h in range(24)],
        "dias_marcantes": dias_marcantes,
        "top_playlists": top_playlists,
        "taxa_pulos": puladas / registradas if registradas >= 20 else None,
        "repeticao": ouvidas / max(1, len(faixas_vistas)),
        "minutos_por_faixa": [
            {"titulo": nomes[chave][0], "artista": nomes[chave][1], "faixas": v["faixas"],
             "minutos": v["segundos"] // 60}
            for chave, v in ordenar(por_faixa)[:FAIXAS_PARA_ALBUM]
        ],
        "fa": _fa(top_artistas[0]["nome"], do_ano, curtidas) if top_artistas else None,
        "periodo_pico": _periodo(hora_pico) if hora_pico is not None else None,
        "por_periodo": dict(por_periodo),
        "por_origem": dict(por_origem),
        "primeira_faixa": {"titulo": do_ano[0][0]["titulo"], "artista": do_ano[0][0]["artista"],
                           "data": _quando(do_ano[0][0]).date()},
    }
    resultado["perfil"], resultado["perfil_texto"] = _perfil(resultado)
    return resultado


def faixas_mais_tocadas(ano, limite=50, historico=None, duracao=_duracao_cache, curtidas=None, mes=None):
    """Para tocar ou salvar como playlist ("Top 2026"), na mesma ordem e
    com a mesma regra do ranking da tela."""
    historico = historico_mod.carregar() if historico is None else historico
    curtidas = faixas_curtidas() if curtidas is None else curtidas
    entradas = sorted((e for e in historico if _quando(e)), key=_quando)
    tempo = Counter()
    nomes = {}
    for entrada, seg in zip(entradas, estimar_segundos(entradas, duracao)):
        if not _no_periodo(entrada, ano, mes) or not escolhida(entrada, curtidas):
            continue
        chave = (entrada["artista"].strip().lower(), entrada["titulo"].strip().lower())
        tempo[chave] += seg
        nomes.setdefault(chave, {"titulo": entrada["titulo"].strip(), "artista": entrada["artista"].strip()})
    return [nomes[chave] for chave, _s in tempo.most_common(limite)]


def formatar_data(dia):
    if isinstance(dia, date):
        return f"{dia.day} de {MESES[dia.month - 1].lower()}"
    return str(dia)
