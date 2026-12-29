# -*- coding: utf-8 -*-
"""Configuração persistente do SIREN (`data/config.json`) - fonte única pra
tudo que deveria ser fácil de mudar sem editar código (pedido do usuário,
2026-09-06: "sempre deixando fácil alterar ou configurar o que importa").
Mesmo padrão de arquivo JSON simples já usado em todo o ecossistema
(`echo/core/perfil.py`, HESTIA etc.) - sem banco de dados, sem dependência
nova.

`modo_ui` é a decisão mais importante daqui - "lite" (janela simples de
sempre, pra rodar de lado com jogo/programa pesado sem competir por CPU/GPU)
ou "full" (biblioteca/playlists/fila/letras, vidro fosco tipo Argus). Ver
docs/ARQUITETURA.md, seção "Dois modos, um motor"."""
import os
import json

from siren.core.arquivos import gravar_json

ARQUIVO_CONFIG = "data/config.json"

PADRAO = {
    "modo_ui": "lite",
    "pasta_downloads": "data/downloads",
    "acrylic_ativado": True,
    # Modo Completo como janela translúcida (vidro fosco real do Windows por
    # trás). Desligado por padrão desde 2026-09-25: o fundo pintado pelo
    # SIREN já é ~97% opaco (o Acrylic quase não aparecia), e a janela
    # translúcida deixava cada quadro de animação ~5x mais caro. O "vidro"
    # continua nos painéis translúcidos sobre o fundo. `acrylic_ativado` só
    # tem efeito com esta chave ligada.
    "janela_translucida": False,
    # Aparência do Modo Completo (`ui/full/tema.py`). "tema": "normal" ou um
    # de `TEMAS`; o "automatico" é de antes da 0.28.0 (normal com sazonais).
    # "tema_sazonal": None segue o "tema" salvo. "meus_temas": os criados pelo
    # usuário, com "nome", "base" (de `TEMAS`), "destaque", "fundo" e "imagem".
    "tema": "automatico",
    "tema_sazonal": None,
    "meus_temas": {},
    # Colunas opcionais da tela Fila (menu "Colunas", 2026-09-26):
    # "album", "origem", "adicionada_em", "duracao".
    "fila_colunas": ["album", "duracao", "origem"],
    # Botões Aleatório e Repetir do player (2026-09-26). "repetir":
    # "desligado", "fila" (a faixa que termina volta pro fim da fila) ou
    # "faixa" (repete a mesma música).
    # Teclas multimídia do teclado + painel de mídia do Windows (SMTC,
    # `integrations/midia_windows.py`, 2026-09-26).
    "teclas_multimidia": True,
    "aleatorio": False,
    "repetir": "desligado",
    # Botão do dado: o que toca quando a fila acaba. "novas" (Caos: só faixas
    # sem voto, do ECHO), "curtidas" (sorteadas) ou "misto" (as duas).
    "modo_fila": "misto",
    # Gota d'água (anéis concêntricos) a cada clique no Modo Completo
    # (2026-09-25). Os efeitos ligados à música (luar, reflexo) não
    # dependem disto.
    "efeitos_mouse_ativados": True,
    # Efeitos contínuos do Modo Completo: reflexo da lua no mar da Home e
    # cáusticas nas bordas. Só rodam com a janela em
    # foco e música tocando (~11 atualizações/s, medido ~10-14% de UM núcleo
    # nesse estado); desligável pra economizar ainda mais.
    "efeitos_ambiente_ativados": True,
    "volume_inicial": 70,
    # Tela Som (2026-12-24): nome do aparelho no MPV, ou "auto" (o padrão do
    # Windows), e ganhos em dB das bandas de `player.BANDAS_EQUALIZADOR`.
    "audio_saida": "auto",
    "equalizador_ganhos": [0, 0, 0, 0, 0, 0],
    "youtube_cookies_file": "",
    "lyrics_ativado": True,
    # "nenhum" (botão "Traduzir" some), "gratis" (MyMemory, sem chave) ou
    # "llm" (Groq, precisa de GROQ_API_KEY no ambiente) - pedido do usuário
    # (2026-09-06): "deixa isso meio que habilitável, só trazer a tradução
    # quando solicitado" - NUNCA traduz sozinho, só quando o usuário clica.
    "traducao_provedor": "nenhum",
    "traducao_idioma_alvo": "pt-BR",
    # Retrospectiva: compara a idade musical com a de verdade. Perguntado
    # no próprio slide da era, na primeira vez; None até lá.
    "ano_nascimento": None,
}


def carregar():
    """Sempre devolve TODAS as chaves de `PADRAO`, mesmo se o arquivo salvo
    for de uma versão mais antiga (chave nova ainda não existia) - nunca
    KeyError em `config[chave]` só porque o config.json é velho."""
    if not os.path.exists(ARQUIVO_CONFIG):
        return dict(PADRAO)
    try:
        with open(ARQUIVO_CONFIG, "r", encoding="utf-8") as f:
            dados = json.load(f)
    except Exception:
        return dict(PADRAO)
    config = dict(PADRAO)
    config.update(dados)
    return config


def salvar(config):
    gravar_json(ARQUIVO_CONFIG, config)


def obter(chave):
    return carregar().get(chave, PADRAO.get(chave))


def definir(chave, valor):
    config = carregar()
    config[chave] = valor
    salvar(config)
    return config
