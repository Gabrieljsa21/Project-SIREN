<p align="center">
  <img src="assets/icone_siren.png" alt="Project SIREN" width="180">
</p>

# Project SIREN

Player de música para desktop com dois modos de interface, biblioteca, playlists, favoritos, fila e histórico.

## Recursos principais

- reprodução com MPV;
- busca própria e resolução de áudio com yt-dlp;
- barra de progresso clicável para avançar ou voltar na faixa;
- modo Leve: miniplayer pequeno, sempre por cima, que gasta poucos recursos;
- modo Completo com biblioteca, fila, artistas e controles extras;
- troca entre os modos sem parar a música, e a última faixa volta pausada ao reabrir;
- teclas multimídia do teclado e painel de mídia do Windows (título, artista e capa);
- botões de curtir, anterior, tocar/pausar e próxima na prévia da barra de tarefas;
- favoritos, playlists, fila e histórico locais;
- Retrospectiva do ano ou de um mês, no estilo da do Spotify (minutos, dias marcantes, artistas com foto, cartão de fã, quiz, músicas e álbuns com capa, era musical, gênero, mês e horário, perfil, recibo de escuta, comparação com o Spotify, gêmeo de áudio, ano como livro e Time Machine), com o top 50 para tocar ou salvar como playlist e uma imagem para compartilhar;
- player expandido com capa, letra e fila, e botão do dado para seguir com músicas novas, curtidas ou as duas;
- saída de áudio e equalizador;
- letras sincronizadas e download para uso offline.

### Retrospectiva

Fica no item "Retrospectiva" da barra lateral do modo Completo (e num atalho do Início em dezembro e janeiro) e é calculada do histórico local (`data/historico_local.jsonl`, uma faixa por linha), que guarda até 60 mil faixas. Fotos, capas, álbum e ano de lançamento vêm do Deezer e ficam em `data/capas/` (o álbum e o ano das cem faixas mais ouvidas, em `info.json`); ouvintes mensais e paradas vêm das páginas públicas do Spotify e do kworb.net, sem conta; o ano como livro vem da GAIA; o slide de gênero depende do ECHO no ar. Conta como ouvida a faixa que passou de 30 s, e o ranking segue o tempo ouvido. Os rankings contam só faixas que você escolheu (fora do Caos e das escutas antigas trazidas do ECHO) ou que estão em Músicas Curtidas; minutos, meses e horários contam tudo. Desde a 0.6.0 o player grava quantos segundos de cada faixa foram ouvidos; nas entradas mais antigas, o tempo é estimado pelo intervalo até a faixa seguinte, limitado pela duração da faixa.

Até a 0.5.0 o histórico guardava só 500 faixas. Para recuperar as antigas a partir dos logs diários, feche o SIREN e rode da raiz do repositório:

```powershell
uv run python scripts/importar_historico_logs.py
```

Outros dois scripts, também com o SIREN fechado e com `--simular` para só ver o resultado: `scripts/corrigir_amv_historico.py` troca entradas de AMV conhecidas pela música oficial, e `scripts/importar_escutas_echo.py` traz as escutas que o ECHO registrou antes do histórico local começar.

O script não duplica faixas e guarda uma cópia do histórico anterior em `data/backups/`.

## Integração com o LOKI

Os dois modos publicam o estado real da reprodução em eventos UDP locais com schema `siren.playback.v1`: início, pausa, retomada, progresso e término. Cada evento traz sessão, faixa e sequência para o consumidor rejeitar mensagens atrasadas. A porta padrão é `8771` e pode ser alterada por `LOKI_PLAYBACK_EVENT_PORT`. Se o LOKI estiver fechado, a reprodução continua sem erro ou espera.

O contrato só informa o estado musical. A decisão visual futura, inclusive respeito a movimento reduzido, pertence ao LOKI e não duplica player, fila ou histórico dentro do Mascot.

## Origem do nome

