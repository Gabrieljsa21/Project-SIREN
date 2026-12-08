# -*- coding: utf-8 -*-
"""Álbuns de Sua Biblioteca (2026-12-08): montados do que você ouviu,
curtiu e pôs em playlists, não de um scanner de arquivos (o SIREN só tem os
arquivos baixados).

O álbum de cada música vem do Deezer (`capas.info_faixa`, que prefere o
álbum original à coletânea), com o do ECHO (`cache_faixas`) na falta dele.
Conta como seu o álbum com pelo menos `MINIMO_FAIXAS` músicas diferentes:
uma música só é a faixa, não o disco. Do Caos e das escutas trazidas do
ECHO, só contam as curtidas (mesma regra do ranking da Retrospectiva)."""
import re
import unicodedata

from siren.core.retrospectiva import escolhida

MINIMO_FAIXAS = 2
# "(Deluxe Edition)", "[Remastered 2011]", " - Single": a mesma obra.
_COMPLEMENTO = re.compile(r"\s*[\(\[][^\)\]]*[\)\]]\s*|\s+-\s+.*$")


def _normalizar(texto):
    texto = unicodedata.normalize("NFKD", texto or "").encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "", texto)


def titulo_base(titulo):
    """Título do álbum sem complementos, para juntar edições."""
    return _normalizar(_COMPLEMENTO.sub(" ", titulo or "")) or _normalizar(titulo)


def montar(historico, curtidas, outras, info_album):
    """`historico`: entradas de `historico_local` (uma por vez que tocou).
    `curtidas`: faixas de Músicas Curtidas. `outras`: faixas das suas
    playlists. `info_album(titulo, artista)`: {"album", "ano"} ou `None`.

    Devolve [{"titulo", "artista", "ano", "faixas", "reproducoes",
    "curtidas", "faixa_capa"}], do mais tocado ao menos; `faixas` = músicas
    diferentes suas nele, `faixa_capa` = a mais tocada (para a capa)."""
    ids_curtidas = {(f["artista"].strip().lower(), f["titulo"].strip().lower()) for f in curtidas}
    albuns = {}
    tocadas = {}

    def album_de(faixa):
        info = info_album(faixa["titulo"], faixa["artista"])
        if not info or not info.get("album"):
            return None
        chave = (_normalizar(faixa["artista"]), titulo_base(info["album"]))
        album = albuns.setdefault(chave, {
            "titulo": info["album"], "artista": faixa["artista"], "ano": info.get("ano"),
            "faixas": set(), "reproducoes": 0, "curtidas": 0,
        })
        if len(info["album"]) < len(album["titulo"]):
            album["titulo"] = info["album"]  # "Meteora" em vez de "Meteora (Bonus Edition)"
        return album

    for entrada in historico:
        if not escolhida(entrada, ids_curtidas):
            continue
        album = album_de(entrada)
        if album is None:
            continue
        id_faixa = _normalizar(entrada["titulo"])
        album["faixas"].add(id_faixa)
        album["reproducoes"] += 1
        tocadas.setdefault(id(album), {}).setdefault(id_faixa, [entrada, 0])[1] += 1
    for faixa in curtidas:
        album = album_de(faixa)
        if album is not None:
            album["faixas"].add(_normalizar(faixa["titulo"]))
            album["curtidas"] += 1
            tocadas.setdefault(id(album), {}).setdefault(_normalizar(faixa["titulo"]), [faixa, 0])
    for faixa in outras:
        album = album_de(faixa)
        if album is not None:
            album["faixas"].add(_normalizar(faixa["titulo"]))
            tocadas.setdefault(id(album), {}).setdefault(_normalizar(faixa["titulo"]), [faixa, 0])

    resultado = []
    for album in albuns.values():
        if len(album["faixas"]) < MINIMO_FAIXAS:
            continue
        mais_tocada = max(tocadas[id(album)].values(), key=lambda par: par[1])[0]
        resultado.append({**album, "faixas": len(album["faixas"]),
                          "faixa_capa": {"titulo": mais_tocada["titulo"], "artista": mais_tocada["artista"]}})
    resultado.sort(key=lambda a: (a["reproducoes"], a["curtidas"], a["faixas"]), reverse=True)
    return resultado


def info_local(infos_deezer, obter_cache):
    """`info_album` sem rede: o que o Deezer já respondeu
    (`capas.infos_em_cache()`, chaves normalizadas como aqui) e, na falta, o
    álbum do ECHO guardado em `cache_faixas` (`obter_cache(titulo, artista)`)."""
    def info(titulo, artista):
        achado = infos_deezer.get((_normalizar(artista), _normalizar(titulo)))
        if achado:
            return achado
        entrada = obter_cache(titulo, artista) or {}
        return {"album": entrada["album"], "ano": None} if entrada.get("album") else None
    return info


def sem_album(historico, curtidas, outras, info_album):
    """Faixas diferentes ainda sem álbum conhecido, das mais tocadas às
    menos: o que vale perguntar ao Deezer primeiro."""
    contagem = {}
    for faixa in list(historico) + list(curtidas) + list(outras):
        chave = (_normalizar(faixa["artista"]), _normalizar(faixa["titulo"]))
        if chave in contagem:
            contagem[chave][1] += 1
        elif not info_album(faixa["titulo"], faixa["artista"]):
            contagem[chave] = [faixa, 1]
    return [faixa for faixa, _n in sorted(contagem.values(), key=lambda par: par[1], reverse=True)]
