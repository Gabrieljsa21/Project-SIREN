# Arquitetura do SIREN

## Visão geral

O SIREN é o player de música pessoal do ecossistema. Roda como aplicativo Qt (PySide6), sem servidor próprio, com um processo auxiliar só para o yt-dlp (ver "Resolver de reprodução"). Toca com MPV, acha o áudio com yt-dlp e guarda tudo em arquivos JSON na pasta `data/`.

- **Entrada:** `siren/main.py` (`uv run siren`, `--lite` ou `--full`).
- **`siren/core/`:** dados locais (config, playlists, favoritos, histórico, fila, sessão, cache de faixas, downloads, votos pendentes, retrospectiva). O `formato.py` é cópia do componente da GAIA: todo número da tela (`1.234`, `3,5`) passa por ele.
- **`siren/playback/`:** motor de reprodução (`player.py` com MPV, `resolver.py` com yt-dlp, `orquestrador.py`, `controlador.py`).
- **`siren/integrations/`:** ECHO, GAIA (tradução), LOKI (eventos), LRCLIB (letras), YouTube (importação) e painel de mídia do Windows.
- **`siren/ui/`:** janela do modo Leve (`main_window.py`) e do modo Completo (`full/`, com uma view por tela). A janela do Completo (`full/main_window.py`) cuida da moldura, da navegação, dos efeitos e do redimensionamento; a sidebar (`full/sidebar.py`) e a barra do player (`full/barra_player.py`) são componentes próprios, sobre o painel de vidro de `full/paineis.py` (divididos na 0.19.0, quando o arquivo passava de 1.300 linhas).
- **Portas:** o SIREN não abre porta. Consome o ECHO em `127.0.0.1:8774` (`ECHO_URL`), a GAIA em `127.0.0.1:8766` (`GAIA_URL`) e envia eventos UDP ao LOKI na `8771`.

Fluxo de uma faixa: a interface chama o controlador, que pede a resolução ao resolver (ou usa o arquivo baixado), entrega a URL ao MPV, grava histórico e sessão, publica eventos ao LOKI e avisa o ECHO do que foi ouvido.

## Fronteira entre SIREN, ECHO e ERIS

Cada projeto tem um domínio. O SIREN toca e organiza. O ECHO entende o gosto e recomenda. O ERIS toca no Discord.

| Pertence ao SIREN | Pertence ao ECHO |
|---|---|
| fila atual | perfil musical |
| playlists pessoais | pool pré-calculado |
| favoritos do player | ranking e recomendações |
| volume, posição, dispositivo de saída | Caos, Em Alta, Redescobertas |
| histórico de reprodução local | votos usados pelo algoritmo |
| biblioteca | sinais comportamentais (feedback passivo) |
| configurações do player | |

Regras fixas, que valem para qualquer mudança futura:

- O SIREN funciona sem o ECHO. Sem ele, perde só a camada de recomendação.
- O SIREN não reimplementa perfil musical, ranking ou recomendação. O ECHO não reimplementa fila, playlists, biblioteca nem favoritos.
- O SIREN não compartilha infraestrutura de reprodução com o ERIS. Uma pequena duplicação do resolver é aceitável para manter os projetos independentes.
- O SIREN nunca fala com um provedor de LLM. Qualquer recurso que precise de IA pede à GAIA, como integração opcional. Serviços que não são LLM (MyMemory, LRCLIB, yt-dlp) continuam diretos.
- Não existe pacote Python compartilhado entre os repositórios. A comunicação é só por HTTP.

O teste `tests/test_echo_client.py` garante que o SIREN não quebra quando o ECHO está fora do ar.

## Stack

Python, PySide6, MPV (`python-mpv`, exige `libmpv-2.dll`) e yt-dlp. Não há Tauri, Svelte nem Rust: resolveriam o mesmo problema com uma toolchain nova sem necessidade. O visual segue os padrões de GAIA, ARGUS e IRIS.

## Resolver de reprodução

`siren/playback/resolver.py` recebe artista e título, busca no yt-dlp, escolhe o primeiro resultado e extrai o stream. Desde a 0.14.0 usa os clientes padrão do YouTube no yt-dlp: o `android`, fixo desde a v1, passou a entregar só o vídeo de 360p ou nada ("Requested format is not available"). Devolve URL, título, artista, duração, capa, fonte e validade. É local ao SIREN, com uma fonte só (YouTube). Quando o primeiro resultado não toca, o plano B lista os próximos resultados da busca e do YouTube Music e tenta um por um, pulando o vídeo que já falhou (o id sai da mensagem de erro do yt-dlp; antes, um vídeo com restrição de idade era aberto duas vezes). O `orquestrador.tocar_faixa` confere antes se a faixa foi baixada e só então resolve pela rede, o que faz o modo offline funcionar. O controlador pré-resolve a próxima faixa da fila.

