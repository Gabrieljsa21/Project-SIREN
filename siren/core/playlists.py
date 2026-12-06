# -*- coding: utf-8 -*-
"""Playlists do SIREN (docs/ARQUITETURA.md) - criadas por você ou
pelo próprio SIREN a partir dos votos (Músicas Curtidas/Não Curtidas).
Salvas localmente; o ECHO nunca guarda playlist nenhuma (só sugere quais
faixas provavelmente combinam, nunca o que fica salvo de fato)."""
import os
import json
import shutil

from siren.core import cache_faixas as cache_faixas_mod
from siren.core import registro as registro_mod
from siren.core.arquivos import gravar_json

ARQUIVO_PLAYLISTS = "data/playlists.json"
ARQUIVO_ORDEM = "data/ordem_playlists.json"
# Coleção automática removida em 2026-09-25 (era um subconjunto de Músicas
# Curtidas: só as curtidas vindas do ECHO) - o nome fica só pra
# `remover_descobertas_legada` limpar o dado antigo.
NOME_LEGADO_DESCOBERTAS = "Descobertas do SIREN"
NOME_PLAYLIST_CURTIDAS = "Músicas Curtidas"
NOME_PLAYLIST_NAO_CURTIDAS = "Não Curtidas"
PLAYLISTS_DO_SISTEMA = {
    NOME_PLAYLIST_CURTIDAS,
    NOME_PLAYLIST_NAO_CURTIDAS,
}


def _track_id(titulo, artista):
    return f"{artista.strip().lower()}::{titulo.strip().lower()}"


def _caminho_backup():
    return ARQUIVO_PLAYLISTS + ".bak"


def _ler(caminho):
    with open(caminho, "r", encoding="utf-8") as f:
        return json.load(f)


def carregar():
    """Arquivo ilegível nunca vira "nenhuma playlist" (2026-10-13, achado
    real: Curtidas e Não Curtidas sumiram ao reiniciar). Antes, qualquer
    erro de leitura devolvia {} e o próximo voto gravava só a faixa nova por
    cima de tudo. Agora cai na cópia `.bak` do último arquivo bom."""
    if not os.path.exists(ARQUIVO_PLAYLISTS):
        return {}
    try:
        return _ler(ARQUIVO_PLAYLISTS)
    except Exception as erro:
        registro_mod.registrar(f"PLAYLISTS ilegível ({erro}), usando a cópia {_caminho_backup()}")
    try:
        return _ler(_caminho_backup())
    except Exception:
        return {}


def _salvar(playlists):
    """Grava num temporário e troca de uma vez (`os.replace`): fechar o SIREN
    no meio da gravação não deixa mais o arquivo pela metade. Depois, a
    versão nova é copiada para o `.bak` que `carregar` usa de reserva."""
    gravar_json(ARQUIVO_PLAYLISTS, playlists)
    shutil.copyfile(ARQUIVO_PLAYLISTS, _caminho_backup())


def listar():
    """Nome + quantidade de faixas de cada playlist, ordenado por nome - o
    suficiente pra montar o grid da tela de Playlists sem carregar as
    faixas inteiras de todas de uma vez."""
    playlists = carregar()
    return sorted(
        [{"nome": nome, "quantidade": len(faixas)} for nome, faixas in playlists.items()],
        key=lambda p: p["nome"].lower(),
    )


def obter_faixas(nome):
    return carregar().get(nome, [])


def criar(nome):
    playlists = carregar()
    if nome not in playlists:
        playlists[nome] = []
        _salvar(playlists)
    return playlists[nome]


def renomear(nome_atual, nome_novo):
    if nome_atual in PLAYLISTS_DO_SISTEMA or nome_novo in PLAYLISTS_DO_SISTEMA:
        return False
    playlists = carregar()
    if nome_atual not in playlists or nome_novo in playlists:
        return False
    playlists[nome_novo] = playlists.pop(nome_atual)
    _salvar(playlists)
    ordens = _ler_ordens()
    if nome_atual in ordens:
        ordens[nome_novo] = ordens.pop(nome_atual)
        gravar_json(ARQUIVO_ORDEM, ordens)
    return True


def excluir(nome):
    if nome in PLAYLISTS_DO_SISTEMA:
        return False
    playlists = carregar()
    if nome in playlists:
        del playlists[nome]
        _salvar(playlists)
        limpar_ordem(nome)
        return True
    return False


