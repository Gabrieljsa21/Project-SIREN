# -*- coding: utf-8 -*-
"""Troca no histórico local as faixas de AMV pela música de verdade.

Em 2026-10-17 as curtidas de AMV viraram a versão oficial nas playlists e
no ECHO, mas o histórico de reprodução continuou com o canal como artista
("VermillionAMV", "Jasi Amvs"...), e o canal aparecia no ranking da
Retrospectiva. O mapa abaixo são os pares em que o título do AMV cita a
música, conferidos contra os votos positivos daquele dia no ECHO. Os AMVs
que não citam a música ficam como estão: a Retrospectiva tira esses canais
do ranking de artistas (`retrospectiva.artistas_sem_ranking`).

Uso, da raiz do repositório e com o SIREN fechado:
`python scripts/corrigir_amv_historico.py` (`--simular` só conta)."""
import argparse
import os
import shutil
import sys
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from siren.core import historico_local as historico_mod  # noqa: E402

MAPA = {
    ("Brasilidades", "Legião Urbana - Que país é esse (Clipe Oficial)"): ("Legião Urbana", "Que País É Este"),
    ("NoCopyrightSounds", "V O E - Giants | Drum & Bass | NCS - Copyright Free Music"): ("V O E", "Giants"),
    ("GSSJ70", "[ AMV ] Warriors"): ("Imagine Dragons", "Warriors"),
    ("Jasi Amvs", "Badass - AMV - Anime Mix"): ("NEFFEX", "Badass"),
    ("Jasi Amvs", "Rumors | AMV | Anime Mix"): ("NEFFEX", "Rumors"),
    ("Jasi Amvs", "Crown | AMV | Anime Mix"): ("NEFFEX", "Crown"),
    ("Jasi Amvs", "Numb [AMV] Anime Mix | ONLAP - NUMB COVER LYRICS VIDEO"): ("Linkin Park", "Numb"),
    ("Jasi Amvs", "Solace and Torment [AMV] Anime Mix"): ("Jordan Schor", "Solace and Torment"),
    ("Jasi Amvs", "Dance Again [AMV] Anime Mix"): ("NEFFEX", "Dance Again"),
    ("VermillionAMV", "AMV Pain Pain Go Away"): ("Very Good Man", "Pain, Pain Go Away"),
    ("League of Legends", "K/DA - POP/STARS (ft. Madison Beer, (G)I-DLE, Jaira Burns) | Music Video - League of Legends"):
        ("K/DA", "POP/STARS"),
    ("StylishLoveLS", "AMV - Watercolour"): ("Pendulum", "Watercolour"),
    ("JessD AMVs", "► Believer ♬ AMV"): ("Imagine Dragons", "Believer"),
    ("Trei1806", "Anime Mix - Be Somebody AMV"): ("Thousand Foot Krutch", "Be Somebody"),
    ("VermillionAMV", "AMV Lets Go Monster!"): ("Skillet", "Monster"),
    ("Dark AMVs", "BOKU NO HERO ACADEMIA「AMV」▪ IN THE END (2018) ▪ (HD)"): ("Tommee Profitt", "In the End"),
    ("BreakerAMV", "[EST] -Sleepers-"): ("Saosin", "Sleepers"),
    ("TheBestAMVsOfAllTime", "AMV - That Girl! - Bestamvsofalltime Anime MV ♫"): ("All Time Low", "That Girl"),
    ("AkaiLidium", "Get Back AMV \\\\"): ("Nine Lashes", "Get Back"),
    ("Megumi", "[AMV] Multi Anime ~ Up in the Air"): ("Thirty Seconds to Mars", "Up in the Air"),
    ("CF", "Akame Ga Kill AMV - One For The Money"): ("Escape the Fate", "One for the Money"),
    ("amv", "Sunny"): ("Papa Ya", "Sunny"),
    ("PluggedToNightcore", "You're Gonna Go Far Kid"): ("The Offspring", "You're Gonna Go Far, Kid"),
    ("RWBY AMV", "Its Over When Its Over"): ("Falling in Reverse", "It's Over When It's Over"),
    ("One Piece AMV", "This Is War - Marineford"): ("Thirty Seconds to Mars", "This Is War"),
}


def corrigir(historico, mapa=MAPA):
    """Devolve quantas entradas mudaram (altera a lista no lugar)."""
    trocadas = 0
    for entrada in historico:
        oficial = mapa.get((entrada["artista"], entrada["titulo"]))
        if oficial:
            entrada["artista"], entrada["titulo"] = oficial
            trocadas += 1
    return trocadas


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--simular", action="store_true")
    args = parser.parse_args()

    historico = historico_mod.carregar()
    trocadas = corrigir(historico)
    print(f"{trocadas} entradas de AMV trocadas pela música oficial.")
    if args.simular or not trocadas:
        return
    os.makedirs("data/backups", exist_ok=True)
    copia = f"data/backups/historico_local.antes-corrigir-amv-{datetime.now():%Y-%m-%d-%H%M%S}.jsonl"
    shutil.copy2(historico_mod.ARQUIVO_HISTORICO, copia)
    historico_mod._salvar(historico)
    print(f"Gravado. Cópia do anterior: {copia}")


if __name__ == "__main__":
    main()