Endereço testado antes de tocar (0.25.2): desde 17/12/2026, uns 30% dos endereços do cliente `visionos` (o único que o yt-dlp usa sem motor de JavaScript) liberam só o começo do arquivo e respondem 403 ao resto. `endereco_liberado` faz o mesmo pedido do MPV (`Range: bytes=0-`) e fecha sem baixar; com 403, `_abrir` repete o mesmo pedido, até `TENTATIVAS_DE_ENDERECO`. A busca nunca vira pedido direto do vídeo: com o YouTube desconfiado, a busca passou em 5 de 5 e o pedido direto foi barrado como robô em 4 de 5 (0.26.0). Medido e descartado: esperar, reabrir o mesmo endereço, trocar o user agent, pedir em partes, o yt-dlp 2026.12.12 e o Node como motor de JavaScript (a outra fonte também dá 403). O vídeo escolhido na Busca que cair no aviso de robô ainda é procurado por texto. Fora isso, três recusas ou o aviso encerram a resolução sem plano B; depois do aviso, o processo passa `PAUSA_APOS_BLOQUEIO` segundos sem novos pedidos de reprodução.

Processo auxiliar (0.19.0): a resolução roda numa `QThread`, mas o yt-dlp em si roda em `playback/processo_resolver.py`, um `ProcessPoolExecutor` de 2 processos que nasce na abertura (`aquecer`, que já importa o yt-dlp) e serve as duas janelas. Na thread, o yt-dlp disputava o GIL com a interface: medido, a maior pausa da janela ao resolver três faixas caiu de 242 ms para 57 ms. Processo que cai ou não nasce faz a resolução voltar para a thread, como antes. O processo grava no mesmo log. Os testes desligam o processo (`controlador.USAR_PROCESSO`), porque trocam o `orquestrador.resolver_faixa` por funções locais. O `logger` do yt-dlp é silencioso: a mensagem de erro já chega pela exceção, e antes cada erro saía duas vezes no log, pelo stderr.

Uma segunda fonte de áudio, cache de URL resolvida entre reinícios e fallback por outros serviços continuam fora: o plano B, a pré-resolução e os downloads cobrem os casos vistos no log.

## Dois modos, um motor

Decisão de 2026-09-06: o mesmo motor (MPV, resolver, orquestrador, controlador) atrás de duas janelas, nunca duas implementações de player.

- **Modo Leve** (`siren/ui/main_window.py`, padrão de fábrica): miniplayer sem borda, sempre por cima, com capa no centro. Sem vidro fosco, sem animação contínua e sem telas extras. Existe para rodar ao lado de jogos sem disputar CPU e GPU.
- **Modo Completo** (`siren/ui/full/`): estrutura do Spotify, com Início, busca no topo, biblioteca lateral e player persistente embaixo. Fila e Letras abrem pelo player. O vidro fosco usa `ui/vidro.py`, cópia do componente `vidro` da GAIA (ctypes puro, sem a variante Mica, que foi rejeitada); mudanças nele se fazem na fonte, em `Project-GAIA/componentes/`.
- `config.modo_ui` decide qual abre por padrão. `--lite` e `--full` sobrescrevem na hora, sem alterar a configuração salva.

Nenhum recurso pesado (Acrylic, biblioteca, fila, letras sincronizadas) entra no modo Leve sem justificar o custo para o objetivo dele.

## Controlador único

`playback/controlador.py` (`ControladorReproducao`, um `QObject` sem interface) concentra fila, modo da fila, aleatório e repetir, votos, capa, retomada da última faixa e eventos para o LOKI. As duas janelas só chamam métodos e reagem a sinais. Antes, a lógica vivia dentro da janela do Completo e o Leve tinha uma cópia mais pobre.

Modo da fila (0.33.0): `modo_fila` ("novas", "curtidas" ou "misto") fica em `config.json`, e só `_definir_modo_fila` o muda, a partir de um clique. Antes havia um Caos ligado ou desligado que o próprio player religava em dois pontos: ao retomar uma música de origem `caos` e ao encontrar a fila vazia. `iniciar_modo_fila` assume quando a fila acaba: toca uma curtida (origem `curtidas`) ou, no "novas" e sem nenhuma curtida, pede ao ECHO. `_garantir_fila_automatica` repõe a fila enquanto ela for automática; no "misto", cada sugestão que chega entra com uma curtida junto. As curtidas são sorteadas no SIREN porque o ECHO nunca devolve música votada. `alternar_modo_fila` tira da fila só as faixas automáticas. O `_CaosWorker` confere os votos de novo pela chave que ignora grafia, porque a mesma música pode ter sido votada com outro título. `alternar_play_pause` sem faixa segue a fila e, com ela vazia, o modo; no "novas" sem ECHO, `_tocar_sem_echo` sorteia as curtidas ou usa o histórico, sem imitar recomendação.

Histórico como playlist (0.27.0): a fila inteira nasce de `tocar_lista(faixas, "historico")`, e quem sai da vez é decidido na hora de tocar (`_filtro_por_voto`), pelo voto daquele momento: sempre as não curtidas e, no modo "novas", toda faixa votada. Por isso o modo muda sem trocar essa fila, e votos dados na tela com a música tocando já valem. Com faixa do Histórico na fila, nenhum pedido vai ao ECHO. "Tocar a seguir" e "Adicionar à fila" entram como escolha sua (`fila`) e nunca são puladas pelo modo. Desde a 0.27.1 o mesmo filtro vale para as sugestões do Caos e das rádios que ganharam voto depois de entrar na fila; a curtida dada na própria Fila não tira a faixa.