SIREN vem das Sereias da mitologia grega, criaturas conhecidas pelo canto irresistível que atraía quem o ouvia. Essa voz marcante combina com o papel do projeto como player e infraestrutura de reprodução musical.

Nas representações gregas antigas, as sereias apareciam muitas vezes com características de mulher e ave. A escolha do nome se concentra em sua voz e em seu canto. A relação pode ser resumida como **Sereias → canto irresistível → música → reprodução**.

### Identidade visual

A logo mostra uma sereia sobre uma pedra diante da lua cheia. O reflexo e as ondulações da água lembram ondas do mar e ondas sonoras. A cauda toca a região de onde elas se propagam, como se o canto atravessasse o próprio mar.

Os quatro cristais azuis e dourados nos pontos cardeais mantêm a linguagem visual do ecossistema. A composição circular preserva três formas reconhecíveis em tamanho pequeno: a lua, a sereia e as ondas.

Em uma frase: **a logo do SIREN representa o canto da sereia se transformando em ondas sobre o mar.**

## Requisitos

- Python 3.11 ou mais recente;
- `ffmpeg` disponível no `PATH`;
- `libmpv-2.dll` acessível ao pacote `python-mpv`.

O pacote `shinchiro.mpv` do Winget traz o executável, mas pode não incluir a DLL usada pelo Python. Baixe uma versão `mpv-dev-x86_64` na página de [releases do mpv para Windows](https://github.com/shinchiro/mpv-winbuild-cmake/releases), extraia `libmpv-2.dll` e coloque o arquivo em `.venv/Lib/site-packages/`.

## Instalação e uso

```powershell
uv sync
uv run siren
uv run siren --lite
uv run siren --full
```

O modo padrão fica em `data/config.json`. Use `iniciar_siren_oculto.vbs` para abrir sem terminal visível. Os dois modos trocam entre si pelo botão de miniplayer (Completo) ou de expandir (Leve), e a música continua tocando durante a troca.

## Integrações com outros projetos

- **ECHO:** usa o histórico, os votos e o comportamento musical para aprender o que funciona e trazer escolhas relacionadas, incluindo músicas novas. Com ele, o SIREN ganha Caos, recomendações, Em Alta e Redescobertas.

> **SIREN canta o que você quer ouvir.**\
> **ECHO ouve o que você gosta e traz de volta algo que combina com você.**

O SIREN entrega o som. O ECHO ajuda a decidir o que merece voltar. O player, a biblioteca e os recursos locais do SIREN continuam funcionando sem essa integração.

O SIREN também conta ao ECHO quanto de cada faixa foi ouvido (até o fim, ou pulada em que segundo), um sinal fraco que só pesa quando se repete com o mesmo artista.

Votos dados ou tirados fora do SIREN (pela Gala ou no Discord, pelo ERIS) chegam às playlists Músicas Curtidas e Não Curtidas em até 3 minutos, ou na hora ao trazer a janela para a frente.

Curtir e não curtir valem na hora no SIREN. Se o ECHO estiver desligado, o voto fica guardado em `data/votos_pendentes.json` e é enviado sozinho na próxima vez que o ECHO responder (ao abrir o SIREN ou no voto seguinte).

## Logs

O player grava uma linha por evento (faixa iniciada, Caos pedido, voto) em `%LOCALAPPDATA%\Ecossistema\SIREN\Logs\AAAA-MM-DD.log`, um arquivo por dia, com 30 dias de retenção (`siren/core/registro.py`). Logs de versões anteriores ficam em `logs/` dentro do repositório.

## Documentação

- [Arquitetura](docs/ARQUITETURA.md)
- [Funcionalidades](docs/FUNCIONALIDADES.md)
- [Pendências](docs/TODO.md)
- [Histórico de versões](CHANGELOG.md)
- [Padrão dos projetos do ecossistema](../Project-GAIA/docs/PADRAO_PROJETOS.md)

## Situação atual

Os dois modos de interface usam o mesmo motor de reprodução. O que ainda está em construção fica listado em `docs/TODO.md`.
