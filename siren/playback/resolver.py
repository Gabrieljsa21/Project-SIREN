# -*- coding: utf-8 -*-
"""Playback Resolver mínimo (docs/ARQUITETURA.md) - artista+título ->
yt-dlp -> 1 resultado -> ResolvedStream. Sem múltiplos provedores, cache ou
fallback nesta fase; o contrato (`ResolvedStream`) é o mesmo conceito usado
pelo Project ERIS (`eris/core/musica.py::_buscar_no_youtube`), cada
repositório com sua própria implementação (guardrail 2 - nenhum código
Python compartilhado entre os dois).

`extrair_resolved_stream` fica separado de `resolver_stream` de propósito -
é a parte pura (sem rede), testável sem depender do yt-dlp de verdade."""
import os
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from datetime import datetime
from typing import Optional

import yt_dlp

from siren.core.log_player import registrar

OPCOES_BASE = {
    "format": "bestaudio/best",
    "noplaylist": True,
    "default_search": "ytsearch1",
    "quiet": True,
    "no_warnings": True,
    # Sem forçar cliente do YouTube (2026-12-06): o `android`, fixo desde a
    # v1, passou a entregar só o formato 18 (vídeo 360p) e às vezes nada
    # ("Requested format is not available", várias por dia no log). Os
    # clientes padrão do yt-dlp entregam o áudio 251 nos mesmos vídeos.
}


class _SemSaida:
    """O yt-dlp escreve o erro no stderr mesmo com `quiet`, e o stderr vai
    para o log: cada erro saía duas vezes. A mensagem já chega pela exceção,
    que o SIREN registra."""

    def debug(self, msg):
        pass

    info = warning = error = debug


OPCOES_BASE["logger"] = _SemSaida()

_ID_NA_MENSAGEM = re.compile(r"\[youtube\] ([\w-]{11}):")

# URL de stream do YouTube expira - 5h é uma folga confortável pra qualquer
# sessão de escuta razoável sem precisar reagendar re-resolução no meio dela.
DURACAO_EXPIRACAO_SEGUNDOS = 5 * 60 * 60
RESULTADOS_PLANO_B = 5

# Desde 17/12/2026, uns 30% dos endereços que o YouTube entrega só liberam o
# começo do arquivo e respondem 403 ao MPV, que pede o arquivo inteiro.
# Reabrir o mesmo endereço nunca resolve; pedir outro, sim.
TENTATIVAS_DE_ENDERECO = 3
TEMPO_TESTE_ENDERECO = 5
# Insistir enquanto o YouTube desconfia de robô só prolonga o bloqueio.
PAUSA_APOS_BLOQUEIO = 60
_bloqueado_ate = 0.0


class _Desistir(Exception):
    """Nem o plano B deve ser tentado: o YouTube bloqueou os pedidos ou só
    entregou endereços com defeito."""


class _Robo(_Desistir):
    """O YouTube pediu para confirmar que não é um robô."""


@dataclass
class ResolvedStream:
    url: str
    title: str
    artist: str
    duration: Optional[float]
    thumbnail: Optional[str]
    source: str
    expires_at: float


def montar_query(titulo, artista):
    return f"{artista} {titulo}".strip()


def extrair_resolved_stream(info, titulo, artista):
    """Converte o dict cru do yt-dlp num `ResolvedStream` - `None` se a busca
    não achou nada tocável (nunca inventa uma faixa)."""
    if info is None:
        return None
    if "entries" in info:
        entradas = [e for e in info["entries"] if e]
        if not entradas:
            return None
        info = entradas[0]
    if not info.get("url"):
        return None
    return ResolvedStream(
        url=info["url"],
        title=titulo,
        artist=artista,
        duration=info.get("duration"),
        thumbnail=info.get("thumbnail"),
        source="youtube",
        expires_at=time.time() + DURACAO_EXPIRACAO_SEGUNDOS,
    )


def url_do_video(url_ou_id):
    """A busca devolve às vezes só o id do vídeo: completa o endereço."""
    if "://" in url_ou_id:
        return url_ou_id
    return f"https://www.youtube.com/watch?v={url_ou_id}"


def endereco_liberado(info):
    """Faz o mesmo pedido do MPV (o arquivo inteiro) e fecha sem baixar.
    Só o 403 reprova: numa falha de rede, quem decide é o MPV."""
    url = info["url"]
    if not (urllib.parse.urlsplit(url).hostname or "").endswith(".googlevideo.com"):
        return True
    cabecalhos = {**(info.get("http_headers") or {}), "Range": "bytes=0-"}
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=cabecalhos), timeout=TEMPO_TESTE_ENDERECO):
            return True
    except urllib.error.HTTPError as e:
        return e.code != 403
    except Exception:
        return True


