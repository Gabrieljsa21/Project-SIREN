# Funcionalidades do SIREN

Estado atual, conferido no código. O histórico de mudanças fica no `CHANGELOG.md`.

## Dois modos

- **Leve** (padrão): miniplayer pequeno, sem borda, sempre por cima, com a capa no centro. Os controles aparecem com o mouse sobre a capa e o volume com o mouse sobre o botão de volume. Embaixo ficam tempo, título, artista e os botões do modo da fila, não curtir e curtir. Também tem aleatório e repetir. A barra de espaço toca e pausa.
- **Completo**: biblioteca, busca, playlists, fila, letras e telas de descoberta.
- O botão de miniplayer (Completo) ou o de expandir (Leve) troca de modo, e a música continua tocando durante a troca.
- Abrir com `uv run siren`, `--lite` ou `--full`. A escolha fica em `data/config.json`.
- Ao reabrir, a última faixa volta pausada.

## Player

- Reprodução com MPV; o áudio vem da busca e resolução do yt-dlp. Faixa baixada toca do arquivo local, mesmo sem internet.
- Anterior, tocar e pausar, próxima, volume e barra de progresso clicável.
- Aleatório e Repetir (desligado, fila ou a mesma música).
- Curtir (coração) e Não curtir, que também pula a faixa.
- **Modo da fila** (dado, ao lado do não curtir): o que toca quando a fila acaba. Cada clique passa ao próximo, e o SIREN lembra a escolha ao reabrir.
  - **Só novas** (o Caos, dourado): músicas sem voto, sugeridas pelo ECHO.
  - **Só curtidas** (rosa): as suas Músicas Curtidas, sorteadas.
  - **Curtidas e novas** (padrão, do dourado ao rosa): alterna as duas. Sem o ECHO, segue só com as curtidas.
- Trocar o modo mantém a música atual e troca só as faixas automáticas da fila. Playlist, Histórico e o que você adicionou tocam até o fim.
- O play sempre toca algo: sem música e sem fila, segue o modo da fila. No Só novas, com o ECHO fora do ar, tocam as curtidas em ordem sorteada ou, sem curtidas, o histórico.
- **Som** (Completo): saída de áudio e equalizador de seis faixas, com ajustes prontos. Se a saída escolhida sumir, o som volta para a padrão do Windows.
- Teclas multimídia do teclado e painel de mídia do Windows, com título, artista e capa.
- Prévia da barra de tarefas com Curtir, Anterior, Tocar ou Pausar e Próxima, nos dois modos. Curtir de novo tira a curtida; sem música, só o Tocar fica aceso.
- Se uma faixa falha ou o áudio trava, o player tenta se recuperar sozinho. O endereço de áudio é testado antes de tocar e trocado quando vem com defeito. Se o primeiro vídeo achado não toca (restrição de idade, por exemplo), o player tenta os próximos resultados da busca e do YouTube Music, sem repetir o que falhou.
- O yt-dlp roda num processo à parte, então a janela não engasga enquanto a próxima faixa carrega.

## Modo Completo

Barra lateral: Início, Descoberta, Histórico, Artistas, Álbuns, Retrospectiva e Sua biblioteca (playlists e artistas seguidos), com botões para criar e importar playlist. A busca fica no topo ("O que você quer ouvir?") e o botão de início ao lado dela.

- **Aparência:** o botão de paleta, no topo, abre o painel, só com duas opções. Tudo muda na hora, sem parar a música.
  - **Tema padrão:** o visual do ano todo. Normal, os seus temas, 16 temas prontos sem data (Aniversário, Aurora, Cerejeira, Chuva, Constelações, Cyberpunk, Espaço, Fantasia, Floresta, Fundo do mar, GAIA, Gatos, Japão, Pixel art, Synthwave e Vinil) e os de época, no fim da lista.
  - **Temas sazonais:** ligado, o tema da época vale só durante a data, e depois volta o padrão: Carnaval (da sexta à terça), São Patrício (17 de março), Páscoa (do Domingo de Ramos ao de Páscoa), Namorados (5 a 12 de junho), Festa Junina (13 a 30 de junho), Dia do Rock (13 de julho), Primavera (22 a 30 de setembro), Halloween (24 a 31 de outubro), Natal (1 a 26 de dezembro) e Ano Novo (27 de dezembro a 2 de janeiro). O tema padrão pode ser trocado a qualquer momento, mesmo durante a data.
  - **Novo tema:** o **+** ao lado da lista cria um tema seu, que começa igual ao padrão: nome, destaque, fundo e imagem. A janela mostra a prévia, e só **Salvar** guarda. Fechar o painel sem salvar mantém o rascunho até o SIREN fechar.
  - **Editar tema:** o lápis aparece quando o tema padrão é um dos seus, e lá também dá para excluir. Tema pronto não se edita.
  - **Cores:** o fundo fica sempre escuro, e o destaque tem limite de brilho, para os textos continuarem legíveis.
  - **Painéis:** cobrem quase todo o desenho do fundo, que aparece inteiro na barra de título e nas bordas.
  - **Imagem:** Luar (a lua do SIREN), a de qualquer tema ou uma sua, por **Importar**. Ela é copiada para o SIREN, aparece inteira, sem cortar nem esticar, e fica escurecida, se for clara. Quando a proporção é diferente da janela, a própria imagem desfocada preenche o que sobra.
  - O modo Leve e os slides da Retrospectiva ficam com as cores de sempre.