def adicionar_faixa(nome, titulo, artista):
    """Cria a playlist na hora se ainda não existir - "adicionar numa
    playlist que ainda não existe" não deveria ser um erro, o usuário só
    quer que a faixa entre lá. Nunca duplica a mesma faixa duas vezes na
    mesma playlist."""
    playlists = carregar()
    faixas = playlists.setdefault(nome, [])
    alvo = _track_id(titulo, artista)
    if not any(_track_id(f["titulo"], f["artista"]) == alvo for f in faixas):
        faixas.append({"titulo": titulo, "artista": artista})
        _salvar(playlists)
    return faixas


def remover_faixa(nome, titulo, artista):
    playlists = carregar()
    if nome not in playlists:
        return []
    alvo = _track_id(titulo, artista)
    restantes = [f for f in playlists[nome] if _track_id(f["titulo"], f["artista"]) != alvo]
    if len(restantes) != len(playlists[nome]):
        playlists[nome] = restantes
        _salvar(playlists)
    return restantes


# Proteção da sincronização: se mais votos que isso sumirem do ECHO de uma
# vez, é mais provável perda de dados no ECHO do que você tirando votos.
LIMITE_REMOCOES_SYNC = 20


def aplicar_votos_echo(aprovadas, desaprovadas, ignorar=(), remover_ausentes=False):
    """Traz os votos do ECHO para Músicas Curtidas/Não Curtidas de uma vez:
    lê e grava o arquivo uma vez só e mexe apenas nas faixas cujo voto local
    é diferente. `ignorar`: ids de faixas com voto local ainda a caminho do
    ECHO (fila de pendentes), que valem mais que o voto antigo dele.
    Devolve a lista das faixas que mudaram (vazia: nada gravado).

    `remover_ausentes` (2026-12-06): o voto local que não existe mais no
    ECHO sai das duas playlists (voto tirado pelo ERIS ou pela Gala). Só com
    as duas listas do ECHO lidas com sucesso, e nunca mais que
    `LIMITE_REMOCOES_SYNC` de uma vez.

    Roda a cada poucos minutos com o SIREN aberto (2026-12-04), para a
    curtida feita pela Gala ou pelo ERIS aparecer sem reabrir. Antes, cada
    faixa passava por `registrar_voto`, que relia o arquivo (200 KB) duas
    vezes por faixa."""
    playlists = carregar()
    locais = {}
    for nome, voto in ((NOME_PLAYLIST_NAO_CURTIDAS, "negativo"), (NOME_PLAYLIST_CURTIDAS, "positivo")):
        for faixa in playlists.get(nome, []):
            locais[_track_id(faixa["titulo"], faixa["artista"])] = voto
    ignorar = set(ignorar)
    mudaram = []
    for lista, voto in ((aprovadas, "positivo"), (desaprovadas, "negativo")):
        destino = NOME_PLAYLIST_CURTIDAS if voto == "positivo" else NOME_PLAYLIST_NAO_CURTIDAS
        oposta = NOME_PLAYLIST_NAO_CURTIDAS if voto == "positivo" else NOME_PLAYLIST_CURTIDAS
        for faixa in lista:
            titulo, artista = faixa.get("titulo"), faixa.get("artista")
            if not titulo or not artista:
                continue
            alvo = _track_id(titulo, artista)
            if alvo in ignorar or locais.get(alvo) == voto:
                continue
            playlists[oposta] = [f for f in playlists.get(oposta, []) if _track_id(f["titulo"], f["artista"]) != alvo]
            playlists.setdefault(destino, []).append({"titulo": titulo, "artista": artista})
            locais[alvo] = voto
            mudaram.append({"titulo": titulo, "artista": artista, "voto": voto})
    if remover_ausentes:
        no_echo = {_track_id(f.get("titulo") or "", f.get("artista") or "") for f in list(aprovadas) + list(desaprovadas)}
        ausentes = {k for k in locais if k not in no_echo and k not in ignorar}
        if len(ausentes) > LIMITE_REMOCOES_SYNC:
            registro_mod.registrar(f"VOTOS: {len(ausentes)} votos sumiram do ECHO de uma vez; nada removido")
        elif ausentes:
            for nome in (NOME_PLAYLIST_CURTIDAS, NOME_PLAYLIST_NAO_CURTIDAS):
                faixas = playlists.get(nome, [])
                for faixa in faixas:
                    if _track_id(faixa["titulo"], faixa["artista"]) in ausentes:
                        mudaram.append({"titulo": faixa["titulo"], "artista": faixa["artista"], "voto": None})
                playlists[nome] = [f for f in faixas if _track_id(f["titulo"], f["artista"]) not in ausentes]
    if mudaram:
        _salvar(playlists)
    return mudaram


