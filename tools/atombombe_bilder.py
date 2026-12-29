"""
DUSTFRONT - Die Bilder der fallenden Atombombe als Datei (seit 0.34.250)
========================================================================

Rechnet die Bilder aus dustfront/atombombe.py aus und legt sie als einen
Bogen nach assets/gebaut/, damit das Spiel sie nur noch laden muss. Aeltere
Boegen nimmt es dort weg. Noetig, sobald sich K.ATOMBOMBE oder das Aussehen
der Bombe aendert:

    python tools/atombombe_bilder.py
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pygame  # noqa: E402

from dustfront import atombombe  # noqa: E402


def schreiben() -> Path:
    while not atombombe.vorbauen(9.0, holen=False):
        pass
    ziel = atombombe.datei()
    ziel.parent.mkdir(parents=True, exist_ok=True)
    pygame.image.save(atombombe.bogen(), str(ziel))
    for alt in ziel.parent.glob("atombombe_*.png"):
        if alt != ziel:
            alt.unlink()
    return ziel


if __name__ == "__main__":
    pfad = schreiben()
    print("%s  %d Bytes" % (pfad, pfad.stat().st_size))