Som (0.22.0): `player.definir_saida` e `definir_equalizador` mexem só no MPV (`audio-device` e um filtro `lavfi`). O equalizador reduz o volume pelo maior ganho antes de aplicar as faixas, para não distorcer, e zerado sai da cadeia de áudio.

## Encerramento

Depois que a janela fecha, `siren/main.py` termina o processo com `TerminateProcess` (0.22.0). Nesse ponto a sessão está salva e o MPV desligado, e o que resta são threads presas na rede (capas, busca, votos). Deixar o Python desmontar os objetos do Qt com elas vivas derrubava o processo e deixava o auxiliar do yt-dlp órfão; o `os._exit` também caía, porque avisa cada DLL. Antes de sair, o SIREN grava o cache de faixas, encerra os auxiliares e fecha o log. O que precisar ser salvo ao fechar entra no `closeEvent` ou em `_encerrar_processo`, nunca num `atexit`.

Pelo mesmo motivo, capa pedida para um cartão avulso (`carregar_capa`) chega por uma ponte única, `_EntregaCapas`: a thread guarda só o número do pedido, sem referência a widget, e a entrega confere com `isValid` se ele ainda existe. Conectar função Python ao sinal `destroyed` corrompia a memória.

## Troca de modo sem parar a música

`ui/mode_switch.py` e `core/sessao.py`. Tocando, a janela que sai segue tocando e grava a posição várias vezes por segundo. A nova carrega o áudio, começa na posição mais recente e avisa por `data/troca_de_modo.json`. Só então a antiga fecha. Se a nova não abrir em 30 segundos, a música continua na antiga. Parada, a janela fecha na hora e a nova retoma a faixa pausada.

## Favorito e voto do ECHO

São dois conceitos diferentes de gostar. A estrela do player é conveniência ("quero achar esta música fácil") e não treina nada. O voto de curtir e não curtir é sinal de treino do ECHO. No modo Completo, Músicas Curtidas e Não Curtidas são playlists especiais mantidas pelos votos. A interface nunca usa um botão só para as duas ações.

## Integração com o ECHO

Cliente em `integrations/echo_client.py`: toda chamada devolve um valor usável e nunca deixa a exceção subir, com timeout de 15 segundos. Usa rotas que já existem no ECHO:

- `POST /radar/semente` e `POST /radar/proxima`: faixa de partida e continuação do Caos;
- `POST /radar/feedback_ao_vivo` e `POST /radar/remover_voto`: curtir, não curtir e tirar o voto;
- `GET /perfil/voto`: voto já dado a uma faixa;
- feedback passivo (quanto da faixa foi ouvido, ou em que segundo foi pulada), enviado ao sair da faixa;
- listas de Em Alta, Redescobertas, artistas, informações de faixa, aprovados e desaprovados.

O voto é gravado primeiro no SIREN. Se o ECHO não responde, `core/votos_pendentes.py` guarda o voto em `data/votos_pendentes.json` e reenvia quando ele voltar. Voto local ainda pendente não é sobrescrito pelo voto antigo do ECHO.

Sincronização de votos (0.7.0): na abertura do Completo, com nova tentativa a cada 15 segundos enquanto o ECHO não responde, depois a cada 3 minutos e ao trazer a janela para a frente (no máximo a cada 20 segundos). A aplicação é em lote (`playlists.aplicar_votos_echo`): o arquivo é lido e gravado uma vez, e só muda faixa com voto diferente. Desde a 0.8.0, o voto que sumiu do ECHO também sai daqui, só com as duas listas do ECHO lidas, nunca o que ainda está na fila de envio e no máximo 20 de uma vez (`LIMITE_REMOCOES_SYNC`).

## Dados locais

Tudo em `data/`, fora do git: `config.json`, `playlists.json` (gravação atômica com cópia `.bak`, usada se o principal estiver ilegível), `favoritos.json`, `historico_local.jsonl` (JSON Lines, até 60 mil faixas, com `segundos` ouvidos), `capas/` (fotos e capas do Deezer com `indice.json`), `cache_faixas.json`, `downloads.json` e `downloads/`, `votos_pendentes.json`, `ordem_playlists.json` (ordem arrastada de cada playlist), `mixes.json` (Seus mixes e a família de gênero de cada artista), `seguidos.json` (artistas seguidos, o último primeiro), `sessao.json`, `troca_de_modo.json`, `janela.json` e `janela_mini.json`. A escrita passa por `core/arquivos.gravar_json`.

## Download offline

`core/downloads.py` reaproveita o resolver trocando a resolução pelo download, sem pós-processamento: fica o contêiner original (webm ou m4a), que o MPV toca direto. O manifesto fica em `data/downloads.json`. O botão de baixar está nas telas de lista (Playlists e Histórico), por `ui/full/widgets.py`, com `ui/full/download_worker.py` para não travar a janela.

