# -*- coding: utf-8 -*-
"""Seus mixes: playlists que o SIREN monta sozinho a partir de Músicas
Curtidas, por gênero, década e artista (o "Seus Mixes" do Spotify), mais
as Descobertas da semana, a lista de artistas novos que o ECHO monta toda
segunda (o "Descobertas da Semana" do Spotify).

Agrupar as próprias curtidas é organizar, não recomendar: fora as
Descobertas, que vêm prontas do ECHO, nenhuma faixa nova entra aqui. O gênero vem das
tags do Last.fm que o ECHO guarda (`/generos`), resumidas numa família
("Rock", "Sertanejo"...); o ano vem do Deezer (`capas`, com cache).

Os mixes ficam em `data/mixes.json`, separados de `playlists.json`: são
refeitos a cada mudança nas curtidas e não aceitam edição à mão.
`montar` é puro; `atualizar` faz rede e disco (chamar fora da interface)."""
import json
import os
import random
import time
from collections import Counter

from siren.core import playlists as playlists_mod
from siren.core.arquivos import gravar_json
from siren.core.retrospectiva import ARTISTAS_DESCONHECIDOS, RE_DECADA, TAGS_IGNORADAS
from siren.integrations import capas, echo_client

ARQUIVO_MIXES = "data/mixes.json"

MINIMO_GENERO = 15
MAXIMO_GENEROS = 8
MINIMO_DECADA = 15
MINIMO_ARTISTA = 8
MAXIMO_ARTISTAS = 10
ARTISTAS_POR_CONSULTA = 20  # o ECHO leva uns 12 s por lote de 20 artistas novos
TENTATIVAS_RADIO = 4  # pedidos ao ECHO por faixa que o rádio do mix precisa achar
ANOS_POR_GRAVACAO = 100  # a cada quantas faixas buscadas no Deezer os mixes são regravados
PAUSA_DEEZER_S = 0.2
NOME_DESCOBERTAS = "Descobertas da semana"
# O ECHO leva uns 3 minutos para montar a lista da semana: enquanto responde
# `gerando`, pergunta de novo a cada ESPERA_DESCOBERTAS_S, até TENTATIVAS_DESCOBERTAS vezes.
ESPERA_DESCOBERTAS_S = 20
TENTATIVAS_DESCOBERTAS = 15

# Família de cada tag do Last.fm. Cada tag do artista é testada em ordem e
# vale a primeira família cujo termo aparece nela; dentro da tag, a ordem
# desta lista decide ("pop punk" é Rock, "dance-pop" é Pop, "rap rock" é Rock).
FAMILIAS = [
    ("J-Pop e Anime", ("j-pop", "j-rock", "anime", "vocaloid", "k-pop")),
    ("Sertanejo", ("sertanejo",)),
    ("Rock", ("rock", "punk", "metal", "hardcore", "emo", "grunge", "screamo")),
    ("Hip-Hop", ("hip hop", "hip-hop", "rap", "trap")),
    ("Pop", ("pop",)),
    ("Eletrônica", ("house", "edm", "electro", "dance", "trance", "techno", "dubstep")),
    ("Reggae", ("reggae",)),
    ("Brasileiras", ("mpb", "pagode", "samba", "forró", "forro", "axé", "axe", "funk carioca", "bossa")),
    ("R&B e Soul", ("r&b", "rnb", "soul", "funk")),
    ("Country", ("country",)),
]


def familia(tags):
    """Família de gênero de um artista pelas tags do Last.fm, ou `None`."""
    for tag in tags or []:
        tag = tag.strip().lower()
        if tag in TAGS_IGNORADAS or RE_DECADA.match(tag):
            continue
        for nome, termos in FAMILIAS:
            if any(termo in tag for termo in termos):
                return nome
    return None


def _chave(faixa):
    return f"{faixa['artista'].strip().lower()}::{faixa['titulo'].strip().lower()}"


def nome_decada(ano):
    decada = ano // 10 * 10
    return f"Anos {decada % 100:02d}" if decada < 2000 else f"Anos {decada}"