def remover_descobertas_legada():
    """Apaga a antiga playlist automática "Descobertas do SIREN", se ainda
    existir no arquivo. Toda faixa dela já estava em Músicas Curtidas (só
    entrava lá quem recebia ❤️), então nada se perde. Idempotente."""
    playlists = carregar()
    if NOME_LEGADO_DESCOBERTAS in playlists:
        del playlists[NOME_LEGADO_DESCOBERTAS]
        _salvar(playlists)
        return True
    return False


def remover_voto(titulo, artista):
    """Tira a faixa das duas playlists de voto (clicar de novo no botão já
    marcado, 2026-10-12)."""
    remover_faixa(NOME_PLAYLIST_CURTIDAS, titulo, artista)
    remover_faixa(NOME_PLAYLIST_NAO_CURTIDAS, titulo, artista)


def votos_locais():
    """`{id da faixa: "positivo"|"negativo"}` a partir das duas playlists de
    voto, lidas uma vez só - pra marcar o voto de muitas faixas de uma vez
    (lista de uma playlist, 2026-10-14) sem varrer as coleções por faixa."""
    global _cache_votos
    assinatura = _assinatura_arquivo()
    if _cache_votos is not None and _cache_votos[0] == assinatura:
        return _cache_votos[1]
    playlists = carregar()
    votos = {}
    for nome, voto in ((NOME_PLAYLIST_NAO_CURTIDAS, "negativo"), (NOME_PLAYLIST_CURTIDAS, "positivo")):
        for faixa in playlists.get(nome, []):
            votos[_track_id(faixa["titulo"], faixa["artista"])] = voto
    _cache_votos = (assinatura, votos)
    return votos


# (assinatura do arquivo, votos): o arquivo passa de 200 KB e a consulta de
# voto acontece a cada faixa que toca e a cada linha de lista. Relido só
# quando o arquivo muda (inclusive por outro processo, na troca de modo).
_cache_votos = None


def _assinatura_arquivo():
    try:
        info = os.stat(ARQUIVO_PLAYLISTS)
        return (ARQUIVO_PLAYLISTS, info.st_mtime_ns, info.st_size)
    except OSError:
        return (ARQUIVO_PLAYLISTS, None, None)


def voto_local(titulo, artista, votos=None):
    """Voto de uma faixa pelas playlists locais (instantâneo, sem esperar o
    ECHO). Passe `votos` (de `votos_locais`) ao consultar várias faixas."""
    return (votos if votos is not None else votos_locais()).get(_track_id(titulo, artista))


def registrar_voto(titulo, artista, positivo):
    """Mantém os votos em duas playlists especiais e mutuamente exclusivas.

    Elas são persistidas no mesmo arquivo das playlists comuns para que toda
    a UI possa tratá-las como coleções normais, mas não podem ser excluídas.
    """
    destino = NOME_PLAYLIST_CURTIDAS if positivo else NOME_PLAYLIST_NAO_CURTIDAS
    oposta = NOME_PLAYLIST_NAO_CURTIDAS if positivo else NOME_PLAYLIST_CURTIDAS
    remover_faixa(oposta, titulo, artista)
    return adicionar_faixa(destino, titulo, artista)


# ---------------- ordem das faixas na tela ----------------
# Padrão: mais visualizações no YouTube primeiro (sem o dado, no fim, na
# ordem original). Arrastar uma faixa grava a ordem da playlist inteira em
# `ordem_playlists.json`; faixa nova entra depois das ordenadas, pela regra
# padrão. Vale também para os mixes, que são refeitos sem perder a ordem.


def _ler_ordens():
    try:
        return _ler(ARQUIVO_ORDEM)
    except (OSError, ValueError):
        return {}


def tem_ordem(nome):
    return bool(_ler_ordens().get(nome))


def ordenar(nome, faixas):
    salva = {chave: i for i, chave in enumerate(_ler_ordens().get(nome) or [])}

    def visualizacoes(faixa):
        return cache_faixas_mod.dados_youtube(faixa["titulo"], faixa["artista"]).get("visualizacoes") or -1

    ordenadas = sorted((f for f in faixas if _track_id(f["titulo"], f["artista"]) in salva),
                       key=lambda f: salva[_track_id(f["titulo"], f["artista"])])
    resto = sorted((f for f in faixas if _track_id(f["titulo"], f["artista"]) not in salva),
                   key=lambda f: -visualizacoes(f))
    return ordenadas + resto


def salvar_ordem(nome, faixas):
    ordens = _ler_ordens()
    ordens[nome] = [_track_id(f["titulo"], f["artista"]) for f in faixas]
    gravar_json(ARQUIVO_ORDEM, ordens)


def limpar_ordem(nome):
    ordens = _ler_ordens()
    if ordens.pop(nome, None) is not None:
        gravar_json(ARQUIVO_ORDEM, ordens)