## Letras e tradução

`integrations/lyrics.py` consulta o LRCLIB (gratuito, sem chave) e devolve linhas do LRC com tempo e texto. A tradução é sempre sob demanda, pelo botão "Traduzir", nunca automática. `integrations/traducao.py` tem três provedores em `config.traducao_provedor`: `nenhum` (padrão, o botão some), `gratis` (MyMemory) e `llm` (pede à GAIA por `POST /siren/traduzir_letra` na porta 8766).

O provedor `llm` nasceu com um cliente Groq dentro do SIREN, que duplicava a rotação de contas e o cooldown da GAIA. A correção foi mover a chamada para a GAIA e criar a regra de nunca falar com LLM direto.

## Importação de playlists

- **YouTube:** `integrations/importador_youtube.py` lista os vídeos de uma playlist pública com yt-dlp (`extract_flat`, sem baixar). Aceita também o link de um vídeo dentro da playlist (`watch?v=...&list=...`), usando o parâmetro `list`, porque o yt-dlp trataria o link como um vídeo só.
- **Texto:** `core/importador_texto.py` lê linhas "Artista - Título" coladas de qualquer fonte. Existe porque a API do Spotify exige assinatura Premium ativa do usuário, o mesmo motivo registrado na arquitetura do ECHO.

## Seus mixes

`core/mixes.py` agrupa as faixas de Músicas Curtidas em mixes de gênero, década e artista. É organização das próprias curtidas, sem faixa nova, então não invade a recomendação do ECHO. O gênero sai das tags do Last.fm que o ECHO guarda (`GET /generos`, em lotes de 20 artistas, uns 12 s por lote quando o ECHO ainda não conhece o artista), resumidas numa família pela tabela `FAMILIAS` ("pop punk" é Rock, "dance-pop" é Pop). A família de cada artista fica guardada em `data/mixes.json`, e o ECHO só é consultado por artista novo. O ano vem de `capas.info_faixa` (Deezer, com cache); a primeira passada nas 800 curtidas leva uns 15 minutos e regrava os mixes a cada 100 faixas.

Limites: gênero e década com 15 faixas ou mais (até 8 gêneros), artista com 8 ou mais (os 10 maiores). As faixas seguem da curtida mais recente para a mais antiga. A capa é a foto do artista mais frequente no mix, sem repetir a de outro mix.

Os mixes ficam fora de `playlists.json`, para não virarem playlist editável nem se misturarem à biblioteca da sidebar. `mixes.faixas_de(nome)` resolve playlist do usuário ou mix (a do usuário ganha num nome igual). A atualização roda em `ui/full/import_worker.AtualizadorMixes`, numa thread daemon: uma QThread ainda buscando no Deezer derrubaria o processo ao fechar a janela. Ela roda 10 s depois de abrir o Completo e 10 s depois da última mudança de votos; um pedido durante uma rodada vira mais uma rodada no fim.

Descobertas da semana (0.20.0): o mix `NOME_DESCOBERTAS`, de `tipo` `descobertas`, vem pronto do ECHO (`echo_client.obter_descobertas`, `GET /descobertas`) e é o único mix com faixa nova. `montar` o põe na frente dos outros, e a lista fica em `data/mixes.json` (chave `descobertas`, com a `semana`) para continuar valendo com o ECHO fora. O ECHO gera a lista da semana numa thread (uns 3 minutos) e responde `gerando` enquanto isso: `atualizar` grava os mixes com a lista que já tinha, termina o resto e só então pergunta de novo a cada `ESPERA_DESCOBERTAS_S` (20 s), até `TENTATIVAS_DESCOBERTAS` vezes, saindo se a rodada for interrompida. O ECHO tira da resposta as faixas votadas, e a próxima atualização (que roda depois de cada mudança de votos) as tira do mix. No rádio, `combina` aceita qualquer sugestão para esse mix, e a semente é uma das descobertas.

Rádio do mix (0.14.0): quando a fila de um mix acaba, ou no botão "Sem curtidas", o controlador chama `iniciar_radio(nome)` no lugar do modo da fila. `mixes.sugerir_radio` pede ao ECHO (`/radar/proxima`) a partir de uma curtida sorteada do mix, nunca da sugestão anterior, para não derivar do estilo, e confere cada resposta: gênero pelas tags que vêm na sugestão, década pelo ano do Deezer, artista pelo nome. Mix de artista começa pelas populares do ECHO (só 10) e segue pelas 50 mais tocadas no Deezer (`capas.top_do_artista`). Curtidas, Não Curtidas, o que já tocou e o que está na fila ficam de fora. A origem é `caos:<mix>`: a Retrospectiva conta como Caos, e a fila se reabastece como a do Caos, de 5 em 5. Sem resultado, segue pelo Caos comum.

Dados do YouTube nas playlists (0.14.0): `resolver.dados_youtube` faz a mesma pesquisa que a reprodução ("artista título") e abre o vídeo pelas curtidas e pela data exata. Fica em `cache_faixas.json` (campo `youtube`), refeito depois de 30 dias. `ui/full/faixas.BuscadorYoutube` busca as faixas da playlist aberta, 4 de cada vez, numa thread daemon, e a tela mostra o andamento ("YouTube 34/225"). A ordem vem de `playlists.ordenar`: a ordem arrastada, gravada em `ordem_playlists.json`, e depois o resto pelas visualizações. A mesma ordem vale para o botão de tocar do Início.