- **Início:** atalhos para abrir e tocar Músicas Curtidas e as suas playlists, cada um com as capas das últimas músicas dela (Não Curtidas fica só na barra lateral), o botão do Caos (passa para Só novas e já toca), Curtidas recentemente (da mais nova para a mais antiga), Seus mixes, Feito para você e Vale ouvir de novo (curtidas que não tocam há mais de dois meses, com as redescobertas do ECHO na frente). As fileiras mostram os cartões que cabem e andam pelas setas. Em dezembro e janeiro, um dos atalhos abre a Retrospectiva do ano.
- **Seus mixes:** playlists montadas sozinhas com Músicas Curtidas, por gênero (Mix Rock, Mix Sertanejo), década (Mix Anos 2000) e artista (Mix Linkin Park), cada uma com a foto do artista que mais aparece nela. Ficam num carrossel no Início, que gira sozinho a cada 9 segundos, para com o mouse em cima e começa num mix diferente a cada abertura, e num grupo próprio em Playlists, mudam quando as curtidas mudam e não aceitam edição à mão. Sem o ECHO, só os mixes de artista e de década aparecem. Quando as curtidas de um mix acabam, ele segue com faixas que você ainda não votou, do mesmo estilo, sugeridas pelo ECHO; o botão **Sem curtidas**, dentro do mix, toca só essas.
- **Descobertas da semana:** o primeiro mix da fileira, com até 30 faixas de artistas que você ainda não ouviu, parecidos com os que você curte. Vem do ECHO, renova toda segunda e fica guardado se o ECHO cair. Faixa votada sai do mix.
- **Listas de músicas:** Busca, Playlists, Fila, Artista, Histórico e Descoberta usam a mesma tabela: número, capa do álbum, título e artista, as colunas que você escolher e as ações da linha. O botão **Colunas**, no canto direito do cabeçalho da tabela (ou o clique direito no cabeçalho), liga e desliga álbum, visualizações, ano de publicação, curtidas e duração, além de origem e adicionada em na Fila e origem e tocada em no Histórico; o menu fica aberto para marcar várias de uma vez. Cada tela guarda a própria escolha. Onde a ordem não é sua (Busca, Artista, Histórico, Descoberta), clicar no cabeçalho ordena pela coluna, e o # volta à ordem original.
- **Busca:** parte do campo no topo da janela. Aba Músicas, direto no YouTube, por música, artista ou os dois; abas Artistas e Álbuns, pelo Deezer, com cartões que abrem a tela do artista ou o álbum. Nada depende do ECHO.
- **Descoberta:** botão Caos, Em Alta e Redescobertas, que vêm do ECHO. Sem o ECHO, as listas ficam vazias.
- **Histórico:** o que já tocou, guardado localmente e separado por dia, com busca por música ou artista. Mais linhas entram ao rolar. Toca como uma playlist: da música escolhida para baixo, sem repetir e sem as não curtidas; no modo Só novas, apenas as que ainda não têm voto. Cada linha tem curtir e não curtir (não curtir a que está tocando passa para a próxima), e a mesma música fica marcada em todas as vezes que tocou. Permite tocar a seguir, adicionar à fila e baixar a faixa selecionada.
- **Artistas:** lista com busca. Abre a tela do artista, no molde do Spotify: faixa larga com a foto da banda, o nome e os ouvintes mensais, play, **Aleatório** e **Seguir** (o artista vai para Sua Biblioteca e o ECHO passa a favorecê-lo), Populares (5, e **Mostrar mais** para as 10), Discografia (cartões de Álbuns ou Singles e EPs, com **Mostrar tudo**) e Suas curtidas. O cartão abre o álbum com as faixas na ordem do disco. Ao rolar, o play e o nome ficam presos no topo. Seguir ou deixar de seguir atualiza Sua Biblioteca na hora.
- **Álbuns:** os álbuns das músicas que você ouviu, curtiu ou pôs em playlists, em cartões com capa, artista e ano, do mais tocado ao menos, com busca por álbum ou artista. Conta o álbum com pelo menos duas músicas diferentes suas; do Caos, só as curtidas. O álbum de cada música vem do Deezer (o original ganha da coletânea), e a tela procura o de até 40 músicas novas a cada vez que abre. O cartão abre o álbum na tela do artista.
- **Playlists:** criar, renomear, excluir, adicionar e remover faixas, buscar dentro da playlist, tocar a lista e baixar a faixa selecionada. Por padrão mostram visualizações, data e curtidas no YouTube e a duração. A ordem padrão é a das mais vistas; arrastar uma faixa muda a ordem, que fica salva, e **Mais vistas** volta à ordem padrão. Músicas Curtidas e Não Curtidas são automáticas, mantidas pelos votos; Músicas Curtidas filtra por gênero e década, e o play leva só o que está filtrado.
- **Importar do YouTube:** playlist pública, ou link de um vídeo dentro dela.
- **Colar playlist (texto):** linhas "Artista - Título" de qualquer origem.
- **Fila:** arrastar para mudar a ordem; a origem do rádio de um mix aparece como "Rádio · Mix X". Vazia, sugere tocar uma playlist ou pedir Caos. As curtidas sorteadas aparecem com a origem "Curtidas".
- **Player expandido:** clicar na capa ou em Letras abre capa grande, letra e fila na mesma tela; clicar de novo, na seta ou Esc fecha. A letra sincronizada vem do LRCLIB e acompanha a música, e clicar numa linha leva a música até ela. O botão "Traduzir" só aparece se a tradução estiver ligada na configuração.
- **Retrospectiva:** telas em sequência, no molde do Wrapped do Spotify (2025 e 2026): abertura, minutos ouvidos, dias marcantes (os 5 dias com mais música e a mais tocada em cada), artista do ano com foto, cartão de fã do artista (faixas, dias, primeira vez, favorita), quiz da música do ano, músicas com capa, álbuns do ano e era musical (década mais ouvida, pelo ano de lançamento no Deezer), mês e horário de pico, gênero do ano quando o ECHO responde, você e o Spotify (paradas do Brasil e do mundo e ouvintes mensais), gêmeo de áudio (playlist pública do Deezer e uma sugestão), perfil de escuta (agora também Exigente e Repetidor), ano em livro e lugar de escuta (pela GAIA), recibo de escuta, Time Machine (com dois anos de histórico) e resumo. A era musical mostra a idade musical e pergunta o ano de nascimento uma vez, com navegação por clique nas metades da tela ou setas. Botões trocam o ano quando o histórico cobre mais de um, e um seletor mostra só um mês, numa versão mais curta. O resumo traz "Tocar top 50", "Salvar playlist" e "Compartilhar" (imagem salva em Imagens e copiada). Canais de AMV não entram no ranking de artistas, e os rankings só contam faixas escolhidas (fora do Caos) ou curtidas. O gráfico do ritmo mostra só os meses com música e, em janela larga, também as horas do dia.
- Um indicador mostra se o ECHO está disponível. Com ele no ar e sem sugestão nova, a seção "Feito para você" do Início não aparece.
- Efeitos visuais (gota d'água no clique, reflexo da lua e cáusticas) podem ser desligados na configuração.

## Integração com o ECHO

- Caos: o ECHO sugere a faixa de partida e as continuações; a ordem da fila continua sendo do usuário.
- Votos de curtir e não curtir valem na hora no SIREN. Com o ECHO desligado, ficam em `data/votos_pendentes.json` e seguem quando ele responde.
- O SIREN conta ao ECHO quanto de cada faixa foi ouvido, um sinal fraco.
- Curtidas feitas fora do SIREN (pela Gala ou pelo ERIS) aparecem em Músicas Curtidas em até 3 minutos, ou na hora ao trazer a janela para a frente.

## Configuração

`data/config.json`, com valor padrão para toda chave ausente: `modo_ui`, `pasta_downloads`, `acrylic_ativado`, `janela_translucida`, `fila_colunas`, `teclas_multimidia`, `aleatorio`, `repetir`, `efeitos_mouse_ativados`, `efeitos_ambiente_ativados`, `volume_inicial`, `audio_saida`, `equalizador_ganhos`, `youtube_cookies_file`, `lyrics_ativado`, `traducao_provedor` (`nenhum`, `gratis` ou `llm`) e `traducao_idioma_alvo`.

Variáveis de ambiente opcionais (`.env.example`): `ECHO_URL`, `GAIA_URL`, `YOUTUBE_COOKIES_FILE` e `LOKI_PLAYBACK_EVENT_PORT`.

## Scripts

- `scripts/importar_historico_logs.py`: recupera dos logs diários (pasta nova por padrão, ou `--pasta logs` para os antigos) as faixas que o histórico perdeu pelo limite antigo. Não duplica e guarda cópia em `data/backups/`. Rodar com o SIREN fechado.
- `scripts/sincronizar_votos_com_echo.py`: uso único, envia ao ECHO os votos que só existem no SIREN (opção `--simular` para ensaiar).
