# -*- coding: utf-8 -*-
"""Cliente HTTP pro Project ECHO (porta 8774, opcional - ver docs/ARQUITETURA.md
seção 2/8) - mesmo padrão de `assistant/integrations/echo_client.py` (GAIA):
toda chamada devolve sempre um valor usável (nunca deixa a exceção subir),
porque o SIREN precisa continuar funcionando com o ECHO desligado. Nenhuma
rota nova foi criada no ECHO pra isso - todas já existem, usadas hoje pelo
`/caos` do ERIS."""
import json
import os
import urllib.error
import urllib.parse
import urllib.request

URL_BASE = os.environ.get("ECHO_URL", "http://127.0.0.1:8774")
_TIMEOUT = 15

# Mesmo id fixo que `assistant/integrations/echo_client.py::DONO_DISCORD_ID`
# usa - SIREN é consumo pessoal (não social, como o Modo Música do ERIS), não
# precisa de um id por pessoa.
DONO_DISCORD_ID = "304469035607916545"


def _get(caminho, timeout=_TIMEOUT):
    try:
        with urllib.request.urlopen(URL_BASE + caminho, timeout=timeout) as resp:
            return json.loads(resp.read())
    except urllib.error.HTTPError as e:
        try:
            return json.loads(e.read())
        except Exception:
            return None
    except Exception:
        return None


def _post(caminho, corpo, timeout=_TIMEOUT):
    try:
        dados = json.dumps(corpo).encode("utf-8")
        req = urllib.request.Request(URL_BASE + caminho, data=dados, method="POST", headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read())
    except Exception:
        return None


def esta_disponivel():
    """True só quando o ECHO está rodando - guarda a camada opcional de
    inteligência (Caos/recomendação) atrás dessa checagem, nunca assume que
    o ECHO vai estar de pé."""
    return _get("/status") is not None


def sugerir_semente(excluidos=None, penalidades_sessao=None):
    """`/radar/semente` - primeira sugestão de uma sessão, sem faixa de
    partida (mesmo endpoint que o `/caos` do ERIS usa). Devolve
    `{"artista", "titulo", ...}` ou `None` se o ECHO não respondeu ou não
    achou nada de qualidade."""
    dados = _post("/radar/semente", {
        "discord_user_id": DONO_DISCORD_ID, "excluir": list(excluidos or []), "penalidades_sessao": penalidades_sessao,
    })
    if dados is None:
        return None
    return dados.get("semente")


def sugerir_proxima(artista_atual, titulo_atual, excluidos=None, penalidades_sessao=None):
    """`/radar/proxima` - continuação a partir da faixa tocando agora.

    `penalidades_sessao` (`{"artista::nome": vezes}`, 2026-09-26): quantas
    vezes cada artista já apareceu na sessão - o ECHO desconta do score pra
    não emendar o mesmo artista várias vezes (o bônus de "mesmo artista da
    faixa atual" se acumula quando a fila do Caos encadeia pedidos)."""
    dados = _post("/radar/proxima", {
        "discord_user_id": DONO_DISCORD_ID, "artista_atual": artista_atual, "titulo_atual": titulo_atual,
        "excluir": list(excluidos or []), "penalidades_sessao": penalidades_sessao,
    })
    if dados is None:
        return None
    return dados.get("proxima")


def enviar_feedback(artista, titulo, feedback, abrir_prova=True):
    """`/radar/feedback_ao_vivo` - 👍/👎 (sinal de treino do ECHO, seção 4 do
    docs/ARQUITETURA.md - NUNCA confundir com favoritar (★), que é local do
    SIREN e não passa por aqui). `feedback`: "positivo" ou "negativo".

    `abrir_prova=False` (importação de votos antigos, 2026-09-26): o 👎 só
    reduz a nota do artista no ECHO, sem abrir a regra das 5 chances."""
    return _post("/radar/feedback_ao_vivo", {
        "discord_user_id": DONO_DISCORD_ID, "artista": artista, "titulo": titulo, "feedback": feedback,
        "abrir_prova": abrir_prova,
    })