## Histórico e Retrospectiva

`core/historico_local.py` registra cada faixa tocada e, na saída, os segundos ouvidos. `core/retrospectiva.py` calcula o ano a partir dele: conta como ouvida a faixa que passou de 30 segundos e o ranking segue o tempo ouvido (a contagem simples colocava um canal de AMV com muitas faixas puladas em primeiro). Em entradas antigas sem `segundos`, o tempo é estimado pelo intervalo até a faixa seguinte, limitado pela duração em `cache_faixas`. O histórico guardava só 500 faixas até a 0.5.0; `scripts/importar_historico_logs.py` recupera as antigas a partir dos logs.

Desde a 0.9.0 o histórico é JSON Lines: `registrar` só acrescenta uma linha (e uma quebra antes, se a anterior ficou cortada) e `registrar_segundos` reescreve só a última linha, lida dos últimos 4 KB. O corte do limite regrava o arquivo inteiro, o que só acontece passadas as 60 mil faixas. Entradas com `sem_hora` (escutas antigas do ECHO, só com o dia) contam em tudo, menos no horário. Os artistas da playlist "AMVs" ficam fora do ranking de artistas, porque o canal não é quem canta.

Desde a 0.10.0 os rankings (artistas, músicas, top 50 e, por consequência, gêneros) contam só a faixa escolhida: origem fora do Caos, ou faixa do Caos que está em "Músicas Curtidas" (`retrospectiva._escolhida`). Desde a 0.12.1 a origem `echo` (escutas de 26/08 a 06/09 trazidas do ECHO, que não dizem se foram escolhidas) segue a mesma regra do Caos. O Caos era 94% do tempo ouvido e tocar passivamente não diz o que o usuário gosta. Minutos, meses, horas e perfil continuam com tudo, porque medem o tempo de música.

Os slides limitam o conteúdo a `LARGURA_CONTEUDO` (760 px) para a lista não esticar até a borda. Itens do Wrapped (0.11.0): `calcular` devolve também `dias_marcantes`, `fa` (o artista do ano, contado com a regra do ranking), `top_playlists` (origem `playlist:<nome>`), `taxa_pulos` (só com 20 ou mais faixas que têm `segundos`, porque o tempo estimado não diz se pulou) e `repeticao`. Álbum e ano de lançamento saem de `capas.info_faixa`: busca no Deezer, confere até 3 versões do mesmo artista em `/album/{id}` e fica com a mais antiga, para o álbum original ganhar da coletânea; cache em `data/capas/info.json`. Só as cem faixas mais ouvidas (`FAIXAS_PARA_ALBUM`) vão ao Deezer, num segundo sinal do worker (`metadados`) para o slide de gênero não esperar; `top_albuns` e `era_musical` são puros. A era só aparece com 30% ou mais dos minutos com ano conhecido. Desde a 0.12.0 os itens que pediam outros ouvintes usam dados públicos, sem conta (a API do Spotify exige Premium desde 2026-02 e não expõe o que outros usuários ouvem). `integrations/spotify_publico.py` lê os ouvintes mensais da página `open.spotify.com/artist/<id>` (id pela relação de URL do MusicBrainz, 1 pedido por segundo) e as tabelas de totais das paradas semanais do kworb.net (Brasil e global), com cache em `data/capas/spotify.json` (30 e 7 dias). `capas.gemeo_de_audio` procura playlists públicas do Deezer pelos 6 artistas mais ouvidos e fica com a que tem mais artistas em comum (mínimo 3), sem guardar o dono. O ano como livro e o lugar de escuta vêm da GAIA (`integrations/gaia_textos.py`, `POST /siren/retrospectiva_texto`), com a resposta guardada pelo resumo do ano. O worker ganhou dois sinais, `publicos` e `textos`, depois de `metadados`, para nenhum slide esperar o mais lento. A idade musical usa `IDADE_DO_GOSTO = 17` (o pico de reminiscência): `ano - ano_mediano + 17`.

O ritmo usa `LARGURA_GRAFICOS` (1400 px): `_GraficosRitmo` mostra o gráfico das horas do dia (`faixas_por_hora`) só quando tem 900 px ou mais, e as barras de mês cortam os meses vazios das pontas.

Os extras da Retrospectiva carregam numa `QThread` depois que os slides aparecem: fotos e capas por `integrations/capas.py` (Deezer, sem chave, conferindo o nome do artista; cache em disco com "não achou" por 30 dias e falha de rede sem cache) e gêneros por `echo_client.obter_generos` (`GET /generos` do ECHO, tags do Last.fm), pesados em `retrospectiva.top_generos`. O slide de gênero entra antes do perfil só quando há resultado.

## Integração com o LOKI

