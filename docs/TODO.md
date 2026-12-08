# TODO - Project SIREN

## Prioridade baixa

- **Resolver avançado: segunda fonte de áudio e cache de URL entre reinícios** - o plano B (próximos resultados da busca e do YouTube Music, sem repetir o vídeo que falhou), a pré-resolução e os downloads cobrem o que aparece no log. Só vale abrir se o log mostrar faixas que nenhum resultado do YouTube toca. Complexidade: grande. Status: não iniciado.
- **Duplo clique pra maximizar pode ter ficado instável com
  `startSystemMove()`** (2026-09-06) - trocar o arrasto manual pelo
  arrasto nativo pode interferir na detecção de duplo clique do Qt, já
  que o SO agora entra num loop de mover a cada 1º clique da barra de
  título. Não confirmado se ainda funciona. Status: aguardando
  confirmação do usuário.
- **Confirmar clique em espaço vazio das views não passa mais através**
  (2026-09-06) - causa raiz real das 2 tentativas anteriores falharem:
  `rgba()` no QSS usa alpha como FRAÇÃO 0.0-1.0, não inteiro 0-255 -
  `rgba(0, 0, 0, 1)` = opacidade TOTAL, não "1 de 255" (mesmo erro que o
  Project-ARGUS já tinha documentado). Corrigido pra `rgba(0, 0, 0,
  0.004)` (≈1/255 de verdade) + `Qt.WA_StyledBackground` na janela de
  topo inteira (`chrome.py::configurar_janela_vidro_fosco`) - cobre
  qualquer espaço vazio sem escurecer o vidro fosco. Status: aguardando
  confirmação do usuário.
