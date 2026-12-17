#!/usr/bin/env bash
# ============================================================
#  DUSTFRONT aktualisieren - unter macOS und Linux doppelklicken.
#
#  Holt die neueste Version des Spiels von GitHub und legt sie
#  in diesen Ordner. Einstellungen, Konten und Spielstaende
#  bleiben (sie liegen gar nicht hier), eigene Bilder auch.
#  Was genau passiert, steht oben in aktualisieren.py.
#
#  Unter macOS beim ersten Mal eventuell Rechtsklick -> Oeffnen.
#  Vorher das Spiel schliessen.
# ============================================================

# Alles in einem Block, und das mit Absicht: bash liest ein Skript
# Stueck fuer Stueck, waehrend es laeuft. Ersetzt das Aktualisieren
# diese Datei, laese bash sonst in der neuen weiter. Einen Block hat
# bash vorher ganz gelesen.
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
else
    "$PY" aktualisieren.py "$@"
fi
echo
read -r -p "  Zum Schliessen Eingabetaste druecken. " _
exit 0
}