`integrations/loki_events.py` publica por UDP local, com o schema `siren.playback.v1`, os eventos de início, pausa, retomada, progresso e término. Cada evento traz sessão, faixa e sequência, para o consumidor descartar mensagens atrasadas. Porta padrão `8771`, alterável por `LOKI_PLAYBACK_EVENT_PORT`. Com o LOKI fechado, a reprodução segue sem erro. O contrato informa só o estado musical: a decisão visual pertence ao LOKI.

## Painel de mídia do Windows

`integrations/midia_windows.py` (WinRT) liga as teclas multimídia e o painel de mídia do Windows, com título, artista e capa. Pode ser desligado em `teclas_multimidia`.

## Botões na prévia da barra de tarefas

`ui/botoes_miniatura.py` (0.21.0) usa o `ITaskbarList3` do Windows por `ctypes`, sem dependência nova, e serve às duas janelas. O Explorer manda `TaskbarButtonCreated` sempre que cria o botão da janela (abertura, janela escondida e reaberta, Explorer reiniciado), e os botões são postos ali com um `ITaskbarList3` novo, porque o antigo aponta para o Explorer que fechou. O clique chega como `WM_COMMAND` num filtro nativo e chama a mesma ação do controlador; o estado sai de `estado_dos_botoes`, e só vai ao Windows quando muda. O Qt mostra ao filtro duas vezes a mesma mensagem postada, então a criação passa por um timer que junta as duas. O Windows não escurece o ícone de um botão desligado: sem música, os ícones são desenhados em cinza, menos o Tocar, que liga o Caos. A cor segue `SystemUsesLightTheme`, o tema da barra, que pode ser diferente do tema dos aplicativos.

## Estado do ECHO no Início

Lista vazia não quer dizer ECHO fora do ar: a rota `/em_alta` não repete por 90 dias o que já mostrou, e fica vazia com o ECHO funcionando. O worker do Início confere `/status` quando nada vem. Se o ECHO estava fora, a leitura de votos seguinte (a cada 15 s na abertura, depois a cada 3 min) atualiza o indicador da sidebar, que manda o Início consultar de novo.

## Aparência e temas

`ui/full/tema.py` guarda o visual em uso (`ATUAL`, a chave do tema, e `VISUAL`, as cores e a imagem do tema pronto ou do criado pelo usuário) e troca só os azuis: escuros viram a cor de fundo e vivos viram o destaque. `styles.atualizar()` refaz as `COR_*` e o `QSS` a partir das cores normais. Cor azul nova pintada com `QPainter` usa `tema.cor(r, g, b, alfa)` no lugar de `QColor`.

A troca acontece com a janela aberta (0.29.0), em `ui/full/troca_tema.py`: o que é pintado só repinta, e o que guarda cor é refeito de uma vez. Até a 0.28.0, trocar abria outro processo pela passagem do modo Leve; com a faixa recusada pelo YouTube, o novo demorava a assumir e os antigos ficavam abertos. Para um widget novo acompanhar a troca:

- **Folha de estilo própria:** usar `{styles.COR_X}` numa f-string. A cor é um `styles.Cor`, que escreve também o próprio nome num comentário do QSS, e é por ele que a troca acha o que mudar. Fora de QSS (HTML), usar `styles.valor(cor)`.
- **Ícone de botão ou ação:** `icones.icone` ou `icones.icone_de`, que lembram como foram feitos. Num `QLabel`, `icones.no_rotulo`.
- **Constante de módulo ou de classe:** nunca guardar o resultado de `tema.cor`; guardar uma função.

O painel é o `ui/full/aparencia.py`, e grava três chaves do `config.json`:

- `tema`: o padrão, `normal`, um de `TEMAS` ou um de `meus_temas`. O `automatico` de antes da 0.28.0 continua lido como normal com sazonais.
- `tema_sazonal`: `null` até a primeira escolha, quando segue o `tema` salvo.
- `meus_temas`: os criados pelo usuário, por chave (`meu_1`), com `nome`, `base` (`normal` ou um de `TEMAS`), `destaque` e `fundo` (`#rrggbb`) e `imagem`. O que falta ou é inválido vem da base, e por isso o tema novo nasce idêntico ao padrão.

Até a 0.31.0, as cores mudadas ficavam no tema pronto, em `tema_ajustes`; ao abrir, `tema.converter_ajustes` faz de cada um deles um tema do usuário.

Durante a edição, a janela recebe uma configuração montada na hora, com o rascunho na chave `previa` e os sazonais desligados. Nada disso vai para o arquivo: cancelar ou fechar o painel aplica de novo o que está salvo. O painel é um popup e o Windows o fecha ao abrir a escolha de arquivo; por isso ele se esconde antes e volta depois.

A imagem importada vira uma cópia em `data/temas/importadas/`, com até 1920 px de largura e escurecida até caber em `MEDIA_MAXIMA` e `CLARO_MAXIMO` (arte já escura passa inteira). Salvar, cancelar ou excluir apaga as cópias que nenhum tema usa.

`tema.fundo_da_janela` monta o fundo no tamanho da janela. A arte dos temas prontos cobre a janela, presa no topo, porque o desenho dela fica no topo e nos cantos; a importada aparece inteira, sobre ela mesma desfocada.