def _extrair(alvo, opcoes):
    """`extract_info` que para tudo quando o YouTube pede para confirmar que
    não é um robô."""
    try:
        with yt_dlp.YoutubeDL(opcoes) as ydl:
            return ydl.extract_info(alvo, download=False)
    except Exception as e:
        if "not a bot" in str(e):
            raise _Robo("o YouTube pediu confirmação de robô") from e
        raise


def _abrir(alvo, opcoes, titulo, artista):
    """Resolve `alvo` (busca ou vídeo) num endereço que o MPV consegue tocar.
    Endereço com defeito: repete o mesmo pedido. A busca não vira pedido
    direto do vídeo: com o YouTube desconfiado, a busca passou em 5 de 5 e o
    pedido direto caiu no aviso de robô em 4 de 5 (2026-12-24)."""
    for _ in range(TENTATIVAS_DE_ENDERECO):
        info = _extrair(alvo, opcoes)
        resolvido = extrair_resolved_stream(info, titulo, artista)
        if resolvido is None:
            return None
        if "entries" in info:
            info = next(e for e in info["entries"] if e)
        if endereco_liberado(info):
            return resolvido
        registrar(f"ENDEREÇO recusado pelo YouTube (403), pedindo outro: {artista} - {titulo}")
    raise _Desistir(f"{TENTATIVAS_DE_ENDERECO} endereços recusados")


def resolver_stream(titulo, artista, url=None):
    """Busca no YouTube (aceita "artista título" como texto livre) e devolve
    o `ResolvedStream` do primeiro resultado, ou `None` se a busca falhar ou
    não achar nada.

    `url`: vídeo exato (resultado clicado na tela Busca). Antes o clique
    mandava só título e canal, e uma nova pesquisa por texto podia tocar
    outro vídeo. Se esse vídeo não tocar, cai na pesquisa por texto."""
    global _bloqueado_ate
    if time.monotonic() < _bloqueado_ate:
        return None
    try:
        return _resolver(titulo, artista, url)
    except _Desistir as e:
        if isinstance(e, _Robo):
            _bloqueado_ate = time.monotonic() + PAUSA_APOS_BLOQUEIO
        registrar(f"DESISTIU de \"{artista} - {titulo}\": {e}")
        return None


def _resolver(titulo, artista, url):
    opcoes = _opcoes_busca()
    falhos = set()  # vídeos que já falharam: o plano B não tenta de novo
    if url:
        try:
            resolvido = _abrir(url_do_video(url), opcoes, titulo, artista)
        except _Robo:
            resolvido = None  # a busca por texto costuma passar
        except _Desistir:
            raise
        except Exception as e:
            registrar(f"ERRO do yt-dlp ao abrir {url} (\"{artista} - {titulo}\"): {e}")
            falhos.update(_ID_NA_MENSAGEM.findall(str(e)))
            resolvido = None
        if resolvido is not None:
            return resolvido
    query = montar_query(titulo, artista)
    try:
        resolvido = _abrir(query, opcoes, titulo, artista)
    except _Desistir:
        raise
    except Exception as e:
        registrar(f"ERRO do yt-dlp ao resolver \"{artista} - {titulo}\": {e}")
        falhos.update(_ID_NA_MENSAGEM.findall(str(e)))
        resolvido = None
    if resolvido is None:
        resolvido = _resolver_pelos_proximos_resultados(query, opcoes, titulo, artista, falhos)
    return resolvido


def _resolver_pelos_proximos_resultados(query, opcoes, titulo, artista, falhos=()):
    """Plano B quando o 1º resultado não toca (2026-10-06, log real: vídeo
    com restrição de idade, ou busca do YouTube que volta vazia - "Frejat
    Por você" não acha nada lá, só no YouTube Music): lista os próximos
    resultados das duas buscas sem abrir nenhum e tenta um por um até achar
    um tocável. `falhos`: ids que já falharam na 1ª tentativa (antes o plano
    B abria o mesmo vídeo com restrição de idade de novo, 2026-12-07)."""
    for url in _candidatos(query, opcoes, falhos):
        try:
            resolvido = _abrir(url, opcoes, titulo, artista)
        except _Desistir:
            raise
        except Exception as e:
            registrar(f"ERRO do yt-dlp no plano B ({url}) de \"{artista} - {titulo}\": {e}")
            continue
        if resolvido is not None:
            return resolvido
    return None


