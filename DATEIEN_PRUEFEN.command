#!/usr/bin/env bash
# ============================================================
#  DUSTFRONT Dateien pruefen - unter macOS und Linux doppelklicken.
#
#  Wie "Integritaet der Spieldateien ueberpruefen" bei Steam:
#  vergleicht jede Datei mit GitHub und holt fehlende oder
#  beschaedigte neu. Einstellungen, Konten und Spielstaende
#  bleiben (sie liegen gar nicht hier), eigene Bilder auch.
#  Was genau passiert, steht oben in dateien_pruefen.py.
#
#  Unter macOS beim ersten Mal eventuell Rechtsklick -> Oeffnen.
#  Vorher das Spiel schliessen.
# ============================================================

# Alles in einem Block, und das mit Absicht: bash liest ein Skript
# Stueck fuer Stueck, waehrend es laeuft. Ersetzt die Pruefung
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
    "$PY" dateien_pruefen.py "$@"
fi
echo
read -r -p "  Zum Schliessen Eingabetaste druecken. " _
exit 0
}