Do fundo escolhido entram só o matiz e a saturação. O destaque também muda o brilho, entre `LUZ_MINIMA` e `LUZ_MAXIMA`, porque o texto dos botões é branco.

Em `TEMAS`, `inicio` e `fim` são mês e dia, ou dias contados da Páscoa no Carnaval e na própria Páscoa (`pascoa(ano)` calcula o domingo). Tema sem as duas datas vale só quando escolhido. As épocas não podem se encontrar, e um teste confere isso até 2049.

As imagens ficam em `data/temas/<tema>.png`, com a chave de `TEMAS` no nome, fora do git: o repositório é público e elas são artes de terceiros. Sem o arquivo, o tema fica com a lua no fundo e a imagem some da lista. O fundo de um tema é liso e escuro, com desenho discreto só na faixa de cima e nos cantos: foto cheia atrás da tela foi recusada pelo usuário por ficar poluída. Natal, Halloween e Espaço vieram do Wallpaper Engine; as outras artes foram geradas pelo usuário no GPT.

Quem garante a leitura é um valor só, `styles.COR_PAINEL`: o véu do menu, do conteúdo, do player e da barra de título, com 86% de opacidade em qualquer tema. Era 50% até a 0.32.3, e os desenhos disputavam com o texto. Tela nova não precisa de véu próprio; `tests/test_tema.py` confere a diferença que passa pelo painel em cada tema.

A linha marcada das listas é branca translúcida, sem o destaque do tema: dourado translúcido sobre fundo escuro vira marrom. Nas tabelas, `accent-color` transparente apaga a barra que o estilo do Windows 11 põe em cada célula; essa barra só aparece na plataforma `windows`, nunca na `offscreen` dos testes.

Painel que abre por um botão herda de `paineis.PainelFlutuante`, que pinta o próprio fundo: janela translúcida não pinta o fundo do QSS sozinha, e o painel Som abriu transparente até a 0.28.0. O interruptor vem de `ui/kit_qt.py`, cópia do componente `kit-qt` da GAIA (não editar aqui).

## Atalhos do Início

`LinhaAtalho` (0.24.0) desenha o fundo só com branco translúcido, sem cor própria, para combinar com qualquer tema de época. As capas vêm das 12 faixas mais novas da playlist, na ordem dela, sem repetir álbum: quatro formam o mosaico e, com menos de quatro, aparece uma só. Playlist sem capa no Deezer (vídeos) mostra o ícone de nota.

## Fileiras do Início

`ui/full/carrossel.py` (0.22.0) serve a todas as fileiras: calcula quantos cartões cabem, anda uma página pelas setas e só os mixes giram sozinhos. O giro é a única animação contínua da tela, dura meio segundo a cada 9 e não roda com a janela minimizada, fora da tela ou com o mouse em cima.

## Janela do Completo

Decisões de interface que já deram problema:

- Widget só é mostrado (`show`, `setVisible(True)`) depois de ter pai: sem pai, ele vira uma janela do Windows e pisca na tela. `tests/test_janelas_soltas.py` vigia as telas em que isso aconteceu. Teste de tela roda com `QT_QPA_PLATFORM=offscreen`.
- `rgba()` no QSS usa alfa de 0 a 1, não de 0 a 255. Para o clique atravessar o espaço vazio, o fundo usa `rgba(0, 0, 0, 0.004)` e a janela de topo recebe `Qt.WA_StyledBackground` (`chrome.py::configurar_janela_vidro_fosco`).
- A janela translúcida vem desligada (`janela_translucida`): o fundo pintado já é cerca de 97% opaco e a translucidez deixava cada quadro de animação cerca de 5 vezes mais caro.
- Os efeitos contínuos (reflexo da lua, cáusticas) só rodam com a janela em foco e música tocando.

Listas de faixas (0.15.0): todas passam por `ui/full/tabela_faixas.TabelaFaixas`, um `QTableWidget`. Cada tela diz as colunas que oferece, as que vêm ligadas e a chave do `config.json` onde a escolha fica (`busca_colunas`, `playlists_colunas`, `fila_colunas`, `artista_colunas`, `historico_colunas`, `descoberta_colunas`); tabelas com a mesma chave mudam juntas. Título e ações são widgets de célula, criados só para as linhas visíveis (998 de uma vez travavam a janela). O arraste (Fila e Playlists) é próprio, com `linha_movida(origem, destino)`, porque o `InternalMove` nativo não leva os widgets de célula junto. Os dados que faltam chegam em threads daemon, só para as colunas à mostra: álbum e duração pelo ECHO, visualizações, data e curtidas pelo YouTube (`resolver.dados_youtube`, cache de 30 dias). A playlist busca o YouTube mesmo com essas colunas desligadas, porque a ordem padrão sai das visualizações.