def enviar_feedback_passivo(artista, titulo, fracao_tocada, pulado, momento_do_skip=None):
    """`/radar/feedback_passivo` (2026-11-12) - quanto de cada faixa foi
    ouvido, pedido da sessão do ECHO: só o ERIS mandava, e o ajuste por
    faixa pulada cedo ou ouvida até o fim estava sem dado do SIREN.
    `fracao_tocada`: 0 a 1, ou `None` com a duração desconhecida.
    `momento_do_skip`: segundos em que foi pulada (`None` se acabou sozinha).
    Sinal fraco: o ECHO só mexe no perfil depois de vários sinais
    consistentes do mesmo artista. Devolve `{"ajustou_peso": bool}` ou
    `None` se o ECHO não respondeu (perder um é aceitável, não há fila)."""
    return _post("/radar/feedback_passivo", {
        "discord_user_id": DONO_DISCORD_ID, "artista": artista, "titulo": titulo,
        "fracao_tocada": fracao_tocada, "pulado": bool(pulado), "momento_do_skip": momento_do_skip,
    })


def remover_voto(artista, titulo):
    """`/radar/remover_voto` (2026-10-12) - clicar de novo no 👍/👎 já
    marcado: a faixa volta a não ter voto no ECHO, que desfaz o ajuste de
    gênero e a nota do artista."""
    return _post("/radar/remover_voto", {"discord_user_id": DONO_DISCORD_ID, "artista": artista, "titulo": titulo})


def obter_voto(artista, titulo):
    """`/perfil/voto` - devolve `"positivo"`/`"negativo"`/`None` se essa
    faixa já foi avaliada antes."""
    query = f"discord_user_id={DONO_DISCORD_ID}&titulo={urllib.parse.quote(titulo)}&artista={urllib.parse.quote(artista)}"
    dados = _get(f"/perfil/voto?{query}")
    return (dados or {}).get("voto")


def obter_info_faixa(artista, titulo):
    """`/faixa/info` (2026-09-26) - `{"album", "duracao"}` (segundos) pelo
    Last.fm; `None` se o ECHO não respondeu."""
    query = f"artista={urllib.parse.quote(artista)}&titulo={urllib.parse.quote(titulo)}"
    dados = _get(f"/faixa/info?{query}")
    if not dados or "erro" in dados:
        return None
    return {"album": dados.get("album"), "duracao": dados.get("duracao")}


def obter_artista(nome):
    """`/artista` (2026-09-26) - tela do artista: `{"nome", "nota",
    "estado", "curtidas", "descurtidas", "populares": [...]}`; `None` se o
    ECHO não respondeu."""
    query = f"discord_user_id={DONO_DISCORD_ID}&nome={urllib.parse.quote(nome)}"
    return _get(f"/artista?{query}")


def seguir_artista(nome):
    """Botão Seguir (2026-12-07): `/perfil/artista_favorito`, o artista passa
    a pesar a favor nas recomendações. `None` se o ECHO não respondeu."""
    return _post("/perfil/artista_favorito", {"discord_user_id": DONO_DISCORD_ID, "nome": nome})


def obter_generos(nomes):
    """`/generos` (ECHO 0.6.0) - tags do MusicBrainz de cada artista, para a
    Retrospectiva: `{nome em minúsculas: [tags]}`. `{}` se o ECHO não
    respondeu ou não tem a rota. Desde o ECHO 0.8.0 a resposta vem em até
    20 s; artista que não coube no prazo volta vazio e aparece numa chamada
    seguinte."""
    if not nomes:
        return {}
    dados = _get(f"/generos?artistas={urllib.parse.quote('|'.join(nomes))}", timeout=30)
    generos = (dados or {}).get("generos")
    return generos if isinstance(generos, dict) else {}


