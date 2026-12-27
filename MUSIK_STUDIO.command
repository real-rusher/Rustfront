#!/usr/bin/env bash
# ============================================================
#  DUSTFRONT MUSIK-STUDIO - unter macOS und Linux doppelklicken.
#
#  Eigene Musik je Situation ins Spiel legen und hoeren, wie
#  sie wirkt (mit Clip, Spielgeraeuschen und Ueberblenden).
#  Die Dateien werden nur kopiert, nie veraendert. Sie liegen
#  im Datenordner, nicht im Spielordner: AKTUALISIEREN und
#  DATEIEN_PRUEFEN lassen sie in Ruhe.
#
#  Fuer die Klangfilter (Bass, Hoehen ...) braucht es numpy;
#  fehlt es, wird es hier einmal nachinstalliert.
#  Unter macOS beim ersten Mal eventuell Rechtsklick -> Oeffnen.
# ============================================================

# Ein Block, wie in DATEIEN_PRUEFEN.command: aendert sich die Datei
# waehrend sie laeuft, liest bash nicht in der neuen weiter.
{
set -u
cd "$(dirname "$0")" || exit 1

PY=""
for kandidat in python3 python; do
    if command -v "$kandidat" >/dev/null 2>&1; then
        PY="$kandidat"
        break
    fi
done
if [ -z "$PY" ]; then
    echo
    echo "  Python wurde nicht gefunden. Hol es dir von python.org."
    read -r -p "  Zum Schliessen Eingabetaste druecken. " _
    exit 1
fi
if ! "$PY" -c "import pygame" >/dev/null 2>&1; then
    echo "  pygame-ce fehlt. Wird jetzt installiert ..."
    "$PY" -m pip install pygame-ce || "$PY" -m pip install --user pygame-ce
fi
if ! "$PY" -c "import numpy" >/dev/null 2>&1; then
    echo "  numpy fehlt (fuer die Klangfilter). Wird jetzt installiert ..."
    "$PY" -m pip install numpy || "$PY" -m pip install --user numpy || true
fi
if ! "$PY" -m dustfront --musikstudio "$@"; then
    echo
    read -r -p "  Zum Schliessen Eingabetaste druecken. " _
fi
exit 0
}