Tela do artista (0.16.0): a discografia vem do Deezer (`capas.discografia`, `capas.faixas_do_album`, sem chave), com o artista conferido pelo nome exato como nas fotos. É catálogo, não recomendação, então fica no SIREN e funciona sem o ECHO; as Populares continuam vindo do ECHO e só caem para as mais tocadas do Deezer quando ele não responde. As capas dos cartões baixam numa `QThread` uma a uma e ficam em `data/capas/` com o mesmo índice das fotos. O álbum abre numa segunda página da própria `ViewArtista` (um `QStackedWidget`), com a origem `album:<título>` na fila.

Capa do artista e capas das linhas (0.17.0): a foto larga vem do TheAudioDB (`capas.fanart_artista`, chave pública gratuita, fanart 1280x720), porque a foto do Spotify e a do Deezer de muitos artistas é só o logo quadrado. Os ouvintes mensais saem da mesma página pública do Spotify que a Retrospectiva já lê (`spotify_publico.perfil_artista`, com o id guardado por um ano e a página por 30 dias; página sem os dados não vai para o cache). A capa de cada linha das tabelas vem de `capas.capa_faixa` (ou da capa do lançamento, nas faixas de um álbum), pedida só pelas linhas criadas. Duas threads daemon atendem todas as tabelas por uma pilha (a lista que acabou de aparecer passa na frente), e a capa chega a todas as listas que esperam a mesma faixa.

Seguir artista (0.18.0): `core/seguidos.py` guarda os nomes em `data/seguidos.json`, e a sidebar os lista em Sua Biblioteca depois das playlists, com a foto do Deezer em cache. Seguir chama `echo_client.seguir_artista` (`POST /perfil/artista_favorito`, rota que já existia) numa thread daemon e baixa a foto para a biblioteca. O ECHO não tem rota para tirar um favorito, então deixar de seguir só muda a lista local; se o ECHO estiver fora do ar no clique, o aviso se perde.

Álbuns (0.19.0): `core/albuns.py` agrupa as faixas do histórico, de Músicas Curtidas e das outras playlists pelo álbum, com a mesma regra de "faixa escolhida" do ranking da Retrospectiva (`retrospectiva.escolhida`). O álbum de cada faixa sai do que o Deezer já respondeu (`capas.infos_em_cache`, o `data/capas/info.json` de `info_faixa`) e, na falta, do álbum do ECHO em `cache_faixas`; edições do mesmo disco ("(Deluxe Edition)", "[Remastered]") viram um álbum só pelo `titulo_base`. Precisa de duas músicas diferentes para contar. A tela (`ui/full/views/albuns.py`) monta numa `QThread`, pergunta ao Deezer o álbum de até 40 faixas ainda sem, das mais tocadas para as menos, e refaz a grade no fim. O cartão abre a `ViewArtista` com `abrir(nome, album=título)`, que procura o lançamento na discografia (`lancamento_por_titulo`, o álbum ganha do single) e, sem correspondência, fica na página do artista.

## Logs

`siren/core/registro.py` (cópia marcada do componente `log` da GAIA desde a 0.19.0; antes, cópia do modelo da CLIO com um `registrar` a mais) grava em `%LOCALAPPDATA%\Ecossistema\SIREN\Logs\AAAA-MM-DD.log`, um arquivo por dia, com 30 dias de retenção e limpeza ao iniciar. Linha no formato `AAAA-MM-DD hh:mm:ss,mmm NÍVEL módulo: mensagem`, com traceback completo nos erros. `print`, stderr e exceções não tratadas também vão para o log, porque o SIREN roda com `pythonw`. Só `siren/main.py` chama `registro.configurar("SIREN")`. Os eventos do player (faixa iniciada e de onde veio, Caos pedido e recebido, voto) usam `registrar(texto)` de `core/log_player.py`, que grava uma linha do logger `siren.player` com o nível tirado do texto pela regra do componente (`nivel_da_linha`): "ERRO do yt-dlp ..." vira WARNING e aparece no filtro de avisos.

## Tudo cabe na largura

`tests/test_largura.py` abre cada tela com a biblioteca cheia de nomes compridos, na
menor largura da janela e em 1280 px, e reprova o que `tests/largura_qt.py` (cópia do
componente `largura-qt`) acusar. Tela nova entra em `TELAS`. Nome que vem de fora usa
`RotuloElidido` (uma linha) ou `RotuloQuebravel` (várias), do `siren/ui/kit_qt.py`;
o `_rotulo` da Retrospectiva já escolhe entre os dois. O palco dela
(`_RolagemPalco.ajustar`) tem a altura que a tela atual precisa.

## Testes e CI

`tests/` roda com `pytest` (extra `dev`) e o lint com `ruff` (`select = ["E9", "F"]`). O GitHub Actions (`.github/workflows/testes.yml`) roda os dois em `windows-latest` em toda PR e push na `main`: as dependências `winrt-*` só existem no Windows. Sem a `libmpv-2.dll` (CI, worktree nova), o `conftest.py` põe um módulo `mpv` falso; nenhum teste toca áudio de verdade. O `conftest` também espera as threads `youtube-tabela` e `echo-tabela` terminarem no fim de cada teste: uma delas, já passada do `parar`, gravava no cache do teste seguinte. Antes da 0.7.1, o log ficava em `logs/` dentro do repositório, com 60 dias de retenção.