def _candidatos(query, opcoes, falhos=()):
    opcoes_lista = dict(opcoes)
    opcoes_lista.update({"extract_flat": "in_playlist", "skip_download": True, "playlistend": RESULTADOS_PLANO_B})
    buscas = [
        f"ytsearch{RESULTADOS_PLANO_B}:{query}",
        f"https://music.youtube.com/search?q={urllib.parse.quote(query)}#songs",
    ]
    vistos = set(falhos)
    for busca in buscas:
        try:
            with yt_dlp.YoutubeDL(opcoes_lista) as ydl:
                lista = ydl.extract_info(busca, download=False)
        except Exception as e:
            registrar(f"ERRO do yt-dlp ao listar resultados ({busca}): {e}")
            continue
        for entrada in ((lista or {}).get("entries") or [])[:RESULTADOS_PLANO_B]:
            url = entrada and (entrada.get("url") or entrada.get("id"))
            if url and entrada.get("id") not in vistos:
                vistos.add(entrada.get("id"))
                yield url


def extrair_resultados_busca(info):
    """Converte a resposta de ``ytsearch`` em faixas exibíveis na Busca.

    A reprodução resolve o stream novamente só quando o usuário escolhe um
    resultado; a pesquisa não abre nem baixa áudio antecipadamente. A data
    que vem aqui é a aproximada do YouTube ("há 2 anos"), trocada pela exata
    quando `detalhes_video` responde.
    """
    resultados = []
    for entrada in (info or {}).get("entries") or []:
        if not entrada or not entrada.get("title"):
            continue
        canal = entrada.get("channel") or entrada.get("uploader")
        artista = entrada.get("artist") or canal or "Artista desconhecido"
        resultados.append({
            "titulo": entrada["title"],
            "artista": artista,
            "duracao": entrada.get("duration"),
            "canal": canal,
            "visualizacoes": entrada.get("view_count"),
            "data": entrada.get("timestamp"),
            "url": entrada.get("url") or entrada.get("id"),
        })
    return resultados


def _opcoes_busca():
    opcoes = dict(OPCOES_BASE)
    cookies = os.getenv("YOUTUBE_COOKIES_FILE")
    if cookies and os.path.exists(cookies):
        opcoes["cookiefile"] = cookies
    return opcoes


def buscar_faixas(texto, limite=5):
    """Pesquisa faixas diretamente no YouTube, sem depender do ECHO."""
    texto = texto.strip()
    if not texto:
        return []
    limite = max(1, min(20, int(limite)))
    opcoes = _opcoes_busca()
    opcoes.update({
        "extract_flat": "in_playlist",
        "skip_download": True,
        # Sem isso a busca não traz data nenhuma: o YouTube só manda o texto
        # "há 2 anos", que o yt-dlp converte numa data aproximada.
        "extractor_args": {"youtubetab": {"approximate_date": [""]}},
    })
    try:
        with yt_dlp.YoutubeDL(opcoes) as ydl:
            info = ydl.extract_info(f"ytsearch{limite}:{texto}", download=False)
    except Exception as e:
        registrar(f"ERRO do yt-dlp na busca \"{texto}\": {e}")
        return []
    return extrair_resultados_busca(info)


def extrair_detalhes_video(info):
    """Parte pura de `detalhes_video`: curtidas (`None` quando o canal
    esconde) e a data exata de publicação como timestamp."""
    info = info or {}
    data = info.get("timestamp")
    if data is None and info.get("upload_date"):
        try:
            data = datetime.strptime(info["upload_date"], "%Y%m%d").timestamp()
        except ValueError:
            data = None
    return {"curtidas": info.get("like_count"), "data": data}


def detalhes_video(url):
    """Abre a página do vídeo só pelos dados que a busca não traz (cerca de
    2 s por vídeo), sem resolver formato de áudio."""
    try:
        with yt_dlp.YoutubeDL(_opcoes_busca()) as ydl:
            info = ydl.extract_info(url, download=False, process=False)
    except Exception as e:
        registrar(f"ERRO do yt-dlp ao ler detalhes do vídeo ({url}): {e}")
        return {"curtidas": None, "data": None}
    return extrair_detalhes_video(info)


def stream_expirado(resolved_stream):
    return time.time() >= resolved_stream.expires_at


def dados_youtube(titulo, artista):
    """Visualizações, data, curtidas, canal, duração e endereço do vídeo que
    a reprodução tocaria (a mesma pesquisa "artista título"), para as listas
    das playlists mostrarem o mesmo que a Busca. `None` se não achou nada."""
    resultados = buscar_faixas(montar_query(titulo, artista), limite=1)
    if not resultados:
        return None
    video = resultados[0]
    dados = {chave: video.get(chave) for chave in ("visualizacoes", "data", "canal", "duracao", "url")}
    detalhes = detalhes_video(url_do_video(video["url"])) if video.get("url") else {}
    dados["curtidas"] = detalhes.get("curtidas")
    if detalhes.get("data"):
        dados["data"] = detalhes["data"]
    return dados
