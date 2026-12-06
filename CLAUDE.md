# Project SIREN

Player de música pessoal em PySide6 (MPV e yt-dlp), com modo Leve e modo Completo. Não abre porta: consome o ECHO (`127.0.0.1:8774`, opcional) e a GAIA (`127.0.0.1:8766`, só para traduzir letras) e envia eventos UDP ao LOKI (`8771`).

## Ao mudar o código

- Fronteiras fixas (ver `docs/ARQUITETURA.md`): o SIREN funciona sem o ECHO e nunca reimplementa recomendação; não compartilha reprodução com o ERIS; nunca fala com provedor de LLM (pede à GAIA).
- O modo Leve fica leve: nada de Acrylic, animação contínua ou tela extra nele.
- Lógica de reprodução vive em `siren/playback/controlador.py`. As duas janelas só chamam métodos e reagem a sinais.
- Chamada ao ECHO passa por `siren/integrations/echo_client.py` e nunca levanta exceção. Mudou rota ou campo: a PR do ECHO acompanha.
- Evento do LOKI (`siren.playback.v1`) é contrato: mudar campo exige combinar com o LOKI.
- Arquivo de `data/`: gravar por `siren/core/arquivos.gravar_json` (escrita atômica). Caminhos de `data/` são relativos: rodar sempre da raiz do repositório.
- QSS: `rgba()` usa alfa de 0 a 1.
- Log em `%LOCALAPPDATA%\Ecossistema\SIREN\Logs\AAAA-MM-DD.log` (`siren/core/registro.py`, padrão do ecossistema). Evento do player usa `registrar(texto)`; módulo novo pode usar `logging.getLogger(__name__)`. Só `siren/main.py` chama `registro.configurar`. Antes de perguntar ao usuário o que aconteceu, ler o log.
- Testes: `.venv/Scripts/python.exe -m pytest -q tests`. Lint: `uv run --extra dev ruff check siren tests scripts`.

## Ao subir para o git

Cada PR leva, no mesmo commit:

- versão nova em `pyproject.toml` e entrada no `CHANGELOG.md` sob `## [X.Y.Z] - AAAA-MM-DD`; tag `vX.Y.Z` no commit mesclado;
- `docs/ARQUITETURA.md` quando a decisão técnica mudar;
- `docs/FUNCIONALIDADES.md` quando mudar o que o usuário vê;
- `docs/TODO.md` só com pendências: item feito sai do arquivo.

Padrão do ecossistema (estrutura, escrita, versão, logs): `../Project-GAIA/docs/PADRAO_PROJETOS.md`.