def montar(curtidas, familias, anos, descobertas=None):
    """Lista de mixes `{"nome", "tipo", "faixas"}`: as Descobertas da semana
    (se houver), gêneros (do maior para o menor), décadas (em ordem) e
    artistas (do mais curtido). As faixas seguem a ordem inversa das
    curtidas, a mais recente primeiro. `descobertas`: faixas da semana do ECHO.
    `familias`: {artista em minúsculas: família ou ""}.
    `anos`: {"artista::título" em minúsculas: ano}."""
    faixas = list(reversed(curtidas))
    por_genero, por_decada, por_artista = {}, {}, {}
    for faixa in faixas:
        artista = faixa["artista"].strip().lower()
        genero = familias.get(artista)
        if genero:
            por_genero.setdefault(genero, []).append(faixa)
        ano = anos.get(_chave(faixa))
        if ano:
            por_decada.setdefault(ano // 10 * 10, []).append(faixa)
        if artista not in ARTISTAS_DESCONHECIDOS:
            por_artista.setdefault(artista, []).append(faixa)

    mixes = []
    if descobertas:
        mixes.append({"nome": NOME_DESCOBERTAS, "tipo": "descobertas", "faixas": list(descobertas)})
    generos = sorted(por_genero.items(), key=lambda item: -len(item[1]))
    for genero, lista in [g for g in generos if len(g[1]) >= MINIMO_GENERO][:MAXIMO_GENEROS]:
        mixes.append({"nome": f"Mix {genero}", "tipo": "genero", "faixas": lista})
    for decada in sorted(por_decada):
        if len(por_decada[decada]) >= MINIMO_DECADA:
            mixes.append({"nome": f"Mix {nome_decada(decada)}", "tipo": "decada", "faixas": por_decada[decada]})
    artistas = sorted(por_artista.values(), key=lambda lista: -len(lista))
    for lista in [a for a in artistas if len(a) >= MINIMO_ARTISTA][:MAXIMO_ARTISTAS]:
        nome = Counter(f["artista"] for f in lista).most_common(1)[0][0]  # a grafia mais usada
        mixes.append({"nome": f"Mix {nome}", "tipo": "artista", "faixas": lista, "capa": nome})
    _escolher_capas(mixes)
    return mixes


def _escolher_capas(mixes):
    """Capa de cada mix: a foto do artista com mais faixas nele, como nos
    mixes do Spotify. Os mixes de artista ficam com o próprio artista; os
    outros pegam o mais frequente que ainda não é capa de outro mix, para
    não repetir a mesma foto na fileira."""
    usados = {m["capa"].lower() for m in mixes if m.get("capa")}
    for mix in mixes:
        if mix.get("capa"):
            continue
        contagem = Counter(f["artista"] for f in mix["faixas"]
                           if f["artista"].strip().lower() not in ARTISTAS_DESCONHECIDOS)
        ordem = [nome for nome, _ in contagem.most_common()]
        livre = next((n for n in ordem if n.lower() not in usados), ordem[0] if ordem else None)
        mix["capa"] = livre
        if livre:
            usados.add(livre.lower())


def carregar():
    if not os.path.exists(ARQUIVO_MIXES):
        return {"familias": {}, "mixes": [], "descobertas": {}}
    try:
        with open(ARQUIVO_MIXES, encoding="utf-8") as f:
            dados = json.load(f)
    except (OSError, ValueError):
        return {"familias": {}, "mixes": [], "descobertas": {}}
    dados.setdefault("familias", {})
    dados.setdefault("descobertas", {})
    dados.setdefault("mixes", [])
    return dados


def listar():
    """`{"nome", "tipo", "quantidade", "capa"}` de cada mix (`capa`: artista da foto), na ordem de `montar`."""
    return [{"nome": m["nome"], "tipo": m["tipo"], "quantidade": len(m["faixas"]), "capa": m.get("capa")}
            for m in carregar()["mixes"]]


def e_mix(nome):
    return any(m["nome"] == nome for m in carregar()["mixes"])


def obter_faixas(nome):
    for mix in carregar()["mixes"]:
        if mix["nome"] == nome:
            return mix["faixas"]
    return []


def faixas_de(nome):
    """Faixas de uma playlist do usuário ou de um mix (a do usuário ganha
    se os nomes coincidirem), na ordem da tela (`playlists.ordenar`)."""
    if nome in playlists_mod.carregar():
        return playlists_mod.ordenar(nome, playlists_mod.obter_faixas(nome))
    return playlists_mod.ordenar(nome, obter_faixas(nome))


def _consultar_familias(artistas, familias, interrompido):
    """Pergunta ao ECHO as tags de quem ainda não tem família guardada.
    Artista que o ECHO não devolveu fica de fora e é pedido na próxima vez."""
    faltando = [a for a in artistas if a.strip().lower() not in familias]
    if not faltando or not echo_client.esta_disponivel():
        return False
    mudou = False
    for inicio in range(0, len(faltando), ARTISTAS_POR_CONSULTA):
        if interrompido():
            break
        lote = faltando[inicio:inicio + ARTISTAS_POR_CONSULTA]
        for nome, tags in echo_client.obter_generos(lote).items():
            familias[nome.strip().lower()] = familia(tags) or ""
            mudou = True
    return mudou


def _baixar_fotos(mixes, interrompido):
    for mix in mixes:
        if interrompido():
            return
        if mix.get("capa") and capas.foto_em_cache(mix["capa"]) is None:
            capas.foto_artista(mix["capa"])


def _gravar(curtidas, familias, anos, descobertas=None):
    descobertas = descobertas or {}
    mixes = montar(curtidas, familias, anos, descobertas.get("faixas"))
    gravar_json(ARQUIVO_MIXES, {"familias": familias, "mixes": mixes, "descobertas": descobertas})
    return mixes


def _pedir_descobertas(guardada):
    """(descobertas, gerando): a lista nova do ECHO quando ele tem faixas;
    senão a guardada. `gerando`: o ECHO ainda está montando a da semana."""
    resposta = echo_client.obter_descobertas()
    if resposta is None:
        return guardada, False
    faixas = [{"titulo": f["titulo"], "artista": f["artista"]}
              for f in resposta["faixas"] if f.get("titulo") and f.get("artista")]
    descobertas = {"semana": resposta.get("semana"), "faixas": faixas} if faixas else guardada
    return descobertas, bool(resposta.get("gerando"))


def _esperar_descobertas(guardada, interrompido):
    """Pergunta de novo enquanto o ECHO monta a lista. Devolve a lista nova
    ou `None` se ela não chegou (ECHO caiu, demorou demais ou interrompido)."""
    for _ in range(TENTATIVAS_DESCOBERTAS):
        for _ in range(ESPERA_DESCOBERTAS_S):
            if interrompido():
                return None
            time.sleep(1)
        descobertas, gerando = _pedir_descobertas(guardada)
        if not gerando:
            return descobertas if descobertas != guardada else None
    return None


def atualizar(interrompido=lambda: False, ao_parcial=None):
    """Refaz os mixes. Grava logo com o que já se sabe (`ao_parcial` é
    chamado a cada gravação intermediária), depois busca os gêneros que
    faltam no ECHO e os anos no Deezer (a primeira vez leva uns 15 minutos
    para 800 faixas), regravando a cada `ANOS_POR_GRAVACAO` faixas. Devolve a lista final de mixes."""
    curtidas = playlists_mod.obter_faixas(playlists_mod.NOME_PLAYLIST_CURTIDAS)
    guardado = carregar()
    familias = guardado["familias"]
    descobertas, gerando = _pedir_descobertas(guardado["descobertas"])
    anos, faltando = capas.anos_conhecidos(curtidas)
    mixes = _gravar(curtidas, familias, anos, descobertas)
    if ao_parcial:
        ao_parcial()

    artistas = list(dict.fromkeys(f["artista"] for f in curtidas))
    if _consultar_familias(artistas, familias, interrompido):
        mixes = _gravar(curtidas, familias, anos, descobertas)
    _baixar_fotos(mixes, interrompido)
    if ao_parcial:
        ao_parcial()

    buscadas = 0
    for faixa in faltando:
        if interrompido():
            break
        capas.info_faixa(faixa["titulo"], faixa["artista"])
        buscadas += 1
        time.sleep(PAUSA_DEEZER_S)
        if buscadas % ANOS_POR_GRAVACAO == 0 or buscadas == len(faltando):
            anos, _ = capas.anos_conhecidos(curtidas)
            mixes = _gravar(curtidas, familias, anos, descobertas)
            _baixar_fotos(mixes, interrompido)
            if ao_parcial:
                ao_parcial()

    nova = _esperar_descobertas(descobertas, interrompido) if gerando else None
    if nova is not None:
        mixes = _gravar(curtidas, familias, anos, nova)
        _baixar_fotos(mixes, interrompido)
        if ao_parcial:
            ao_parcial()
    return mixes


# ---------------- rádio do mix ----------------
# Quando as curtidas de um mix acabam (ou no botão "Sem curtidas"), o mix
# segue com faixas que você ainda não votou, do mesmo estilo. Quem sugere é
# o ECHO; aqui só se escolhe a semente e se confere o estilo do que veio.


def obter_mix(nome):
    return next((m for m in carregar()["mixes"] if m["nome"] == nome), None)


def _familia_de(artista, familias):
    chave = artista.strip().lower()
    if chave not in familias:
        tags = echo_client.obter_generos([artista]).get(chave)
        familias[chave] = familia(tags) if tags is not None else None
    return familias[chave]


def combina(mix, faixa, familias):
    """A faixa é do estilo do mix? Gênero pelas tags que vêm na sugestão
    do ECHO ou, sem elas, pela família do artista; década pelo ano do Deezer; artista
    pelo nome. Sem saber o gênero ou o ano, fica de fora."""
    if mix["tipo"] == "descobertas":
        return True
    if mix["tipo"] == "artista":
        return faixa["artista"].strip().lower() == (mix.get("capa") or "").strip().lower()
    if mix["tipo"] == "genero":
        genero = familia(faixa["generos"]) if faixa.get("generos") else _familia_de(faixa["artista"], familias)
        return genero == mix["nome"].removeprefix("Mix ")
    info = capas.info_faixa(faixa["titulo"], faixa["artista"])
    ano = info and info.get("ano")
    return bool(ano) and f"Mix {nome_decada(ano)}" == mix["nome"]


def sugerir_radio(nome, excluidos, quantidade, interrompido=lambda: False):
    """Até `quantidade` faixas sem voto no estilo do mix `nome`. Mix de
    artista começa pelas populares dele no ECHO e segue pelas mais tocadas
    no Deezer (o ECHO só conhece 10); depois (e nos outros
    mixes) cada pedido parte de uma curtida sorteada do mix, para não
    derivar para longe do estilo como o Caos encadeado."""
    mix = obter_mix(nome)
    if mix is None:
        return []
    excluir = set(excluidos) | set(playlists_mod.votos_locais())
    familias = dict(carregar()["familias"])
    achadas = []

    def aceitar(faixa):
        chave = _chave(faixa)
        if chave in excluir:
            return
        excluir.add(chave)
        if combina(mix, faixa, familias):
            achadas.append({"titulo": faixa["titulo"], "artista": faixa["artista"]})

    if mix["tipo"] == "artista":
        populares = (echo_client.obter_artista(mix["capa"]) or {}).get("populares") or []
        for fonte in (populares, None):
            for faixa in fonte if fonte is not None else capas.top_do_artista(mix["capa"]):
                if len(achadas) >= quantidade or interrompido():
                    return achadas
                if faixa.get("titulo") and faixa.get("artista"):
                    aceitar(faixa)
    for _ in range(quantidade * TENTATIVAS_RADIO):
        if len(achadas) >= quantidade or interrompido():
            break
        semente = random.choice(mix["faixas"])
        faixa = echo_client.sugerir_proxima(semente["artista"], semente["titulo"], excluidos=sorted(excluir))
        if faixa is None:
            break  # ECHO fora do ar ou sem nada novo: não adianta insistir
        aceitar(faixa)
    return achadas