def obter_artistas():
    """`/perfil/artistas` (2026-09-26) - nota, estado e votos de cada
    artista; `None` se o ECHO não respondeu (a tela Artistas mostra só os
    dados locais)."""
    dados = _get(f"/perfil/artistas?discord_user_id={DONO_DISCORD_ID}")
    if dados is None or "artistas" not in dados:
        return None
    return dados["artistas"]


def obter_em_alta():
    """`/em_alta` (seção 3.3 do ECHO_SPEC) - músicas atualmente relevantes,
    sem filtrar por compatibilidade pessoal. Devolve sempre uma lista
    (vazia se o ECHO estiver fora do ar ou sem provedor configurado)."""
    dados = _get(f"/em_alta?discord_user_id={DONO_DISCORD_ID}")
    return (dados or {}).get("em_alta", [])


def obter_redescobertas(quantidade=3):
    """`/redescobertas` (seção 9 do ECHO_SPEC) - faixas aprovadas sem
    aparecer há muito tempo. Devolve sempre uma lista (vazia se o ECHO
    estiver fora do ar - esta rota nunca depende do provedor musical, só de
    dado local do ECHO, mas ainda depende do ECHO estar respondendo)."""
    dados = _get(f"/redescobertas?discord_user_id={DONO_DISCORD_ID}&quantidade={quantidade}")
    return (dados or {}).get("redescobertas", [])


def obter_descobertas():
    """`/descobertas` (ECHO 0.9.0): a lista da semana de artistas novos,
    `{"semana", "faixas", "gerando"?, "vencida"?}`. `None` com o ECHO fora."""
    dados = _get(f"/descobertas?discord_user_id={DONO_DISCORD_ID}")
    return dados if isinstance(dados, dict) and "faixas" in dados else None


def obter_aprovados():
    """`/perfil/aprovados` - faixas com 👍 desse `discord_user_id`, MESMO
    ID que o Modo Música do ERIS usa quando é o dono na call (2026-09-06,
    pedido do usuário: "não consegue já importar as músicas que gostei e
    não gostei que coloquei enquanto ouvia pelo Discord?") - voto dado lá
    já é O MESMO perfil do ECHO que o SIREN consulta, `core/importar_
    votos_echo.py` usa isso pra semear favoritos/playlist/histórico locais
    do SIREN. Devolve sempre uma lista (vazia se o ECHO estiver fora do ar)."""
    dados = _get(f"/perfil/aprovados?discord_user_id={DONO_DISCORD_ID}")
    return (dados or {}).get("aprovadas", [])


def obter_votos():
    """`(aprovadas, desaprovadas)` do ECHO, ou None se qualquer uma das duas
    falhar. Diferente de `obter_aprovados`, aqui "ECHO fora do ar" não vira
    lista vazia: a sincronização tira do SIREN o voto que sumiu do ECHO, e
    uma lista vazia por falha apagaria todos."""
    aprovadas = _get(f"/perfil/aprovados?discord_user_id={DONO_DISCORD_ID}")
    desaprovadas = _get(f"/perfil/desaprovados?discord_user_id={DONO_DISCORD_ID}")
    if not isinstance(aprovadas, dict) or not isinstance(desaprovadas, dict):
        return None
    if not isinstance(aprovadas.get("aprovadas"), list) or not isinstance(desaprovadas.get("desaprovadas"), list):
        return None
    return aprovadas["aprovadas"], desaprovadas["desaprovadas"]


def obter_desaprovados():
    """`/perfil/desaprovados` - mesma ideia de `obter_aprovados`, faixas com
    👎. O SIREN não faz nada de especial com essa lista hoje (o ECHO já
    evita sugerir de novo sozinho, via dedup de 90 dias) - só exposto aqui
    por simetria com `obter_aprovados`, caso alguma tela queira mostrar."""
    dados = _get(f"/perfil/desaprovados?discord_user_id={DONO_DISCORD_ID}")
    return (dados or {}).get("desaprovadas", [])
