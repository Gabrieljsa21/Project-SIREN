# -*- coding: utf-8 -*-
"""Uma linha de log por evento do player (TOCANDO, ESCUTA, voto, Caos, erro
do yt-dlp), no logger `siren.player`.

Fica fora do `registro.py`, que é cópia idêntica do componente `log` da GAIA
(`Project-GAIA/docs/COMPONENTES.md`). O nível sai do texto pela mesma regra
do componente: "ERRO do yt-dlp ..." vira WARNING e aparece no filtro de
avisos do log (antes ficava como INFO)."""
import logging

from siren.core.registro import nivel_da_linha

_log = logging.getLogger("siren.player")


def registrar(texto: str) -> None:
    """Sem `registro.configurar` (testes), não grava."""
    _log.log(nivel_da_linha(texto, logging.INFO), texto)
