# Changelog

Este arquivo registra as mudanças importantes do projeto. O formato segue o [Keep a Changelog](https://keepachangelog.com/pt-BR/1.1.0/) e as versões seguem o [Versionamento Semântico](https://semver.org/lang/pt-BR/).

## [Unreleased]

## [0.33.2] - 2026-12-29

### Mudado

- **Cores do dado:** dourado no Só novas, rosa no Só curtidas e um degradê das duas no Curtidas e novas, no lugar do roxo.

### Corrigido

- **Cor do dado mudava com o tema:** o de Ano Novo trocava o azul do Só novas por dourado, ao contrário do que a 0.33.1 dizia. Agora as cores são fixas.
- **Fechar durante um pedido ao ECHO:** o player espera o pedido terminar antes de encerrar.

## [0.33.1] - 2026-12-29

### Mudado

- **Uma cor para cada modo do dado:** azul no Só novas, rosa no Só curtidas e roxo no Curtidas e novas, no ícone e, no Completo, também no círculo do botão. As cores são as mesmas em todos os temas.

## [0.33.0] - 2026-12-29

### Mudado

- **Botão do dado com três modos:** cada clique passa ao próximo, como o Repetir: Só novas (o Caos de antes), Só curtidas ou Curtidas e novas, que é o padrão. A música atual fica, e as faixas automáticas da fila são trocadas na hora. Playlist, Histórico e o que você pôs na fila tocam até o fim, e só então o modo assume.

### Corrigido

- **Caos ligado ao abrir:** o SIREN decidia pela origem da última música, e se ela tivesse vindo do Caos ele voltava ligado. Agora a escolha fica guardada e vale ao reabrir e ao trocar entre Leve e Completo.
- **Só não votadas com o Caos desligado:** quando a fila acabava, o player religava o Caos sozinho. Como desligar podia deixar a fila vazia, isso acontecia na música seguinte. Agora só você muda o modo.

## [0.32.5] - 2026-12-27

### Mudado

- **Busca com um campo só:** saíram o campo e o botão Buscar da página, que repetiam o campo do topo da janela.

### Corrigido

- **Buscar de novo durante uma busca** era ignorado. Agora a nova toma o lugar da anterior.

## [0.32.4] - 2026-12-27

### Corrigido

- **Fundo do tema por cima dos textos:** o desenho ficava atrás, mas o menu, o conteúdo e a barra do player deixavam passar metade dele. Agora passa 14%, em todos os temas e nas imagens importadas, e o desenho continua forte na barra de título e nas bordas. O nome e os botões da janela ganharam o mesmo véu.
- **Barras claras na linha marcada:** o estilo do Windows 11 punha uma em cada coluna das tabelas.
- **Linha marcada marrom:** o dourado translúcido do Ano Novo virava marrom. A marcação das listas agora é neutra em todos os temas.

## [0.32.3] - 2026-12-26

### Corrigido

- **Nomes compridos cortados:** na página do artista e na do álbum, o nome alargava a tela e escondia as colunas e os botões da direita. Na barra do player, em Playlists, Artistas e Álbuns, ele terminava no meio da letra. Agora ganha reticências, com o nome inteiro ao passar o mouse, ou quebra a linha.
- **Retrospectiva:** nomes compridos saíam pela lateral, e títulos grandes ficavam uns por cima dos outros. A tela agora cresce e rola quando precisa.
- **A SEGUIR:** no player expandido, a ponta das linhas ficava escondida depois de estreitar a janela.

### Interno

- `tests/test_largura.py` mede todas as telas do Modo Completo, a Retrospectiva, os painéis e o Modo Leve na menor largura, com o componente `largura-qt`.

## [0.32.2] - 2026-12-26

### Corrigido

- **Números com ponto a cada 3 casas** nas contagens de músicas, faixas, artistas, álbuns e reproduções, no menu lateral e na Retrospectiva (`1.234 músicas`). Antes só o Histórico e parte da Retrospectiva usavam.
- **Número da linha acima de 999** sumia na tabela de faixas, porque a coluna era estreita.

### Interno

- Componente `formato` (`siren/core/formato.py`), cópia da fonte na GAIA, no lugar das trocas de vírgula repetidas.

## [0.32.1] - 2026-12-25

### Corrigido

- **Imagem importada aparecia cortada** quando a proporção dela era diferente da janela. Agora ela aparece inteira, sem esticar, e as sobras são preenchidas por ela mesma, desfocada.

## [0.32.0] - 2026-12-24

### Adicionado

- **Temas seus.** O **+** ao lado do tema padrão cria um tema com nome, destaque, fundo e imagem, e **Importar** traz uma imagem do PC. A janela mostra a prévia, e só **Salvar** guarda. O lápis edita ou exclui.

### Mudado

- **Painel Aparência enxuto:** de cara, só o tema padrão e os temas sazonais. Pedido do usuário: "eu n quero é esse tanto de opcao logo de cara".
- **Tema padrão nunca trava:** com os sazonais ligados, o tema da época vale só durante a data, e a lista continua mostrando o padrão.
- **Tema pronto não se edita mais.** Quem já tinha mudado cores ou imagem de um deles ganha um tema próprio com o mesmo visual.

## [0.31.0] - 2026-12-24

### Adicionado

- **Mais 16 temas no painel Aparência.** Sem data: Aniversário, Aurora, Chuva, Constelações, Cyberpunk, Fantasia, Fundo do mar, GAIA, Gatos, Japão, Pixel art, Synthwave e Vinil. De época: São Patrício (17 de março), Dia do Rock (13 de julho) e Primavera (22 a 30 de setembro).

### Mudado

- **Fundos mais leves:** Carnaval, Páscoa, Namorados, Festa Junina, Cerejeira, Floresta e Ano Novo ganharam arte nova, só no topo e nos cantos, e cores que combinam com ela. Pedido do usuário: "é p ser algo leve, principalmente no topo e bordas".
- **Lista de temas** separada em três grupos: Normal, sem data e de época.

### Corrigido

- **Faixa branca** em cima e embaixo das listas abertas nos painéis Aparência e Som.

## [0.30.0] - 2026-12-24

### Adicionado

- **Sete temas novos no painel Aparência**, cada um com cores e imagem de fundo próprias. Espaço, Floresta e Cerejeira valem quando escolhidos. Carnaval, Páscoa, Namorados e Festa Junina também entram sozinhos na data, com os **Temas sazonais** ligados; as datas do Carnaval e da Páscoa são calculadas a cada ano.

## [0.29.1] - 2026-12-24

### Corrigido

- **Janelinhas piscando:** ao abrir Álbuns, a página de um artista ou a busca por artistas e álbuns, cada cartão aparecia por um instante como uma janela própria do Windows. O mesmo acontecia com as capas do slide de álbuns da Retrospectiva.

## [0.29.0] - 2026-12-24

### Mudado

- **Tema, cores e imagem trocam na hora**, na própria janela e com a música tocando. O painel Aparência perdeu a prévia e o botão **Aplicar**: cada escolha já aparece e fica salva. Ao arrastar na paleta, a janela muda quando o mouse para. Pedido do usuário: "essa mudança tem q ser mais instantanea".

### Corrigido

- **Vários SIREN abertos ao trocar o tema:** cada Aplicar abria outro SIREN, e o anterior só fechava quando o novo começava a tocar. Com a faixa recusada pelo YouTube, eles se acumulavam. A troca de tema não abre mais outro SIREN.
- **Miniplayer e modo Completo abertos juntos:** clicar de novo durante a troca de modo não abre mais um terceiro, e o modo antigo fecha mesmo quando o YouTube recusa a faixa.

## [0.28.0] - 2026-12-24

### Adicionado

- **Painel Aparência**, no botão de paleta, no molde do Wallpaper Engine: tema e imagem de fundo em listas, cores de destaque e de fundo numa paleta (cores prontas, quadro de tons ou código) e o interruptor **Temas sazonais**. Uma prévia mostra o resultado, e nada muda até **Aplicar**, que reabre a janela sem parar a música. Cada tema guarda as próprias cores. Quem estava no Automático fica com os sazonais ligados. Pedido do usuário: "faz igual o wallpaper engine, coloca uma config q permite escolher o layout pelos dropdowns, personalizar com as cores p paleta e a opcao de Usar temas sazonais automaticamente".

### Corrigido

- **Nomes de mix cortados no Início:** o nome em duas linhas perdia a segunda quando os mixes eram atualizados com a tela aberta.
- **Painel Som sem fundo:** abria transparente, com a tela aparecendo atrás das opções.

## [0.27.1] - 2026-12-24

### Corrigido

- **Caos tocava música já votada** quando o voto vinha depois de ela entrar na fila, por exemplo pelo Histórico. Agora ela é pulada quando chega a vez. A que você curte na própria Fila continua nela.

## [0.27.0] - 2026-12-24

### Mudado

- **O Histórico toca como playlist:** ao tocar uma música dele, a fila segue a lista da tela, da linha escolhida para baixo, sem repetir música e sem as não curtidas. Pular ou não curtir vai para a próxima do Histórico; não curtir pela própria linha também, se for a que está tocando.
- **Caos com o Histórico:** ligado, a próxima é a primeira do Histórico ainda sem voto, e quando a lista acaba ele continua com as sugestões do ECHO. Ligar ou desligar o Caos no meio não troca a fila. Pedido do usuário: "é como se o historico fosse uma playlist, e se o modo caos ta ativo, vai p proxima sem voto".

## [0.26.0] - 2026-12-24

### Adicionado

- **Curtir e não curtir no Histórico**, em cada música que já tocou. O voto marca todas as vezes que a mesma música aparece, e clicar de novo tira. Pedido do usuário: "quero poder ver as ultimas musicas tocadas tbm [...] P mim sair pondo deslike nelas".

### Corrigido

- **Troca de endereço com defeito (0.25.2):** o segundo pedido ia direto ao vídeo, e o YouTube o barrava como robô. Agora repete a busca, que passa. Música escolhida na Busca que for barrada ainda é procurada pelo nome.

## [0.25.2] - 2026-12-24

### Corrigido

- **Músicas puladas por "erro do MPV":** desde 17 de dezembro, cerca de 3 em cada 10 endereços de áudio do YouTube só liberam o começo do arquivo. O SIREN agora testa o endereço antes de tocar e pede outro quando ele vem com defeito, até 3 por música.
- **Bloqueio do YouTube:** quando ele pede para confirmar que você não é um robô, o SIREN para de tentar outros vídeos e espera 1 minuto antes de um novo pedido. Antes, uma música só podia disparar mais de dez pedidos seguidos.

## [0.25.1] - 2026-12-24

### Corrigido

- **Datas dos temas no Automático**, iguais às aprovadas no Catálogo de design: Halloween de 24 a 31 de outubro e Ano Novo de 27 de dezembro a 2 de janeiro. A 0.25.0 saiu com períodos mais longos.

## [0.25.0] - 2026-12-24

### Adicionado

- **Temas de época no modo Completo:** Natal, Ano Novo e Halloween, com imagem de fundo na janela inteira e cores próprias, no estilo dos temas de estação do Wallpaper Engine. No **Automático**, que vem ligado, o SIREN muda sozinho pela data; o botão de paleta, no topo, fixa um tema ou volta ao Normal. Escolha do usuário no Catálogo de design (peça `temas-epoca`, opção 4).

## [0.24.0] - 2026-12-24

### Mudado

- **Atalhos do Início com as capas das suas músicas**, em linhas baixas no molde do Spotify, no lugar dos banners com desenhos genéricos. A Retrospectiva virou um dos atalhos, sem o banner colorido. Escolha do usuário no Catálogo de design (peça `siren-inicio`, opção 1).

### Removido

- **Não Curtidas** saiu do Início; continua na barra lateral. Pedido do usuário: "n vejo sentido no banner de nao curtidos".

## [0.23.1] - 2026-12-24

### Mudado

- **Curtidas recentemente** no Início, no lugar de Ouvidas recentemente: as 20 últimas curtidas, da mais nova para a mais antiga. A fileira muda na hora ao curtir ou tirar a curtida.

### Corrigido

- **Título longo nos cartões de música** do Início termina em reticências, em vez de cortado no meio da letra.

## [0.23.0] - 2026-12-24

### Alterado

- **Dicas no balão do ecossistema** (componente `dica-qt` v3, da GAIA), nos dois modos: título em dourado, texto que quebra em até 360 px e seta apontando para o botão. Todos os textos foram revistos; a dica da Retrospectiva virou lista e a do Caos diz o que ele faz também quando desligado. Pedido do usuário: "vamos fazer o msm com essas dicas para levar aos outros projetos".

## [0.22.0] - 2026-12-24

### Adicionado

- **Botão Caos no player** - ao lado do não curtir, nos dois modos. Ligado, mantém a música atual e troca a fila por músicas sem voto; desligado, devolve a fila de antes.
- **Play sempre toca algo** - sem música e sem fila, o play liga o Caos. Com o ECHO fora do ar, tocam as curtidas em ordem sorteada ou, sem curtidas, o histórico.
- **Player expandido** - clicar na capa ou em Letras abre capa grande, letra e fila na mesma tela. Clicar numa linha da letra leva a música até ela, e Esc fecha.
- **Painel Som** - saída de áudio e equalizador de seis faixas, com ajustes prontos.
- **Ouvidas recentemente** e **Vale ouvir de novo** no Início, a segunda com curtidas que não tocam há mais de dois meses, mesmo sem o ECHO.
- **Abas na Busca** - Músicas, Artistas e Álbuns.
- **Filtros em Músicas Curtidas** - por gênero e por década. O play leva só o que está filtrado.
- **Retrospectiva por mês** - um seletor troca entre o ano todo e cada mês com música.

### Mudado

- **Seus mixes virou carrossel** - gira sozinho a cada 9 segundos, para com o mouse em cima, tem setas e começa num mix diferente a cada abertura.
- **Histórico por dia** - Hoje, Ontem e as datas, com busca e sem o limite de 50 músicas: mais linhas entram ao rolar.
- **Botão do Modo Leve** - a lua, que lembrava modo escuro, deu lugar a um ícone de miniplayer.
- As fileiras de cartões não têm mais barra de rolagem: mostram os que cabem e andam pelas setas.
- Com uma playlist aberta, o cabeçalho geral de Playlists some e sobra mais espaço para as faixas.

### Corrigido

- **SIREN caía ao fechar** - com capas ou buscas ainda baixando, o processo terminava com erro e podia deixar um processo auxiliar aberto. Agora sai direto depois de salvar a sessão.
- **Música começando sozinha na abertura** - se o áudio da última faixa, ainda pausada, falhava duas vezes, outra começava a tocar.
- **Janela estreita** - as tabelas não pedem mais rolagem para o lado nas colunas padrão, o título não encosta no coração e as setas da Retrospectiva não ficam sobre o texto.

## [0.21.0] - 2026-12-24

### Adicionado

- **Botões na prévia da barra de tarefas** - com o mouse sobre o ícone do SIREN, a miniatura mostra Curtir, Anterior, Tocar ou Pausar e Próxima, nos modos Leve e Completo. O coração fica preenchido na faixa curtida, e sem música os quatro ficam apagados. Os ícones acompanham a barra clara ou escura.

### Corrigido

- **"ECHO conectado" e "ECHO offline" ao mesmo tempo** - o Início tratava lista vazia como ECHO fora do ar e não perguntava de novo quando ele voltava. Agora a barra lateral e o Início mudam juntos, em até 15 segundos depois de o ECHO subir na abertura, e "Feito para você" some quando o ECHO está no ar sem sugestão nova.
- **Títulos cortados nos cartões** - nomes como "Descobertas da semana" e "Mix Zé Neto & Cristiano" ocupam duas linhas em vez de terminar em reticências.

## [0.20.0] - 2026-12-08

### Adicionado

- **Descobertas da semana** - primeiro mix da fileira do Início e do grupo de mixes em Playlists: até 30 faixas de artistas que você ainda não ouviu, parecidos com os que você curte, renovadas toda segunda. A lista vem pronta do ECHO (`GET /descobertas`, ECHO 0.9.0) e fica guardada em `data/mixes.json`, então continua lá com o ECHO fora do ar. Na primeira abertura da semana o ECHO leva uns 3 minutos para montar a lista, e o SIREN pergunta de novo a cada 20 s até ela chegar. Faixa votada sai do mix na atualização seguinte, e quando o mix acaba ele segue com sugestões do ECHO a partir das próprias descobertas.

### Mudado

- A fileira de mixes do Início passou a se chamar "Feitos para você", porque as Descobertas não saem das curtidas.

## [0.19.1] - 2026-12-08

### Mudado

- **TODO zerado** - o duplo clique na faixa de cima maximiza e o clique em espaço vazio não atravessa a janela, os dois confirmados no uso. O resolver avançado (segunda fonte de áudio e cache de URL) saiu da lista: o plano B já cobre as falhas vistas no log.

## [0.19.0] - 2026-12-08

### Adicionado

- **Álbuns** - item novo na barra lateral, depois de Artistas: os álbuns das músicas que você ouviu, curtiu ou pôs em playlists, em cartões com capa, artista e ano, do mais tocado ao menos, com busca. Conta o álbum com pelo menos duas músicas diferentes suas; do Caos, só as curtidas. O cartão abre o álbum na tela do artista.
- **Testes no GitHub** - toda PR roda os testes e o lint num Windows do GitHub Actions.

### Mudado

- **Resolver em processo à parte** - o yt-dlp roda num processo auxiliar, e a janela engasga menos ao carregar uma faixa (medido: a maior pausa caiu de 242 ms para 57 ms). Se o processo cair, a resolução volta para a thread, como antes.
- **Log no componente do ecossistema** - `registro.py` virou cópia do componente `log` da GAIA, e os eventos do player passaram para `log_player.py`. Erros do yt-dlp entram como WARNING (antes, INFO) e não saem mais duplicados pelo stderr.
- **Janela do Completo dividida** - a sidebar e a barra do player saíram do `main_window.py` para arquivos próprios. O visual não muda.

### Corrigido

- **Vídeo com restrição de idade** - quando o primeiro resultado não tocava, o plano B tentava o mesmo vídeo de novo ("10 Years - Wasteland" falhava três vezes por dia no log). Agora pula para o próximo resultado.
- **Seguir artista** - Sua Biblioteca não atualizava na hora ao seguir ou deixar de seguir: a ligação ficava depois de um `return` e nunca rodava.
- **Testes instáveis** - dois testes falhavam só na suíte completa: uma thread de um teste gravava no cache do seguinte, e a espera pela capa estourava com a máquina carregada.
- **Código morto** - saiu a tela "em construção", que ninguém abria, e a descrição de `obter_generos` diz que as tags vêm do MusicBrainz (aviso do ECHO 0.8.0).

## [0.18.2] - 2026-12-07

### Corrigido

- **Botão Colunas** - volta o botão com ícone e texto, agora menor e no canto direito do cabeçalho da tabela, no lugar do ícone sozinho. O menu abre embaixo dele, com a borda direita alinhada à do botão.

## [0.18.1] - 2026-12-07

### Mudado

- **Colunas dentro da tabela** - o botão Colunas saiu do topo das telas e virou um ícone no canto direito do cabeçalho de cada tabela, ao lado dos títulos que ele liga e desliga.
- **Ano na coluna Publicada** - mostra o ano ("2007") no lugar de "há 19 anos".

## [0.18.0] - 2026-12-07

### Adicionado

- **Seguir artista** - o botão **Seguir** da tela do artista põe o artista em Sua Biblioteca, com foto redonda, e avisa o ECHO, que passa a tratá-lo como favorito nas recomendações. Clicar de novo em **Seguindo** tira o artista da biblioteca; o ECHO não tem como desfazer o favorito.

## [0.17.0] - 2026-12-07

### Adicionado

- **Capa do artista** - o topo da tela do artista virou uma faixa larga com a foto da banda (TheAudioDB), o nome grande por cima e os ouvintes mensais do Spotify ao lado da nota do ECHO.
- **Aleatório no artista** - ao lado do play, toca as populares e as 50 mais tocadas do artista em ordem embaralhada.
- **Barra fixa ao rolar** - descendo a tela do artista ou do álbum, o play e o nome ficam presos no topo.
- **Capa do álbum nas músicas** - todas as listas mostram a capa do álbum de cada música (Deezer), no lugar do desenho genérico.

### Mudado

- **Mostrar mais** - o botão das Populares passou de "Ver mais" para "Mostrar mais", como no Spotify.

### Corrigido

- **Mancha no botão Colunas** - depois de fechar o menu, o botão ficava com uma área mais clara onde foi clicado.

## [0.16.0] - 2026-12-07

### Adicionado

- **Artista no molde do Spotify** - a tela do artista ganhou foto, as Populares em 5 com **Ver mais** para as 10 e a seção **Discografia**: cartões com capa, ano e tipo, filtrados em Álbuns ou Singles e EPs, numa fileira com **Mostrar tudo**. O cartão abre o álbum com capa, ano, número de músicas, duração total e as faixas na ordem do disco; o play toca o álbum a partir dali. Sem o ECHO, as Populares vêm do Deezer.

## [0.15.2] - 2026-12-06

### Alterado

- **Vidro pelo componente do ecossistema** - o `win32_dwm.py` virou `siren/ui/vidro.py`, cópia marcada do componente `vidro` da GAIA (`Project-GAIA/docs/COMPONENTES.md`). O visual do Modo Completo não muda.

### Corrigido

- **Fundo da janela translúcida** - a janela de topo agora pinta o próprio QSS (o fundo translúcido desligava isso). Sem Acrylic, o fundo sólido de reserva passa a aparecer de verdade.

## [0.15.1] - 2026-12-06

### Corrigido

- **Hover na linha inteira** - passar o mouse numa lista acendia só a célula embaixo do cursor; agora acende a linha toda, como o clique.
- **Menu Colunas** - as colunas ligadas ganham um check azul (antes não dava para ver o que estava marcado), o menu continua aberto para marcar várias de uma vez e perdeu o título repetido.
- **Botão Colunas** - não fica mais com contorno nem cor de hover depois de fechar o menu.
- **Botão de tocar** - círculo azul sólido, sem o degradê e a borda clara que deixavam o contorno borrado (Artista e Início).

## [0.15.0] - 2026-12-06

### Mudado

- **Todas as listas na mesma tabela** - Busca, Playlists, Fila, Artista, Histórico e Descoberta mostram as faixas do mesmo jeito: número, capa, título, artista, as colunas escolhidas e as ações. O botão **Colunas** (ou o clique direito no cabeçalho) liga álbum, visualizações, data, curtidas e duração em qualquer lista, e cada tela guarda a sua escolha. Histórico e Descoberta deixam de ser só texto; nas listas cuja ordem não é sua, clicar no cabeçalho ordena pela coluna.

### Corrigido

- **Origem do rádio do mix na Fila** - aparecia como "Caos:mix linkin park"; agora "Rádio · Mix Linkin Park".

## [0.14.0] - 2026-12-06

### Adicionado

- **Mix que continua depois das curtidas** - quando as curtidas de um mix acabam, ele segue com faixas que você ainda não votou, do mesmo estilo, sugeridas pelo ECHO e conferidas pelo SIREN (gênero, década ou artista). Dentro do mix, o botão **Sem curtidas** toca só essas. Mix de artista usa as populares do ECHO e as mais tocadas no Deezer.
- **Playlists com os dados da Busca** - cada faixa mostra visualizações, data e curtidas no YouTube, artista e duração. A lista começa pelas mais vistas; arrastar uma faixa muda a ordem, que fica salva, e **Mais vistas** volta à ordem padrão. Os dados são buscados em segundo plano, com o andamento na tela, e ficam em cache por 30 dias.

### Corrigido

- **"Requested format is not available" do yt-dlp** - o SIREN forçava o cliente `android` do YouTube, que passou a entregar só o vídeo de 360p ou nada, e faixas eram puladas várias vezes por dia. Agora usa os clientes padrão do yt-dlp (áudio 251 nos mesmos vídeos), atualizado para a 2026.12.6.
- **Erro no log ao fechar** - um timer da tela Tocando Agora lia o MPV já encerrado e gravava um `ShutdownError` a cada saída.

## [0.13.0] - 2026-12-06

### Adicionado

- **Seus mixes** - playlists automáticas feitas com Músicas Curtidas, no molde dos mixes do Spotify: por gênero (Rock, Pop, Eletrônica, Sertanejo...), por década (Anos 2000, 2010...) e por artista (os 10 com mais curtidas). Aparecem numa fileira no Início e num grupo em Playlists, cada uma com a foto do artista mais frequente nela. São refeitas sozinhas quando as curtidas mudam e não aceitam edição. O gênero vem das tags que o ECHO guarda, resumidas numa família por artista, e o ano vem do Deezer.

## [0.12.1] - 2026-12-06

### Corrigido

- **Escutas trazidas do ECHO no ranking só quando curtidas** - as escutas de 26/08 a 06/09 voltaram ao histórico (492, sem os dias 27 e 28/08, que tinham cara de teste). Como o ECHO não registra se a faixa foi escolhida ou tocou sozinha, a origem `echo` segue a regra do Caos: conta nos minutos e nos meses e só entra nos rankings se estiver em Músicas Curtidas.

## [0.12.0] - 2026-12-06

### Adicionado

- **O que faltava do Wrapped, com dados públicos e sem conta paga** - a API do Spotify pede app com Premium desde 2026-02 e não entrega o que outros usuários ouvem, então cada item social virou a versão possível:
  - **Você e o Spotify** (no lugar da Wrapped Party): quantas das suas 50 mais ouvidas já foram top 200 semanal no Brasil e no mundo (tabelas do kworb.net) e os ouvintes mensais dos seus 5 artistas, do mais de nicho ao mais popular.
  - **Cartão de fã com ouvintes mensais** (no lugar do ranking de fã): "um dos 457 mil ouvintes mensais dele no Spotify", lido da página pública do artista, com o id vindo do MusicBrainz.
  - **Gêmeo de áudio:** a playlist pública do Deezer com mais artistas em comum com os seus, anônima como no Spotify, e uma música dela que você nunca ouviu, com botão de tocar.
  - **Idade musical:** quem ouve música lançada em média em X "tem" a idade de quem tinha 17 anos em X. O slide da era pergunta o ano de nascimento uma vez (`ano_nascimento` no config) para comparar.
  - **Seu ano em livro e lugar de escuta:** gerados pela GAIA (`POST /siren/retrospectiva_texto`, GAIA 0.153.0) e guardados em `data/capas/textos.json`. Sem a GAIA, o slide não entra.
  - **Time Machine:** cada ano lado a lado (minutos, artista, música e perfil); aparece quando o histórico tiver dois anos.

## [0.11.0] - 2026-12-06

### Adicionado

- **Retrospectiva no molde do Wrapped 2025 e 2026** - seis slides novos: dias marcantes (os 5 dias com mais música e a mais tocada de cada), cartão de fã do artista do ano (faixas, dias juntos, primeira vez, mês de pico e favorita), quiz da música do ano (quatro opções, a certa em dourado), álbuns do ano com capa, era musical (década de lançamento mais ouvida e o ano mediano) e recibo de escuta (top 5 com vezes e minutos, repetição média, puladas, playlist do ano e total).
- Álbum e ano de lançamento das cem faixas mais ouvidas pelo Deezer (`capas.info_faixa`), ficando com a versão mais antiga do mesmo artista; cache em `data/capas/info.json`.
- Perfis Exigente (40% ou mais de puladas) e Repetidor (cada música tocada 4 vezes ou mais, em média).

## [0.10.0] - 2026-12-06

### Alterado

- **Ranking da Retrospectiva só com o que você escolheu** - artistas, músicas, top 50 e gêneros contam só faixas que não vieram do Caos, ou faixas do Caos que estão em "Músicas Curtidas". O Caos era 94% do tempo ouvido e enchia o ranking de artistas nunca escolhidos. Minutos, mês, horário e perfil continuam contando tudo.
- Os slides limitam o conteúdo a 760 px de largura: em tela cheia, o botão de tocar fica perto do nome da música em vez de ir para a borda.

### Adicionado

- **Gráfico do ritmo responsivo** - as barras de mês vão só do primeiro ao último mês com música, com as horas ouvidas em cima de cada uma. Com espaço sobrando, aparece ao lado um gráfico das horas do dia com o pico em dourado; em janela estreita ele some.

## [0.9.0] - 2026-12-06

### Adicionado

- **Fotos e capas na Retrospectiva** - foto do artista do ano e dos quatro seguintes, capa de cada música do top 5 e foto no resumo. Vêm da API pública do Deezer, sem chave (`integrations/capas.py`), aceitas só quando o nome do artista bate, e ficam guardadas em `data/capas/`. Sem rede, o slide aparece sem imagem e tenta de novo na próxima vez; "não achou" fica guardado por 30 dias.
- **Slide de gênero do ano** - os gêneros dos 50 artistas mais ouvidos vêm do ECHO (rota `GET /generos`, ECHO 0.6.0), pesados pelos minutos de cada artista; tags que não são gênero ("seen live", país, década) ficam de fora. Com o ECHO fora do ar, o slide não aparece.
- **Compartilhar** - botão no resumo que salva "SIREN Retrospectiva AAAA.png" (quadrada, 720 px) em Imagens e copia a imagem para a área de transferência.
- **Cartão da Retrospectiva no Início** - em dezembro destaca o ano atual e em janeiro o que acabou; o clique abre a Retrospectiva naquele ano.
- **`scripts/corrigir_amv_historico.py`** - troca 25 entradas de AMV conhecidas (canal e nome do vídeo) pelo artista e título oficiais, com cópia do histórico antes.
- **`scripts/importar_escutas_echo.py`** - traz as escutas registradas pelo ECHO antes do primeiro dia do histórico local. Elas só têm o dia, então entram com `sem_hora` e ficam fora do horário de pico.

### Alterado

- **Histórico em JSON Lines** (`data/historico_local.jsonl`) - cada faixa nova é acrescentada ao fim e o tempo ouvido reescreve só a última linha; antes o arquivo inteiro (até 8 MB) era regravado a cada faixa. Linha cortada por queda de energia é ignorada. O `historico_local.json` antigo é convertido na primeira leitura e fica como `.json.migrado`.
- **Canais de AMV fora do ranking de artistas** - os artistas da playlist "AMVs" e "Desconhecido" continuam somando minutos e músicas, mas não disputam o artista do ano.
- O artista do ano mostra a foto acima do nome, e o vermelho do slide trocou o âmbar puxado para o marrom.

## [0.8.0] - 2026-12-06

### Alterado

- **Voto tirado fora do SIREN também sai dele (2026-12-06)** - a sincronização com o ECHO (0.7.0) só trazia curtidas e descurtidas novas. Uma faixa que perdeu o voto pelo ERIS ou pela Gala continuava em Músicas Curtidas. Agora o voto local que não existe mais no ECHO sai das duas playlists (`playlists.aplicar_votos_echo(..., remover_ausentes=True)`). Três proteções: só remove com as duas listas do ECHO lidas com sucesso (novo `echo_client.obter_votos`, que devolve None com o ECHO fora do ar em vez de listas vazias), nunca tira voto que ainda está na fila de envio (lida antes e depois da consulta) e não remove nada se mais de 20 votos sumirem de uma vez (`LIMITE_REMOCOES_SYNC`). Nos dados reais, os 2.370 votos do SIREN e do ECHO batem um a um.

## [0.7.1] - 2026-12-05

### Alterado

- **Log no padrão do ecossistema** - o player gravava `logs/AAAA-MM-DD.log` dentro do repositório, com 60 dias de retenção e linhas só com a hora. Agora `siren/core/registro.py` (modelo da CLIO) grava em `%LOCALAPPDATA%\Ecossistema\SIREN\Logs\AAAA-MM-DD.log`, com 30 dias de retenção, nível e módulo em cada linha e traceback completo. `print`, stderr e exceções não tratadas também vão para o log. `registrar(texto)` continua igual para quem chama e grava uma linha INFO do logger `siren.player`. A configuração é feita só em `siren/main.py`. Os logs antigos de `logs/` não foram movidos.
- **`scripts/importar_historico_logs.py`** lê por padrão a pasta nova, entende o formato novo e o antigo, e aceita `--pasta logs` para os logs velhos do repositório.

## [0.7.0] - 2026-12-04

### Alterado

- **Curtidas do ECHO chegam sem reabrir o SIREN (2026-12-04)** - os votos do ECHO eram lidos só ao abrir o modo Completo, então uma curtida feita pela Gala ("que música é essa?", GAIA 0.115.0) ou pelo ERIS só aparecia em Músicas Curtidas depois de reiniciar. Agora a leitura se repete a cada 3 minutos e ao trazer a janela para a frente (no máximo a cada 20 s). O coração da faixa tocando e a tela da playlist aberta se atualizam juntos (`ControladorReproducao.recarregar_votos`).
- **Votos do ECHO aplicados em lote** (`playlists.aplicar_votos_echo`) - o arquivo de playlists é lido e gravado uma vez só, e só muda faixa com voto diferente; antes eram duas leituras do arquivo (200 KB) por faixa votada. Com os votos reais (834 curtidas e 1.536 descurtidas), a rodada sem mudança leva 40 ms e não grava nada. Voto local ainda na fila de envio ao ECHO (`votos_pendentes.ids_pendentes`) não é sobrescrito pelo voto antigo dele.

## [0.6.0] - 2026-12-02

### Adicionado

- **Retrospectiva do ano (2026-12-02)** - pedido do usuário: "algo como a retrospectiva do Spotify". Item novo na barra lateral do modo Completo, com sete telas em sequência e barra de progresso em segmentos: abertura (a primeira faixa do ano), minutos ouvidos (número que sobe do zero, dias com música, maior sequência e dia recorde), artista do ano e o top 5, músicas do ano com botão de tocar, mês mais musical com gráfico por mês e o horário de pico, perfil de escuta (Coruja, Fiel, Explorador, Maratonista ou Eclético) e um resumo final com "Tocar top 50" e "Salvar playlist" (cria "Top AAAA"). Clique na metade direita ou seta para a direita avança; metade esquerda ou seta para a esquerda volta. Com mais de um ano no histórico, botões no topo trocam o ano. O cálculo fica em `core/retrospectiva.py`; a tela em `ui/full/views/retrospectiva.py`.
- **Tempo ouvido no histórico (2026-12-02)** - cada entrada de `data/historico_local.json` ganha `segundos` quando a faixa sai (`historico_local.registrar_segundos`, chamado junto do envio de tempo de escuta ao ECHO). Entradas antigas têm o tempo estimado pelo intervalo até a faixa seguinte, limitado pela duração em `cache_faixas`.
- **`scripts/importar_historico_logs.py` (2026-12-02)** - recupera dos logs diários (`TOCANDO` e `ESCUTA`) as faixas que o histórico perdeu pelo limite antigo, sem duplicar, e guarda cópia do anterior em `data/backups/`. No histórico real: 500 entradas viram 3.620 (desde 2026-10-06).

### Alterado

- **Histórico guarda até 60 mil faixas (2026-12-02)** - o limite de 500 cobria só umas três semanas; a Retrospectiva precisa do ano inteiro.
- **Ranking da Retrospectiva pelo tempo ouvido, e só conta faixa que passou de 30 s** - pela contagem simples, o primeiro artista era um canal de AMV com 69 faixas puladas e 2 h 45 min no total.

## [0.5.0] - 2026-11-12

### Adicionado

- **Tempo de escuta enviado ao ECHO (2026-11-12)** - pedido da sessão do ECHO: a rota `/radar/feedback_passivo` só recebia dado do ERIS, e o ajuste por faixa pulada cedo ou ouvida até o fim estava sem informação do SIREN desde 2026-09-06. Quando outra faixa começa, o SIREN manda quanto da anterior foi ouvido: fração 1,0 se acabou sozinha; se foi trocada antes (próxima, anterior, não curtir, clique noutra faixa), a fração e o segundo em que saiu (`echo_client.enviar_feedback_passivo`). O envio roda numa thread e falha em silêncio com o ECHO desligado (sinal fraco, sem fila de pendentes). Não contam como pulo: faixa que o MPV largou por erro, retomada que nunca saiu da pausa e fechar o SIREN. Cada envio aparece no log como `ESCUTA artista - título: até o fim` ou `pulada em Ns (P%)`.

### Corrigido

- **Teste de thread instável (2026-11-12)** - `test_resolucao_roda_em_thread_e_a_chamada_volta_na_hora` media o relógio e falhava com a máquina carregada; agora usa um evento que só é liberado depois de a chamada voltar.

## [0.4.0] - 2026-11-09

Revisão do projeto a partir de 34 dias de log real (3.282 faixas tocadas).

### Corrigido

- **A música parava em silêncio quando o MPV perdia a faixa (2026-11-09)** - o log tinha 112 registros de "POSIÇÃO PARADA", muitos com o MPV sem faixa nenhuma e a interface ainda em "tocando" (um caso ficou 28 minutos assim). O `Player` só reagia ao fim de faixa normal e ignorava o fim por erro (endereço do YouTube vencido depois de uma pausa longa, conexão que caiu). Agora `Player.observar_erro` avisa o controlador, que acha o áudio de novo e continua da mesma posição (`_recuperar_faixa`); se a mesma faixa falhar outra vez, pula para a próxima. A vigia de posição parada também recupera quando o MPV está sem faixa (`idle_active`) ou parado de verdade por 20 s depois de recriar a saída de áudio. Com o MPV sem faixa, o play acha o áudio de novo em vez de não fazer nada. Validado ao vivo: erro forçado em 62 s, a faixa voltou sozinha no mesmo ponto.
- **Trocar de faixa congelava a janela (2026-11-09)** - `tocar_faixa` chamava o yt-dlp na thread da interface, e o plano B do resolver podia abrir até 10 vídeos em sequência. A resolução passou para uma thread (`_ResolverWorker`): a chamada volta na hora, o player mostra "Carregando artista - título…" e a faixa anterior segue tocando até a nova ficar pronta. Um pedido novo substitui o que ainda resolvia. Medido ao vivo: a primeira resolução levou 8 s com a interface respondendo (maior pausa 0,9 s, antes eram os 8 s inteiros).
- **A Busca podia tocar um vídeo diferente do clicado (2026-11-09)** - o clique mandava só título e canal, e o resolver pesquisava de novo por texto. Agora o endereço do resultado vai até o resolver (`resolver_stream(..., url=)`), que abre exatamente aquele vídeo; se ele não tocar, cai na pesquisa por texto.
- **Voto travava a janela e se perdia com o ECHO desligado (2026-11-09)** - o envio ao ECHO era feito na thread da interface, com espera de até 15 s. Agora o voto vale na hora nas playlists locais, entra em `data/votos_pendentes.json` (`core/votos_pendentes.py`) e é enviado em segundo plano; fica na fila até o ECHO responder e é reenviado ao abrir o SIREN e a cada voto novo. Só o voto mais recente de cada faixa fica na fila, e um voto recusado 30 vezes é descartado com registro no log.
- **Cinco arquivos de `data/` podiam ficar pela metade (2026-11-09)** - `config`, `favoritos`, `historico_local`, `downloads` e `cache_faixas` gravavam direto no arquivo final, a mesma falha que apagou as Curtidas em outubro e que só `playlists` e `sessao` tinham corrigido. Todos usam agora `core/arquivos.gravar_json` (arquivo temporário e troca de uma vez).
- **Sem internet, o SIREN não esvazia mais a fila tentando (2026-11-09)** - depois de 5 faixas seguidas sem resolver, para e avisa, em vez de descartar a fila inteira ou pedir Caos sem parar.
- **Primeira faixa de uma playlist ou do Caos que não resolve (2026-11-09)** - antes nada tocava; agora segue para a próxima.

### Adicionado

- **Próxima faixa resolvida com antecedência (2026-11-09)** - enquanto uma faixa toca, o áudio da próxima da fila já é achado em segundo plano, e a troca sai em menos de 1 s (medido ao vivo). Com o Aleatório ligado não há pré-resolução, porque a próxima só é sorteada na hora. O prazo de validade do endereço (`expires_at`), que existia sem uso, passou a valer aqui.
- **Erros do yt-dlp no log (2026-11-09)** - o resolver, o download e o importador usavam `print`, que se perde com o `pythonw`. As 77 falhas "ERRO ao resolver" do log não tinham a causa. Agora cada erro do yt-dlp vai para `logs/` com a mensagem.
- **Limpeza de logs (2026-11-09)** - arquivos de `logs/` com mais de 60 dias são apagados, uma vez por dia.
- **Lint (2026-11-09)** - `ruff` nas dependências de desenvolvimento, só com erros de verdade (nome indefinido, import sem uso). O código atual passa limpo.

### Alterado

- **Menos leitura e gravação de arquivo grande (2026-11-09)** - a consulta de voto relia `playlists.json` (205 KB) a cada faixa e a cada linha de lista; agora o resultado fica em memória e só é refeito quando o arquivo muda. O `cache_faixas.json` (250 KB) era regravado inteiro a cada faixa e a cada resposta do ECHO; agora as mudanças são juntadas e gravadas a cada 5 s e ao fechar.
- **`.gitignore`** - `data/downloads/`, `data/backups/` e temporários de `data/` ignorados (a pasta `data/` aparecia como não rastreada). As três cópias manuais antigas de playlists foram movidas para `data/backups/`.
- **`docs/TODO.md`** - saiu "Confirmar auto-avanço do Caos": os logs mostram milhares de faixas encadeadas sozinhas. Entraram a divisão do `main_window.py`, o CI e o resolver em processo separado.

## [0.3.0] - 2026-10-26

### Adicionado

- **Busca mostra canal, visualizações, data, curtidas e duração (2026-10-26)** - pedido do usuário ("igual youtube"). Cada resultado da tela Busca virou uma linha de três níveis: título; "7,4 mi visualizações · há 2 anos · 51 mil curtidas"; e o canal, com a duração à direita. Visualizações, canal, duração e uma data aproximada já vêm na própria busca (o yt-dlp converte o "há 2 anos" do YouTube com `approximate_date`). Curtidas e a data exata exigem abrir cada vídeo (cerca de 2 s), então `resolver.detalhes_video` roda em segundo plano para os 5 resultados em paralelo e preenche cada linha assim que responde, sem atrasar a lista; respostas de uma busca anterior são descartadas. Vídeo com restrição de idade ou curtidas ocultas fica sem a contagem. Números no formato do YouTube em português, truncados como lá ("1,8 mil", "7,4 mi"). Validado ao vivo com a busca "cópia proibida".

## [0.2.0] - 2026-10-14

### Adicionado

- **Curtir/não curtir na lista de uma playlist (2026-10-14)** - pedido do usuário. Cada faixa da playlist aberta mostra o mesmo par ❤️/👎 da Fila, marcado conforme o voto atual; clicar alterna entre sem voto, curtida e não curtida (reclicar no marcado tira o voto). O voto segue o mesmo caminho da Fila (ECHO + Músicas Curtidas/Não Curtidas), e voto dado no player aparece na lista aberta. As linhas com botões são criadas só para o que aparece na tela, para Não Curtidas (quase mil faixas) abrir sem travar. `core/playlists.votos_locais`/`voto_local` passam a ser a consulta única de voto local, usada também pelo controlador.

- **Botão de fila no miniplayer (2026-10-06)** - pedido do usuário. O ícone de fila, ao lado do botão de abrir o Modo Completo, troca a capa por uma lista compacta da fila (título e artista). Clicar numa faixa toca ela e a tira da fila; o clique direito remove. A lista acompanha a fila em tempo real, inclusive o reabastecimento do Caos. A tabela da tela Fila do Modo Completo não cabe na largura do miniplayer, por isso é uma lista própria.
- **Log do player (2026-10-06)** - pedido do usuário ("um log das músicas passando e tudo que tá acontecendo"). `siren/core/registro.py` grava em `logs/AAAA-MM-DD.log`, uma linha por evento com horário: faixa que começou (origem, voto atual e tamanho da fila), pedidos de faixas ao ECHO pelo Caos, faixa enfileirada ou ignorada por repetição, ECHO sem faixa nova, falha ao achar a faixa no YouTube e votos. De onde cada sugestão do Caos veio fica no log do ECHO. A pasta `logs/` está no `.gitignore`.

- **Backup do ícone recortado (2026-10-01)** - `assets/icone_siren_recortado_old.png` guarda a versão recortada do ícone (PR #35), substituída depois pelo emblema original. Fica só como histórico, nada no código aponta pra ele.

- **Fila do Caos no Modo Completo (2026-09-26)** - antes, o Caos pedia uma faixa ao ECHO só quando a anterior acabava: a tela Fila ficava vazia durante todo o Caos, e a troca de faixa congelava a janela enquanto o ECHO respondia. Agora, ao acionar o Caos, a fila é substituída (como ao tocar uma playlist), a primeira faixa toca assim que chega e as próximas 5 entram na fila, visíveis e editáveis na tela Fila. Quando sobram menos de 2 faixas do Caos, a fila é reabastecida em segundo plano a partir da última enfileirada. Os pedidos ao ECHO rodam fora da thread da interface (`_CaosWorker`), e respostas atrasadas de um Caos anterior são descartadas. O SIREN passou a enviar ao ECHO a penalidade de artista repetido da sessão (últimas 10 faixas) e descarta a mesma música escrita de outro jeito, por exemplo "(feat. X)" e "- feat. X". Validado ao vivo contra o ECHO. O Modo Leve continua com o comportamento antigo.
- **Teclas multimídia do teclado e painel de mídia do Windows (2026-09-26)** - play/pausa, próxima, anterior e parar do teclado controlam o SIREN mesmo com a janela em segundo plano, nos dois modos. Usa os Controles de Transporte de Mídia do Sistema do Windows (SMTC, `integrations/midia_windows.py`), o mesmo mecanismo do Spotify e dos navegadores: o Windows entrega as teclas à sessão de mídia ativa, então o SIREN não rouba as teclas de outro player tocando, e aparece no painel de volume e mídia do Windows com título, artista e capa. Integrado ao controlador de reprodução, desligável com `teclas_multimidia` no `data/config.json`. Novas dependências `winrt-*` (pywinrt); sem elas, o SIREN funciona igual, só sem as teclas. Validado ao vivo com teclas simuladas: play/pausa pausou e retomou, próxima avançou na fila. Isso encerra o item "Mini-player + atalhos multimídia" do `docs/TODO.md`.
- **Modo Leve virou um miniplayer no estilo do Spotify (2026-09-26)** - janela pequena (320x360, mínimo 260x300), sem borda e sempre por cima, que arrasta pela alça do topo e redimensiona pelo canto. A capa ocupa o centro; com o mouse sobre ela aparecem volume, aleatório, anterior, tocar, próximo, repetir e abrir o Modo Completo. O volume é um controle vertical que só aparece com o mouse sobre o botão de volume. Embaixo ficam tempo, linha do tempo clicável, título, artista, o não curtir (pula para a próxima) e o coração de curtir. Sem nenhuma faixa, o play começa um Caos. O botão de voltar ao Modo Completo também fica sempre visível no canto superior esquerdo, além dos controles sobre a capa. Tamanho e posição são lembrados em `data/janela_mini.json`. Continua sem vidro fosco e sem animação contínua.
- **Controlador de reprodução único (2026-09-26)** - fila, Caos com fila, aleatório/repetir, votos, capa, retomar a última faixa e eventos pro LOKI saíram de dentro da janela do Modo Completo para `playback/controlador.py`, usado pelas duas janelas. O Modo Leve ganhou tudo isso (antes era só Caos, uma faixa por vez). O voto da faixa atual passou a vir das playlists locais, sem esperar o ECHO. 8 testes novos (`tests/test_controlador.py`) com um player falso.
- **Troca entre Modo Completo e Modo Leve sem parar a música (2026-09-26)** - antes a troca fechava a janela e a música parava. Agora, se algo está tocando, a janela que sai continua tocando e grava a posição várias vezes por segundo enquanto a nova abre; a nova carrega o áudio, começa na posição mais recente (compensando o tempo desde a última gravação) e avisa (`data/troca_de_modo.json`); só então a antiga fecha. Validado ao vivo: o Completo seguiu tocando por cerca de 6 s e o Leve assumiu na sequência. Se a nova janela não abrir em 30 s, a música continua na antiga. Parada, a troca é imediata e a nova abre com a faixa pausada.
- **Tela Artistas (2026-09-26)** - novo item "Artistas" na navegação da sidebar. Lista os artistas das músicas ouvidas ou votadas com nota no ECHO, curtidas, não curtidas, reproduções no SIREN e estado (em prova, rejeitado). Abre ordenada pela nota, maior primeiro; clicar num cabeçalho ordena por aquela coluna, há busca por nome e duplo clique abre a tela do artista. Sem ECHO, mostra as contagens das playlists locais.
- **Busca dentro das playlists (2026-09-26)** - campo de busca na tela de uma playlist (inclusive Músicas Curtidas e Não Curtidas) que filtra as faixas por título ou artista, sem diferenciar acento, maiúsculas nem a ordem das palavras, com a contagem "14 de 251".
- **Botões Aleatório e Repetir (2026-09-26)** - nas mesmas posições do Spotify, ao lado de anterior e próximo, azuis e com um pontinho quando ligados. Aleatório sorteia a próxima entre as faixas da fila (no Caos, entre as já enfileiradas), nunca uma não curtida (`Fila.proxima(aleatorio=True)`). Repetir alterna entre desligado, "fila" (a faixa que termina volta para o fim da fila, menos quando acabou de levar voto negativo) e "esta música" (o MPV repete o arquivo com `loop-file`; o próximo manual ainda avança). Os dois estados ficam salvos em `aleatorio` e `repetir` no `data/config.json`. Com Repetir "fila" no Caos, as faixas que voltam para a fila contam como faixas do Caos, então o ECHO deixa de ser consultado e a mesma seleção se repete.
- **Retoma a última faixa ao reabrir (2026-09-26)** - o Modo Completo guarda a faixa atual, a origem e a posição (`core/sessao.py`, `data/sessao.json`) ao fechar e a cada 10 segundos enquanto toca, para sobreviver a um encerramento forçado. Ao abrir, a faixa aparece na hora no player e o áudio é resolvido em segundo plano; quando fica pronto, o MPV carrega a faixa pausada na posição salva. Apertar play antes disso toca assim que o áudio chegar. Se a faixa era do Caos, a fila do Caos volta a ser preenchida no primeiro play. A fila continua sendo só da sessão, de propósito. `Player.tocar` passou a definir a pausa explicitamente, porque o MPV mantém `pause` entre arquivos. Validado ao vivo: fechou em 1:02, reabriu pausada em 1:02 e o play continuou de lá.
- **Janela redimensionável, tamanho mínimo e layout compacto (2026-09-26)** - a janela sem borda nativa não podia ser redimensionada, só maximizada ou no tamanho fixo de 1280x820. Agora as bordas e os cantos redimensionam (clique a até 6 px da borda chama `startSystemResize`, com o cursor de redimensionar), o tamanho mínimo é 900x620 e o tamanho, a posição e o estado maximizado são lembrados (`data/janela.json`). Abaixo de 1120 px de largura a sidebar fica só com ícones (os nomes viram tooltip) e abaixo de 1060 px os botões Letras e Fila perdem o texto, como o Spotify faz. O `closeEvent` passou a ignorar uma segunda chamada, que em teste acontecia com o MPV já encerrado. O cursor muda para as setas de redimensionar perto das bordas: a posição é conferida pelo relógio de efeitos, porque eventos de movimento sem botão apertado não chegam de forma confiável nessas áreas.
- **Tela do artista (2026-09-26)** - o nome do artista vira link (na Fila e no player) e abre uma tela dele, como no Spotify: nome, nota no ECHO com contagem de curtidas e não curtidas, aviso quando o artista está em prova ou rejeitado pela regra das 5 chances, "Populares" (as 10 mais ouvidas no Last.fm, via ECHO) e "Suas curtidas" (faixas dele em Músicas Curtidas, funciona sem ECHO). Cada linha tem curtir, não curtir e adicionar à fila; duplo clique numa popular toca a partir dela e enfileira as seguintes, e o botão de tocar toca todas.
- **Colunas "Álbum" e "Duração" (2026-09-26)** - na Fila (opcionais, ligadas por padrão) e na tela do artista. Os dados vêm de um cache em disco (`core/cache_faixas.py`, `data/cache_faixas.json`) preenchido em segundo plano pelo ECHO (Last.fm `track.getInfo`) e pela duração real de cada faixa que toca. Enquanto a consulta não volta, a célula mostra "…".
- **Tela Fila em tabela, no estilo do Spotify (2026-09-26)** - colunas fixas "#", "Título" (capa, nome e artista) e ações por linha: curtir, não curtir e remover, sem precisar selecionar a faixa antes. Os botões de subir e descer saíram depois que o arraste chegou. Colunas opcionais "Origem" e "Adicionada em" ligam e desligam pelo botão "Colunas" ou pelo clique direito no cabeçalho, e a escolha fica salva em `fila_colunas` no `data/config.json` (padrão: só "Origem"). Duplo clique numa linha toca a faixa. Arrastar uma linha troca a posição dela, no mesmo padrão do editor da Gesture Wheel do Project-LOKI: um retrato semitransparente da linha acompanha o cursor e uma linha dourada mostra onde ela vai entrar (`Fila.mover_para`). O arraste reordena a tabela inteira, sem o `InternalMove` nativo do Qt, que não leva junto a capa e os botões da linha. A fila passou a registrar quando cada faixa entrou (`adicionada_em`). Álbum e duração não aparecem porque a fila não tem esse dado.
- **Curtir e não curtir pela tela Fila (2026-09-26)** - os botões de cada linha têm o mesmo efeito dos botões do player (voto no ECHO e playlists Curtidas/Não Curtidas). A faixa não curtida continua visível na fila, em cinza e marcada como "será pulada", e sai sem tocar quando chega a vez dela (`Fila.definir_voto` e `Fila.proxima`). A fila do Caos não conta as faixas não curtidas ao decidir se precisa reabastecer.
- **Contador de músicas nas coleções da sidebar (2026-09-26)** - Músicas Curtidas e Não Curtidas mostram o número de faixas à direita do nome.
- **`scripts/sincronizar_votos_com_echo.py` (2026-09-26)** - envia ao ECHO os votos que só existem no SIREN (curtidas como votos positivos; Não Curtidas como negativos que só reduzem a nota do artista, sem abrir a regra das 5 chances do ECHO). Ignora o que o ECHO já conhece e aceita `--simular`. Na primeira execução não havia nada pendente: o ECHO já conhecia todas as curtidas e não curtidas.

- **Contrato de eventos de reprodução SIREN para LOKI (2026-09-07)** - os modos Leve e Completo publicam `track_started`, `playback_paused`, `playback_resumed`, `progress` e `track_ended` pelo schema versionado `siren.playback.v1`, via UDP local. Sessão, faixa e sequência permitem ao LOKI descartar eventos atrasados; sem receptor, o player segue normalmente. O LOKI mantém apenas estado de reprodução, sem impor uma cena visual. O item concluído foi removido de `docs/TODO.md`.
- **Barra de progresso com seek** (2026-09-07): o rodapé do player agora mostra posição e duração em tempo real. Clicar ou arrastar a barra move a reprodução para aquele ponto exato; a duração descoberta pelo MPV cobre também faixas locais que não trazem essa informação no resolvedor.
- **Busca própria no Modo Completo** (2026-09-07): a antiga tela vazia agora pesquisa até cinco resultados diretamente no YouTube com `yt-dlp`, sem depender do ECHO. A consulta roda fora da thread da interface, Enter também inicia a busca e ativar um resultado o envia ao fluxo único de reprodução com origem `busca`.

### Alterado

- **Clicar de novo no curtir ou no não curtir tira o voto (2026-10-12)** - pedido do usuário ("o siren tem de permitir ficar trocando o like e dislike qnd clica nele novamente"). Antes, reclicar no botão já marcado não fazia nada, porque o ECHO não tinha como retirar um voto. Agora a faixa sai de Músicas Curtidas ou Não Curtidas e o ECHO desfaz o ajuste de gênero e a nota do artista (nova rota `POST /radar/remover_voto`). Vale no player do Modo Completo, no miniplayer, na Fila e na tela do artista. Trocar de curtir para não curtir também passou a desfazer o voto anterior no ECHO, em vez de somar os dois. O não curtir da faixa atual continua pulando para a próxima; se ela já estava com não curtir, o clique só tira o voto e a música continua.

- **Fila do Caos maior (2026-10-06)** - pedido do usuário ("acho que tem poucas músicas na fila"). O Caos agora mantém 10 faixas na fila (antes 5) e reabastece quando sobram menos de 4 (antes 2).
- **Ícone de volta ao emblema original (2026-09-26)** - `assets/icone_siren.png` volta a ser a arte completa (sereia na pedra diante da lua, moldura dourada e os quatro cristais, a mesma de `E:\Downloads\Icones\Siren.png` que o IRIS já usava), no lugar do recorte do rosto feito em 2026-09-07 para ficar legível em tamanho pequeno - o usuário preferiu o original. O recorte ficou guardado como `assets/icone_siren_recortado_old.png`. Vale para a janela, a barra de tarefas e o botão "Abrir SIREN" da bandeja da GAIA.

- **Coração de curtir igual em todo lugar, de volta ao rosa (2026-09-26)** - player do Modo Completo, linhas da Fila, tela do artista e miniplayer usam o mesmo ícone (`faixas.icone_curtir`): contorno quando não curtido, cheio e rosa quando curtido. O dourado, que chegou a ser usado no coração curtido, ficou só no cristal do item ativo da sidebar. No miniplayer, o "+" virou esse coração. Os quatro botões já chamavam o mesmo voto do controlador (`curtir`/`votar_faixa`). O não curtir ganhou o mesmo tratamento (`faixas.icone_nao_curtir`) e passou a existir também no miniplayer, ao lado do coração, chamando o mesmo `nao_curtir` do player do Modo Completo.

- **Gota do clique e sonar do ECHO menores (2026-09-26)** - os anéis passaram de 70 para 26 px (gota) e de 48 para 16 px (sonar, que agora fica em volta do pontinho do indicador do ECHO), com traço mais fino.

- **Modo Completo com visual "noturno azul" (2026-09-25)** - a paleta índigo/dourado deu lugar a um fundo azul marinho com brilho difuso no topo, e sidebar, conteúdo e player viraram painéis flutuantes arredondados. Os emojis da interface foram trocados por ícones vetoriais (`ui/full/icones.py`), e playlists ganharam capas procedurais por tema (`ui/full/arte.py`: coração para Curtidas, lua para Não Curtidas, gradiente derivado do nome para as demais). A Home agora mostra cartões de playlist com botão de tocar, um cartão de destaque quando o ECHO não traz sugestões, cartões de faixa quando traz e estados vazios com ícone. O botão de tocar de um cartão toca a primeira faixa e coloca o resto na fila, substituindo a fila atual. O player exibe a capa real da faixa (thumbnail do YouTube, baixada em segundo plano), e a barra de título ganhou botão de maximizar.
- **Sidebar em três grupos, neon no hover e play compacto (2026-09-25)** - Músicas Curtidas e Não Curtidas saíram de "Sua biblioteca" e viraram um grupo próprio de coleções automáticas, logo abaixo da navegação. "Sua biblioteca" agora lista só playlists criadas ou importadas pelo usuário (com aviso quando está vazia). Importar playlist e Modo Leve viraram botões pequenos, ao lado do título da biblioteca e do logo. Cartões da Home, o botão Caos, os botões de tocar, Letras, Fila e curtir ganharam um brilho neon azul que acende só com o mouse por cima (`ui/full/neon.py`). O play do player encolheu de 52 para 40 px, em anel, e não encosta mais na linha do tempo.
- **Efeitos de água e luar ligados à identidade do SIREN (2026-09-25)** - todos derivados da logo ("o canto da sereia se transformando em ondas sobre o mar"), substituindo a luz que seguia o mouse (halo e grade de pontos, testados e descartados): cada clique solta uma gota com anéis concêntricos (`ui/full/ondas.py`); uma lua cheia difusa no canto superior direito substitui o brilho azul fixo e fica mais forte enquanto toca; a paisagem da Home ganhou um mar com o reflexo da lua tremendo na água; as bordas dos painéis ondulam como cáusticas (luz filtrada pela água); o brilho de hover virou bioluminescência ciano com pulsação lenta; o indicador do ECHO emite pulsos de sonar enquanto o ECHO é consultado ou o Caos é acionado; e um cristal dourado (da logo) marca o item ativo da sidebar. Os painéis ficaram mais translúcidos (alpha 0,74 para 0,50). Linha do tempo em onda, anéis do "canto" ao começar uma faixa e rastro de ondulações atrás do mouse chegaram a ser implementados e foram removidos a pedido (2026-09-26).
- **Modo Completo como janela opaca por padrão (2026-09-25)** - medido: numa janela translúcida o Windows reenvia a janela inteira ao compositor a cada quadro (~8 ms fixos), e os efeitos animados custavam ~83% de um núcleo tocando música; com a janela opaca, 12% tocando em foco, 2% parado e 0% sem foco. O fundo pintado já era ~97% opaco, então o Acrylic quase não aparecia; o "vidro" continua nos painéis translúcidos. Nova chave `janela_translucida` (padrão `false`) religa o modo antigo; `acrylic_ativado` só vale com ela ligada. Todos os efeitos usam um relógio único com taxa adaptativa (30 fps só durante ondas curtas, ~11 fps para o contínuo), e o contínuo pausa sem foco ou sem música. Chaves `efeitos_mouse_ativados` (gota ao clicar) e `efeitos_ambiente_ativados` (reflexo e cáusticas) desligam cada grupo.

### Removido

- **Coleção automática "Descobertas do SIREN" (2026-09-25)** - era um subconjunto quase idêntico de Músicas Curtidas (só as curtidas de faixas vindas do ECHO: 231 de 232 faixas), sem valor próprio, e ainda mantinha faixas descurtidas depois. Saiu da sidebar, dos cartões da Home e da importação de votos do ECHO; `playlists.remover_descobertas_legada()` apaga a playlist antiga do `data/playlists.json` na abertura do Modo Completo. Nenhuma faixa se perde, porque todas já estavam em Músicas Curtidas.

### Corrigido

- **Botões de voto cortados na lista da playlist (2026-10-14)** - o botão de 30 px da Fila não cabia na linha da lista (24 px úteis depois do padding do item) e o círculo do voto marcado aparecia cortado. Na lista da playlist os botões têm 24 px.

- **Playlist não seguia depois da faixa clicada (2026-10-14)** - duplo clique numa faixa da playlist tocava só ela, e o Caos assumia em seguida. Agora toca a partir dela e põe o resto da playlist na fila (substituindo a fila atual, igual ao ▶ dos cartões da Home).

- **Importar playlist pelo link de um vídeo dela (2026-10-14)** - o link copiado com um vídeo da playlist aberto (`watch?v=...&list=...`) importava zero faixas: com `extract_flat`, o yt-dlp trata esse link como um vídeo só, sem lista de itens. O importador agora extrai o parâmetro `list` e usa o link da playlist em si.

- **Músicas Curtidas e Não Curtidas encolhiam ao reiniciar (2026-10-13)** - relato do usuário. Depois de reiniciar, Curtidas tinha 209 faixas (eram 566 no ECHO) e Não Curtidas tinha sumido (eram 929). Os votos no ECHO estavam intactos; a perda foi só no `data/playlists.json`. Três causas: (1) `carregar()` devolvia `{}` para qualquer erro de leitura, e o voto seguinte gravava só a faixa nova por cima de tudo; as 209 eram as 205 estrelas legadas de `favoritos.json`, migradas de novo na abertura, mais 4 votos; (2) a gravação não era atômica (`open("w")` apaga o arquivo antes de escrever), então fechar o SIREN no meio deixava o arquivo pela metade; (3) a sincronização com o ECHO rodava uma vez só na abertura, e o SIREN abriu 6 s antes do ECHO, então nada foi reposto. Agora a gravação usa arquivo temporário com `os.replace` e mantém a cópia `playlists.json.bak`, que `carregar()` usa se o arquivo principal estiver ilegível; a sincronização tenta de novo a cada 15 s (até 10 vezes) enquanto o ECHO não responde; e `remover_faixa` só grava quando algo saiu, para a sincronização não regravar o arquivo a cada voto. As listas foram restauradas a partir do ECHO.
- **Pular parava numa faixa que não abre no YouTube (2026-10-06)** - achado no log: o não curtir em "not the same" tentou "Frejat - Por você - ao vivo", que falhou, e a música atual continuou tocando, parecendo que o botão não funcionou; o segundo clique queimou outra faixa que também falhou. Duas causas. (1) `proxima()` desistia na primeira falha: agora tira a faixa da fila e tenta a seguinte (e, com a fila vazia, segue pelo Caos), e a faixa que falhou não volta a ser sugerida pelo Caos nesta sessão. (2) O resolvedor só olhava o 1º resultado do YouTube: agora, se ele não toca (restrição de idade, caso do "Alô Ambev"), tenta os próximos 5 resultados e, se a busca do YouTube vier vazia (caso do Frejat, que só aparece no YouTube Music), os 5 primeiros do YouTube Music. Validado ao vivo com as duas faixas do log.
- **Linha do tempo parada com a música tocando (2026-10-06)** - no SIREN aberto havia 7 horas, o MPV passou a devolver posição fixa em 64 s em toda faixa (inclusive em faixas novas), com o áudio tocando normalmente: a linha do tempo e o relógio paravam e só o clique para pular de ponto funcionava. Um MPV novo com o mesmo stream avança normalmente, então o problema está no MPV daquela sessão, não no stream. O controlador agora percebe a posição parada por 4 s enquanto toca (sem estar esperando rede ou pulando de ponto), grava no log o estado do MPV (`time-pos`, `playback-time`, `audio-pts`, saída de áudio e outros) e recria a saída de áudio (`ao-reload`), uma vez por faixa. Se voltar a acontecer, o log mostra a causa.

- **Janela abria fora da tela (2026-09-26)** - a posição salva (Completo ou miniplayer) era usada mesmo sem nenhum monitor naquele ponto, por exemplo com um segundo monitor desligado, e o SIREN parecia não abrir. Agora ela só vale se o topo da janela cair em algum monitor conectado; senão a janela abre na tela principal (`sessao.geometria_visivel`).

- **Salvamento periódico da sessão nunca rodava (2026-09-26)** - o trecho que grava a última faixa a cada 10 segundos tinha ido parar na função de retomar, e só o salvamento ao fechar funcionava. Corrigido junto com a extração do controlador.
- **Suíte de testes abortava o processo (2026-09-26)** - o controlador criado nos testes era destruído pelo coletor de lixo no meio do processamento de eventos de outro teste de interface, e o Qt abortava. Agora ele é liberado de forma controlada no fim de cada teste.

- **Cursor de redimensionar nunca aparecia (2026-09-26)** - o `import` de `QCursor` tinha saído junto com o rastro do mouse, e cada movimento sobre a janela gerava um erro silencioso dentro do filtro de eventos. Uma verificação estática (`pyflakes`) no SIREN e no ECHO não encontrou outros nomes indefinidos.
- **Botões Letras e Fila esticavam com a janela larga (2026-09-26)** - a área central do player tinha largura máxima de 620 px e a sobra ia para os botões. Agora eles têm tamanho fixo e o player tem três blocos, como no Spotify: esquerda e direita encostados nas bordas, e o centro (controles e linha do tempo) cresce só até 720 px e fica sempre no meio da janela. O que sobra vira espaço vazio nas laterais.

- **Colunas da Fila se sobrepondo (2026-09-26)** - ao ligar várias colunas opcionais, os botões de ação ficavam desenhados por cima do texto de outras colunas e o título encolhia até sumir. Duas causas: `setItem` não remove um widget de célula antigo, então ao mudar as colunas os botões da posição anterior continuavam lá (agora a tabela é zerada antes de remontar); e o título em modo `Stretch` podia encolher a zero (agora ele fica com o espaço que sobra, com mínimo de 260 px, e a tabela ganha rolagem horizontal quando as colunas não cabem).

- **Descoberta e Histórico voltam a ser navegáveis na Home nova (2026-09-17)** - a reescrita do Modo Completo pra uma Home estilo Spotify (`main_window.py`, 2026-09-07) trocou a sidebar antiga por biblioteca/playlists e nunca ligou de volta `views/descoberta.py` e `views/historico.py` na navegação real - código órfão, incluindo o fix de travamento da Descoberta feito na mesma época (PRs #31/#33), que ficou inalcançável. Achado numa revisão de auditoria (`REVISAO_CLAUDE_CODE_2026-09-07.md`, arquivo removido depois de resolvido). Sidebar ganhou os botões "🔍 Descoberta" e "🕐 Histórico" ao lado de "⌂ Início", com o mesmo destaque visual de aba ativa (`#navBotao:checked`). **Favoritos (★) não voltou** - a própria `_migrar_favoritos_legados` já unificou favoritos legados nas playlists especiais "Músicas Curtidas"/"Não Curtidas" (acessíveis pela biblioteca lateral), então `views/favoritos.py` era uma 2ª UI de favoritar duplicando um sistema já substituído de propósito - removida em vez de reintegrada. `views/em_construcao.py` (placeholder da futura Biblioteca real) segue órfã de propósito - já rastreada em `docs/TODO.md`, fora do escopo desta correção.

- **Tradução de letras não congela mais a janela** (2026-09-07): MyMemory ou GAIA agora são consultados em uma `QThread`, o botão informa que a tradução está em andamento e bloqueia pedidos duplicados. Se a faixa mudar antes da resposta, o resultado antigo é descartado em vez de sobrescrever a letra atual.
- **Importações duplicadas do YouTube bloqueadas** (2026-09-07): o botão "Importar do YouTube" permanecia ativo durante o `ImportYoutubeWorker`, permitindo iniciar duas importações sobrepostas. Agora ele é desabilitado enquanto o worker roda, há uma segunda trava pelo estado da thread e o controle volta ao normal no sinal `finished` mesmo quando a importação falha.

## [0.1.0] - 2026-09-06

### Adicionado

- Player com modos Leve e Completo.
- Reprodução por MPV e busca de áudio com yt-dlp.
- Biblioteca, playlists, favoritos, fila e histórico locais.
- Integração opcional com o ECHO para recomendações e modo Caos.
- Letras sincronizadas, tradução sob demanda e download offline.
